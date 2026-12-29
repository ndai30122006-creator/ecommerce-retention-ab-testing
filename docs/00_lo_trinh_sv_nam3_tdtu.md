# Kế hoạch Học tập & Thực tập cho Sinh viên Năm 3 Thống kê (TDTU)

> **Thời điểm bắt đầu:** Cuối tháng 12/2026 (Hết HK1 năm 3)
> **Mục tiêu:** Đạt năng lực Junior/Intern Data Analyst nổi bật vào hè 2027 (06/2027) và sẵn sàng cho vị trí Full-time khi tốt nghiệp (2028).

---

## 1. Định vị bản thân: Sinh viên Thống kê TDTU có lợi thế gì?
Khi ứng tuyển Data Analyst (DA), đối thủ của bạn thường đến từ Kinh tế/Marketing (mạnh business, yếu toán & code) hoặc IT (mạnh code, yếu tư duy thống kê). Bạn có **vũ khí riêng**:
- **Tư duy xác suất & phân phối:** Hiểu bản chất trung bình (mean) dễ bị kéo lệch bởi outlier, biết khi nào dùng median, phân vị (percentile), log-transform.
- **Kiểm định giả thuyết & Thử nghiệm (A/B Testing):** Không chỉ biết vẽ chart, bạn chứng minh được một thay đổi thực sự có ý nghĩa thống kê (p-value, confidence interval, statistical power).
- **Mô hình hóa & Dự báo:** Hồi quy, chuỗi thời gian, phân cụm — cực kỳ ăn điểm ở mảng **Product Analytics**, **Risk Analytics (Ngân hàng/Fintech)** và **Growth Analytics**.

---

## 2. Lộ trình chi tiết theo từng giai đoạn (12–18 tháng)

### Giai đoạn 1: Khóa chặt Nền tảng Kỹ thuật (Tháng 1 – Tháng 3/2027)
**Mục tiêu:** Thành thạo SQL truy vấn phân tích, làm chủ Power BI cơ bản-trung cấp và biết dùng Git.

| Tuần / Tháng | Nội dung trọng tâm | Mục tiêu đầu ra (Deliverable) | Tài nguyên gợi ý |
| :--- | :--- | :--- | :--- |
| **Tháng 1/2027** | **SQL nền tảng & nâng cao:** `SELECT`, `JOIN` (Inner/Left), `GROUP BY`, `HAVING`, `CASE WHEN`, `CTE` (`WITH`), `Window Functions` (`ROW_NUMBER`, `RANK`, `DENSE_RANK`, `LAG`, `LEAD`). | Hoàn thành **Bước 1** của dự án ShopVN + giải tối thiểu 30–40 bài SQL trên web. | DataLemur, LeetCode SQL 50, SQLBolt. |
| **Tháng 2/2027** | **Python cho DA & Phân tích Cohort/RFM:** Làm sạch dữ liệu với `pandas` (làm quen thêm `polars`), thao tác ngày tháng, pivot table, vẽ chart kể chuyện với `matplotlib`/`seaborn`. | Hoàn thành **Bước 2** (Cohort Retention & RFM) của dự án ShopVN. | Kaggle Learn (Pandas), tài liệu chính thức `pandas` / `polars`. |
| **Tháng 3/2027** | **Power BI & Git:** Power Query (ETL), Data Modeling (**Star Schema**: Fact vs Dimension), DAX cốt lõi (`SUMX`, `CALCULATE`, Time Intelligence: `SAMEPERIODLASTYEAR`, `DATESYTD`), đẩy code lên GitHub. | Hoàn thành **Bước 4** (Dashboard 2 trang) + **Bước 5** (đưa dự án lên GitHub). | Microsoft Learn Power BI, Guy in a Cube (YouTube), SQLBI (DAX cơ bản). |

---

### Giai đoạn 2: Đánh trúng Thế mạnh Thống kê & Rải CV Thực tập (Tháng 4 – Tháng 6/2027)
**Mục tiêu:** Hoàn thiện Portfolio 2–3 dự án chất lượng, hoàn thành chuẩn tiếng Anh và nộp hồ sơ thực tập hè.

