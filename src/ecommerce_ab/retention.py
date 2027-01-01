"""Deterministic retention diagnosis, cohort retention, and RFM segmentation."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
import pandas as pd

from ecommerce_ab.io import DataStore


@dataclass(frozen=True)
class RetentionResult:
    """Outputs of the retention diagnosis and RFM pipeline."""

    first_order_repeat: pd.DataFrame
    inter_purchase_gaps: pd.DataFrame
    slowdown_users: pd.DataFrame
    rfm_users: pd.DataFrame
    rfm_summary: pd.DataFrame
    channel_quality: pd.DataFrame
    cohort_retention: pd.DataFrame


def postgres_ntile(n_rows: int, buckets: int = 5) -> np.ndarray:
    """Exact equivalent of PostgreSQL NTILE(buckets) over already-sorted rows.

    The first `n_rows % buckets` buckets receive `n_rows // buckets + 1` rows;
    the remaining buckets receive `n_rows // buckets` rows.
    """
    if n_rows <= 0:
        return np.array([], dtype=int)
    base_size, remainder = divmod(n_rows, buckets)
    labels: list[int] = []
    for bucket in range(1, buckets + 1):
        size = base_size + (1 if bucket <= remainder else 0)
        if size > 0:
            labels.extend([bucket] * size)
    return np.asarray(labels, dtype=int)


def _assign_ntile(
    df: pd.DataFrame,
    sort_cols: list[str],
    ascending: list[bool],
    buckets: int = 5,
) -> pd.Series:
    ordered = df.sort_values(sort_cols, ascending=ascending, kind="mergesort")
    scores = pd.Series(postgres_ntile(len(ordered), buckets), index=ordered.index, dtype=int)
    return scores.reindex(df.index)


def label_rfm_segment(r_score: int, f_score: int) -> str:
    """Map (R, F) quintile scores to business RFM segments."""
    if r_score >= 4 and f_score >= 4:
        return "Champions"
    if r_score >= 3 and f_score >= 3:
        return "Loyal Customers"
    if r_score >= 4 and f_score <= 2:
        return "Potential Loyalists"
    if r_score <= 2 and f_score >= 3:
        return "At Risk"
    return "Hibernating / Lost"


def first_order_repeat_rate(orders_all: pd.DataFrame) -> pd.DataFrame:
    """Compare repeat purchase rate by the status of each user's first order."""
    oa = orders_all.copy()
    oa["order_date"] = pd.to_datetime(oa["order_date"])
    oa = oa.sort_values(["user_id", "order_date", "order_id"], kind="mergesort")
    oa["order_seq"] = oa.groupby("user_id").cumcount() + 1
    oa["total_orders_all"] = oa.groupby("user_id")["order_id"].transform("count")

    first_ord = oa[oa["order_seq"] == 1].copy()
    first_ord["has_repeat"] = (first_ord["total_orders_all"] >= 2).astype(int)

    return (
        first_ord.groupby("status", as_index=False)
        .agg(
            total_users=("user_id", "count"),
            repeat_users=("has_repeat", "sum"),
            repeat_rate_pct=("has_repeat", lambda s: round(float(s.mean()) * 100, 2)),
        )
        .rename(columns={"status": "first_order_status"})
        .sort_values(["repeat_rate_pct", "first_order_status"], ascending=[False, True])
        .reset_index(drop=True)
    )


def inter_purchase_gaps(orders_completed: pd.DataFrame, max_seq: int = 5) -> pd.DataFrame:
    """Compute mean and median days between consecutive completed orders."""
    od = orders_completed.copy()
    od["order_date"] = pd.to_datetime(od["order_date"])
    od = od.sort_values(["user_id", "order_date", "order_id"], kind="mergesort")
    od["prev_order_date"] = od.groupby("user_id")["order_date"].shift(1)
    od["completed_seq"] = od.groupby("user_id").cumcount() + 1
    od["gap_days"] = (od["order_date"] - od["prev_order_date"]).dt.days

    gaps = od[od["prev_order_date"].notna() & (od["completed_seq"] <= max_seq)]
    return (
        gaps.groupby("completed_seq", as_index=False)
        .agg(
            order_count=("order_id", "count"),
            avg_days_since_prev=("gap_days", lambda s: round(float(s.mean()), 1)),
            median_days_since_prev=("gap_days", lambda s: round(float(s.median()), 1)),
        )
        .sort_values("completed_seq")
        .reset_index(drop=True)
    )


