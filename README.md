# E-Commerce Customer Retention & A/B Testing Analysis (ShopVN)

> **Tech Stack:** Python (`pandas`, `numpy`, `scipy`, `matplotlib`, `seaborn`) · PostgreSQL (Optional `raw` -> `clean` sync & Window Functions) · Power BI (Star Schema & DAX) · `pytest` & GitHub Actions CI

---

## 1. Business Problem
**ShopVN** is an e-commerce marketplace operating across `2025–2026` (5,000 customers, 11,074 raw orders, 10,000 A/B checkout sessions). This project solves two core analytics problems:
1. **Retention Diagnosis:** When do customers churn, which high-value segments are cooling down, and where should retention budget be prioritized?
2. **Checkout A/B Experiment:** Does the new Checkout experience with Freeship nudges (`treatment`) statistically improve **Conversion Rate (CVR)**, **Average Order Value (AOV)**, and **Revenue per Session (RPS)** compared to `control`?

---

## 2. Executive Key Findings

### A. Data Quality Audit & Cleaning (`raw` -> `clean`)
- Standardized **75 users with missing `city`** -> `'Unknown'` to preserve 100% join coverage.
- Deduplicated **33 duplicate `order_id` rows** (`11,074 -> 11,041` unique orders); separated **9,482 `completed` orders** (GMV: **4.577B VND**) from **1,027 `cancelled`** and **532 `returned`** orders.
- Audited A/B assignment contamination: in the historical snapshot, **2,005 / 4,316 users (46.46%)** appeared in both arms due to session-level randomization. The analysis therefore reports **user-level cluster bootstrap CIs** alongside session-level tests, and `ecommerce-ab generate` defaults to **user-level assignment** (`--assignment-unit user`) for clean future experiments.

### B. Retention Diagnosis & Deterministic RFM (`NTILE(5)`)
- **Ruled out "bad first-order experience" (`ROW_NUMBER`):** Repeat purchase rates for `cancelled` (65.43%) and `returned` (68.72%) first orders closely match `completed` (67.77%).
- **Optimal win-back window (`LAG` + Median):** Inter-purchase gaps are strongly right-skewed — **Median is 36–39 days** vs Mean ~65 days. Automated reminders should trigger at **days 35–40**.
- **Highest-leverage retention opportunity (`At Risk`):** **856 `At Risk` customers (23.80% of buyers)** historically generated **35.78% of total GMV (~1.64B VND)** at an average of `3.88 orders/buyer`, but have been inactive for an average of **442 days**.

![Cohort Retention Heatmap](images/cohort_retention_heatmap.png)
![RFM Segments vs GMV](images/rfm_segments_gmv.png)

### C. A/B Testing Results (Checkout Redesign)
| Check / Metric | Method | Result | 95% CI | Conclusion |
| :--- | :--- | :--- | :--- | :--- |
| **SRM (50/50 split)** | Chi-square GoF ($\alpha=0.01$) | `5,017` vs `4,983` ($p = 0.7339$) | — | Pass (no SRM) |
| **Device Balance** | Chi-square Indep. ($\alpha=0.05$) | $p = 0.3224$ | — | Balanced |
| **CVR (Primary)** | Two-prop Z-test + Cluster Boot | `11.18% -> 13.12%` (**+17.37%**, **$p = 0.00295$**, Power `0.845`) | Z: `[+0.66%, +3.22%]`<br>Cluster: `[+0.72%, +3.26%]` | **Reject $H_0$** |
| **AOV (Converted)** | Welch's t / Mann-Whitney U / Boot | `360.7k -> 380.0k` (+5.36%, $p_{\text{Welch}}=0.0683$, $p_{\text{MWU}}=0.1143$) | `[-1.5k, +40.4k]` VND | **Fail to reject $H_0$** (no AOV drop) |
| **RPS** | Welch's t + Cluster Boot | `40.3k -> 49.9k` (**+23.66%**, **$p = 0.00052$**) | Cluster: `[+4.4k, +15.1k]` VND | **Reject $H_0$** (+95.4M VND / 10k sessions) |

