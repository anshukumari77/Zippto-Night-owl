-- ============================================================================
-- Zippto Night Owl: M4 Experiment Readout & Novelty Analysis (DuckDB SQL)
-- ============================================================================
-- Prerequisites: Run sql/data_quality.sql first.
-- ============================================================================

-- 1. Sample Ratio Mismatch (SRM) & City Balance
SELECT
    e.experiment_group,
    COUNT(*) AS assigned_users,
    ROUND(100.0 * COUNT(*) / SUM(COUNT(*)) OVER (), 2) AS share_pct,
    SUM(CASE WHEN c.city = 'Bengaluru' THEN 1 ELSE 0 END) AS bengaluru_users,
    SUM(CASE WHEN c.city = 'Mumbai' THEN 1 ELSE 0 END) AS mumbai_users,
    SUM(CASE WHEN c.city = 'Gurugram' THEN 1 ELSE 0 END) AS gurugram_users,
    SUM(CASE WHEN c.city = 'Hyderabad' THEN 1 ELSE 0 END) AS hyderabad_users
FROM read_csv_auto('data/raw/experiment_assignment.csv') e
JOIN read_csv_auto('data/raw/customers.csv') c
    ON e.customer_id = c.customer_id
GROUP BY e.experiment_group
ORDER BY e.experiment_group DESC;

-- 2. Pre-Launch AA Balance Check (Weeks 1-8: before 2026-09-28)
WITH pre_orders AS (
    SELECT
        customer_id,
        COUNT(*) AS pre_orders,
        SUM(gmv) AS pre_gmv
    FROM read_parquet('data/processed/cleaned_orders.parquet')
    WHERE since_launch = FALSE
    GROUP BY customer_id
)
SELECT
    e.experiment_group,
    COUNT(*) AS assigned_users,
    ROUND(AVG(COALESCE(p.pre_orders, 0)), 4) AS pre_orders_per_user,
    ROUND(AVG(COALESCE(p.pre_gmv, 0)), 2) AS pre_gmv_per_user,
    ROUND(SUM(COALESCE(p.pre_gmv, 0)) / NULLIF(SUM(COALESCE(p.pre_orders, 0)), 0), 2) AS pre_aov
FROM read_csv_auto('data/raw/experiment_assignment.csv') e
LEFT JOIN pre_orders p ON e.customer_id = p.customer_id
GROUP BY e.experiment_group
ORDER BY e.experiment_group DESC;

-- 3. Post-Launch Treatment Effects (Weeks 9-16: Night Orders, Conversion, Frequency, AOV, Variable CM)
WITH post_night AS (
    SELECT
        o.customer_id,
        COUNT(*) AS night_orders,
        SUM(o.gmv) AS night_gmv,
        SUM(o.delivery_fee) AS night_deliv_fee,
        SUM(0.22 * (o.gmv - o.discount) + o.delivery_fee - r.rider_cost_per_order - 7.0) AS night_var_cm
    FROM read_parquet('data/processed/cleaned_orders.parquet') o
    JOIN read_csv_auto('data/raw/cost_rider_by_hour.csv') r
        ON o.order_hour = r.hour
    WHERE o.since_launch = TRUE AND o.is_night = TRUE
    GROUP BY o.customer_id
)
SELECT
    e.experiment_group,
    COUNT(*) AS assigned_users,
    SUM(CASE WHEN COALESCE(p.night_orders, 0) >= 1 THEN 1 ELSE 0 END) AS night_converters,
    ROUND(100.0 * AVG(CASE WHEN COALESCE(p.night_orders, 0) >= 1 THEN 1.0 ELSE 0.0 END), 2) AS night_conversion_pct,
    SUM(COALESCE(p.night_orders, 0)) AS total_night_orders,
    ROUND(AVG(COALESCE(p.night_orders, 0)), 4) AS night_orders_per_user,
    ROUND(SUM(COALESCE(p.night_gmv, 0)) / NULLIF(SUM(COALESCE(p.night_orders, 0)), 0), 2) AS night_aov_inr,
    ROUND(SUM(COALESCE(p.night_deliv_fee, 0)) / NULLIF(SUM(COALESCE(p.night_orders, 0)), 0), 2) AS avg_delivery_fee_per_order,
    ROUND(SUM(COALESCE(p.night_var_cm, 0)) / NULLIF(SUM(COALESCE(p.night_orders, 0)), 0), 2) AS var_cm_per_night_order,
    ROUND(AVG(COALESCE(p.night_var_cm, 0)), 2) AS var_cm_per_assigned_user
FROM read_csv_auto('data/raw/experiment_assignment.csv') e
LEFT JOIN post_night p ON e.customer_id = p.customer_id
GROUP BY e.experiment_group
ORDER BY e.experiment_group DESC;

-- 4. Week-by-Week Novelty Effect Check (Weeks 9-16)
WITH grp_sizes AS (
    SELECT experiment_group, COUNT(*) AS n_users
    FROM read_csv_auto('data/raw/experiment_assignment.csv')
    GROUP BY experiment_group
),
weekly_orders AS (
    SELECT
        o.week_num,
        e.experiment_group,
        COUNT(*) AS night_orders,
        COUNT(DISTINCT o.customer_id) AS active_night_users,
        AVG(o.gmv) AS aov
    FROM read_parquet('data/processed/cleaned_orders.parquet') o
    JOIN read_csv_auto('data/raw/experiment_assignment.csv') e
        ON o.customer_id = e.customer_id
    WHERE o.since_launch = TRUE AND o.is_night = TRUE
    GROUP BY o.week_num, e.experiment_group
)
SELECT
    w.week_num,
    MAX(CASE WHEN w.experiment_group = 'free_delivery' THEN w.night_orders END) AS fd_orders,
    MAX(CASE WHEN w.experiment_group = 'control' THEN w.night_orders END) AS ctrl_orders,
    ROUND(MAX(CASE WHEN w.experiment_group = 'free_delivery' THEN 1.0 * w.night_orders / g.n_users END), 4) AS fd_orders_per_user,
    ROUND(MAX(CASE WHEN w.experiment_group = 'control' THEN 1.0 * w.night_orders / g.n_users END), 4) AS ctrl_orders_per_user,
    ROUND(100.0 * (
        MAX(CASE WHEN w.experiment_group = 'free_delivery' THEN 1.0 * w.night_orders / g.n_users END) -
        MAX(CASE WHEN w.experiment_group = 'control' THEN 1.0 * w.night_orders / g.n_users END)
    ) / MAX(CASE WHEN w.experiment_group = 'control' THEN 1.0 * w.night_orders / g.n_users END), 2) AS weekly_lift_pct
FROM weekly_orders w
JOIN grp_sizes g ON w.experiment_group = g.experiment_group
GROUP BY w.week_num
ORDER BY w.week_num;
