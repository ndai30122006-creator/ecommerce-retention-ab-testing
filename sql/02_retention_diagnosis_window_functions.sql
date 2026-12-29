-- ============================================================================
-- BƯỚC 2 (PostgreSQL Window Functions): ĐIỀU TRA "VÌ SAO KHÁCH HÀNG GIẢM?"
-- Chạy trên schema `clean` trong database `shopvn_da`
-- ============================================================================


-- ----------------------------------------------------------------------------
-- BÀI 2.1 (ROW_NUMBER): Trải nghiệm đơn hàng ĐẦU TIÊN có làm khách bỏ đi không?
-- Mục tiêu: So sánh tỷ lệ quay lại mua tiếp (Repeat Rate) giữa nhóm khách có
-- đơn đầu tiên 'completed' và nhóm gặp 'cancelled' / 'returned'.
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
ORDER BY repeat_rate_pct DESC;


-- ----------------------------------------------------------------------------
-- BÀI 2.2 (LAG): Khoảng cách giữa các lần mua hàng (Inter-purchase Time)
-- Mục tiêu: Khách quay lại mua đơn thứ 2, thứ 3 sau bao nhiêu ngày?
-- Nếu quá số ngày này mà chưa mua -> nguy cơ rời bỏ cao.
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
ORDER BY completed_seq;


-- ----------------------------------------------------------------------------
-- BÀI 2.3 (LAG + Window AVG): Phát hiện khách hàng đang "nguội dần" (Slowdown)
-- Mục tiêu: So sánh số ngày chờ gần nhất đến ngày mốc ('2026-12-29') với
-- nhịp mua trung bình của chính khách đó trước đây.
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
ORDER BY overdue_ratio DESC
LIMIT 20;


-- ----------------------------------------------------------------------------
-- BÀI 2.4 (NTILE + SUM() OVER ()): Phân khúc RFM & Tỷ trọng đóng góp GMV
-- Mục tiêu: Xem nhóm khách hàng nào đang rời bỏ (At Risk) và họ chiếm bao nhiêu % doanh thu.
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
        -- Recency nhỏ -> điểm cao (5), nên ORDER BY recency_days DESC
        NTILE(5) OVER (ORDER BY recency_days DESC) AS r_score,
        NTILE(5) OVER (ORDER BY frequency ASC, monetary ASC) AS f_score,
        NTILE(5) OVER (ORDER BY monetary ASC) AS m_score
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
