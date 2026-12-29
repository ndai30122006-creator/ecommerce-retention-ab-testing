# Bước 1: PostgreSQL & Kiểm tra chất lượng dữ liệu (Data Cleaning & KPI)

> **File thực hành:** [`sql/01_exploration_and_kpi.sql`](../sql/01_exploration_and_kpi.sql)
> **Cơ sở dữ liệu:** PostgreSQL (`shopvn_da` — gồm 2 schema: `raw` và `clean`)

---

## 1. Mục tiêu học tập
Sau bước này, bạn sẽ nắm vững:
- Tư duy **Data Quality Audit** theo mô hình chuẩn **Raw -> Clean** trên PostgreSQL.
- Cách xử lý trùng lặp (*deduplication*), giá trị thiếu (`NULL`), và lọc trạng thái đơn hàng hợp lệ.
- Sử dụng thành thạo `CTE` (`WITH`), `FILTER (WHERE ...)` (đặc sản cực gọn của PostgreSQL), ép kiểu `::NUMERIC` và `Window Functions` (`DENSE_RANK`, `ROW_NUMBER`).

---

## 2. Sơ đồ dữ liệu (Schema)
Trong PostgreSQL có 2 schema tách biệt:
1. **Schema `raw` (Dữ liệu gốc — không sửa trực tiếp):**
   - `raw.users`: `user_id`, `signup_date`, `acquisition_channel`, `city`
   - `raw.orders`: `order_id`, `user_id`, `order_date`, `category`, `amount_vnd`, `status`
   - `raw.ab_test_events`: `session_id`, `user_id`, `session_date`, `ab_group`, `device`, `converted`, `order_value_vnd`
2. **Schema `clean` (Dữ liệu đã làm sạch, chuẩn kiểu `DATE`):**
   - `clean.dim_users`, `clean.fact_orders_all`, `clean.fact_orders_completed`, `clean.fact_ab_test`

---

## 3. Hướng dẫn khởi chạy & kết nối PostgreSQL
- **Cách 1 (Khuyên dùng — đã cấu hình sẵn `docker-compose.yml`):**
  1. Bật **Docker Desktop**.
  2. Chạy `docker compose up -d` trong thư mục dự án.
  3. Chạy `python scripts/generate_data.py` và `python src/01_data_cleaning.py` để nạp bảng vào `raw` và `clean`.
- **Cách 2 (Cloud PostgreSQL miễn phí — Neon / Supabase):** Tạo project miễn phí, copy Connection String vào file `.env` (`DATABASE_URL=postgresql+psycopg2://...`), rồi chạy 2 script Python trên.
- **Tool viết & chạy SQL:** **DBeaver** (miễn phí, hỗ trợ cả Power BI/Postgres rất tốt), **pgAdmin 4**, hoặc extension **PostgreSQL** trong VS Code (`localhost:5432`, DB `shopvn_da`, user `da_user`, pass `da_password`).

---

## 4. Chi tiết từng bài tập & Kiến thức cần nhớ

### Bài 1.1: Kiểm tra quy mô dữ liệu
- **Nhiệm vụ:** Đếm số dòng của 3 bảng `raw.users`, `raw.orders`, `raw.ab_test_events`.
- **Kiến thức:** Dùng `COUNT(*)` và gộp bằng `UNION ALL`:
  ```sql
  SELECT 'raw.users' AS table_name, COUNT(*) AS row_count FROM raw.users
  UNION ALL
  ...
  ```

### Bài 1.2: Kiểm tra dữ liệu bẩn (Data Quality Check)
1. **Missing values:** Đếm số lượng và tỷ lệ `%` user bị thiếu `city` (`city IS NULL`).
   - *Lưu ý PostgreSQL:* Giống nhiều hệ SQL khác, chia 2 số nguyên (`COUNT / COUNT`) sẽ ra phần nguyên! Trong PostgreSQL, ta dùng ép kiểu `::NUMERIC` kết hợp `ROUND(..., 2)` và `FILTER (WHERE ...)`:
     ```sql
     SELECT
         COUNT(*) FILTER (WHERE city IS NULL) AS missing_city,
         ROUND(COUNT(*) FILTER (WHERE city IS NULL)::NUMERIC * 100 / COUNT(*), 2) AS missing_pct
     FROM raw.users;
     ```
2. **Duplicate records:** Kiểm tra `order_id` bị lặp trong `raw.orders` bằng `GROUP BY order_id HAVING COUNT(*) > 1`.
3. **Phân bổ trạng thái đơn hàng (`status`):** Đếm số đơn và tổng tiền theo từng `status` (`completed`, `cancelled`, `returned`).

### Bài 1.3: Tính KPI tổng quan từ dữ liệu đã làm sạch
- **Yêu cầu:** Từ `raw.orders`, loại bỏ trùng lặp `order_id` và chỉ giữ `status = 'completed'`, tính: `Total Orders`, `GMV`, `AOV`, `Active Buyers`, `Orders per Buyer`.
- **Gợi ý kỹ thuật khử trùng lặp (Deduplication) trên PostgreSQL:**
  - Dùng `ROW_NUMBER() OVER (PARTITION BY order_id ORDER BY order_date)` trong một `CTE`, rồi lọc `WHERE rn = 1`.
  - Sau đó so sánh kết quả vừa tính với bảng `clean.fact_orders_completed` xem có khớp 100% không!

### Bài 1.4: Window Function — Top 3 khách hàng chi tiêu cao nhất mỗi thành phố
- **Yêu cầu:** Tìm Top 3 khách hàng chi tiêu cao nhất ở mỗi `city` (bỏ qua `'Unknown'` / `NULL`).
- **Tư duy từng bước bằng `CTE`:**
  1. `user_spend`: `JOIN` `clean.fact_orders_completed` với `clean.dim_users` (lọc `city <> 'Unknown'`), `GROUP BY city, user_id`.
  2. `ranked_users`: Dùng `DENSE_RANK() OVER (PARTITION BY city ORDER BY total_spend DESC) AS rnk`.
  3. Câu `SELECT` cuối: Lọc `WHERE rnk <= 3`.
- **Câu hỏi tư duy:** *Vì sao ở đây nên dùng `DENSE_RANK()` hoặc `RANK()` thay vì `ROW_NUMBER()`?*

---

## 5. Checklist hoàn thành Bước 1
- [ ] Kết nối thành công vào PostgreSQL (`shopvn_da`) bằng DBeaver / pgAdmin / VS Code.
- [ ] Hiểu sự khác biệt giữa schema `raw` và `clean`.
- [ ] Dùng thành thạo `FILTER (WHERE ...)`, `::NUMERIC`, `CTE`, `ROW_NUMBER()`, `DENSE_RANK()` trên PostgreSQL.
