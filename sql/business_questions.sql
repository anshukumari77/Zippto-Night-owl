-- ============================================================================
-- Zippto Night Owl: M2 Unit Economics & M3 The 12 Business Questions (DuckDB)
-- ============================================================================
-- Prerequisites: Run sql/data_quality.sql first to generate:
--   data/processed/cleaned_orders.parquet
--   data/processed/data_quality_audit.csv
-- ============================================================================

-- Q1: How many delivered orders are there after cleaning (all 16 weeks)?
-- Answer: 316,981
SELECT
    'Q1' AS question_id,
    'Delivered orders after cleaning (all 16 weeks)' AS metric,
    COUNT(*)::VARCHAR AS answer
FROM read_parquet('data/processed/cleaned_orders.parquet');

-- Q2: What is the net GMV (GMV minus refunds) by city since launch? Rank the cities.
SELECT
    RANK() OVER (ORDER BY SUM(net_gmv) DESC) AS city_rank,
    city,
    COUNT(*) AS delivered_orders,
    ROUND(SUM(gmv), 2) AS gross_gmv_inr,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv_inr,
    ROUND(SUM(net_gmv), 2) AS net_gmv_inr
FROM read_parquet('data/processed/cleaned_orders.parquet')
WHERE since_launch = TRUE
GROUP BY city
ORDER BY net_gmv_inr DESC;

-- Q3: What share of orders since launch are night orders (%)?
SELECT
    COUNT(*) AS total_orders_since_launch,
    SUM(CASE WHEN is_night THEN 1 ELSE 0 END) AS night_orders,
    ROUND(100.0 * SUM(CASE WHEN is_night THEN 1 ELSE 0 END) / COUNT(*), 2) AS night_order_share_pct
FROM read_parquet('data/processed/cleaned_orders.parquet')
WHERE since_launch = TRUE;

-- Q4: What is the average order value (GMV) of night orders and of day orders since launch?
SELECT
    time_window,
    COUNT(*) AS orders,
    ROUND(AVG(gmv), 2) AS aov_gmv_inr,
    ROUND(AVG(net_gmv), 2) AS aov_net_gmv_inr
FROM read_parquet('data/processed/cleaned_orders.parquet')
WHERE since_launch = TRUE
GROUP BY time_window
ORDER BY time_window DESC;

-- Q5: What is the on-time % (delivered within promised minutes) for night and day orders since launch?
SELECT
    time_window,
    COUNT(*) AS orders,
    SUM(CASE WHEN is_on_time THEN 1 ELSE 0 END) AS on_time_orders,
    ROUND(100.0 * AVG(CASE WHEN is_on_time THEN 1.0 ELSE 0.0 END), 2) AS on_time_pct
FROM read_parquet('data/processed/cleaned_orders.parquet')
WHERE since_launch = TRUE
GROUP BY time_window
ORDER BY time_window DESC;

-- Q6: Contribution margin per order for night and day orders since launch
-- (Net revenue = 22% * (GMV - discount) + delivery_fee, minus rider, packaging (7), and night store cost (2300/store/night))
WITH orders_with_costs AS (
    SELECT
        o.*,
        r.rider_cost_per_order,
        7.0 AS packaging_cost,
        0.22 * (o.gmv - o.discount) + o.delivery_fee AS net_revenue
    FROM read_parquet('data/processed/cleaned_orders.parquet') o
    JOIN read_csv_auto('data/raw/cost_rider_by_hour.csv') r
        ON o.order_hour = r.hour
    WHERE o.since_launch = TRUE
),
night_store_pool AS (
    SELECT
        (SELECT COUNT(*) FROM read_csv_auto('data/raw/stores.csv') WHERE night_enabled = TRUE)
        * (SELECT COUNT(DISTINCT order_date) FROM orders_with_costs)
        * 2300.0 AS total_night_store_cost_inr
)
SELECT
    o.time_window,
    COUNT(*) AS orders,
    ROUND(AVG(o.gmv), 2) AS avg_gmv,
    ROUND(AVG(o.discount), 2) AS avg_discount,
    ROUND(AVG(o.delivery_fee), 2) AS avg_delivery_fee,
    ROUND(AVG(o.net_revenue), 2) AS avg_net_revenue,
    ROUND(AVG(o.rider_cost_per_order), 2) AS avg_rider_cost,
    ROUND(AVG(o.packaging_cost), 2) AS avg_packaging_cost,
    ROUND(CASE WHEN o.time_window = 'Night (00-04)'
        THEN (SELECT total_night_store_cost_inr FROM night_store_pool) / COUNT(*)
        ELSE 0.0 END, 2) AS avg_night_store_cost,
    ROUND(AVG(o.net_revenue - o.rider_cost_per_order - o.packaging_cost)
        - CASE WHEN o.time_window = 'Night (00-04)'
            THEN (SELECT total_night_store_cost_inr FROM night_store_pool) / COUNT(*)
            ELSE 0.0 END, 2) AS contribution_margin_per_order
