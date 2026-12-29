# Bước 1: SQL & Kiểm tra chất lượng dữ liệu (Data Cleaning & KPI)

> **File thực hành:** [`sql/01_exploration_and_kpi.sql`](../sql/01_exploration_and_kpi.sql)
> **Cơ sở dữ liệu:** `data/ecommerce.db` (SQLite)

---

## 1. Mục tiêu học tập
Sau bước này, bạn sẽ nắm vững:
- Tư duy **Data Quality Audit** trước khi phân tích (không bao giờ tin tưởng dữ liệu thô ngay lập tức).
- Cách xử lý trùng lặp (*deduplication*), giá trị thiếu (`NULL`), và lọc trạng thái đơn hàng hợp lệ.
- Sử dụng thành thạo `CTE` (`WITH`), hàm tổng hợp có điều kiện và `Window Functions` (`DENSE_RANK`, `ROW_NUMBER`).

---

## 2. Sơ đồ dữ liệu (Schema)
Trong `data/ecommerce.db` có 3 bảng:
1. **`users`**: `user_id` (PK), `signup_date`, `acquisition_channel`, `city`
2. **`orders`**: `order_id`, `user_id` (FK), `order_date`, `category`, `amount_vnd`, `status` (`completed`, `cancelled`, `returned`)
3. **`ab_test_events`**: `session_id` (PK), `user_id` (FK), `session_date`, `ab_group` (`control`/`treatment`), `device`, `converted` (`0`/`1`), `order_value_vnd`

---

## 3. Hướng dẫn cách chạy SQL trên máy
Bạn có thể chọn 1 trong 3 cách rất tiện lợi:
- **Cách 1 (Khuyên dùng trong VS Code/Cursor):** Cài extension **SQLite Viewer** hoặc **SQLite** (alexcvzz), mở file `data/ecommerce.db` và chạy trực tiếp trong file `.sql`.
- **Cách 2 (Phần mềm trực quan):** Tải **DB Browser for SQLite** (nhẹ, miễn phí), mở `data/ecommerce.db` -> qua tab *Execute SQL*.
- **Cách 3 (Qua Python):** Dùng `sqlite3` + `pandas.read_sql_query()` trong terminal/notebook.

---

## 4. Chi tiết từng bài tập & Kiến thức cần nhớ

### Bài 1.1: Kiểm tra quy mô dữ liệu
- **Nhiệm vụ:** Đếm số dòng của cả 3 bảng `users`, `orders`, `ab_test_events`.
- **Kiến thức:** Dùng `COUNT(*)` và có thể gộp bằng `UNION ALL` để ra 1 bảng tổng hợp đẹp mắt:
  ```sql
  SELECT 'users' AS table_name, COUNT(*) AS row_count FROM users
  UNION ALL
  ...
  ```

### Bài 1.2: Kiểm tra dữ liệu bẩn (Data Quality Check)
Khi đi làm DA, dữ liệu luôn có lỗi. Hãy kiểm tra:
1. **Missing values:** Đếm số lượng và tỷ lệ `%` user bị thiếu `city` (`WHERE city IS NULL`).
   - *Lưu ý SQLite:* Phép chia 2 số nguyên trong SQLite trả về số nguyên! Muốn ra số thập phân phải nhân với `1.0` (ví dụ: `COUNT(*) * 100.0 / ...`).
2. **Duplicate records:** Kiểm tra xem `order_id` trong bảng `orders` có bị lặp không bằng `GROUP BY order_id HAVING COUNT(*) > 1`.
3. **Phân bổ trạng thái đơn hàng (`status`):** Đếm số đơn và tổng tiền theo từng `status` (`completed`, `cancelled`, `returned`) để thấy nếu quên lọc `status = 'completed'`, doanh thu sẽ bị thổi phồng thế nào!

### Bài 1.3: Tính KPI tổng quan từ dữ liệu đã làm sạch
- **Yêu cầu:** Loại bỏ các dòng `order_id` bị trùng và chỉ giữ đơn `status = 'completed'`. Sau đó tính:
  - Tổng số đơn hàng hợp lệ (`Total Orders`)
  - Tổng doanh thu (`GMV`)
  - Giá trị đơn hàng trung bình (`AOV = GMV / Total Orders`)
  - Số khách hàng có ít nhất 1 đơn hợp lệ (`Active Buyers`)
  - Tần suất mua trung bình (`Orders per Buyer`)
- **Gợi ý kỹ thuật khử trùng lặp (Deduplication):**
  - Cách 1: Dùng `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY order_date)` trong một `CTE`, rồi lọc `WHERE rn = 1`.
  - Cách 2: Dùng `SELECT DISTINCT order_id, user_id, order_date, category, amount_vnd, status FROM orders` (chỉ đúng khi toàn bộ các cột của dòng trùng giống hệt nhau). Hãy tập dùng **Cách 1 (`ROW_NUMBER`)** vì nó là chuẩn đi làm khi xử lý dữ liệu thật!

### Bài 1.4: Window Function — Top 3 khách hàng chi tiêu cao nhất mỗi thành phố
- **Yêu cầu:** Tìm Top 3 khách hàng chi tiêu cao nhất ở mỗi `city` (bỏ qua `city IS NULL`).
- **Tư duy từng bước bằng `CTE`:**
  1. `clean_orders`: Khử trùng `orders` và lọc `status = 'completed'`.
  2. `user_spend`: `JOIN` với `users` (bỏ `city IS NULL`), `GROUP BY city, user_id` để tính `total_spend`.
  3. `ranked_users`: Dùng `DENSE_RANK() OVER (PARTITION BY city ORDER BY total_spend DESC) AS rnk`.
  4. Câu `SELECT` cuối: Lọc `WHERE rnk <= 3`.
- **Câu hỏi tư duy:** *Vì sao ở đây nên dùng `DENSE_RANK()` hoặc `RANK()` thay vì `ROW_NUMBER()`?* (Hãy tự trả lời câu này để ghi nhớ khi đi phỏng vấn!).

---

## 5. Checklist hoàn thành Bước 1
- [ ] Chạy được các câu SQL trên `data/ecommerce.db` không báo lỗi.
- [ ] Trả lời được: Có bao nhiêu user thiếu `city`? Có bao nhiêu `order_id` bị trùng?
- [ ] Tính ra được GMV và AOV chuẩn sau khi làm sạch.
- [ ] Viết được ít nhất 2 `CTE` lồng nhau và sử dụng thành thạo `ROW_NUMBER()`, `DENSE_RANK()`.
