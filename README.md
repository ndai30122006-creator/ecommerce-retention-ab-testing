# E-Commerce Customer Retention & A/B Testing Analysis (ShopVN)

> **Tech Stack:** PostgreSQL (Raw -> Clean Schemas, Window Functions) · Python (`pandas`, `numpy`, `scipy`, `matplotlib`, `seaborn`) · Power BI (Star Schema & DAX)

---

## 1. Bối cảnh kinh doanh (Business Problem)
**ShopVN** là sàn thương mại điện tử hoạt động giai đoạn `01/2025 – 12/2026` (5,000 khách hàng, 11,074 giao dịch thô, 10,000 phiên thử nghiệm A/B). Dự án giải quyết 2 bài toán cốt lõi của doanh nghiệp:
1. **Chẩn đoán nguyên nhân sụt giảm khách hàng (Retention Diagnosis):** Khách hàng rời bỏ vào thời điểm nào, nhóm khách hàng giá trị nào đang "nguội dần", và cần ưu tiên ngân sách giữ chân vào đâu?
2. **Đánh giá thử nghiệm A/B tính năng Checkout mới (A/B Testing):** Giao diện Checkout mới kèm gợi ý Freeship (`treatment`) có thực sự làm tăng tỷ lệ chuyển đổi (**CVR**), giá trị đơn hàng (**AOV**) và doanh thu kỳ vọng (**RPS**) so với giao diện cũ (`control`) hay không?

---

## 2. Kết quả phân tích nổi bật (Executive Key Findings)

### A. Data Quality Audit & Cleaning (`raw` -> `clean`)
- Phát hiện và xử lý **75 user thiếu `city` (`NULL`)** -> điền `'Unknown'` để bảo toàn toàn bộ lịch sử mua hàng khi `JOIN`.
- Khử **33 `order_id` trùng lặp** (`11,074 -> 11,041` đơn duy nhất); tách riêng **9,482 đơn `completed`** (GMV: **4.577 tỷ VNĐ**) khỏi **1,027 đơn `cancelled`** và **532 đơn `returned`** (tổng giá trị hủy/hoàn ~734.7 triệu VNĐ).
- Phát hiện thí nghiệm A/B đang chia ngẫu nhiên theo **session** (`2,005 / 4,316` user xuất hiện ở cả 2 nhóm) -> ghi nhận đơn vị phân tích là *Session-level* và khuyến nghị đổi sang *User-level randomization* ở thử nghiệm sau.

### B. Điều tra Retention bằng PostgreSQL Window Functions & RFM
- **Loại trừ giả thuyết "do đơn đầu tiên lỗi" (`ROW_NUMBER`):** Tỷ lệ mua lại của nhóm đơn đầu `cancelled` (65.43%) và `returned` (68.72%) gần tương đương `completed` (67.77%).
- **Ngưỡng vàng giữ chân khách (`LAG` + `PERCENTILE_CONT`):** Phân phối khoảng cách giữa các lần mua lệch phải mạnh — **Trung vị (Median) chỉ 36–39 ngày** trong khi Trung bình (Mean) là 65 ngày. Nhắc mua lại ở ngày thứ 65 là quá trễ; thời điểm tối ưu là **ngày thứ 35–40**.
- **Cảnh báo lớn nhất nằm ở nhóm `At Risk` (`NTILE(5)` + `SUM() OVER ()`):** **874 khách hàng `At Risk` (24.30% khách mua hàng)** từng đóng góp tới **35.46% tổng GMV (~1.62 tỷ VNĐ)** với tần suất trung bình `3.84 đơn/người`, nhưng trung bình đã **443 ngày** chưa quay lại.

![Cohort Retention Heatmap](images/cohort_retention_heatmap.png)
![RFM Segments vs GMV](images/rfm_segments_gmv.png)

### C. Kiểm định Giả thuyết ($H_0$ vs $H_1$) — A/B Testing Checkout
| Hạng mục | Phép kiểm định | Kết quả | 95% CI | Kết luận |
| :--- | :--- | :--- | :--- | :--- |
| **SRM (Chia nhóm 50/50)** | Chi-square GoF ($\alpha=0.01$) | `5,017` vs `4,983` ($p = 0.7339$) | — | Đạt chuẩn, không bị SRM |
| **Cân bằng Thiết bị** | Chi-square Indep. ($\alpha=0.05$) | $p = 0.3224$ | — | Mobile/Desktop cân bằng |
| **Conversion Rate (Chính)** | Two-prop Z-test & Chi-square | `11.18% -> 13.12%` (**+17.37%**, **$p = 0.0029$**) | `[+0.66%, +3.22%]` | **Bác bỏ $H_0$** (Tăng có ý nghĩa!) |
| **AOV (Đơn thành công)** | Welch's t / Mann-Whitney U / Bootstrap | `360.7k -> 380.0k` (+5.36%, $p_{\text{Welch}}=0.0683$, $p_{\text{MWU}}=0.1143$) | `[-1.5k, +40.4k]` VNĐ | Không bác bỏ $H_0$ (Không giảm AOV) |
| **Revenue / Session (RPS)** | Welch's t-test & Bootstrap | `40.3k -> 49.9k` (**+23.66%**, **$p = 0.0005$**) | `[+4.2k, +14.9k]` VNĐ | **Bác bỏ $H_0$** (+95.4 triệu / 10k sessions) |

