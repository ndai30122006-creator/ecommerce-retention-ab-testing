"""Pure data-cleaning functions and star-schema table builders."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from ecommerce_ab.io import DataStore

VALID_ORDER_STATUSES = frozenset({"completed", "cancelled", "returned"})
VALID_AB_GROUPS = frozenset({"control", "treatment"})
VALID_DEVICES = frozenset({"Mobile", "Desktop"})


@dataclass(frozen=True)
class CleaningResult:
    """Cleaned star-schema tables and granular data-quality audit metrics."""

    dim_users: pd.DataFrame
    dim_date: pd.DataFrame
    fact_orders_all: pd.DataFrame
    fact_orders_completed: pd.DataFrame
    fact_ab_test: pd.DataFrame
    audit: dict[str, dict[str, int | str]]


def standardize_text(series: pd.Series) -> pd.Series:
    """Strip leading/trailing whitespace on non-null string entries."""
    return series.where(series.isna(), series.astype(str).str.strip())


def clean_users(users_raw: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Clean users table: deduplicate user_id, normalize strings, fill missing city."""
    df = users_raw.copy()
    raw_rows = len(df)

    df["user_id"] = standardize_text(df["user_id"])
    df["acquisition_channel"] = standardize_text(df["acquisition_channel"])
    df["city"] = standardize_text(df["city"]).replace({"": None, "None": None, "nan": None})

    missing_city_filled = int(df["city"].isna().sum())
    df["city"] = df["city"].fillna("Unknown")

    df["signup_date"] = pd.to_datetime(df["signup_date"], errors="coerce")
    df = df.dropna(subset=["user_id", "signup_date"]).drop_duplicates(
        subset=["user_id"], keep="first"
    )
    df = df.reset_index(drop=True)

    audit = {
        "raw_rows": raw_rows,
        "clean_rows": len(df),
        "dropped_rows": raw_rows - len(df),
        "missing_city_filled": missing_city_filled,
    }
    return df, audit


def clean_orders(
    orders_raw: pd.DataFrame,
    valid_users: pd.DataFrame,
) -> tuple[pd.DataFrame, pd.DataFrame, dict[str, int]]:
    """Clean orders table with step-by-step audit counts and split completed orders."""
    df = orders_raw.copy()
    raw_rows = len(df)

    df["order_id"] = standardize_text(df["order_id"])
    df["user_id"] = standardize_text(df["user_id"])
    df["category"] = standardize_text(df["category"])
    df["status"] = standardize_text(df["status"]).str.lower()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")

    # 1. Deduplicate primary key order_id
    before_dedup = len(df)
    df = df.dropna(subset=["order_id", "order_date"]).sort_values(["order_id", "order_date"])
    df = df.drop_duplicates(subset=["order_id"], keep="first")
    dropped_duplicates_or_null_key = before_dedup - len(df)

    # 2. Keep valid status and positive amount
    before_valid = len(df)
    df = df[df["status"].isin(VALID_ORDER_STATUSES) & (df["amount_vnd"] > 0)].copy()
    dropped_invalid_status_or_amount = before_valid - len(df)

    # 3. Referential integrity + order_date >= signup_date
    before_ri = len(df)
    user_signup = valid_users[["user_id", "signup_date"]].copy()
    user_signup["signup_date"] = pd.to_datetime(user_signup["signup_date"])
    df = df.merge(
        user_signup.rename(columns={"signup_date": "signup_dt"}),
        on="user_id",
        how="inner",
    )
    df = df[df["order_date"] >= df["signup_dt"]].drop(columns=["signup_dt"])
    dropped_orphan_or_pre_signup = before_ri - len(df)

    df = df.reset_index(drop=True)
    df_completed = df[df["status"] == "completed"].reset_index(drop=True)

    audit = {
        "raw_rows": raw_rows,
        "clean_all_rows": len(df),
        "dropped_total": raw_rows - len(df),
        "dropped_duplicates_or_null_key": dropped_duplicates_or_null_key,
        "dropped_invalid_status_or_amount": dropped_invalid_status_or_amount,
        "dropped_orphan_or_pre_signup": dropped_orphan_or_pre_signup,
        "completed_rows": len(df_completed),
        "cancelled_rows": int((df["status"] == "cancelled").sum()),
        "returned_rows": int((df["status"] == "returned").sum()),
    }
    return df, df_completed, audit


