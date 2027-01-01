"""End-to-end smoke test for CLI and chart generation in CSV-only mode."""

from __future__ import annotations

from ecommerce_ab.cli import main


def test_cli_end_to_end_csv_only(tmp_path) -> None:
    rc_gen = main(
        [
            "--project-dir",
            str(tmp_path),
            "--seed",
            "11",
            "generate",
            "--n-users",
            "150",
            "--n-sessions",
            "400",
            "--assignment-unit",
            "user",
        ]
    )
    assert rc_gen == 0

    rc_all = main(["--project-dir", str(tmp_path), "--seed", "11", "run-all"])
    assert rc_all == 0

    clean_dir = tmp_path / "data" / "clean"
    for fname in [
        "dim_users.csv",
        "dim_date.csv",
        "rfm_segments.csv",
        "fact_orders_all.csv",
        "fact_orders_completed.csv",
        "fact_ab_test.csv",
    ]:
        assert (clean_dir / fname).is_file(), f"Missing {fname}"

    img_dir = tmp_path / "images"
    for fname in [
        "ab_cvr_ci.png",
        "ab_aov_distribution.png",
        "cohort_retention_heatmap.png",
        "rfm_segments_gmv.png",
    ]:
        assert (img_dir / fname).is_file(), f"Missing {fname}"