FROM orders_with_costs o
GROUP BY o.time_window
ORDER BY o.time_window DESC;

-- Q7: Which city has the most negative contribution margin per night order?
WITH night_orders AS (
    SELECT
        o.*,
        r.rider_cost_per_order,
        7.0 AS packaging_cost,
        0.22 * (o.gmv - o.discount) + o.delivery_fee AS net_revenue
    FROM read_parquet('data/processed/cleaned_orders.parquet') o
    JOIN read_csv_auto('data/raw/cost_rider_by_hour.csv') r
        ON o.order_hour = r.hour
    WHERE o.since_launch = TRUE AND o.is_night = TRUE
),
city_nights AS (
    SELECT
        city,
        COUNT(*) * (SELECT COUNT(DISTINCT order_date) FROM night_orders) * 2300.0 AS city_night_store_cost
    FROM read_csv_auto('data/raw/stores.csv')
    WHERE night_enabled = TRUE
    GROUP BY city
)
SELECT
    n.city,
    COUNT(*) AS night_orders,
    ROUND(AVG(n.net_revenue), 2) AS avg_net_revenue,
    ROUND(AVG(n.rider_cost_per_order + n.packaging_cost), 2) AS avg_var_cost,
    ROUND(cn.city_night_store_cost / COUNT(*), 2) AS avg_night_store_cost,
    ROUND(AVG(n.net_revenue - n.rider_cost_per_order - n.packaging_cost) - (cn.city_night_store_cost / COUNT(*)), 2) AS cm_per_night_order
FROM night_orders n
JOIN city_nights cn ON n.city = cn.city
GROUP BY n.city, cn.city_night_store_cost
ORDER BY cm_per_night_order ASC;

-- Q8: Night repeat rate (% of night customers since launch with 2+ night orders)
WITH cust_nights AS (
    SELECT
        customer_id,
        COUNT(*) AS night_order_count
    FROM read_parquet('data/processed/cleaned_orders.parquet')
    WHERE since_launch = TRUE AND is_night = TRUE
    GROUP BY customer_id
)
SELECT
    COUNT(*) AS night_customers,
    SUM(CASE WHEN night_order_count >= 2 THEN 1 ELSE 0 END) AS repeat_night_customers,
    ROUND(100.0 * AVG(CASE WHEN night_order_count >= 2 THEN 1.0 ELSE 0.0 END), 2) AS night_repeat_rate_pct
FROM cust_nights;

-- Q9: Refund rate (refunded GMV as % of GMV) for night and day orders since launch
SELECT
    time_window,
    ROUND(SUM(gmv), 2) AS gross_gmv,
    ROUND(SUM(refund_amount), 2) AS refunded_gmv,
    ROUND(100.0 * SUM(refund_amount) / SUM(gmv), 2) AS refund_rate_pct
FROM read_parquet('data/processed/cleaned_orders.parquet')
WHERE since_launch = TRUE
GROUP BY time_window
ORDER BY time_window DESC;

-- Q10: How many duplicate order rows did you remove?
SELECT
    rows_removed_or_fixed AS duplicate_order_rows_removed
FROM read_csv_auto('data/processed/data_quality_audit.csv')
WHERE step_order = 5;

-- Q11: How many raw rows have timestamps stamped in UTC?
SELECT
    rows_removed_or_fixed AS raw_utc_rows
FROM read_csv_auto('data/processed/data_quality_audit.csv')
WHERE step_order = 2;

-- Q12: Experiment: night orders per assigned user in free_delivery vs control since launch, and % lift
WITH assigned AS (
    SELECT
        e.customer_id,
        e.experiment_group,
        COALESCE(n.night_orders, 0) AS night_orders
    FROM read_csv_auto('data/raw/experiment_assignment.csv') e
    LEFT JOIN (
        SELECT customer_id, COUNT(*) AS night_orders
        FROM read_parquet('data/processed/cleaned_orders.parquet')
        WHERE since_launch = TRUE AND is_night = TRUE
        GROUP BY customer_id
    ) n ON e.customer_id = n.customer_id
),
grp_summary AS (
    SELECT
        experiment_group,
        COUNT(*) AS assigned_users,
        SUM(night_orders) AS total_night_orders,
        AVG(night_orders) AS orders_per_user
    FROM assigned
    GROUP BY experiment_group
)
SELECT
    experiment_group,
    assigned_users,
    total_night_orders,
    ROUND(orders_per_user, 4) AS night_orders_per_assigned_user,
    ROUND(100.0 * (orders_per_user - (SELECT orders_per_user FROM grp_summary WHERE experiment_group = 'control'))
        / (SELECT orders_per_user FROM grp_summary WHERE experiment_group = 'control'), 2) AS lift_vs_control_pct
FROM grp_summary
ORDER BY experiment_group DESC;
