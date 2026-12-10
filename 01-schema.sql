-- 01_schema.sql
-- Schema for the DesiKart order cleaning pipeline (SQLite).
-- Run it through 02_etl.py, or by hand:  sqlite3 etl_orders.db < 01_schema.sql
-- Staging keeps the raw file exactly as it arrived, all TEXT, no rules.
-- The cleaned tables carry the real types and constraints.

DROP TABLE IF EXISTS cleaning_log;
DROP TABLE IF EXISTS orders;
DROP TABLE IF EXISTS customers;
DROP TABLE IF EXISTS staging_orders;

CREATE TABLE staging_orders (
    order_id TEXT,
    order_date TEXT,
    customer_name TEXT,
    email TEXT,
    phone TEXT,
    city TEXT,
    product TEXT,
    quantity TEXT,
    unit_price TEXT,
    payment_method TEXT
);

CREATE TABLE customers (
    customer_id INTEGER PRIMARY KEY AUTOINCREMENT,
    customer_name TEXT NOT NULL,
    email TEXT,
    phone TEXT
);

CREATE TABLE orders (
    order_id TEXT PRIMARY KEY,
    order_date TEXT NOT NULL,
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    city TEXT NOT NULL,
    product TEXT NOT NULL,
    quantity INTEGER NOT NULL CHECK (quantity > 0),
    unit_price REAL NOT NULL CHECK (unit_price >= 0),
    total_amount REAL NOT NULL CHECK (total_amount >= 0),
    payment_method TEXT NOT NULL
);

-- One row per cleaning rule, written by 02_etl.py.
CREATE TABLE cleaning_log (
    log_id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_name TEXT NOT NULL,
    rows_affected INTEGER NOT NULL,
    example TEXT,
    run_at TEXT NOT NULL
);
