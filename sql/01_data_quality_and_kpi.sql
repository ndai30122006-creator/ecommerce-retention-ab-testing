-- ============================================================================
-- 01. DATA QUALITY AUDIT & CORE BUSINESS KPIs (PostgreSQL)
-- Schemas: `raw` (ingested source tables) and `clean` (star schema tables)
-- ============================================================================


-- ----------------------------------------------------------------------------
-- 1.1 Row counts across raw tables
-- ----------------------------------------------------------------------------
SELECT 'raw.users' AS table_name, COUNT(*) AS row_count FROM raw.users
UNION ALL
SELECT 'raw.orders' AS table_name, COUNT(*) AS row_count FROM raw.orders
UNION ALL
SELECT 'raw.ab_test_events' AS table_name, COUNT(*) AS row_count FROM raw.ab_test_events;


-- ----------------------------------------------------------------------------
-- 1.2a Data Quality Audit: missing `city` in `raw.users`
-- ----------------------------------------------------------------------------
SELECT
    COUNT(*) AS total_users,
    COUNT(*) FILTER (WHERE city IS NULL OR TRIM(city) = '') AS missing_city_users,
    ROUND(
        COUNT(*) FILTER (WHERE city IS NULL OR TRIM(city) = '')::NUMERIC * 100 / NULLIF(COUNT(*), 0),
        2
    ) AS missing_city_pct
FROM raw.users;


-- ----------------------------------------------------------------------------
-- 1.2b Data Quality Audit: duplicate `order_id` in `raw.orders`
-- ----------------------------------------------------------------------------
SELECT
    order_id,
    COUNT(*) AS occurrence_count
FROM raw.orders
GROUP BY order_id
HAVING COUNT(*) > 1
ORDER BY occurrence_count DESC, order_id ASC;


-- ----------------------------------------------------------------------------
-- 1.2c Data Quality Audit: A/B cross-group user contamination in `raw.ab_test_events`
-- ----------------------------------------------------------------------------
WITH user_arms AS (
    SELECT
        user_id,
        COUNT(DISTINCT LOWER(TRIM(ab_group))) AS distinct_arms
    FROM raw.ab_test_events
    GROUP BY user_id
)
SELECT
    COUNT(*) AS unique_users,
    COUNT(*) FILTER (WHERE distinct_arms > 1) AS cross_group_users,
    ROUND(
        COUNT(*) FILTER (WHERE distinct_arms > 1)::NUMERIC * 100 / NULLIF(COUNT(*), 0),
        2
    ) AS cross_group_pct
FROM user_arms;


-- ----------------------------------------------------------------------------
-- 1.3 Executive KPI Summary (on `clean.fact_orders_all`)
-- ----------------------------------------------------------------------------
SELECT
    COUNT(*) AS total_orders_all,
    COUNT(*) FILTER (WHERE status = 'completed') AS completed_orders,
    COUNT(*) FILTER (WHERE status = 'cancelled') AS cancelled_orders,
    COUNT(*) FILTER (WHERE status = 'returned') AS returned_orders,
    ROUND(COUNT(*) FILTER (WHERE status = 'cancelled')::NUMERIC * 100 / NULLIF(COUNT(*), 0), 2) AS cancel_rate_pct,
    ROUND(COUNT(*) FILTER (WHERE status = 'returned')::NUMERIC * 100 / NULLIF(COUNT(*), 0), 2) AS return_rate_pct,
    SUM(amount_vnd) FILTER (WHERE status = 'completed') AS gmv_vnd,
    ROUND(AVG(amount_vnd) FILTER (WHERE status = 'completed')::NUMERIC, 0) AS aov_vnd,
    COUNT(DISTINCT user_id) FILTER (WHERE status = 'completed') AS active_buyers
FROM clean.fact_orders_all;


-- ----------------------------------------------------------------------------
-- 1.4 Top 3 spenders per city (excluding Unknown / NULL)
-- ----------------------------------------------------------------------------
WITH user_city_spend AS (
    SELECT
        u.city,
        o.user_id,
        COUNT(*) AS completed_orders,
        SUM(o.amount_vnd) AS total_spend
    FROM clean.fact_orders_completed AS o
    INNER JOIN clean.dim_users AS u
        ON o.user_id = u.user_id
    WHERE u.city IS NOT NULL
      AND u.city <> 'Unknown'
    GROUP BY u.city, o.user_id
),
ranked_spenders AS (
    SELECT
        city,
        user_id,
        completed_orders,
        total_spend,
        DENSE_RANK() OVER (
            PARTITION BY city
            ORDER BY total_spend DESC, user_id ASC
        ) AS spend_rank
    FROM user_city_spend
)
SELECT
    city,
    spend_rank,
    user_id,
    completed_orders,
    total_spend
FROM ranked_spenders
WHERE spend_rank <= 3
ORDER BY city ASC, spend_rank ASC, user_id ASC;