def detect_slowdown(
    orders_completed: pd.DataFrame,
    snapshot_date: str,
    *,
    min_orders: int = 3,
    overdue_multiplier: float = 2.0,
) -> pd.DataFrame:
    """Identify repeat customers whose current gap exceeds their historical cycle.

    Matches SQL `ORDER BY overdue_ratio DESC NULLS LAST, user_id ASC`.
    """
    snap = pd.Timestamp(snapshot_date)
    od = orders_completed.copy()
    od["order_date"] = pd.to_datetime(od["order_date"])
    od = od.sort_values(["user_id", "order_date", "order_id"], kind="mergesort")
    od["gap_days"] = (od["order_date"] - od.groupby("user_id")["order_date"].shift(1)).dt.days

    user_rhythm = od.groupby("user_id", as_index=False).agg(
        completed_orders=("order_id", "count"),
        last_order_date=("order_date", "max"),
        avg_purchase_cycle_days=("gap_days", lambda s: round(float(s.mean()), 1)),
    )
    user_rhythm = user_rhythm[user_rhythm["completed_orders"] >= min_orders].copy()
    user_rhythm["days_since_last_order"] = (snap - user_rhythm["last_order_date"]).dt.days
    user_rhythm["overdue_ratio"] = np.where(
        user_rhythm["avg_purchase_cycle_days"] > 0,
        (user_rhythm["days_since_last_order"] / user_rhythm["avg_purchase_cycle_days"]).round(2),
        np.nan,
    )

    slowdown = user_rhythm[
        user_rhythm["days_since_last_order"]
        > user_rhythm["avg_purchase_cycle_days"] * overdue_multiplier
    ].copy()
    return slowdown.sort_values(
        ["overdue_ratio", "user_id"],
        ascending=[False, True],
        na_position="last",
        kind="mergesort",
    ).reset_index(drop=True)


