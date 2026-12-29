# E-Commerce Retention & A/B Testing Project (Learn by Doing)

> **Mục tiêu:** Dự án thực chiến cho sinh viên Thống kê / Data Analyst với bộ công cụ **SQL (SQLite) + Python + Power BI**.

---

## 1. Bối cảnh kinh doanh (Business Context)
Bạn là Data Analyst tại một sàn thương mại điện tử **ShopVN** (hoạt động từ 01/2025 đến 12/2026). Ban giám đốc đang đối mặt với 2 vấn đề:
1. **Tỷ lệ khách quay lại (Retention) giảm:** Có nhiều khách mua 1 lần rồi rời bỏ, cần phân nhóm khách hàng (RFM) và phân tích Cohort để tìm ra nhóm khách hàng giá trị và thời điểm rơi rụng.
2. **Thử nghiệm tính năng mới (A/B Testing):** Tháng 11–12/2026, team Product chạy một chiến dịch thử nghiệm **giao diện Checkout mới kèm gợi ý Freeship (`treatment`)** so với **giao diện cũ (`control`)** để xem có tăng **tỷ lệ chuyển đổi (Conversion Rate)** và **giá trị đơn hàng trung bình (AOV)** hay không.

---

## 2. Cấu trúc thư mục
```text
ecommerce-retention-ab-testing/
├── data/
│   ├── ecommerce.db          # SQLite database (chứa 3 bảng: users, orders, ab_test_events)
│   ├── users.csv             # Thông tin khách hàng (5,000 users)
│   ├── orders.csv            # Lịch sử đơn hàng (bao gồm completed, cancelled, returned)
│   └── ab_test_events.csv    # Dữ liệu thí nghiệm A/B (10,000 sessions)
├── scripts/
│   └── generate_data.py      # Script tạo dữ liệu giả lập thực tế
├── sql/
│   └── 01_exploration_and_kpi.sql   # Bài tập thực hành SQL (có gợi ý)
├── src/
│   └── 02_ab_testing_starter.py     # Khung Python thực hành EDA & A/B Testing
└── README.md
```

---

## 3. Lộ trình 5 bước "Vừa làm vừa học" & Tài liệu chi tiết
- **Lộ trình tổng thể cho SV năm 3 Thống kê TDTU (12/2026 – 2028):** [`docs/00_lo_trinh_sv_nam3_tdtu.md`](docs/00_lo_trinh_sv_nam3_tdtu.md)
- **Bước 1 — SQL & Data Cleaning:** [`docs/01_step1_sql_data_cleaning.md`](docs/01_step1_sql_data_cleaning.md)
- **Bước 2 — Cohort & RFM Analysis (SQL + Python):** [`docs/02_step2_cohort_rfm_analysis.md`](docs/02_step2_cohort_rfm_analysis.md)
- **Bước 3 — A/B Testing Chuẩn Thống kê:** [`docs/03_step3_ab_testing_statistics.md`](docs/03_step3_ab_testing_statistics.md)
- **Bước 4 — Power BI Dashboard (Star Schema & DAX):** [`docs/04_step4_powerbi_dashboard.md`](docs/04_step4_powerbi_dashboard.md)
- **Bước 5 — Đóng gói Portfolio & Phỏng vấn:** [`docs/05_step5_portfolio_interview.md`](docs/05_step5_portfolio_interview.md)
