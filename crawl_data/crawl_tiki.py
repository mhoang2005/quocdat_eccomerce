"""Thu thập JSON thô ở tầng Bronze từ API Tiki trong báo cáo nhóm 6."""

import argparse
import json
import os
import sys
import time
from datetime import datetime, timedelta, timezone
from http.client import HTTPException
from pathlib import Path
from tempfile import TemporaryDirectory
from textwrap import indent
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


API_URL = "https://tiki.vn/api/personalish/v1/blocks/listings"
PAGE_SIZE = 40
DEFAULT_PAGES = 2
REPORT_PAGES = 44
VIETNAM_TIME = timezone(timedelta(hours=7))

# Mã và urlKey lấy từ amplitude.search_request trong tiki_data-8H.json.
CATEGORIES = (
    (8322, "nha-sach-tiki", "Sách"),
    (1883, "nha-cua-doi-song", "Nội thất"),
    (1789, "dien-thoai-may-tinh-bang", "Điện thoại - Máy tính bảng"),
    (2549, "do-choi-me-be", "Đồ chơi"),
    (1815, "thiet-bi-kts-phu-kien-so", "Thiết bị kỹ thuật số - Phụ kiện số"),
    (1882, "dien-gia-dung", "Điện gia dụng"),
    (1520, "lam-dep-suc-khoe", "Mỹ phẩm"),
    (931, "thoi-trang-nu", "Thời trang nữ"),
    (915, "thoi-trang-nam", "Thời trang nam"),
    (1846, "laptop-may-vi-tinh-linh-kien", "Laptop"),
    (1686, "giay-dep-nam", "Giày - dép"),
    (1703, "giay-dep-nu", "Giày - dép"),
    (1801, "may-anh", "Máy ảnh"),
    (27498, "phu-kien-thoi-trang", "Phụ kiện"),
    (8371, "dong-ho-va-trang-suc", "Đồng hồ - Trang sức"),
)


def get_products(category_id, url_key, page):
    params = urlencode({
        "limit": PAGE_SIZE,
        "page": page,
        "category": category_id,
        "urlKey": url_key,
    })
    request = Request(f"{API_URL}?{params}", headers={
        "Accept": "application/json, text/plain, */*",
        "User-Agent": "TikiBronzeCrawler/1.0",
    })

    for attempt in (1, 2):
        try:
            with urlopen(request, timeout=15) as response:
                payload = json.load(response)
            break
        except HTTPError as error:
            error.close()
            if attempt == 2 or error.code not in (500, 502, 503, 504):
                raise
        except (URLError, TimeoutError, ConnectionError, HTTPException):
            if attempt == 2:
                raise
        time.sleep(1)

    if not isinstance(payload, dict) or not isinstance(payload.get("data"), list):
        raise ValueError("Phản hồi thiếu mảng data")
    if payload["data"]:
        paging = payload.get("paging")
        if (
            not isinstance(paging, dict)
            or paging.get("current_page") != page
            or not isinstance(paging.get("last_page"), int)
            or paging["last_page"] < page
        ):
            raise ValueError("Thông tin phân trang của API không khớp")
    return payload


def write_pages(output, max_pages, metadata):
    page_count = 0
    product_count = 0
    status = 0
    output.write("[")
    try:
        for category_id, url_key, category in CATEGORIES:
            for page in range(1, max_pages + 1):
                try:
                    time.sleep(0.5)
                    payload = get_products(category_id, url_key, page)
                    if not payload["data"]:
                        break
                    payload.update(Src="Tiki", category=category, **metadata)
                    raw_page = json.dumps(payload, ensure_ascii=False, indent=2, allow_nan=False)
                except HTTPError as error:
                    if error.code in (401, 403, 429):
                        raise
                    status = 1
                    print(f"{url_key}, trang {page}: HTTP {error.code}", file=sys.stderr, flush=True)
                    if error.code in (400, 404):
                        break
                    continue
                except (OSError, HTTPException, ValueError) as error:
                    status = 1
                    print(f"{url_key}, trang {page}: {error}", file=sys.stderr, flush=True)
                    continue
                except KeyboardInterrupt:
                    print("Đã dừng thu thập theo yêu cầu.", file=sys.stderr)
                    status = 130
                    break

                separator = ",\n" if page_count else "\n"
                output.write(separator + indent(raw_page, "  "))
                page_count += 1
                product_count += len(payload["data"])
                print(f"{url_key}, trang {page}: {len(payload['data'])} sản phẩm", flush=True)
                if page >= payload["paging"]["last_page"]:
                    break
            if status == 130:
                break
    except HTTPError as error:
        status = 1
        print(f"{url_key}, trang {page}: Tiki trả HTTP {error.code}. Dừng thu thập.", file=sys.stderr)

    output.write("\n]\n" if page_count else "]\n")
    return page_count, product_count, status


def crawl_tiki(max_pages=DEFAULT_PAGES):
    now = datetime.now(VIETNAM_TIME)
    day = f"{now.day}-{now.month}-{now.year}"
    metadata = {
        "crawl-timestamp": f"{now.hour}:{now.minute}:{now.second}",
        "crawl-day": day,
    }
    folder = Path(__file__).resolve().parent / "bronze" / day
    folder.mkdir(parents=True, exist_ok=True)
    file_stem = f"tiki_data-{now.hour}H"
    temp_prefix = ".tiki-"

    with TemporaryDirectory(dir=folder, prefix=temp_prefix) as work_dir:
        staged = Path(work_dir) / "snapshot.tmp"
        with staged.open("w", encoding="utf-8", newline="\n") as output:
            pages, products, status = write_pages(output, max_pages, metadata)
        if not pages:
            print("Không thu được trang có sản phẩm.", file=sys.stderr)
            return status or 1

        # Chỉ công bố JSON hoàn chỉnh về cú pháp, đồng thời giữ các lần cào trước.
        output_path = folder / f"{file_stem}.json"
        try:
            os.link(staged, output_path)
        except FileExistsError:
            run_id = Path(work_dir).name[len(temp_prefix):]
            output_path = folder / f"{file_stem}-{now:%M%S}-{run_id}.json"
            os.link(staged, output_path)

    message = "Đã lưu dữ liệu thu được trước khi dừng hoặc gặp lỗi" if status else "Đã lưu"
    print(f"{message} {pages} trang, {products} sản phẩm vào {output_path}", flush=True)
    return status


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--pages", type=int, default=DEFAULT_PAGES, metavar="N",
        help=f"Số trang tối đa mỗi danh mục (mặc định {DEFAULT_PAGES}, tối đa {REPORT_PAGES})",
    )
    args = parser.parse_args()
    if not 1 <= args.pages <= REPORT_PAGES:
        parser.error(f"--pages phải nằm trong khoảng 1 đến {REPORT_PAGES}")
    try:
        return crawl_tiki(args.pages)
    except OSError as error:
        print(f"Lỗi lưu dữ liệu: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("Đã dừng thu thập theo yêu cầu.", file=sys.stderr)
        return 130


if __name__ == "__main__":
    sys.exit(main())