def compute_rfm(
    orders_completed: pd.DataFrame,
    snapshot_date: str,
) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Compute deterministic RFM scores (matching PostgreSQL NTILE(5)) and segment summary.

    Tie-breakers match SQL:
      - r_score: ORDER BY recency_days DESC, user_id ASC
      - f_score: ORDER BY frequency ASC, monetary ASC, user_id ASC
      - m_score: ORDER BY monetary ASC, user_id ASC
    """
    snap = pd.Timestamp(snapshot_date)
    od = orders_completed.copy()
    od["order_date"] = pd.to_datetime(od["order_date"])

    rfm = od.groupby("user_id", as_index=False).agg(
        last_order_date=("order_date", "max"),
        frequency=("order_id", "count"),
        monetary=("amount_vnd", "sum"),
    )
    rfm["recency_days"] = (snap - rfm["last_order_date"]).dt.days

    rfm["r_score"] = _assign_ntile(rfm, ["recency_days", "user_id"], [False, True])
    rfm["f_score"] = _assign_ntile(rfm, ["frequency", "monetary", "user_id"], [True, True, True])
    rfm["m_score"] = _assign_ntile(rfm, ["monetary", "user_id"], [True, True])
    rfm["segment"] = [
        label_rfm_segment(int(r), int(f))
        for r, f in zip(rfm["r_score"], rfm["f_score"], strict=True)
    ]

    rfm_users = (
        rfm[
            [
                "user_id",
                "recency_days",
                "frequency",
                "monetary",
                "r_score",
                "f_score",
                "m_score",
                "segment",
            ]
        ]
        .sort_values("user_id")
        .reset_index(drop=True)
    )

    rfm_summary = (
        rfm_users.groupby("segment", as_index=False)
        .agg(
            customer_count=("user_id", "count"),
            total_gmv=("monetary", "sum"),
            avg_recency_days=("recency_days", lambda s: round(float(s.mean()), 1)),
            avg_frequency=("frequency", lambda s: round(float(s.mean()), 2)),
        )
        .sort_values("total_gmv", ascending=False)
        .reset_index(drop=True)
    )
    total_customers = rfm_summary["customer_count"].sum()
    total_gmv = rfm_summary["total_gmv"].sum()
    rfm_summary["customer_pct"] = (
        (rfm_summary["customer_count"] * 100 / total_customers).round(2) if total_customers else 0.0
    )
    rfm_summary["gmv_pct"] = (
        (rfm_summary["total_gmv"] * 100 / total_gmv).round(2) if total_gmv else 0.0
    )
    rfm_summary = rfm_summary[
        [
            "segment",
            "customer_count",
            "customer_pct",
            "total_gmv",
            "gmv_pct",
            "avg_recency_days",
            "avg_frequency",
        ]
    ]
    return rfm_users, rfm_summary


def channel_repeat_quality(
    users: pd.DataFrame,
    orders_completed: pd.DataFrame,
) -> pd.DataFrame:
    """Summarize 0-order, 1-order, and 2+ repeat rates by acquisition channel."""
    order_counts = orders_completed.groupby("user_id", as_index=False).agg(
        completed_orders=("order_id", "count")
    )
    merged = users.merge(order_counts, on="user_id", how="left")
    merged["completed_orders"] = merged["completed_orders"].fillna(0).astype(int)

    return (
        merged.groupby("acquisition_channel", as_index=False)
        .agg(
            total_users=("user_id", "count"),
            zero_order_users=("completed_orders", lambda s: int((s == 0).sum())),
            one_time_users=("completed_orders", lambda s: int((s == 1).sum())),
            repeat_2plus_pct=("completed_orders", lambda s: round(float((s >= 2).mean()) * 100, 2)),
        )
        .sort_values(["repeat_2plus_pct", "acquisition_channel"], ascending=[False, True])
        .reset_index(drop=True)
    )


def compute_cohort_retention(
    users: pd.DataFrame,
    orders_completed: pd.DataFrame,
    *,
    cohort_year: int | None = None,
    max_month: int = 12,
) -> pd.DataFrame:
    """Compute monthly cohort retention matrix (% of cohort active in month M0..Mmax).

    Includes all cohort years by default (`cohort_year=None`) instead of silently
    dropping later years.
    """
    u = users[["user_id", "signup_date"]].copy()
    u["signup_date"] = pd.to_datetime(u["signup_date"])
    u["cohort_month"] = u["signup_date"].dt.to_period("M")

    if cohort_year is not None:
        u = u[u["cohort_month"].dt.year == cohort_year].copy()

    od = orders_completed[["user_id", "order_date"]].copy()
    od["order_date"] = pd.to_datetime(od["order_date"])

    merged = od.merge(u[["user_id", "cohort_month"]], on="user_id", how="inner")
    merged["order_month"] = merged["order_date"].dt.to_period("M")
    merged["month_index"] = (
        merged["order_month"].dt.year - merged["cohort_month"].dt.year
    ) * 12 + (merged["order_month"].dt.month - merged["cohort_month"].dt.month)
    merged = merged[(merged["month_index"] >= 0) & (merged["month_index"] <= max_month)]

    cohort_sizes = u.groupby("cohort_month")["user_id"].nunique()
    active_counts = (
        merged.groupby(["cohort_month", "month_index"])["user_id"]
        .nunique()
        .unstack(fill_value=0)
        .reindex(cohort_sizes.index, fill_value=0)
    )
    retention_pct = active_counts.div(cohort_sizes, axis=0) * 100.0
    retention_pct.index = retention_pct.index.astype(str)
    retention_pct.columns = [f"M{int(c)}" for c in retention_pct.columns]
    return retention_pct.round(2)


def run_retention(store: DataStore) -> RetentionResult:
    """Run retention diagnosis and always persist `rfm_segments` (CSV + optional Postgres)."""
    orders_all = store.read_clean("fact_orders_all", parse_dates=["order_date"])
    orders_done = store.read_clean("fact_orders_completed", parse_dates=["order_date"])
    users = store.read_clean("dim_users", parse_dates=["signup_date"])

    snapshot = store.config.snapshot_date
    first_ord = first_order_repeat_rate(orders_all)
    gaps = inter_purchase_gaps(orders_done)
    slowdown = detect_slowdown(orders_done, snapshot)
    rfm_users, rfm_summary = compute_rfm(orders_done, snapshot)
    channel_qual = channel_repeat_quality(users, orders_done)
    cohort = compute_cohort_retention(users, orders_done)

    store.write_clean("rfm_segments", rfm_users)

    return RetentionResult(
        first_order_repeat=first_ord,
        inter_purchase_gaps=gaps,
        slowdown_users=slowdown,
        rfm_users=rfm_users,
        rfm_summary=rfm_summary,
        channel_quality=channel_qual,
        cohort_retention=cohort,
    )
