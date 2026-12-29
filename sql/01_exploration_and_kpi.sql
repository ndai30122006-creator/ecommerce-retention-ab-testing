-- ============================================================================
-- BƯỚC 1: LÀM QUEN DỮ LIỆU & KIỂM TRA CHẤT LƯỢNG (PostgreSQL)
-- Kết nối vào database `shopvn_da` (schema `raw` chứa dữ liệu thô, `clean` chứa dữ liệu sạch)
-- Công cụ gợi ý: DBeaver, pgAdmin 4, hoặc extension PostgreSQL trong VS Code.
-- ============================================================================

-- Bài 1.1: Kiểm tra số lượng dòng của 3 bảng trong schema `raw`:
-- raw.users, raw.orders, raw.ab_test_events
-- TODO: Viết câu query đếm số dòng mỗi bảng


-- Bài 1.2: Phát hiện dữ liệu bẩn (Data Quality Check) trên schema `raw`
-- a) Có bao nhiêu user bị thiếu thông tin `city` (IS NULL) và chiếm bao nhiêu %?
--    (Gợi ý PostgreSQL: Dùng `FILTER (WHERE city IS NULL)` hoặc `::NUMERIC` để chia ra số thập phân)
-- b) Bảng `raw.orders` có bị trùng lặp `order_id` không? Liệt kê các `order_id` bị trùng.


-- Bài 1.3: Tính KPI tổng quan từ `raw.orders` (lọc status = 'completed' và loại bỏ trùng lặp)
-- Yêu cầu: Tổng số đơn hàng, Tổng doanh thu (GMV), Giá trị đơn trung bình (AOV), Số khách hàng đã mua hàng.
-- (Sau đó thử so sánh kết quả với bảng đã làm sạch sẵn: `clean.fact_orders_completed`!)


-- Bài 1.4 (Window Function):
-- Tìm Top 3 khách hàng có tổng chi tiêu cao nhất ở mỗi thành phố (bỏ qua city = 'Unknown' hoặc NULL).
-- Gợi ý: Dùng CTE tính tổng chi tiêu theo (city, user_id) từ `clean.fact_orders_completed` JOIN `clean.dim_users`,
-- sau đó dùng DENSE_RANK() OVER (PARTITION BY city ORDER BY total_spend DESC).