def clean_ab_events(
    ab_raw: pd.DataFrame,
    valid_users: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[str, int | str]]:
    """Clean A/B test events and report contamination/drop metrics accurately."""
    df = ab_raw.copy()
    raw_rows = len(df)

    df["session_id"] = standardize_text(df["session_id"])
    df["user_id"] = standardize_text(df["user_id"])
    df["ab_group"] = standardize_text(df["ab_group"]).str.lower()
    df["device"] = standardize_text(df["device"]).str.title()
    df["session_date"] = pd.to_datetime(df["session_date"], errors="coerce")

    df = df.dropna(subset=["session_id", "session_date"]).drop_duplicates(
        subset=["session_id"], keep="first"
    )
    df = df[df["user_id"].isin(valid_users["user_id"])]
    df = df[df["ab_group"].isin(VALID_AB_GROUPS)]
    df = df[df["device"].isin(VALID_DEVICES)]
    df = df[df["converted"].isin([0, 1])]

    valid_logic = ((df["converted"] == 1) & (df["order_value_vnd"] > 0)) | (
        (df["converted"] == 0) & (df["order_value_vnd"] == 0)
    )
    df = df[valid_logic].reset_index(drop=True)

    user_arm_counts = df.groupby("user_id")["ab_group"].nunique()
    cross_group_users = int((user_arm_counts > 1).sum())
    assignment_level = "user" if cross_group_users == 0 else "session (cross-group overlap)"

    audit: dict[str, int | str] = {
        "raw_rows": raw_rows,
        "clean_rows": len(df),
        "dropped_rows": raw_rows - len(df),
        "unique_users": int(user_arm_counts.shape[0]),
        "cross_group_users": cross_group_users,
        "assignment_level": assignment_level,
    }
    return df, audit


def build_dim_date(start_date: str, end_date: str) -> pd.DataFrame:
    """Build calendar dimension table for BI time intelligence."""
    dates = pd.date_range(start_date, end_date, freq="D")
    return pd.DataFrame(
        {
            "date": dates.strftime("%Y-%m-%d"),
            "year": dates.year,
            "quarter": "Q" + dates.quarter.astype(str),
            "month": dates.month,
            "month_name": dates.strftime("%b"),
            "year_month": dates.strftime("%Y-%m"),
            "day_of_week": dates.day_name(),
            "is_weekend": dates.dayofweek.isin([5, 6]).astype(int),
        }
    )


def _format_date_col(df: pd.DataFrame, col: str) -> pd.DataFrame:
    out = df.copy()
    out[col] = pd.to_datetime(out[col]).dt.strftime("%Y-%m-%d")
    return out


def run_cleaning(store: DataStore) -> CleaningResult:
    """Execute full raw -> clean pipeline and persist cleaned tables via DataStore."""
    users_raw = store.read_raw("users")
    orders_raw = store.read_raw("orders")
    ab_raw = store.read_raw("ab_test_events")

    dim_users, users_audit = clean_users(users_raw)
    fact_orders_all, fact_orders_completed, orders_audit = clean_orders(orders_raw, dim_users)
    fact_ab_test, ab_audit = clean_ab_events(ab_raw, dim_users)
    dim_date = build_dim_date(store.config.date_start, store.config.date_end)

    sql_date_type = None
    if store.config.use_postgres:
        from sqlalchemy import Date

        sql_date_type = Date()

    store.write_clean(
        "dim_users",
        _format_date_col(dim_users, "signup_date"),
        sql_dtype={"signup_date": sql_date_type} if sql_date_type else None,
    )
    store.write_clean(
        "dim_date",
        dim_date,
        sql_dtype={"date": sql_date_type} if sql_date_type else None,
    )
    store.write_clean(
        "fact_orders_all",
        _format_date_col(fact_orders_all, "order_date"),
        sql_dtype={"order_date": sql_date_type} if sql_date_type else None,
    )
    store.write_clean(
        "fact_orders_completed",
        _format_date_col(fact_orders_completed, "order_date"),
        sql_dtype={"order_date": sql_date_type} if sql_date_type else None,
    )
    store.write_clean(
        "fact_ab_test",
        _format_date_col(fact_ab_test, "session_date"),
        sql_dtype={"session_date": sql_date_type} if sql_date_type else None,
    )

    return CleaningResult(
        dim_users=dim_users,
        dim_date=dim_date,
        fact_orders_all=fact_orders_all,
        fact_orders_completed=fact_orders_completed,
        fact_ab_test=fact_ab_test,
        audit={
            "users": users_audit,
            "orders": orders_audit,
            "ab_test_events": ab_audit,
        },
    )
