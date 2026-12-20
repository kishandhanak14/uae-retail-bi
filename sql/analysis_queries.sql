-- =====================================================================
-- BI Command Centre - SQL analysis (SQLite)
-- Run against data/retail.db (DB Browser for SQLite, or Python sqlite3)
-- Run the VIEW first; every query below reads from it.
-- =====================================================================

-- 0. Flattened sales view: one row per order line, with revenue and profit.
--    This keeps the formulas in one place so you never repeat them.
DROP VIEW IF EXISTS v_sales;
CREATE VIEW v_sales AS
SELECT
    oi.order_item_id,
    o.order_id,
    o.order_date,
    substr(o.order_date, 1, 7)  AS month,
    o.promo_event,
    o.payment_method,
    c.customer_id,
    c.segment,
    c.emirate                   AS customer_emirate,
    s.store_id,
    s.store_name,
    s.emirate                   AS store_emirate,
    p.product_id,
    p.product_name,
    p.category,
    oi.quantity,
    oi.discount_pct,
    oi.quantity * oi.unit_price * (1 - oi.discount_pct / 100.0)                       AS revenue,
    oi.quantity * (oi.unit_price * (1 - oi.discount_pct / 100.0) - oi.unit_cost)      AS profit
FROM order_items oi
JOIN orders    o ON o.order_id    = oi.order_id
JOIN customers c ON c.customer_id = o.customer_id
JOIN stores    s ON s.store_id    = o.store_id
JOIN products  p ON p.product_id  = oi.product_id;


-- 1. Monthly revenue, profit, margin, MoM growth and running total
--    Skills: CTE, LAG, running SUM window
WITH m AS (
    SELECT month,
           SUM(revenue)             AS revenue,
           SUM(profit)              AS profit,
           COUNT(DISTINCT order_id) AS orders
    FROM v_sales
    GROUP BY month
)
SELECT month,
       ROUND(revenue)                                   AS revenue,
       ROUND(profit)                                    AS profit,
       ROUND(100.0 * profit / revenue, 1)               AS margin_pct,
       orders,
       ROUND(100.0 * (revenue - LAG(revenue) OVER (ORDER BY month))
                   / LAG(revenue) OVER (ORDER BY month), 1) AS mom_growth_pct,
       ROUND(SUM(revenue) OVER (ORDER BY month))        AS running_revenue
FROM m
ORDER BY month;


-- 2. Best 10 and worst 10 products by profit margin
--    Skills: CTE, RANK (two directions)
WITH p AS (
    SELECT product_id, product_name, category,
           SUM(revenue)                        AS revenue,
           SUM(profit)                         AS profit,
           100.0 * SUM(profit) / SUM(revenue)  AS margin_pct
    FROM v_sales
    GROUP BY product_id, product_name, category
),
r AS (
    SELECT *,
           RANK() OVER (ORDER BY margin_pct DESC) AS rk_best,
           RANK() OVER (ORDER BY margin_pct ASC)  AS rk_worst
    FROM p
)
SELECT product_name, category,
       ROUND(revenue) AS revenue,
       ROUND(profit)  AS profit,
       ROUND(margin_pct, 1) AS margin_pct,
       CASE WHEN rk_best <= 10 THEN 'Top 10' ELSE 'Bottom 10' END AS bucket
FROM r
WHERE rk_best <= 10 OR rk_worst <= 10
ORDER BY margin_pct DESC;


-- 3. Revenue by emirate and store, ranked within each emirate
--    Skills: PARTITION BY, window over aggregate, share of total
SELECT store_emirate,
       store_name,
       ROUND(SUM(revenue)) AS revenue,
       ROUND(SUM(profit))  AS profit,
       RANK() OVER (PARTITION BY store_emirate ORDER BY SUM(revenue) DESC) AS rank_in_emirate,
       ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 1)          AS share_of_total_pct
FROM v_sales
GROUP BY store_emirate, store_name
ORDER BY store_emirate, rank_in_emirate;


-- 4a. Customer lifetime value and repeat-purchase rate by segment
WITH cust AS (
    SELECT customer_id, segment,
           COUNT(DISTINCT order_id) AS orders,
           SUM(revenue)             AS revenue,
           SUM(profit)              AS profit
    FROM v_sales
    GROUP BY customer_id, segment
)
SELECT segment,
       COUNT(*)                                        AS customers,
       ROUND(AVG(revenue))                             AS avg_lifetime_revenue,
       ROUND(AVG(profit))                              AS avg_lifetime_profit,
       ROUND(AVG(orders), 1)                           AS avg_orders,
       ROUND(100.0 * SUM(orders > 1) / COUNT(*), 1)    AS repeat_rate_pct
