# Bước 2: Phân tích Cohort Retention & Phân khúc Khách hàng RFM

> **Công cụ sử dụng:** SQL (trích xuất & tổng hợp) + Python (`pandas`, `matplotlib`/`seaborn`)
> **Mục tiêu kinh doanh:** Trả lời câu hỏi *"Khách hàng rời bỏ vào thời điểm nào sau khi đăng ký?"* và *"Ai là nhóm khách hàng VIP cần giữ chân?"*.

---

## 1. Phần A — Cohort Retention Analysis

### 1.1 Khái niệm cốt lõi
**Cohort** là nhóm người dùng có cùng đặc điểm trong một khoảng thời gian (ở đây là **cùng tháng đăng ký** — `signup_month`).
**Cohort Retention Rate** đo lường tỷ lệ % khách hàng của một cohort quay lại mua hàng ở tháng thứ 0, tháng thứ 1, tháng thứ 2... sau khi đăng ký.

### 1.2 Công thức & Các bước thực hiện
1. **Lấy dữ liệu sạch:** Chỉ dùng đơn hàng `completed` và đã khử trùng `order_id`.
2. **Xác định `cohort_month` của từng user:**
   - Là tháng đầu tiên user đăng ký (`signup_date` chuyển về dạng `YYYY-MM-01`), hoặc tháng mua hàng đầu tiên (hãy thử làm theo `signup_month` trước).
3. **Xác định `order_month` của từng đơn hàng:** Chuyển `order_date` về dạng `YYYY-MM-01`.
4. **Tính `cohort_index` (số tháng kể từ khi đăng ký):**
   $$\text{cohort\_index} = (\text{Năm}_{\text{order}} - \text{Năm}_{\text{cohort}}) \times 12 + (\text{Tháng}_{\text{order}} - \text{Tháng}_{\text{cohort}})$$
   - `cohort_index = 0`: Mua ngay trong tháng đăng ký.
   - `cohort_index = 1`: Quay lại mua ở tháng tiếp theo.
5. **Tạo bảng Pivot & Heatmap:**
   - Đếm `COUNT(DISTINCT user_id)` cho mỗi cặp `(cohort_month, cohort_index)`.
   - Chia cho tổng số user ban đầu của cohort đó (lấy từ bảng `users`, chú ý: **không** chỉ chia cho số người mua ở tháng 0 nếu bạn đang đo *Signup-to-Purchase Retention*!).
   - Vẽ **Heatmap** bằng `seaborn.heatmap(..., annot=True, fmt='.1%')`.

### 1.3 Góc nhìn Thống kê cần lưu ý
- **Censoring (Kiểm duyệt phải):** Những cohort mới đăng ký gần đây (ví dụ tháng 09–10/2026) chưa đủ thời gian để có `cohort_index = 4, 5` -> đừng nhầm các ô trống phía dưới bên phải là retention = 0%!
- **So sánh theo kênh (`acquisition_channel`):** Tách Heatmap hoặc vẽ đường Retention Curve riêng cho *Organic*, *Facebook Ads*, *TikTok Ads* để xem kênh nào kéo được khách trung thành, kênh nào chỉ kéo khách săn sale 1 lần.

---

## 2. Phần B — Phân khúc Khách hàng theo Mô hình RFM

### 2.1 Định nghĩa 3 chỉ số (Tính đến ngày mốc `snapshot_date = 2026-12-29`)
Với mỗi khách hàng có ít nhất 1 đơn `completed`:
- **Recency ($R$):** Số ngày từ lần mua hàng gần nhất đến `snapshot_date` (`snapshot_date - MAX(order_date)`). **Càng nhỏ càng tốt**.
- **Frequency ($F$):** Tổng số đơn hàng hợp lệ (`COUNT(DISTINCT order_id)`). **Càng lớn càng tốt**.
- **Monetary ($M$):** Tổng số tiền đã chi tiêu (`SUM(amount_vnd)`). **Càng lớn càng tốt**.

### 2.2 Chấm điểm (Scoring) từ 1 đến 5
- Dùng hàm phân vị **`pd.qcut(..., q=5)`** (chia thành 5 nhóm bằng nhau, mỗi nhóm 20% khách hàng):
  - Với **$R$**: R nhỏ nhất được **5 điểm**, lớn nhất được **1 điểm** (`labels=[5, 4, 3, 2, 1]`).
  - Với **$F$** và **$M$**: Giá trị lớn nhất được **5 điểm**, nhỏ nhất được **1 điểm**.
- *Bẫy thực tế hay gặp với `qcut`:* Nếu $F$ có nhiều khách chỉ mua 1 lần (trùng giá trị biên), `pd.qcut` sẽ báo lỗi `Bin edges must be unique`!
  - **Cách xử lý chuẩn:** Dùng `rfm['F'].rank(method='first')` trước khi `qcut`, hoặc chia ngưỡng thủ công (*custom bins*) dựa trên phân phối thực tế của $F$ (xem histogram/value_counts trước khi chia!).

### 2.3 Đặt tên phân khúc (Segments) & Đề xuất hành động
Từ điểm `R_score` và `F_score` (hoặc `M_score`), gộp thành 5–6 nhóm dễ hiểu cho team Marketing:
1. **Champions** ($R \ge 4, F \ge 4$): Khách VIP, mua gần đây và mua nhiều -> Gửi ưu đãi độc quyền, chương trình giới thiệu bạn bè.
2. **Loyal Customers** ($R \ge 3, F \ge 3$): Khách trung thành -> Upsell/Cross-sell các ngành hàng khác.
3. **Potential Loyalists** ($R \ge 4, F \in [1, 2]$): Khách mới mua gần đây -> Tặng voucher cho đơn tiếp theo để tăng Frequency.
4. **At Risk** ($R \le 2, F \ge 3$): Trước đây mua nhiều nhưng lâu rồi chưa quay lại -> **Nhóm cần cứu gấp**, gửi email/push notification cá nhân hóa.
5. **Hibernating / Lost** ($R \le 2, F \le 2$): Mua ít và đã lâu không tương tác -> Không nên đốt quá nhiều ngân sách quảng cáo vào nhóm này.

---

## 3. Checklist hoàn thành Bước 2
- [ ] Vẽ được biểu đồ **Cohort Retention Heatmap** rõ ràng, có nhận xét ít nhất 3 insight.
- [ ] So sánh được Retention theo ít nhất 1 chiều phân tách (`acquisition_channel` hoặc `city`).
- [ ] Tính được bảng RFM cho toàn bộ khách hàng đã mua hàng, xử lý được vấn đề phân vị trùng biên của `Frequency`.
- [ ] Xuất được file sạch `data/rfm_customers.csv` (hoặc lưu thành bảng `clean.rfm_customers` trong PostgreSQL) để chuẩn bị đưa vào Power BI ở Bước 4.
