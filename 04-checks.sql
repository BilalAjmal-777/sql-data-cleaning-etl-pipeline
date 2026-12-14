-- 04-checks.sql
-- Verification queries. Every check should return 0 or the expected count.
-- Run after the ETL and the views:  sqlite3 etl-orders.db < 04-checks.sql

-- 1. Row counts: raw file vs staging vs cleaned tables.
SELECT 'staging_rows' AS check_name, COUNT(*) AS value FROM staging_orders
UNION ALL
SELECT 'clean_orders', COUNT(*) FROM orders
UNION ALL
SELECT 'customers', COUNT(*) FROM customers
UNION ALL
SELECT 'cleaning_log_rules', COUNT(*) FROM cleaning_log;

-- 2. Duplicate order_ids in the cleaned orders table. Must be 0.
SELECT 'duplicate_order_ids' AS check_name,
       COUNT(*) - COUNT(DISTINCT order_id) AS value FROM orders;

-- 3. NULLs in critical columns. Each one must be 0.
SELECT 'null_order_date' AS check_name,
       COUNT(*) AS value FROM orders WHERE order_date IS NULL
UNION ALL
SELECT 'null_customer_id', COUNT(*) FROM orders WHERE customer_id IS NULL
UNION ALL
SELECT 'null_product', COUNT(*) FROM orders WHERE product IS NULL
UNION ALL
SELECT 'null_quantity', COUNT(*) FROM orders WHERE quantity IS NULL
UNION ALL
SELECT 'null_unit_price', COUNT(*) FROM orders WHERE unit_price IS NULL
UNION ALL
SELECT 'null_customer_name', COUNT(*) FROM customers
WHERE customer_name IS NULL OR customer_name = '';

-- 4. Quantities that are zero or negative. Must be 0.
SELECT 'quantity_le_zero' AS check_name,
       COUNT(*) AS value FROM orders WHERE quantity <= 0;

-- 5. Dates that are not valid YYYY-MM-DD. Must be 0.
SELECT 'bad_dates' AS check_name,
       COUNT(*) AS value FROM orders
WHERE date(order_date) IS NULL OR length(order_date) != 10;

-- 6. Orders with no matching customer. Must be 0.
SELECT 'orphan_orders' AS check_name,
       COUNT(*) AS value FROM orders o
LEFT JOIN customers c ON c.customer_id = o.customer_id
WHERE c.customer_id IS NULL;

-- 7. City values left outside the four canonical names. Must be 0.
SELECT 'non_standard_cities' AS check_name,
       COUNT(*) AS value FROM orders
WHERE city NOT IN ('Islamabad', 'Rawalpindi', 'Lahore', 'Karachi');

-- 8. What the cleaning log says, rule by rule.
SELECT rule_name, rows_affected, example FROM cleaning_log ORDER BY log_id;

-- 9. Revenue totals on the cleaned data.
SELECT 'total_revenue_pkr' AS check_name,
       ROUND(SUM(total_amount), 2) AS value FROM orders;
