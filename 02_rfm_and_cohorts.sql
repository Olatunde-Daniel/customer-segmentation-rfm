-- 02_rfm_and_cohorts.sql  (PostgreSQL)
SET search_path TO retail;

-- 1. RFM scores (quintiles with NTILE) ---------------------------------------------------
-- Snapshot date = day after the last transaction
CREATE OR REPLACE VIEW v_rfm AS
WITH snapshot AS (
    SELECT MAX(invoice_day) + 1 AS snap FROM sales
),
base AS (
    SELECT s.customer_id,
           (SELECT snap FROM snapshot) - MAX(s.invoice_day) AS recency_days,
           COUNT(DISTINCT s.invoice)                        AS frequency,
           ROUND(SUM(s.line_total), 2)                      AS monetary
    FROM sales s
    GROUP BY s.customer_id
),
scored AS (
    SELECT *,
           NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,   -- recent buyers score highest
           NTILE(5) OVER (ORDER BY frequency)         AS f_score,
           NTILE(5) OVER (ORDER BY monetary)          AS m_score
    FROM base
)
SELECT *,
       CASE
           WHEN r_score >= 4 AND f_score >= 4                    THEN 'Champions'
           WHEN r_score >= 3 AND f_score >= 3                    THEN 'Loyal'
           WHEN r_score >= 4 AND f_score <= 2                    THEN 'New / Promising'
           WHEN r_score = 3  AND f_score <= 2                    THEN 'Needs Attention'
           WHEN r_score <= 2 AND f_score >= 4                    THEN 'At Risk (high value)'
           WHEN r_score <= 2 AND f_score >= 2                    THEN 'About to Sleep'
           ELSE                                                       'Lost'
       END AS segment
FROM scored;

-- Segment summary: the table that goes in the README
SELECT segment,
       COUNT(*)                                          AS customers,
       ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 1) AS pct_customers,
       ROUND(SUM(monetary), 0)                           AS revenue,
       ROUND(100.0 * SUM(monetary) / SUM(SUM(monetary)) OVER (), 1) AS pct_revenue,
       ROUND(AVG(monetary), 0)                           AS avg_spend
FROM v_rfm
GROUP BY segment
ORDER BY revenue DESC;

-- 2. Monthly acquisition cohorts and retention --------------------------------------------
CREATE OR REPLACE VIEW v_cohort_retention AS
WITH first_purchase AS (
    SELECT customer_id,
           DATE_TRUNC('month', MIN(invoice_day))::date AS cohort_month
    FROM sales
    GROUP BY customer_id
),
activity AS (
    SELECT DISTINCT customer_id,
           DATE_TRUNC('month', invoice_day)::date AS active_month
    FROM sales
),
joined AS (
    SELECT f.cohort_month,
           (EXTRACT(YEAR FROM a.active_month) - EXTRACT(YEAR FROM f.cohort_month)) * 12
         + (EXTRACT(MONTH FROM a.active_month) - EXTRACT(MONTH FROM f.cohort_month)) AS month_index,
           a.customer_id
    FROM first_purchase f
    JOIN activity a USING (customer_id)
)
SELECT cohort_month,
       month_index::int,
       COUNT(DISTINCT customer_id) AS active_customers,
       ROUND(100.0 * COUNT(DISTINCT customer_id)
             / FIRST_VALUE(COUNT(DISTINCT customer_id)) OVER (PARTITION BY cohort_month ORDER BY month_index), 1) AS retention_pct
FROM joined
GROUP BY cohort_month, month_index
ORDER BY cohort_month, month_index;

-- 3. Pareto: what share of revenue comes from the top 20% of customers? --------------------
WITH ranked AS (
    SELECT customer_id, monetary,
           PERCENT_RANK() OVER (ORDER BY monetary DESC) AS pr
    FROM v_rfm
)
SELECT ROUND(100.0 * SUM(monetary) FILTER (WHERE pr <= 0.2) / SUM(monetary), 1) AS pct_revenue_from_top_20pct
FROM ranked;

-- 4. Revenue by country (excluding the home market) ----------------------------------------
SELECT country,
       COUNT(DISTINCT customer_id) AS customers,
       ROUND(SUM(line_total), 0)   AS revenue
FROM sales
WHERE country <> 'United Kingdom'
GROUP BY country
ORDER BY revenue DESC
LIMIT 10;
