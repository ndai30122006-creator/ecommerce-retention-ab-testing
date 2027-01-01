# Power BI Data Model (Star Schema & DAX)

All 6 cleaned CSV tables exported to `data/clean/` (or PostgreSQL schema `clean`) by `ecommerce-ab run-all` follow a strict **Star Schema** ready for Power BI Desktop.

---

## 1. Tables & Roles

| Table (`data/clean/*.csv`) | Type | Grain | Key Columns |
| :--- | :--- | :--- | :--- |
| `dim_users.csv` | Dimension | 1 row per user | `user_id` (PK), `signup_date`, `acquisition_channel`, `city` |
| `dim_date.csv` | Dimension | 1 row per calendar day | `date` (PK), `year`, `quarter`, `month`, `month_name`, `year_month`, `day_of_week`, `is_weekend` |
| `rfm_segments.csv` | Dimension | 1 row per active buyer | `user_id` (PK), `recency_days`, `frequency`, `monetary`, `r_score`, `f_score`, `m_score`, `segment` |
| `fact_orders_all.csv` | Fact | 1 row per unique order | `order_id` (PK), `user_id` (FK), `order_date` (FK), `category`, `amount_vnd`, `status` |
| `fact_orders_completed.csv` | Fact | 1 row per completed order | `order_id` (PK), `user_id` (FK), `order_date` (FK), `category`, `amount_vnd` |
| `fact_ab_test.csv` | Fact | 1 row per A/B session | `session_id` (PK), `user_id` (FK), `session_date` (FK), `ab_group`, `device`, `converted`, `order_value_vnd` |

---

## 2. Relationships (Single-Direction Star Schema)

Mark `dim_date` as a **Date Table** (`dim_date[date]`), and avoid bidirectional cross-filtering or fact-to-fact joins:

- `dim_users[user_id]` `1 -> *` `fact_orders_all[user_id]`
- `dim_date[date]` `1 -> *` `fact_orders_all[order_date]`
- `dim_users[user_id]` `1 -> *` `fact_orders_completed[user_id]` *(optional if using `fact_orders_all` with status filter)*
- `dim_date[date]` `1 -> *` `fact_orders_completed[order_date]`
- `dim_users[user_id]` `1 -> 1` `rfm_segments[user_id]`
- `dim_users[user_id]` `1 -> *` `fact_ab_test[user_id]`
- `dim_date[date]` `1 -> *` `fact_ab_test[session_date]`

---

## 3. Core Explicit DAX Measures (`_Measures` Table)

```dax
GMV =
CALCULATE(
    SUM(fact_orders_all[amount_vnd]),
    fact_orders_all[status] = "completed"
)
```

```dax
Completed Orders =
CALCULATE(
    DISTINCTCOUNT(fact_orders_all[order_id]),
    fact_orders_all[status] = "completed"
)
```

```dax
AOV =
DIVIDE([GMV], [Completed Orders], 0)
```

```dax
Cancel Rate =
DIVIDE(
    CALCULATE(
        DISTINCTCOUNT(fact_orders_all[order_id]),
        fact_orders_all[status] = "cancelled"
    ),
    DISTINCTCOUNT(fact_orders_all[order_id]),
    0
)
```

```dax
Return Rate =
DIVIDE(
    CALCULATE(
        DISTINCTCOUNT(fact_orders_all[order_id]),
        fact_orders_all[status] = "returned"
    ),
    DISTINCTCOUNT(fact_orders_all[order_id]),
    0
)
```

```dax
GMV Prev Month =
CALCULATE([GMV], DATEADD(dim_date[date], -1, MONTH))
```

```dax
GMV MoM % =
DIVIDE([GMV] - [GMV Prev Month], [GMV Prev Month])
```

```dax
AB Conversion Rate =
DIVIDE(
    SUM(fact_ab_test[converted]),
    COUNTROWS(fact_ab_test),
    0
)
```

```dax
AB Revenue per Session =
DIVIDE(
    SUM(fact_ab_test[order_value_vnd]),
    COUNTROWS(fact_ab_test),
    0
)
```

---

## 4. Recommended Report Pages

1. **Executive Business Overview:** KPI cards (GMV, Completed Orders, AOV, Active Buyers, Cancel/Return Rate + MoM %), monthly GMV trend, GMV by `category` and `city`, acquisition channel breakdown.
2. **Retention & RFM Diagnostics:** Cohort retention matrix (with heatmap conditional formatting), RFM customer share vs GMV share bar chart, actionable export table of `At Risk` customers.
3. **A/B Test Monitoring:** Control vs Treatment comparison of CVR, AOV, and RPS sliced by `device` (`Mobile` / `Desktop`).
