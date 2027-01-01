"""Synthetic dataset generator for ShopVN retention and A/B testing."""

from __future__ import annotations

from typing import Literal

import numpy as np
import pandas as pd

from ecommerce_ab.config import ProjectConfig
from ecommerce_ab.io import DataStore

AssignmentUnit = Literal["user", "session"]


def generate_datasets(
    config: ProjectConfig | None = None,
    *,
    n_users: int = 5000,
    n_sessions: int = 10000,
    assignment_unit: AssignmentUnit = "user",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Generate synthetic raw users, orders, and A/B test events DataFrames.

    Uses `assignment_unit="user"` by default so each user stays in a single
    experiment arm across sessions (preventing cross-group contamination).
    """
    cfg = config or ProjectConfig()
    rng = np.random.default_rng(cfg.seed)

    start_date = pd.Timestamp(cfg.date_start)
    end_date = pd.Timestamp(cfg.snapshot_date) - pd.Timedelta(days=1)
    ab_start = pd.Timestamp(cfg.ab_start_date)

    # 1. Users table
    max_signup_offset = max(1, (ab_start - start_date).days)
    signup_days = rng.integers(0, max_signup_offset, size=n_users)
    signup_dates = start_date + pd.to_timedelta(signup_days, unit="D")
    channels = rng.choice(
        ["Organic", "Facebook Ads", "TikTok Ads", "Google Ads", "Referral"],
        size=n_users,
        p=[0.30, 0.25, 0.22, 0.15, 0.08],
    )
    cities = rng.choice(
        ["Ho Chi Minh", "Ha Noi", "Da Nang", "Can Tho", "Other"],
        size=n_users,
        p=[0.42, 0.28, 0.12, 0.08, 0.10],
    )
    segments = rng.choice(["High", "Medium", "Low"], size=n_users, p=[0.18, 0.47, 0.35])

    users = pd.DataFrame(
        {
            "user_id": [f"U{idx:05d}" for idx in range(1, n_users + 1)],
            "signup_date": signup_dates.strftime("%Y-%m-%d"),
            "acquisition_channel": channels,
            "city": cities,
            "latent_tier": segments,
        }
    )

    # Inject realistic missing values in city (~1.5%)
    n_missing_city = int(0.015 * n_users)
    if n_missing_city > 0:
        missing_city_idx = rng.choice(users.index, size=n_missing_city, replace=False)
        users.loc[missing_city_idx, "city"] = None

    # 2. Orders table (with realistic retention decay and a small fraction of duplicates)
    order_rows: list[dict[str, object]] = []
    order_counter = 1
    tier_order_rate = {"High": 4.2, "Medium": 2.1, "Low": 0.9}
    tier_aov = {"High": 650000, "Medium": 350000, "Low": 180000}

    for row in users.itertuples(index=False):
        s_date = pd.Timestamp(row.signup_date)
        max_days = (end_date - s_date).days
        if max_days < 1:
            continue

        lam = tier_order_rate[row.latent_tier] * (max_days / 365.0)
        n_orders = int(rng.poisson(lam))
        for _ in range(n_orders):
            offset = int(min(max_days, rng.exponential(scale=120)))
            o_date = s_date + pd.Timedelta(days=offset)
            category = rng.choice(
                ["Fashion", "Electronics", "Beauty", "Home & Living", "Books"],
                p=[0.30, 0.18, 0.22, 0.20, 0.10],
            )
            base_amount = rng.lognormal(mean=np.log(tier_aov[row.latent_tier]), sigma=0.45)
            amount = max(1000, int(round(base_amount, -3)))
            status = rng.choice(["completed", "cancelled", "returned"], p=[0.86, 0.09, 0.05])
            order_rows.append(
                {
                    "order_id": f"ORD{order_counter:06d}",
                    "user_id": row.user_id,
                    "order_date": o_date.strftime("%Y-%m-%d"),
                    "category": category,
                    "amount_vnd": amount,
                    "status": status,
                }
            )
            order_counter += 1

    orders = pd.DataFrame(order_rows)
    if not orders.empty:
        n_dups = min(len(orders), max(1, int(0.003 * len(orders))))
        dup_rows = orders.sample(n=n_dups, random_state=cfg.seed)
        orders = pd.concat([orders, dup_rows], ignore_index=True)

    users_export = users.drop(columns=["latent_tier"])

    # 3. A/B Test Events table
    user_ids = users_export["user_id"].to_numpy()
    ab_users = rng.choice(user_ids, size=n_sessions, replace=True)

    if assignment_unit == "user":
        user_arm_map = dict(
            zip(
                user_ids,
                rng.choice(["control", "treatment"], size=n_users, p=[0.5, 0.5]),
                strict=True,
            )
        )
        groups = np.array([user_arm_map[uid] for uid in ab_users])
    elif assignment_unit == "session":
        groups = rng.choice(["control", "treatment"], size=n_sessions, p=[0.5, 0.5])
    else:
        raise ValueError(f"Unsupported assignment_unit: {assignment_unit!r}")

    devices = rng.choice(["Mobile", "Desktop"], size=n_sessions, p=[0.72, 0.28])
    ab_days_span = max(1, (end_date - ab_start).days)
    session_days = rng.integers(0, ab_days_span, size=n_sessions)
    session_dates = ab_start + pd.to_timedelta(session_days, unit="D")

    conv_probs = np.where(groups == "control", 0.115, 0.134)
    conv_probs = np.where(devices == "Mobile", conv_probs * 0.92, conv_probs * 1.15)
    converted = rng.binomial(1, np.clip(conv_probs, 0, 1))

    order_values = np.where(
        converted == 1,
        np.where(
            groups == "control",
            rng.lognormal(mean=np.log(320000), sigma=0.5, size=n_sessions),
            rng.lognormal(mean=np.log(345000), sigma=0.5, size=n_sessions),
        ),
        0,
    )
    order_values = np.round(order_values, -3).astype(int)
    order_values = np.where((converted == 1) & (order_values <= 0), 1000, order_values)

    ab_events = pd.DataFrame(
        {
            "session_id": [f"S{idx:06d}" for idx in range(1, n_sessions + 1)],
            "user_id": ab_users,
            "session_date": session_dates.strftime("%Y-%m-%d"),
            "ab_group": groups,
            "device": devices,
            "converted": converted,
            "order_value_vnd": order_values,
        }
    )

    return users_export, orders, ab_events


def run_generate(
    store: DataStore,
    *,
    n_users: int = 5000,
    n_sessions: int = 10000,
    assignment_unit: AssignmentUnit = "user",
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Generate raw datasets and persist them via the provided DataStore."""
    users, orders, ab_events = generate_datasets(
        store.config,
        n_users=n_users,
        n_sessions=n_sessions,
        assignment_unit=assignment_unit,
    )
    store.write_raw("users", users)
    store.write_raw("orders", orders)
    store.write_raw("ab_test_events", ab_events)
    return users, orders, ab_events
