-- ============================================================================
-- BƯỚC 1: LÀM QUEN DỮ LIỆU & KIỂM TRA CHẤT LƯỢNG (SQLite)
-- Gợi ý: Bạn có thể chạy các câu SQL này bằng extension SQLite trong VS Code,
-- DB Browser for SQLite, hoặc chạy trực tiếp qua Python sqlite3.
-- ============================================================================

-- Bài 1.1: Kiểm tra số lượng dòng của 3 bảng: users, orders, ab_test_events
-- TODO: Viết câu query đếm số dòng mỗi bảng


-- Bài 1.2: Phát hiện dữ liệu bẩn (Data Quality Check)
-- a) Có bao nhiêu user bị thiếu thông tin `city` (NULL)?
-- b) Bảng `orders` có bị trùng lặp `order_id` không? Liệt kê các `order_id` bị trùng.


-- Bài 1.3: Tính KPI tổng quan cho các đơn hàng hợp lệ (status = 'completed' và loại bỏ trùng lặp)
-- Yêu cầu: Tổng số đơn hàng, Tổng doanh thu (GMV), Giá trị đơn trung bình (AOV), Số khách hàng đã mua hàng.


-- Bài 1.4 (Window Function):
-- Tìm Top 3 khách hàng có tổng chi tiêu cao nhất ở mỗi thành phố (bỏ qua city NULL).
-- Gợi ý: Dùng CTE tính tổng chi tiêu theo (city, user_id), sau đó dùng DENSE_RANK() OVER (PARTITION BY city ORDER BY ... DESC).