FROM cust
GROUP BY segment
ORDER BY avg_lifetime_revenue DESC;

-- 4b. Pareto check: how much revenue comes from the top 10% of customers?
--     Skills: NTILE
WITH cust AS (
    SELECT customer_id, SUM(revenue) AS revenue
    FROM v_sales
    GROUP BY customer_id
),
d AS (
    SELECT *, NTILE(10) OVER (ORDER BY revenue DESC) AS decile
    FROM cust
)
SELECT decile,
       COUNT(*)                                                 AS customers,
       ROUND(SUM(revenue))                                      AS revenue,
       ROUND(100.0 * SUM(revenue) / SUM(SUM(revenue)) OVER (), 1) AS share_pct
FROM d
GROUP BY decile
ORDER BY decile;


-- 5a. Discount level vs profit (the core recommendation query)
SELECT discount_pct,
       COUNT(*)                                        AS order_lines,
       ROUND(SUM(revenue))                             AS revenue,
       ROUND(SUM(profit))                              AS profit,
       ROUND(100.0 * SUM(profit) / SUM(revenue), 1)    AS margin_pct,
       ROUND(100.0 * SUM(profit < 0) / COUNT(*), 1)    AS loss_making_lines_pct
FROM v_sales
GROUP BY discount_pct
ORDER BY discount_pct;

-- 5b. Margin by category and discount band (find where discounts hurt most)
SELECT category,
       ROUND(100.0 * SUM(CASE WHEN discount_pct <= 10 THEN profit END)
                   / SUM(CASE WHEN discount_pct <= 10 THEN revenue END), 1) AS margin_0_10_pct,
       ROUND(100.0 * SUM(CASE WHEN discount_pct BETWEEN 15 AND 20 THEN profit END)
                   / SUM(CASE WHEN discount_pct BETWEEN 15 AND 20 THEN revenue END), 1) AS margin_15_20_pct,
       ROUND(100.0 * SUM(CASE WHEN discount_pct >= 25 THEN profit END)
                   / SUM(CASE WHEN discount_pct >= 25 THEN revenue END), 1) AS margin_25_plus_pct
FROM v_sales
GROUP BY category
ORDER BY category;

-- 5c. Total profit destroyed by loss-making lines, per category
SELECT category,
       COUNT(*)            AS loss_lines,
       ROUND(SUM(profit))  AS total_loss
FROM v_sales
WHERE profit < 0
GROUP BY category
ORDER BY total_loss;


-- 6. Do promo events actually pay off? Compare per-day performance.
SELECT COALESCE(promo_event, 'Normal days')              AS event,
       COUNT(DISTINCT order_date)                        AS days,
       ROUND(SUM(revenue) / COUNT(DISTINCT order_date))  AS revenue_per_day,
       ROUND(SUM(profit)  / COUNT(DISTINCT order_date))  AS profit_per_day,
       ROUND(AVG(discount_pct), 1)                       AS avg_discount_pct,
       ROUND(100.0 * SUM(profit) / SUM(revenue), 1)      AS margin_pct
FROM v_sales
GROUP BY COALESCE(promo_event, 'Normal days')
ORDER BY revenue_per_day DESC;


-- 7. Customers at risk: no purchase in the last 90 days of the dataset
WITH last AS (
    SELECT customer_id,
           MAX(order_date)          AS last_order,
           COUNT(DISTINCT order_id) AS orders
    FROM v_sales
    GROUP BY customer_id
)
SELECT c.segment,
       COUNT(*) AS customers_with_orders,
       SUM(julianday('2025-12-31') - julianday(l.last_order) > 90) AS inactive_90d,
       ROUND(100.0 * SUM(julianday('2025-12-31') - julianday(l.last_order) > 90) / COUNT(*), 1) AS inactive_pct
FROM last l
JOIN customers c ON c.customer_id = l.customer_id
GROUP BY c.segment
ORDER BY inactive_pct DESC;


-- 8. Year-over-year growth by category
SELECT category,
       ROUND(SUM(CASE WHEN substr(month, 1, 4) = '2024' THEN revenue END)) AS revenue_2024,
       ROUND(SUM(CASE WHEN substr(month, 1, 4) = '2025' THEN revenue END)) AS revenue_2025,
       ROUND(100.0 * (SUM(CASE WHEN substr(month, 1, 4) = '2025' THEN revenue END)
                    - SUM(CASE WHEN substr(month, 1, 4) = '2024' THEN revenue END))
                    / SUM(CASE WHEN substr(month, 1, 4) = '2024' THEN revenue END), 1) AS yoy_growth_pct
FROM v_sales
GROUP BY category
ORDER BY yoy_growth_pct DESC;
