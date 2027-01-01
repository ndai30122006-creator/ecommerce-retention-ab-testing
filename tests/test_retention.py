"""Unit tests for retention diagnosis, cohort matrix, and deterministic RFM."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ecommerce_ab.retention import (
    compute_cohort_retention,
    compute_rfm,
    detect_slowdown,
    first_order_repeat_rate,
    inter_purchase_gaps,
    postgres_ntile,
)


def test_postgres_ntile_exact_bucket_sizes() -> None:
    # 7 rows into 5 buckets -> sizes [2, 2, 1, 1, 1]
    assert list(postgres_ntile(7, 5)) == [1, 1, 2, 2, 3, 4, 5]
    # 10 rows into 5 buckets -> sizes [2, 2, 2, 2, 2]
    assert list(postgres_ntile(10, 5)) == [1, 1, 2, 2, 3, 3, 4, 4, 5, 5]
    # 3 rows into 5 buckets -> [1, 2, 3]
    assert list(postgres_ntile(3, 5)) == [1, 2, 3]


def test_rfm_uses_monetary_tiebreaker_for_frequency() -> None:
    # 5 users all with frequency=1, distinct monetary values
    orders = pd.DataFrame(
        {
            "order_id": [f"O{i}" for i in range(1, 6)],
            "user_id": ["U1", "U2", "U3", "U4", "U5"],
            "order_date": ["2026-12-01"] * 5,
            "amount_vnd": [100, 500, 300, 200, 400],
        }
    )
    rfm_users, rfm_summary = compute_rfm(orders, snapshot_date="2026-12-29")
    f_scores = dict(zip(rfm_users["user_id"], rfm_users["f_score"], strict=True))

    # Tie-breaker on frequency is monetary ASC:
    # U1(100)=1, U4(200)=2, U3(300)=3, U5(400)=4, U2(500)=5
    assert f_scores == {"U1": 1, "U4": 2, "U3": 3, "U5": 4, "U2": 5}
    assert rfm_summary["customer_count"].sum() == 5
    assert np.isclose(rfm_summary["gmv_pct"].sum(), 100.0, atol=0.1)


def test_detect_slowdown_puts_null_overdue_ratio_last() -> None:
    orders = pd.DataFrame(
        {
            "order_id": ["O1", "O2", "O3", "O4", "O5", "O6"],
            "user_id": ["U_ZERO", "U_ZERO", "U_ZERO", "U_SLOW", "U_SLOW", "U_SLOW"],
            # U_ZERO bought 3 times on same day -> avg_purchase_cycle_days = 0 -> NaN ratio
            # U_SLOW bought every 10 days, last order 50 days before snapshot -> overdue_ratio = 5.0
            "order_date": [
                "2026-10-01",
                "2026-10-01",
                "2026-10-01",
                "2026-10-20",
                "2026-10-30",
                "2026-11-09",
            ],
            "amount_vnd": [100000] * 6,
        }
    )
    slowdown = detect_slowdown(orders, snapshot_date="2026-12-29")
    assert list(slowdown["user_id"]) == ["U_SLOW", "U_ZERO"]
    assert slowdown.loc[0, "overdue_ratio"] == 5.0
    assert pd.isna(slowdown.loc[1, "overdue_ratio"])


def test_cohort_retention_includes_all_years_by_default() -> None:
    users = pd.DataFrame(
        {
            "user_id": ["U1", "U2"],
            "signup_date": ["2025-01-10", "2026-02-15"],
        }
    )
    orders = pd.DataFrame(
        {
            "order_id": ["O1", "O2", "O3"],
            "user_id": ["U1", "U1", "U2"],
            "order_date": ["2025-01-15", "2025-02-15", "2026-02-20"],
        }
    )
    matrix_all = compute_cohort_retention(users, orders)
    assert "2025-01" in matrix_all.index
    assert "2026-02" in matrix_all.index
    assert matrix_all.loc["2025-01", "M0"] == 100.0
    assert matrix_all.loc["2025-01", "M1"] == 100.0

    matrix_2025 = compute_cohort_retention(users, orders, cohort_year=2025)
    assert list(matrix_2025.index) == ["2025-01"]


def test_first_order_repeat_and_inter_purchase_gaps() -> None:
    orders = pd.DataFrame(
        {
            "order_id": ["O1", "O2", "O3"],
            "user_id": ["U1", "U1", "U2"],
            "order_date": ["2026-01-01", "2026-01-21", "2026-01-05"],
            "status": ["completed", "completed", "cancelled"],
        }
    )
    rep = first_order_repeat_rate(orders).set_index("first_order_status")
    assert rep.loc["completed", "repeat_rate_pct"] == 100.0
    assert rep.loc["cancelled", "repeat_rate_pct"] == 0.0

    gaps = inter_purchase_gaps(orders[orders["status"] == "completed"])
    assert len(gaps) == 1
    assert gaps.loc[0, "completed_seq"] == 2
    assert gaps.loc[0, "median_days_since_prev"] == 20.0