- **Phân mảnh theo Thiết bị (hiệu chỉnh Bonferroni $\alpha_{\text{adj}} = 0.025$):** Mobile tăng có ý nghĩa (`10.41% -> 12.32%`, $p=0.0112$); Desktop có mức lift tương đương (`+1.95%`) nhưng chưa đạt ý nghĩa ($p=0.1344$) do cỡ mẫu nhỏ (~28% traffic -> Statistical Power thấp).

![Conversion Rate 95% CI](images/ab_cvr_ci.png)
![AOV Distribution](images/ab_aov_distribution.png)

---

## 3. Khuyến nghị kinh doanh (Business Recommendations)
1. **Triển khai (SHIP) giao diện Checkout mới:** Tăng +17.37% tỷ lệ chuyển đổi và +95.43 triệu VNĐ / 10,000 sessions ($p < 0.001$), đồng thời đối chiếu chi phí trợ giá Freeship trên mỗi đơn hàng.
2. **Chiến dịch Win-back tập trung vào 874 khách `At Risk`:** Ưu tiên ngân sách giữ chân cho phân khúc chiếm 35.46% GMV này thay vì nhóm `Hibernating / Lost`.
3. **Tự động hóa nhắc mua lại ở ngày thứ 35–40:** Dựa trên Median chu kỳ mua (36–39 ngày) để ngăn khách hàng `Loyal` và `Potential Loyalists` rơi rụng.

---

## 4. Cấu trúc dự án & Dữ liệu sẵn sàng cho Power BI
```text
ecommerce-retention-ab-testing/
├── data/
│   ├── clean/                          # 6 bảng sạch chuẩn Star Schema cho Power BI:
│   │   ├── dim_users.csv               #   - Dimension: Khách hàng (đã xử lý NULL)
│   │   ├── dim_date.csv                #   - Dimension: Lịch 2025-2026 (Time Intelligence)
│   │   ├── rfm_segments.csv            #   - Dimension: Phân khúc RFM (NTILE 5)
│   │   ├── fact_orders_all.csv         #   - Fact: Toàn bộ đơn (tính Cancel/Return Rate)
│   │   ├── fact_orders_completed.csv   #   - Fact: Đơn hoàn thành (tính GMV, AOV, Retention)
│   │   └── fact_ab_test.csv            #   - Fact: 10,000 phiên thử nghiệm A/B
│   └── *.csv                           # Dữ liệu thô (Raw)
├── docs/                               # Bộ tài liệu hướng dẫn chi tiết từng bước (00 -> 05)
├── images/                             # 4 biểu đồ phân tích xuất tự động từ Python
├── scripts/generate_data.py            # Sinh dữ liệu & nạp PostgreSQL (`raw`)
├── sql/
│   ├── 01_exploration_and_kpi.sql      # Bài tập kiểm tra chất lượng dữ liệu & KPI
│   └── 02_retention_diagnosis_window_functions.sql  # 4 bài toán Window Function
├── src/
│   ├── db.py                           # Kết nối PostgreSQL dùng chung
│   ├── 01_data_cleaning.py             # Pipeline làm sạch (`raw` -> `clean`)
│   ├── 02_retention_diagnosis.py       # Chạy Window Function & xuất RFM
│   ├── 03_ab_testing_analysis.py       # Kiểm định A/B Testing & xuất biểu đồ
│   └── 04_cohort_rfm_charts_and_pbi_prep.py  # Tạo dim_date & biểu đồ Cohort/RFM
├── docker-compose.yml                  # PostgreSQL 16 Docker
├── .env.example                        # Mẫu cấu hình DATABASE_URL
└── requirements.txt
```

---

## 5. Cách chạy lại dự án
```bash
pip install -r requirements.txt
# (Tùy chọn) Bật PostgreSQL qua Docker:
docker compose up -d

python scripts/generate_data.py
python src/01_data_cleaning.py
python src/02_retention_diagnosis.py
python src/03_ab_testing_analysis.py
python src/04_cohort_rfm_charts_and_pbi_prep.py
```

### Tài liệu chi tiết từng giai đoạn
- [Lộ trình học tập & thực tập SV năm 3 Thống kê TDTU](docs/00_lo_trinh_sv_nam3_tdtu.md)
- [Bước 1: PostgreSQL & Data Cleaning](docs/01_step1_sql_data_cleaning.md)
- [Bước 2: Cohort Retention & RFM Analysis](docs/02_step2_cohort_rfm_analysis.md)
- [Bước 3: A/B Testing Chuẩn Thống kê](docs/03_step3_ab_testing_statistics.md)
- [Bước 4: Thiết kế Dashboard Power BI (Star Schema & DAX)](docs/04_step4_powerbi_dashboard.md)
- [Bước 5: Đóng gói GitHub Portfolio & Phỏng vấn](docs/05_step5_portfolio_interview.md)
