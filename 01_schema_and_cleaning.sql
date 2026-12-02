-- 01_schema_and_cleaning.sql  (PostgreSQL)
-- Online Retail II (UCI). Load the raw CSV into a staging table, then build a clean table.

CREATE SCHEMA IF NOT EXISTS retail;
SET search_path TO retail;

CREATE TABLE IF NOT EXISTS raw_transactions (
    invoice      TEXT,
    stock_code   TEXT,
    description  TEXT,
    quantity     INT,
    invoice_date TIMESTAMP,
    price        NUMERIC(10,2),
    customer_id  TEXT,
    country      TEXT
);
-- \copy retail.raw_transactions FROM 'data/raw/online_retail_II.csv' CSV HEADER

-- Data-quality profile ---------------------------------------------------------------
SELECT COUNT(*)                                              AS total_rows,
       COUNT(*) FILTER (WHERE customer_id IS NULL)           AS missing_customer,
       COUNT(*) FILTER (WHERE invoice LIKE 'C%')             AS cancellations,
       COUNT(*) FILTER (WHERE quantity <= 0)                 AS non_positive_qty,
       COUNT(*) FILTER (WHERE price <= 0)                    AS non_positive_price
FROM raw_transactions;

-- Clean sales table: real purchases by identified customers only ---------------------
DROP TABLE IF EXISTS sales;
CREATE TABLE sales AS
SELECT invoice,
       stock_code,
       description,
       quantity,
       invoice_date,
       invoice_date::date          AS invoice_day,
       price,
       quantity * price            AS line_total,
       customer_id,
       country
FROM raw_transactions
WHERE customer_id IS NOT NULL
  AND invoice NOT LIKE 'C%'        -- cancellations
  AND quantity > 0
  AND price > 0
  AND stock_code ~ '^[0-9]{5}';    -- drop postage, fees, manual adjustments

CREATE INDEX idx_sales_customer ON sales(customer_id);
CREATE INDEX idx_sales_day      ON sales(invoice_day);
