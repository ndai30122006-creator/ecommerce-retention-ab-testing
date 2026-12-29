# Bước 4: Thiết kế Dashboard với Power BI (Data Modeling & DAX)

> **Công cụ:** Microsoft Power BI Desktop (miễn phí trên Windows)
> **Mục tiêu:** Chuyển hóa kết quả phân tích từ SQL/Python thành Dashboard tương tác cho Ban giám đốc.

---

## 1. Chuẩn bị dữ liệu sạch trước khi đưa vào Power BI
Không kéo thẳng dữ liệu bẩn vào rồi vẽ! Bạn có 2 lựa chọn:
- **Cách 1 (Đơn giản, ổn định):** Xuất các bảng sạch từ Python/SQL ra thư mục `data/clean/`:
  - `dim_users.csv` (đã xử lý `city NULL` thành `'Unknown'`)
  - `dim_date.csv` (bảng lịch từ `2025-01-01` đến `2026-12-31` — tạo bằng DAX hoặc Python)
  - `fact_orders.csv` (đã khử trùng `order_id`, giữ `status` để có thể theo dõi cả tỷ lệ hủy/hoàn đơn)
  - `fact_ab_test.csv` (bảng sự kiện A/B)
  - `rfm_segments.csv` (kết quả phân khúc RFM từ Bước 2)
- **Cách 2 (Nâng cao):** Dùng Power Query ngay trong Power BI để tự loại bỏ trùng lặp và xử lý `NULL`.

---

## 2. Thiết kế Data Model chuẩn **Star Schema**
Khi đi phỏng vấn DA ở Việt Nam, nhà tuyển dụng rất hay hỏi về **Star Schema**:
- **Bảng Fact (ở giữa, chứa số liệu giao dịch):** `fact_orders`, `fact_ab_test`
- **Bảng Dimension (xung quanh, chứa thuộc tính để lọc/slice):** `dim_users`, `dim_date`, `dim_category` (hoặc cột category)
- **Quan hệ (Relationships):**
  - `dim_users[user_id]` (1) ---> (*) `fact_orders[user_id]`
  - `dim_date[date]` (1) ---> (*) `fact_orders[order_date]`
  - `dim_users[user_id]` (1) ---> (1) `rfm_segments[user_id]`
- *Lưu ý:* Tránh để quan hệ Many-to-Many hoặc nối 2 bảng Fact trực tiếp với nhau.

---

## 3. Các công thức DAX cốt lõi cần tự viết
Không dùng hàm kéo thả mặc định (`Implicit Measures`), hãy tạo một bảng `_Measures` riêng và viết **Explicit Measures**:

1. **GMV (Doanh thu hoàn thành):**
   ```dax
   GMV = CALCULATE(SUM(fact_orders[amount_vnd]), fact_orders[status] = "completed")
   ```
2. **Completed Orders:**
   ```dax
   Completed Orders = CALCULATE(DISTINCTCOUNT(fact_orders[order_id]), fact_orders[status] = "completed")
   ```
3. **AOV (Average Order Value):**
   ```dax
   AOV = DIVIDE([GMV], [Completed Orders], 0)
   ```
4. **Cancel & Return Rate:**
   ```dax
   Cancel Rate =
   DIVIDE(
       CALCULATE(DISTINCTCOUNT(fact_orders[order_id]), fact_orders[status] = "cancelled"),
       DISTINCTCOUNT(fact_orders[order_id]),
       0
   )
   ```
5. **MoM Growth % (Tăng trưởng doanh thu theo tháng — Time Intelligence):**
   ```dax
   GMV Prev Month = CALCULATE([GMV], DATEADD(dim_date[date], -1, MONTH))
   GMV MoM % = DIVIDE([GMV] - [GMV Prev Month], [GMV Prev Month])
   ```

---

## 4. Bố cục Dashboard gợi ý (2–3 trang gọn gàng)

### Trang 1: Executive Business Overview (Tổng quan Kinh doanh)
- **Hàng trên (KPI Cards):** Tổng GMV, Completed Orders, AOV, Active Buyers, Cancel Rate (kèm % thay đổi MoM).
- **Giữa trái (Line/Area Chart):** Xu hướng GMV & Số đơn hàng theo tháng.
- **Giữa phải (Bar Chart):** GMV theo Ngành hàng (`category`) và Thành phố (`city`).
- **Dưới (Stacked Bar / Table):** Hiệu quả theo Kênh thu hút (`acquisition_channel`: CAC/GMV/Số user).
- **Slicers:** Năm/Tháng, Thành phố, Ngành hàng.

### Trang 2: Customer Retention & RFM Segmentation
- **Ma trận Cohort Retention:** Dùng Visual **Matrix** (`cohort_month` ở Rows, `cohort_index` ở Columns, Retention % ở Values) và bật **Conditional Formatting** (tô màu đậm nhạt như Heatmap).
- **Treemap hoặc Bar Chart:** Tỷ trọng số lượng khách hàng và doanh thu đóng góp theo từng nhóm RFM (*Champions, Loyal, At Risk...*).
- **Bảng chi tiết:** Danh sách top khách hàng nhóm *At Risk* để team Marketing xuất ra chăm sóc lại.

### Trang 3 (Tùy chọn): A/B Test Monitoring
- So sánh CVR, AOV, Revenue per Session giữa `Control` và `Treatment`, tách theo `Mobile` / `Desktop`.

---

## 5. Checklist hoàn thành Bước 4
- [ ] Mô hình dữ liệu dạng **Star Schema** rõ ràng, không dùng quan hệ hai chiều bừa bãi.
- [ ] Tất cả chỉ số đều dùng **Explicit DAX Measures**.
- [ ] Thiết kế tối giản, nhất quán màu sắc (tối đa 2–3 màu chủ đạo), mỗi biểu đồ trả lời đúng 1 câu hỏi, có tiêu đề dạng insight (ví dụ: *"GMV tăng trưởng ổn định nhưng tỷ lệ hủy đơn tập trung ở nhóm..."*).
- [ ] Chụp ảnh màn hình từng trang Dashboard sắc nét lưu vào thư mục `images/` để chèn vào GitHub `README.md`.
