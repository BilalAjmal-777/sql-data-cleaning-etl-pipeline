-- 03-views.sql
-- Useful views on the cleaned DesiKart data.
-- Run after the ETL:  sqlite3 etl-orders.db < 03-views.sql

DROP VIEW IF EXISTS clean_orders;
DROP VIEW IF EXISTS monthly_revenue;
DROP VIEW IF EXISTS revenue_by_city;
DROP VIEW IF EXISTS customer_order_summary;
DROP VIEW IF EXISTS product_summary;

-- Every cleaned order with the customer attached.
CREATE VIEW clean_orders AS
SELECT
    o.order_id,
    o.order_date,
    c.customer_name,
    c.email,
    o.city,
    o.product,
    o.quantity,
    o.unit_price,
    o.total_amount,
    o.payment_method
FROM orders o
JOIN customers c ON c.customer_id = o.customer_id;

-- Revenue and order count per month.
CREATE VIEW monthly_revenue AS
SELECT
    substr(order_date, 1, 7) AS month,
    COUNT(*) AS orders,
    ROUND(SUM(total_amount), 2) AS revenue_pkr
FROM orders
GROUP BY month
ORDER BY month;

-- Revenue and order count per city, with share of total revenue.
CREATE VIEW revenue_by_city AS
SELECT
    city,
    COUNT(*) AS orders,
    ROUND(SUM(total_amount), 2) AS revenue_pkr,
    ROUND(100.0 * SUM(total_amount)
        / (SELECT SUM(total_amount) FROM orders), 2) AS revenue_share_pct
FROM orders
GROUP BY city
ORDER BY revenue_pkr DESC;

-- One row per customer: how often they buy and how much they spend.
CREATE VIEW customer_order_summary AS
SELECT
    c.customer_name,
    c.email,
    COUNT(o.order_id) AS orders,
    ROUND(SUM(o.total_amount), 2) AS total_spent_pkr,
    MIN(o.order_date) AS first_order,
    MAX(o.order_date) AS last_order
FROM customers c
JOIN orders o ON o.customer_id = c.customer_id
GROUP BY c.customer_id
ORDER BY total_spent_pkr DESC;

-- One row per product: units sold, revenue and order count.
CREATE VIEW product_summary AS
SELECT
    product,
    SUM(quantity) AS units_sold,
    COUNT(*) AS orders,
    ROUND(SUM(total_amount), 2) AS revenue_pkr
FROM orders
GROUP BY product
ORDER BY revenue_pkr DESC;
