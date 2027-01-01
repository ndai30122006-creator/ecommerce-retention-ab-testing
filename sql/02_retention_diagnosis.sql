-- ============================================================================
-- 02. RETENTION DIAGNOSIS & RFM SEGMENTATION (PostgreSQL Window Functions)
-- Synced 1:1 with `ecommerce_ab.retention` (tie-breakers & NULLS LAST).
-- ============================================================================


-- ----------------------------------------------------------------------------
-- 2.1 (ROW_NUMBER): First-order status vs repeat purchase rate
-- ----------------------------------------------------------------------------
WITH ranked_orders AS (
    SELECT
        user_id,
        order_id,
        order_date,
        status,
        ROW_NUMBER() OVER (
            PARTITION BY user_id
            ORDER BY order_date ASC, order_id ASC
        ) AS order_seq,
        COUNT(*) OVER (PARTITION BY user_id) AS total_orders_all
    FROM clean.fact_orders_all
),
first_order_per_user AS (
    SELECT
        user_id,
        status AS first_order_status,
        CASE WHEN total_orders_all >= 2 THEN 1 ELSE 0 END AS has_repeat_order
    FROM ranked_orders
    WHERE order_seq = 1
)
SELECT
    first_order_status,
    COUNT(*) AS total_users,
    SUM(has_repeat_order) AS repeat_users,
    ROUND(AVG(has_repeat_order)::NUMERIC * 100, 2) AS repeat_rate_pct
FROM first_order_per_user
GROUP BY first_order_status
ORDER BY repeat_rate_pct DESC, first_order_status ASC;


-- ----------------------------------------------------------------------------
-- 2.2 (LAG + PERCENTILE_CONT): Inter-purchase time between consecutive orders
-- ----------------------------------------------------------------------------
WITH order_gaps AS (
    SELECT
        user_id,
        order_id,
        order_date,
        LAG(order_date) OVER (
            PARTITION BY user_id
            ORDER BY order_date ASC, order_id ASC
        ) AS prev_order_date,
        ROW_NUMBER() OVER (
            PARTITION BY user_id
            ORDER BY order_date ASC, order_id ASC
        ) AS completed_seq
    FROM clean.fact_orders_completed
)
SELECT
    completed_seq,
    COUNT(*) AS order_count,
    ROUND(AVG((order_date - prev_order_date))::NUMERIC, 1) AS avg_days_since_prev,
    PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY (order_date - prev_order_date)) AS median_days_since_prev
FROM order_gaps
WHERE prev_order_date IS NOT NULL
  AND completed_seq <= 5
GROUP BY completed_seq
ORDER BY completed_seq ASC;


-- ----------------------------------------------------------------------------
-- 2.3 (LAG + Window AVG): Customer slowdown detection (overdue ratio)
-- Synced with `detect_slowdown`: NULLS LAST + deterministic `user_id ASC`.
-- ----------------------------------------------------------------------------
WITH order_intervals AS (
    SELECT
        user_id,
        order_date,
        order_date - LAG(order_date) OVER (
            PARTITION BY user_id
            ORDER BY order_date ASC, order_id ASC
        ) AS gap_days,
        MAX(order_date) OVER (PARTITION BY user_id) AS last_order_date,
        COUNT(*) OVER (PARTITION BY user_id) AS completed_orders
    FROM clean.fact_orders_completed
),
user_rhythm AS (
    SELECT
        user_id,
        MAX(completed_orders) AS completed_orders,
        MAX(last_order_date) AS last_order_date,
        (DATE '2026-12-29' - MAX(last_order_date)) AS days_since_last_order,
        ROUND(AVG(gap_days)::NUMERIC, 1) AS avg_purchase_cycle_days
    FROM order_intervals
    GROUP BY user_id
    HAVING MAX(completed_orders) >= 3
)
SELECT
    user_id,
    completed_orders,
    last_order_date,
    days_since_last_order,
    avg_purchase_cycle_days,
    ROUND((days_since_last_order / NULLIF(avg_purchase_cycle_days, 0))::NUMERIC, 2) AS overdue_ratio
FROM user_rhythm
WHERE days_since_last_order > avg_purchase_cycle_days * 2
ORDER BY overdue_ratio DESC NULLS LAST, user_id ASC
LIMIT 20;


-- ----------------------------------------------------------------------------
-- 2.4 (NTILE(5) + SUM() OVER ()): Deterministic RFM segmentation & GMV share
-- Synced 1:1 with `compute_rfm` tie-breakers (`user_id ASC`).
-- ----------------------------------------------------------------------------
WITH rfm_raw AS (
    SELECT
        user_id,
        (DATE '2026-12-29' - MAX(order_date)) AS recency_days,
        COUNT(*) AS frequency,
        SUM(amount_vnd) AS monetary
    FROM clean.fact_orders_completed
    GROUP BY user_id
),
rfm_scores AS (
    SELECT
        *,
        NTILE(5) OVER (ORDER BY recency_days DESC, user_id ASC) AS r_score,
        NTILE(5) OVER (ORDER BY frequency ASC, monetary ASC, user_id ASC) AS f_score,
        NTILE(5) OVER (ORDER BY monetary ASC, user_id ASC) AS m_score
    FROM rfm_raw
),
rfm_segments AS (
    SELECT
        *,
        CASE
            WHEN r_score >= 4 AND f_score >= 4 THEN 'Champions'
            WHEN r_score >= 3 AND f_score >= 3 THEN 'Loyal Customers'
            WHEN r_score >= 4 AND f_score <= 2 THEN 'Potential Loyalists'
            WHEN r_score <= 2 AND f_score >= 3 THEN 'At Risk'
            ELSE 'Hibernating / Lost'
        END AS segment
    FROM rfm_scores
)
SELECT
    segment,
    COUNT(*) AS customer_count,
    ROUND(COUNT(*)::NUMERIC * 100 / SUM(COUNT(*)) OVER (), 2) AS customer_pct,
    SUM(monetary) AS total_gmv,
    ROUND(SUM(monetary)::NUMERIC * 100 / SUM(SUM(monetary)) OVER (), 2) AS gmv_pct,
    ROUND(AVG(recency_days)::NUMERIC, 1) AS avg_recency_days,
    ROUND(AVG(frequency)::NUMERIC, 2) AS avg_frequency
FROM rfm_segments
GROUP BY segment
ORDER BY total_gmv DESC;
