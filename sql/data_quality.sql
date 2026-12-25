-- ============================================================================
-- Zippto Night Owl: M1 Data Quality Audit & Cleaning Pipeline (DuckDB SQL)
-- ============================================================================
-- Input:  data/raw/orders.csv (read with created_at as VARCHAR to preserve Z)
-- Output: data/processed/cleaned_orders.parquet
--         data/processed/data_quality_audit.csv
-- ============================================================================

CREATE OR REPLACE TABLE raw_orders AS
SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    city,
    CAST(created_at AS VARCHAR) AS created_at_raw,
    source_system,
    status,
    CAST(gmv AS DOUBLE) AS gmv,
    CAST(discount AS DOUBLE) AS discount,
    CAST(delivery_fee AS DOUBLE) AS delivery_fee,
    COALESCE(promo_code, 'NONE') AS promo_code,
    CAST(promised_minutes AS INTEGER) AS promised_minutes,
    CAST(delivered_minutes AS DOUBLE) AS delivered_minutes,
    CAST(is_test AS BOOLEAN) AS is_test
FROM read_csv('data/raw/orders.csv',
    header = true,
    types = {'created_at': 'VARCHAR', 'promo_code': 'VARCHAR'}
);

-- Step 1: Normalize city spellings and convert mixed UTC/IST timestamps to IST
CREATE OR REPLACE TABLE normalized_orders AS
SELECT
    order_id,
    customer_id,
    store_id,
    rider_id,
    city AS city_raw,
    CASE LOWER(TRIM(city))
        WHEN 'bengaluru' THEN 'Bengaluru'
        WHEN 'bangalore' THEN 'Bengaluru'
        WHEN 'blr'       THEN 'Bengaluru'
        WHEN 'mumbai'    THEN 'Mumbai'
        WHEN 'bombay'    THEN 'Mumbai'
        WHEN 'gurugram'  THEN 'Gurugram'
        WHEN 'gurgaon'   THEN 'Gurugram'
        WHEN 'hyderabad' THEN 'Hyderabad'
        WHEN 'hyd'       THEN 'Hyderabad'
        ELSE TRIM(city)
    END AS city,
    created_at_raw,
    source_system,
    (source_system = 'legacy_pos' OR created_at_raw LIKE '%Z') AS is_utc_raw,
    CASE
        WHEN source_system = 'legacy_pos' OR created_at_raw LIKE '%Z'
            THEN (STRPTIME(REPLACE(created_at_raw, 'Z', ''), '%Y-%m-%dT%H:%M:%S')::TIMESTAMP AT TIME ZONE 'UTC' AT TIME ZONE 'Asia/Kolkata')::TIMESTAMP
        ELSE STRPTIME(created_at_raw, '%Y-%m-%d %H:%M:%S')::TIMESTAMP
    END AS created_at_ist,
    status,
    gmv,
    discount,
    delivery_fee,
    promo_code,
    promised_minutes,
    delivered_minutes,
    is_test
FROM raw_orders;

-- Step 2: Remove test orders
CREATE OR REPLACE TABLE non_test_orders AS
SELECT *
FROM normalized_orders
WHERE is_test = FALSE
  AND UPPER(customer_id) NOT LIKE 'TEST%'
  AND UPPER(order_id) NOT LIKE 'TEST%';

-- Step 3: Deduplicate at order_id level (preferring 'app' if cross-system duplicate)
CREATE OR REPLACE TABLE deduped_orders AS
SELECT * EXCLUDE (rn)
FROM (
    SELECT *,
        ROW_NUMBER() OVER (
            PARTITION BY order_id
            ORDER BY CASE WHEN source_system = 'app' THEN 0 ELSE 1 END, created_at_ist
        ) AS rn
    FROM non_test_orders
)
WHERE rn = 1;

-- Step 4: Separate REFUNDED (-R) rows and link to parent order_id
CREATE OR REPLACE TABLE refunds_clean AS
SELECT
    REGEXP_REPLACE(order_id, '-R$', '') AS parent_order_id,
    order_id AS refund_order_id,
    created_at_ist AS refunded_at_ist,
    ABS(gmv) AS refund_amount,
    gmv AS refund_gmv_neg
FROM deduped_orders
WHERE status = 'REFUNDED';

