# Bước 3: Thử nghiệm A/B Testing Chuẩn Thống kê

> **File thực hành:** [`src/02_ab_testing_starter.py`](../src/02_ab_testing_starter.py)
> **Dữ liệu:** Bảng `ab_test_events` (10,000 sessions trong tháng 11–12/2026)

---

## 1. Bối cảnh thí nghiệm
- **Nhóm `control`:** Giao diện Checkout cũ.
- **Nhóm `treatment`:** Giao diện Checkout mới kèm gợi ý Freeship.
- **Metric chính (Primary Metric):** **Conversion Rate (CVR)** — Tỷ lệ session có phát sinh đơn hàng (`converted = 1`).
- **Metric phụ / Guardrail Metrics:**
  - **AOV (Average Order Value):** Giá trị đơn trung bình trên các session có chuyển đổi (`converted = 1`).
  - **Revenue per Session (RPS):** Doanh thu kỳ vọng trên mỗi lượt truy cập (bao gồm cả session `order_value_vnd = 0`).

---

## 2. Quy trình 5 bước kiểm định chuẩn Data Analyst (Không được nhảy cóc!)

### Bước 3.1: Kiểm tra chất lượng thí nghiệm & Sample Ratio Mismatch (SRM)
Trước khi tính p-value xem giao diện mới thắng hay thua, **luôn phải kiểm tra xem việc chia nhóm 50/50 có bị lỗi kỹ thuật không**.
- **Cách làm:** Đếm số session ở nhóm `control` ($n_C$) và `treatment` ($n_T$).
- **Kiểm định Chi-square Goodness-of-Fit (`scipy.stats.chisquare`):**
  - $H_0$: Tỷ lệ phân bổ là 50% / 50%.
  - Nếu $p\text{-value} < 0.001$ (hoặc $< 0.01$): Có dấu hiệu SRM -> hệ thống tracking/chia traffic bị lỗi, kết quả A/B không đáng tin!
- **Kiểm tra thêm:** Tỷ lệ `Mobile` vs `Desktop` giữa 2 nhóm có cân bằng không? (tránh thiên lệch Simpson's Paradox). Nếu 1 user có nhiều session, kiểm tra xem user đó có bị rơi vào cả 2 nhóm (`control` và `treatment`) cùng lúc không!

### Bước 3.2: Kiểm định Conversion Rate (Biến nhị phân `0/1`)
- **Giả thuyết thống kê:**
  - $H_0: p_{\text{treatment}} = p_{\text{control}}$
  - $H_1: p_{\text{treatment}} \neq p_{\text{control}}$ (kiểm định 2 phía với $\alpha = 0.05$).
- **Phương pháp kiểm định:**
  1. **Chi-square Test of Independence (`scipy.stats.chi2_contingency`)** trên bảng tần số 2x2 (`ab_group` $\times$ `converted`).
  2. Hoặc **Two-proportion Z-test** (`statsmodels.stats.proportion.proportions_ztest`) + tính **Khoảng tin cậy 95% (95% Confidence Interval)** cho mức chênh lệch $\Delta p = p_T - p_C$.
- **Câu hỏi Thống kê:** *Tại sao cỡ mẫu lớn ($n \approx 5,000$ mỗi nhóm) cho phép dùng Z-test theo Định lý Giới hạn Trung tâm (CLT)?*

### Bước 3.3: Kiểm định Order Value (AOV) & Revenue per Session (Biến liên tục lệch phải)
Đây là chỗ **sinh viên Thống kê thể hiện đẳng cấp**:
1. Hãy vẽ **Histogram / Boxplot** của `order_value_vnd` khi `converted = 1` và tính **Skewness (độ lệch)**. Bạn sẽ thấy dữ liệu tiền bạc tuân theo phân phối **lệch phải (Log-normal / Right-skewed)** chứ không phải phân phối chuẩn!
2. So sánh 2 phương pháp kiểm định:
   - **Welch's t-test (`stats.ttest_ind(..., equal_var=False)`):** Kiểm tra sự khác biệt về **Mean**. Nhờ $n$ lớn, CLT giúp trung bình mẫu xấp xỉ chuẩn, nhưng vẫn có thể nhạy cảm với outlier cực lớn.
   - **Mann-Whitney U test (`stats.mannwhitneyu`):** Kiểm định phi tham số (so sánh phân phối/thứ hạng, không yêu cầu phân phối chuẩn).
   - **Bootstrap (Khuyến khích làm thêm):** Tự lấy mẫu lặp lại 5,000–10,000 lần để ước lượng phân phối hiệu số trung bình và 95% CI không cần giả định phân phối!

### Bước 3.4: Phân tích phân mảnh (Subgroup / Segment Analysis)
- Tính riêng CVR cho `Mobile` và `Desktop`.
- Kiểm tra xem hiệu ứng của giao diện mới có mạnh hơn trên `Mobile` hay `Desktop` không.
- *Lưu ý bẫy Thống kê:* Khi chia nhỏ nhiều phân nhóm để kiểm định cùng lúc, phải cẩn thận lỗi **Multiple Testing (tăng xác suất sai lầm loại I)** — có thể nhắc tới hiệu chỉnh **Bonferroni** khi trình bày!

### Bước 3.5: Tính Practical Significance & Đưa ra Khuyến nghị Kinh doanh
Có ý nghĩa thống kê ($p < 0.05$) **chưa chắc** đã đáng triển khai nếu mức tăng quá nhỏ so với chi phí vận hành (ví dụ: chi phí Freeship!).
Hãy trả lời trong báo cáo:
1. Mức tăng tuyệt đối (*Absolute Lift* = $p_T - p_C$) và tương đối (*Relative Lift* = $\frac{p_T - p_C}{p_C}$) của CVR là bao nhiêu?
2. AOV có tăng đủ để bù chi phí gợi ý Freeship không?
3. Doanh thu kỳ vọng trên mỗi 10,000 sessions tăng thêm bao nhiêu VNĐ?
4. **Kết luận cuối cùng:** *Ship (Triển khai toàn bộ)*, *Ship theo phân khúc (ví dụ chỉ Desktop/Mobile)*, hay *Iterate (Thử nghiệm lại)*?

---

## 3. Checklist hoàn thành Bước 3
- [ ] Code chạy hoàn chỉnh trong `src/02_ab_testing_starter.py` (hoặc tạo file `src/02_ab_testing_solution.py` để so sánh).
- [ ] Đã kiểm tra SRM và tính cân bằng thiết bị (`device`) trước khi kết luận.
- [ ] Báo cáo đầy đủ: Point Estimate, p-value, và **95% Confidence Interval** (không chỉ báo mỗi p-value!).
- [ ] Có biểu diễn trực quan (biểu đồ cột kèm thanh sai số 95% CI cho CVR, biểu đồ phân phối AOV).
