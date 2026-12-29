# Bước 5: Đóng gói GitHub Portfolio & Chuẩn bị Phỏng vấn

> **Mục tiêu:** Biến dự án thành tài sản CV thực sự khiến nhà tuyển dụng muốn gọi bạn đi phỏng vấn.

---

## 1. Cấu trúc GitHub Repository chuẩn nhà tuyển dụng
Nhà tuyển dụng chỉ dành khoảng **30–60 giây** lướt qua repo của bạn. Hãy đảm bảo:
1. **`README.md` ở thư mục gốc được viết như một bản Executive Summary:**
   - **Problem Statement:** Vấn đề kinh doanh của ShopVN là gì?
   - **Dataset & Tech Stack:** Dữ liệu gồm gì, dùng công cụ nào (SQL, Python, Power BI)?
   - **Key Findings (Đưa số liệu cụ thể lên đầu!):** Ví dụ:
     - *Phát hiện X% đơn hàng bị hủy/hoàn trả và Y% khách hàng chỉ mua 1 lần.*
     - *Nhóm "Champions" chiếm A% tổng số khách nhưng đóng góp B% GMV.*
     - *Thử nghiệm A/B giao diện Checkout mới tăng CVR từ 11.5% lên 13.4% ($p < 0.01$, 95% CI: [...]) -> Đề xuất triển khai.*
   - **Business Recommendations:** 2–3 hành động cụ thể cho team Marketing & Product.
   - **Visual Previews:** Chèn trực tiếp ảnh Heatmap Cohort, biểu đồ A/B Testing và ảnh chụp Dashboard Power BI vào `README.md`!
2. **Code sạch sẽ:**
   - Đẩy các file `.sql`, `.py`, `.pbix` (hoặc `.pbit` nếu file nặng), và folder `images/` lên GitHub.
   - Không đẩy file rác tạm thời (`__pycache__`, `.ipynb_checkpoints`). Tạo file `.gitignore`.

---

## 2. Cách đưa dự án vào CV (1–2 dòng ấn tượng)
Tránh viết chung chung: *"Làm dự án phân tích E-commerce bằng SQL, Python, Power BI."*
Hãy viết theo công thức **[Hành động + Công cụ + Kết quả định lượng]**:
> **E-Commerce Customer Retention & A/B Testing Analysis** *(SQL, Python, Power BI)*
> - Làm sạch và chuẩn hóa 11,000+ giao dịch trên SQL (CTE, Window Functions); xây dựng Cohort Retention & phân khúc RFM xác định nhóm khách hàng cốt lõi đóng góp X% GMV.
> - Thiết kế và thực hiện kiểm định thống kê A/B Testing trên 10,000 phiên truy cập (SRM check, Z-test, Mann-Whitney U, 95% CI) để đánh giá tính năng Checkout mới; xây dựng Dashboard Power BI theo mô hình Star Schema.

---

## 3. Bộ câu hỏi Phỏng vấn hay gặp từ chính dự án này
Hãy tự luyện trả lời thành thạo 6 câu hỏi sau:

1. **SQL:** *Trong dự án này, bạn xử lý các dòng `order_id` bị trùng thế nào? Tại sao dùng `ROW_NUMBER()` mà không dùng `DISTINCT`?*
2. **Data Modeling:** *Star Schema là gì? Tại sao Power BI khuyến khích Star Schema thay vì gộp hết thành 1 bảng lớn?*
3. **Thống kê (Rất hay hỏi SV Thống kê):** *Vì sao khi kiểm định AOV (giá trị đơn hàng), bạn lại kiểm tra thêm Mann-Whitney U test hoặc Bootstrap thay vì chỉ chạy t-test thông thường?*
4. **A/B Testing:** *SRM (Sample Ratio Mismatch) là gì? Nếu kết quả A/B có $p\text{-value} = 0.001$ nhưng bị SRM thì bạn xử lý ra sao?*
5. **Business Sense:** *Nếu biến thể B giúp tăng Conversion Rate lên 1.9% có ý nghĩa thống kê, nhưng AOV lại giảm 10% do khách chỉ mua hàng giá rẻ để lấy Freeship thì bạn khuyên team Product làm gì?*
6. **RFM / Cohort:** *Nhóm khách hàng "At Risk" trong phân tích RFM của bạn được định nghĩa thế nào và chiến lược giữ chân ra sao?*

---

## 4. Checklist hoàn tất toàn bộ dự án
- [ ] Đã đẩy toàn bộ code, ảnh biểu đồ/dashboard và `README.md` hoàn chỉnh lên GitHub public.
- [ ] Link GitHub có thể bấm mở từ file CV PDF.
- [ ] Tự thuyết trình trôi chảy dự án trong 3 phút (1 phút bối cảnh -> 1 phút phương pháp -> 1 phút kết quả & đề xuất).
