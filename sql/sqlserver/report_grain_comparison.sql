USE QuocDatDWH;
GO

-- Read-only comparison. Change @month_start to inspect another month.
SET NOCOUNT ON;
DECLARE @month_start date = '2026-11-01';
DECLARE @date_from int = CONVERT(int, CONVERT(char(8), @month_start, 112));
DECLARE @date_to int = CONVERT(int, CONVERT(char(8), DATEADD(month, 1, @month_start), 112));

-- (a) Detail grain: one order line; selected month, all cities.
SELECT f.source_order_item_id AS order_line_id,
       f.order_number, f.date_key, pr.product_code,
       pr.category_name, p.platform_name, f.quantity,
       CAST(f.net_amount AS decimal(18,2)) AS net_amount
FROM dbo.fact_sales f
JOIN dbo.dim_product pr ON pr.product_key = f.product_key
JOIN dbo.dim_platform p ON p.platform_key = f.platform_key
WHERE f.date_key >= @date_from AND f.date_key < @date_to
ORDER BY f.date_key, f.order_number, f.source_order_item_id;

-- (b) Aggregate grain: month x category x platform, all cities.
-- grouping_mask=4 aggregates cities and retains category/platform.
SELECT time_key AS sales_month, category_name, platform_name,
       line_count, order_count, quantity_sold,
       CAST(net_revenue AS decimal(18,2)) AS net_revenue
FROM dbo.cube_sales
WHERE time_level = N'MONTH' AND grouping_mask = 4
  AND year_number = YEAR(@month_start) AND month_number = MONTH(@month_start)
ORDER BY category_name, platform_name;

-- Same scope totals: line counts, quantities and revenue must match.
-- Distinct orders must be computed from the detail, not by adding group counts.
SELECT N'fact_sales' AS source, COUNT_BIG(*) AS line_count,
       SUM(quantity) AS quantity,
       CAST(SUM(net_amount) AS decimal(18,2)) AS revenue
FROM dbo.fact_sales
WHERE date_key >= @date_from AND date_key < @date_to
UNION ALL
SELECT N'cube_sales', SUM(line_count), SUM(quantity_sold),
       CAST(SUM(net_revenue) AS decimal(18,2))
FROM dbo.cube_sales
WHERE time_level = N'MONTH' AND grouping_mask = 4
  AND year_number = YEAR(@month_start) AND month_number = MONTH(@month_start);