| Thời gian | Việc cần làm | Chi tiết hành động |
| :--- | :--- | :--- |
| **Tháng 4/2027** | **Hoàn thành Project A/B Testing & làm Project 2** | - Hoàn thiện **Bước 3** (A/B Testing) của dự án ShopVN.<br>- Tận dụng **1 đồ án môn học Thống kê trên trường** (ví dụ: Hồi quy/Phân tích đa biến/Rủi ro tín dụng) để viết lại thành Project 2 trên GitHub theo góc nhìn bài toán kinh doanh. |
| **Tháng 5/2027** | **Chuẩn hóa CV, LinkedIn & Rải CV** | - Viết CV 1 trang (nhấn mạnh: *Ngành Thống kê TDTU + SQL/Python/Power BI + Kết quả định lượng từ 2 dự án*).<br>- Lập LinkedIn, kết nối với anh/chị alumni TDTU và HR/DA Lead ở TP.HCM.<br>- Rải CV vào các công ty E-commerce, Fintech, Ngân hàng, Retail, Gaming (vị trí: *DA Intern, BI Intern, Risk Intern, Product Analyst Intern*). |
| **Tháng 6/2027** | **Phỏng vấn & Chốt nơi thực tập** | - Ôn bộ câu hỏi phỏng vấn SQL (Window Functions, Self Join), xác suất thống kê ứng dụng (p-value, Type I/II error, lệch phân phối) và giải thích dự án theo mô hình STAR / Business Impact. |

---

### Giai đoạn 3: Thực tập Hè Năm 3 (Tháng 6 – Tháng 9/2027)
**Mục tiêu:** Tích lũy kinh nghiệm dữ liệu thật, quy trình doanh nghiệp và tìm hiểu bài toán thực tế cho Khóa luận.

**Checklist khi đi thực tập:**
- [ ] Tìm hiểu cách công ty lưu dữ liệu (Data Warehouse: BigQuery, Snowflake, SQL Server hay Fabric?).
- [ ] Hỏi mentor cách định nghĩa các KPI chuẩn của công ty (ví dụ: *Đơn hàng tính doanh thu là trạng thái nào? Khách hàng Active định nghĩa ra sao?*).
- [ ] Tập viết báo cáo có **Actionable Recommendation** (Đề xuất hành động), không chỉ gửi bảng số liệu khô khan.
- [ ] Ghi lại các bài toán mình đã giải quyết (ẩn đi số liệu bảo mật) để đưa vào CV.

---

### Giai đoạn 4: Năm 4 — Modern Stack & Chốt việc Full-time (Tháng 9/2027 – Tháng 6/2028)
**Mục tiêu:** Làm chủ stack hiện đại 2026–2028 để vượt lên nhóm Junior thông thường.

1. **Nâng cấp Analytics Engineering:**
   - Học **dbt Core** (tổ chức bảng Staging -> Intermediate -> Marts, viết data quality tests).
   - Thực hành **DuckDB** & **Polars** để xử lý dữ liệu lớn nhanh ngay trên máy cá nhân.
2. **Ứng dụng AI & MCP có kiểm soát:**
   - Dùng AI (ChatGPT, Claude, Cursor, Power BI Copilot) để tăng tốc viết query/DAX, nhưng luôn **kiểm chứng logic thống kê, kiểm tra duplicate khi JOIN, kiểm tra metric drift**.
3. **Khóa luận tốt nghiệp (HK2 năm 4):**
   - Chọn đề tài thực tiễn cao: *Phân tích rời bỏ khách hàng (Churn Prediction)*, *Đánh giá tác động nhân quả (Causal Inference / Uplift Modeling)*, hoặc *Chấm điểm rủi ro tín dụng (Credit Scoring)*.
4. **Hoàn thiện chứng chỉ ngoại ngữ:**
   - Đảm bảo đạt chuẩn đầu ra tiếng Anh của TDTU sớm để không bị vướng tốt nghiệp và tự tin ứng tuyển các công ty đa quốc gia / Product.