-- Step 5: Build final cleaned DELIVERED orders table (all 16 weeks)
CREATE OR REPLACE TABLE cleaned_orders AS
SELECT
    d.order_id,
    d.customer_id,
    d.store_id,
    d.rider_id,
    d.city,
    d.created_at_ist,
    CAST(d.created_at_ist AS DATE) AS order_date,
    EXTRACT(HOUR FROM d.created_at_ist)::INTEGER AS order_hour,
    CASE
        WHEN EXTRACT(HOUR FROM d.created_at_ist) BETWEEN 0 AND 3 THEN 'Night (00-04)'
        ELSE 'Day (04-24)'
    END AS time_window,
    (EXTRACT(HOUR FROM d.created_at_ist) BETWEEN 0 AND 3) AS is_night,
    (d.created_at_ist >= TIMESTAMP '2026-09-28 00:00:00') AS since_launch,
    (FLOOR(DATE_DIFF('day', DATE '2026-08-03', CAST(d.created_at_ist AS DATE)) / 7) + 1)::INTEGER AS week_num,
    d.source_system,
    d.gmv,
    d.discount,
    d.delivery_fee,
    d.promo_code,
    d.promised_minutes,
    d.delivered_minutes,
    (d.delivered_minutes <= d.promised_minutes) AS is_on_time,
    COALESCE(r.refund_amount, 0.0) AS refund_amount,
    (r.refund_amount IS NOT NULL) AS is_refunded,
    (d.gmv - COALESCE(r.refund_amount, 0.0)) AS net_gmv
FROM deduped_orders d
LEFT JOIN refunds_clean r
    ON d.order_id = r.parent_order_id
WHERE d.status = 'DELIVERED';

-- Step 6: Export Data Quality Audit table
CREATE OR REPLACE TABLE data_quality_audit AS
SELECT 1 AS step_order, 'Raw orders.csv rows' AS step_name,
       (SELECT COUNT(*) FROM raw_orders) AS rows_before,
       (SELECT COUNT(*) FROM raw_orders) AS rows_after,
       0 AS rows_removed_or_fixed,
       'Initial raw dataset across 16 weeks (Aug 3 - Nov 22, 2026)' AS notes
UNION ALL
SELECT 2, 'UTC timestamps converted to IST',
       (SELECT COUNT(*) FROM raw_orders),
       (SELECT COUNT(*) FROM normalized_orders),
       (SELECT COUNT(*) FROM normalized_orders WHERE is_utc_raw),
       'legacy_pos rows stamped in UTC (Z) converted to Asia/Kolkata (+05:30)'
UNION ALL
SELECT 3, 'City spellings standardized',
       (SELECT COUNT(*) FROM normalized_orders),
       (SELECT COUNT(*) FROM normalized_orders),
       (SELECT COUNT(*) FROM normalized_orders WHERE city_raw <> city),
       'Normalized Bangalore/BLR, Bombay/mumbai, Gurgaon/gurugram, Hyd/hyderabad'
UNION ALL
SELECT 4, 'Test orders removed (is_test = TRUE)',
       (SELECT COUNT(*) FROM normalized_orders),
       (SELECT COUNT(*) FROM non_test_orders),
       (SELECT COUNT(*) FROM normalized_orders) - (SELECT COUNT(*) FROM non_test_orders),
       'Removed internal QA/test orders flagged is_test=TRUE'
UNION ALL
SELECT 5, 'Duplicate order_id rows removed',
       (SELECT COUNT(*) FROM non_test_orders),
       (SELECT COUNT(*) FROM deduped_orders),
       (SELECT COUNT(*) FROM non_test_orders) - (SELECT COUNT(*) FROM deduped_orders),
       'Deduplicated exact and cross-system (app vs legacy_pos) order_id duplicates'
UNION ALL
SELECT 6, 'Cancelled orders excluded',
       (SELECT COUNT(*) FROM deduped_orders),
       (SELECT COUNT(*) FROM deduped_orders WHERE status <> 'CANCELLED'),
       (SELECT COUNT(*) FROM deduped_orders WHERE status = 'CANCELLED'),
       'Excluded non-fulfilled CANCELLED orders from delivered order analysis'
UNION ALL
SELECT 7, 'Refund (-R) rows linked to parent orders',
       (SELECT COUNT(*) FROM deduped_orders WHERE status <> 'CANCELLED'),
       (SELECT COUNT(*) FROM cleaned_orders),
       (SELECT COUNT(*) FROM refunds_clean),
       'Stripped -R suffix and joined negative refund GMV to parent DELIVERED order';

COPY data_quality_audit TO 'data/processed/data_quality_audit.csv' (HEADER, DELIMITER ',');
COPY cleaned_orders TO 'data/processed/cleaned_orders.parquet' (FORMAT PARQUET);
