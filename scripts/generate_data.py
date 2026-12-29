"""Generate realistic e-commerce retention and A/B testing datasets and load to PostgreSQL (`raw` schema)."""

from pathlib import Path
import sys
import numpy as np
import pandas as pd
from sqlalchemy.exc import OperationalError

PROJECT_DIR = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_DIR / "src"))

from db import ensure_schemas, get_engine  # noqa: E402


def main() -> None:
    rng = np.random.default_rng(42)
    data_dir = PROJECT_DIR / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    # 1. Users table (5,000 users signed up between 2025-01-01 and 2026-10-31)
    n_users = 5000
    signup_days = rng.integers(0, 669, size=n_users)
    signup_dates = pd.Timestamp("2025-01-01") + pd.to_timedelta(signup_days, unit="D")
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
    missing_city_idx = rng.choice(users.index, size=int(0.015 * n_users), replace=False)
    users.loc[missing_city_idx, "city"] = None

    # 2. Orders table (with realistic retention decay and dirty rows)
    order_rows = []
    order_counter = 1
    end_date = pd.Timestamp("2026-12-28")

    tier_order_rate = {"High": 4.2, "Medium": 2.1, "Low": 0.9}
    tier_aov = {"High": 650000, "Medium": 350000, "Low": 180000}

    for row in users.itertuples(index=False):
        s_date = pd.Timestamp(row.signup_date)
        max_days = (end_date - s_date).days
        if max_days < 1:
            continue

        lam = tier_order_rate[row.latent_tier] * (max_days / 365.0)
        n_orders = rng.poisson(lam)
        for _ in range(n_orders):
            offset = int(min(max_days, rng.exponential(scale=120)))
            o_date = s_date + pd.Timedelta(days=offset)
            category = rng.choice(
                ["Fashion", "Electronics", "Beauty", "Home & Living", "Books"],
                p=[0.30, 0.18, 0.22, 0.20, 0.10],
            )
            base_amount = rng.lognormal(
                mean=np.log(tier_aov[row.latent_tier]), sigma=0.45
            )
            amount = int(round(base_amount, -3))
            status = rng.choice(
                ["completed", "cancelled", "returned"], p=[0.86, 0.09, 0.05]
            )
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
    # Inject a few duplicate order rows (~0.3%) for data cleaning practice
    dup_rows = orders.sample(n=max(5, int(0.003 * len(orders))), random_state=42)
    orders = pd.concat([orders, dup_rows], ignore_index=True)

    # Drop latent_tier from exported users table so the analyst discovers tiers via RFM
    users_export = users.drop(columns=["latent_tier"])

    # 3. A/B Test Events table (10,000 sessions in Nov-Dec 2026)
    n_sessions = 10000
    ab_users = rng.choice(users_export["user_id"].values, size=n_sessions, replace=True)
    groups = rng.choice(["control", "treatment"], size=n_sessions, p=[0.5, 0.5])
    devices = rng.choice(["Mobile", "Desktop"], size=n_sessions, p=[0.72, 0.28])
    session_days = rng.integers(0, 55, size=n_sessions)
    session_dates = pd.Timestamp("2026-11-01") + pd.to_timedelta(session_days, unit="D")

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

    # Save CSVs
    users_export.to_csv(data_dir / "users.csv", index=False)
    orders.to_csv(data_dir / "orders.csv", index=False)
    ab_events.to_csv(data_dir / "ab_test_events.csv", index=False)
    print(f"Generated CSVs: {len(users_export)} users, {len(orders)} orders, {len(ab_events)} A/B sessions")

    # Load raw tables into PostgreSQL (`raw` schema)
    try:
        engine = get_engine()
        ensure_schemas(engine)
        users_export.to_sql("users", engine, schema="raw", if_exists="replace", index=False, chunksize=1000)
        orders.to_sql("orders", engine, schema="raw", if_exists="replace", index=False, chunksize=1000)
        ab_events.to_sql("ab_test_events", engine, schema="raw", if_exists="replace", index=False, chunksize=1000)
        print("Loaded tables into PostgreSQL schema `raw` (raw.users, raw.orders, raw.ab_test_events).")
    except OperationalError as exc:
        print("\n[CHÚ Ý] Chưa kết nối được PostgreSQL để nạp bảng `raw.*`.")
        print("Hãy bật Docker Desktop rồi chạy `docker compose up -d`, hoặc cấu hình DATABASE_URL trong `.env`, sau đó chạy lại script này.")
        print(f"Chi tiết: {exc.orig}")


if __name__ == "__main__":
    main()
