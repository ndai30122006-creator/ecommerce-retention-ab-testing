# Analytics Methodology

This document defines the data-cleaning rules, KPI formulas, Cohort/RFM logic, and statistical hypothesis tests implemented in `ecommerce_ab` and synced with `sql/`.

---

## 1. Data Cleaning & Quality Rules (`raw` -> `clean`)

| Table | Rules Applied | Output Table |
| :--- | :--- | :--- |
| `users` | Trim whitespace; normalize blank/`"None"`/`"nan"` cities to `'Unknown'` (preserves join coverage); parse `signup_date`; drop null/duplicate `user_id`. | `dim_users` |
| `orders` | Trim strings; lowercase `status`; deduplicate primary key `order_id` (`ORDER BY order_id, order_date`); filter `status IN ('completed','cancelled','returned')` and `amount_vnd > 0`; enforce referential integrity (`user_id` in `dim_users`) and `order_date >= signup_date`. | `fact_orders_all`, `fact_orders_completed` |
| `ab_test_events` | Trim strings; lowercase `ab_group`; title-case `device`; deduplicate `session_id`; enforce valid `user_id`, arm, device, and conversion logic (`converted = 1 <=> order_value_vnd > 0`); report cross-group user overlap. | `fact_ab_test` |
| Calendar | Daily calendar over `[date_start, date_end]` with `year`, `quarter`, `month`, `month_name`, `year_month`, `day_of_week`, `is_weekend`. | `dim_date` |

---

## 2. Core Business KPIs

- **GMV (Gross Merchandise Value):** `SUM(amount_vnd)` over `fact_orders_completed`.
- **AOV (Average Order Value):** `GMV / COUNT(order_id)` over `fact_orders_completed`.
- **Cancel Rate / Return Rate:** share of `cancelled` / `returned` orders over `fact_orders_all`.
- **Repeat Rate (2+ orders):** share of users with `>= 2` completed orders.

---

## 3. Retention Diagnosis, Cohort Analysis & RFM

All retention logic is implemented once in `ecommerce_ab.retention` and mirrored 1:1 in [`sql/02_retention_diagnosis.sql`](../sql/02_retention_diagnosis.sql).

### A. First-Order Experience & Inter-Purchase Rhythm
- **First-Order Repeat Rate (`ROW_NUMBER`):** Compares repeat purchase rate across users whose first order was `completed`, `cancelled`, or `returned`.
- **Inter-Purchase Gaps (`LAG` + Median):** Computes both mean and median days between consecutive completed orders (`completed_seq <= 5`). Because inter-purchase times are heavily right-skewed, **Median** (not Mean) is used to set automated win-back triggers.
- **Slowdown Detection:** Flags users with `>= 3` completed orders whose `days_since_last_order > 2 * avg_purchase_cycle_days`, ordered by `overdue_ratio DESC NULLS LAST, user_id ASC`.

### B. Monthly Cohort Retention
- Cohorts are grouped by `signup_date` month (`YYYY-MM`) across **all available years** by default (no silent year filtering).
- `month_index = (order_year - cohort_year) * 12 + (order_month - cohort_month)` for `0 <= month_index <= 12`.
- Retention % = `active_buyers_in_month_k / cohort_size * 100`.

### C. Deterministic RFM Segmentation (`NTILE(5)`)
Computed on `fact_orders_completed` relative to `snapshot_date` (`2026-12-29` by default):
- `r_score`: `NTILE(5) OVER (ORDER BY recency_days DESC, user_id ASC)` (lower recency -> score 5)
- `f_score`: `NTILE(5) OVER (ORDER BY frequency ASC, monetary ASC, user_id ASC)`
- `m_score`: `NTILE(5) OVER (ORDER BY monetary ASC, user_id ASC)`

| Segment | Rule |
| :--- | :--- |
| **Champions** | `r_score >= 4 AND f_score >= 4` |
| **Loyal Customers** | `r_score >= 3 AND f_score >= 3` (excluding Champions) |
| **Potential Loyalists** | `r_score >= 4 AND f_score <= 2` |
| **At Risk** | `r_score <= 2 AND f_score >= 3` |
| **Hibernating / Lost** | All remaining buyers |

---

## 4. A/B Testing Statistical Framework

Implemented in `ecommerce_ab.ab_testing`:

1. **Experiment Validity Checks:**
   - **SRM (Sample Ratio Mismatch):** Chi-square goodness-of-fit test against a 50/50 split ($\alpha = 0.01$).
   - **Covariate Balance:** Chi-square test of independence between `ab_group` and `device` ($\alpha = 0.05$).
   - **Contamination Audit:** Counts unique users appearing in both `control` and `treatment`. New synthetic data defaults to **user-level assignment** (`--assignment-unit user`); when analyzing session-randomized datasets, **user-level cluster bootstrap** is reported alongside i.i.d. tests.
2. **Primary Metric — Conversion Rate (CVR):**
   - Two-sided two-proportion Z-test (pooled SE under $H_0$, unpooled SE for 95% CI) cross-checked with Pearson's Chi-square test.
   - Observed **Statistical Power** and **MDE** (at 80% power).
   - **User-level Cluster Bootstrap** 95% CI resampling users with replacement to account for intra-user session correlation.
3. **Secondary Metric — AOV (Converted Sessions Only):**
   - Skewness check, **Welch's t-test**, **Mann-Whitney U test**, and **Bootstrap 95% CI**.
   - Decision logic explicitly distinguishes `reject_h0` (both significant), `fail_to_reject_h0` (neither significant), and `discordant`.
4. **Revenue per Session (RPS):**
   - Welch's t-test, standard Bootstrap 95% CI, User-level Cluster Bootstrap 95% CI, and projected revenue impact per 10,000 sessions.
5. **Subgroup Analysis (`Mobile` vs `Desktop`):**
   - Bonferroni-adjusted significance threshold ($\alpha_{\text{adj}} = \alpha / k = 0.025$), per-arm 95% CIs, and subgroup Statistical Power / MDE.
