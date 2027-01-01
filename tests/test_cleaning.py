"""Unit tests for data generation and cleaning modules."""

from __future__ import annotations

import pandas as pd

from ecommerce_ab.cleaning import (
    build_dim_date,
    clean_ab_events,
    clean_orders,
    clean_users,
    run_cleaning,
)
from ecommerce_ab.config import ProjectConfig
from ecommerce_ab.generate import generate_datasets
from ecommerce_ab.io import DataStore


def test_clean_users_fills_missing_city_and_deduplicates() -> None:
    raw = pd.DataFrame(
        {
            "user_id": [" U001 ", "U001", "U002", "U003"],
            "signup_date": ["2025-01-10", "2025-01-10", "2025-02-01", "not-a-date"],
            "acquisition_channel": [" Organic ", "Organic", "TikTok Ads", "Referral"],
            "city": [None, "Ha Noi", "  ", "Da Nang"],
        }
    )
    clean, audit = clean_users(raw)

    assert list(clean["user_id"]) == ["U001", "U002"]
    assert list(clean["city"]) == ["Unknown", "Unknown"]
    assert audit["missing_city_filled"] == 2
    assert audit["dropped_rows"] == 2


def test_clean_orders_separates_drop_reasons_and_splits_completed() -> None:
    users = pd.DataFrame(
        {
            "user_id": ["U001", "U002"],
            "signup_date": pd.to_datetime(["2025-01-10", "2025-02-01"]),
            "acquisition_channel": ["Organic", "Referral"],
            "city": ["Ha Noi", "Da Nang"],
        }
    )
    orders_raw = pd.DataFrame(
        {
            "order_id": ["O1", "O1", "O2", "O3", "O4", "O5", "O6"],
            "user_id": ["U001", "U001", "U001", "U001", "U999", "U002", "U002"],
            "order_date": [
                "2025-01-15",
                "2025-01-15",
                "2025-01-20",
                "2025-01-25",
                "2025-01-25",
                "2025-01-01",  # before U002 signup_date
                "2025-02-10",
            ],
            "category": ["Fashion"] * 7,
            "amount_vnd": [100000, 100000, -5000, 200000, 150000, 120000, 300000],
            "status": [
                "completed",
                "completed",
                "completed",
                "bad_status",
                "completed",
                "completed",
                "cancelled",
            ],
        }
    )

    orders_all, orders_done, audit = clean_orders(orders_raw, users)

    assert list(orders_all["order_id"]) == ["O1", "O6"]
    assert list(orders_done["order_id"]) == ["O1"]
    assert audit["dropped_duplicates_or_null_key"] == 1
    assert audit["dropped_invalid_status_or_amount"] == 2
    assert audit["dropped_orphan_or_pre_signup"] == 2
    assert audit["completed_rows"] == 1
    assert audit["cancelled_rows"] == 1
    assert audit["returned_rows"] == 0


def test_clean_ab_events_reports_drops_and_cross_group_contamination() -> None:
    users = pd.DataFrame({"user_id": ["U001", "U002"]})
    ab_raw = pd.DataFrame(
        {
            "session_id": ["S1", "S2", "S3", "S4"],
            "user_id": ["U001", "U001", "U002", "U002"],
            "session_date": ["2026-11-01", "2026-11-02", "2026-11-03", "2026-11-04"],
            "ab_group": ["control", "treatment", "control", "treatment"],
            "device": ["mobile", "Desktop", "Mobile", "Desktop"],
            "converted": [1, 0, 1, 0],
            "order_value_vnd": [200000, 0, 0, 50000],  # S3 & S4 violate conversion logic
        }
    )
    clean, audit = clean_ab_events(ab_raw, users)

    assert list(clean["session_id"]) == ["S1", "S2"]
    assert audit["dropped_rows"] == 2
    assert audit["cross_group_users"] == 1
    assert "session" in str(audit["assignment_level"])


def test_generate_user_level_assignment_has_zero_contamination(tmp_path) -> None:
    cfg = ProjectConfig(project_dir=tmp_path, seed=7)
    users, orders, ab_events = generate_datasets(
        cfg, n_users=200, n_sessions=500, assignment_unit="user"
    )
    assert len(users) == 200
    assert len(ab_events) == 500
    assert not orders.empty

    store = DataStore(cfg)
    store.write_raw("users", users)
    store.write_raw("orders", orders)
    store.write_raw("ab_test_events", ab_events)

    result = run_cleaning(store)
    assert result.audit["ab_test_events"]["cross_group_users"] == 0
    assert (tmp_path / "data" / "clean" / "dim_date.csv").is_file()
    assert len(build_dim_date("2025-01-01", "2025-01-10")) == 10
