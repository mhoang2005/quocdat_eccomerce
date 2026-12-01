-- Read-only report examples. Run in SSMS connected to the Database Engine.
USE QuocDatDWH;
GO
SET NOCOUNT ON;

-- Section 2.2.4 / Figure 2.8: SCD Type 2 product history.
-- Replace this product code with the product edited in the demo.
DECLARE @product_code nvarchar(100) = N'TIK-99998451';
SELECT product_key, product_nk, product_code, product_name, brand_name,
       valid_from, valid_to, is_current
FROM dbo.dim_product
WHERE product_code = @product_code
ORDER BY valid_from, product_key;

-- Section 2.2.5 / Figures 2.9-2.10: run before and after incremental ETL.
SELECT TOP 10 event_id, source_table, operation, order_id
FROM QuocDatOLTP.dbo.cdc_event
ORDER BY event_id DESC;

SELECT stream, event_id
FROM QuocDatStaging.dbo.cdc_checkpoint;

-- Replace this value with the order number created during the demo.
DECLARE @order_number nvarchar(100) = N'<ma don demo>';
SELECT order_number, source_order_item_id, quantity, net_amount
FROM dbo.fact_sales
WHERE order_number = @order_number;

-- Section 3.2.2: quarterly Roll-up, retaining category and platform.
SELECT time_key, platform_name, category_name, quantity_sold, net_revenue
FROM dbo.cube_sales
WHERE time_level = 'QUARTER' AND grouping_mask = 4
ORDER BY time_key, net_revenue DESC;

-- Section 3.2.3 / Figure 3.11: detail and aggregate grains.
-- TOP 10 is a detail sample; do not compare its total with the full cube.
SELECT TOP 10 f.order_number, p.category_name, pl.platform_name,
       f.quantity, f.net_amount
FROM dbo.fact_sales f
JOIN dbo.dim_product p ON p.product_key = f.product_key
JOIN dbo.dim_platform pl ON pl.platform_key = f.platform_key
ORDER BY f.sales_key;

SELECT time_key, category_name, platform_name, order_count,
       quantity_sold, net_revenue
FROM dbo.cube_sales
WHERE time_level = 'MONTH' AND grouping_mask = 4
ORDER BY time_key, category_name, platform_name;

-- For equal-scope totals, run report_grain_comparison.sql.
-- For the index/partition benchmark, run benchmark_snapshot.sql separately.