- **Device Subgroups (Bonferroni $\alpha_{\text{adj}} = 0.025$):** Mobile is statistically significant (`10.41% -> 12.32%`, $p=0.0112$, Power `0.62`); Desktop shows a similar absolute lift (`+1.95pp`, $p=0.1344$) but is underpowered (Power `0.23`, ~28% traffic share).

![Conversion Rate 95% CI](images/ab_cvr_ci.png)
![AOV Distribution](images/ab_aov_distribution.png)

---

## 3. Business Recommendations
1. **Ship the new Checkout UI** (+17.37% CVR, +95.4M VND / 10,000 sessions, $p < 0.001$) while tracking unit Freeship subsidy cost against incremental margin.
2. **Target the 856 `At Risk` buyers** (35.78% historical GMV) with a focused win-back campaign before spending on `Hibernating / Lost`.
3. **Automate retention nudges at days 35–40** based on the median inter-purchase cycle.
4. **Switch future experiments to user-level randomization** to eliminate cross-group contamination.

---

## 4. Project Structure
```text
ecommerce-retention-ab-testing/
├── pyproject.toml                  # PEP 621 package config, ruff, pytest & CLI entrypoint
├── .env.example                    # Optional PostgreSQL DATABASE_URL template
├── docker-compose.yml              # Optional PostgreSQL 16 service
├── LICENSE                         # MIT License
├── .github/workflows/ci.yml        # Ruff lint/format + pytest + CLI smoke test
├── data/
│   ├── clean/                      # 6 Star Schema CSVs ready for Power BI
│   └── *.csv                       # Raw datasets
├── docs/
│   ├── methodology.md              # KPIs, Cohort/RFM & A/B statistical methodology
│   └── powerbi_model.md            # Power BI Star Schema relationships & DAX measures
├── images/                         # 4 charts generated via `ecommerce-ab charts`
├── sql/
│   ├── 01_data_quality_and_kpi.sql # Executable PostgreSQL audit & KPI queries
│   └── 02_retention_diagnosis.sql  # Window Functions synced 1:1 with Python
├── src/ecommerce_ab/
│   ├── config.py                   # Centralized paths, seed, dates & experiment params
│   ├── io.py                       # CSV-only default + optional fail-fast PostgreSQL adapter
│   ├── generate.py                 # Synthetic generator (user-level & session-level A/B)
│   ├── cleaning.py                 # Pure data cleaning & dim_date builder
│   ├── retention.py                # Cohort, slowdown & deterministic PostgreSQL-synced RFM
│   ├── ab_testing.py               # SRM, Z-test, Power/MDE, cluster bootstrap, Bonferroni
│   ├── charts.py                   # Decoupled matplotlib/seaborn visual exports
│   └── cli.py                      # Unified `ecommerce-ab` CLI
└── tests/
    ├── test_cleaning.py
    ├── test_retention.py
    ├── test_ab_testing.py
    └── test_cli_and_charts.py
```

---

## 5. Quickstart

### Install (Standalone CSV-only)
```bash
pip install -e ".[dev]"
```

*(Optional PostgreSQL support:)*
```bash
pip install -e ".[postgres,dev]"
cp .env.example .env
docker compose up -d
```

### Run Pipeline via CLI
```bash
# Run full pipeline on existing data (clean -> retention -> ab-test -> charts)
ecommerce-ab run-all

# Or regenerate fresh user-level synthetic data first
ecommerce-ab run-all --regenerate --assignment-unit user

# Individual steps
ecommerce-ab generate --assignment-unit user
ecommerce-ab clean
ecommerce-ab retention
ecommerce-ab ab-test
ecommerce-ab charts

# Optional PostgreSQL sync (requires DATABASE_URL in environment or .env)
ecommerce-ab --postgres run-all
```

### Run Tests & Lint
```bash
pytest
ruff check src tests
```

---

## 6. Documentation
- [Analytics Methodology](docs/methodology.md)
- [Power BI Star Schema & DAX Model](docs/powerbi_model.md)
