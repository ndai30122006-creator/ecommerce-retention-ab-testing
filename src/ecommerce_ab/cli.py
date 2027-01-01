"""Unified CLI entrypoint for the ShopVN retention & A/B testing pipeline."""

from __future__ import annotations

import argparse
from collections.abc import Sequence
from pathlib import Path

from ecommerce_ab.ab_testing import run_ab_analysis
from ecommerce_ab.charts import generate_all_charts
from ecommerce_ab.cleaning import run_cleaning
from ecommerce_ab.config import PACKAGE_ROOT, ProjectConfig
from ecommerce_ab.generate import run_generate
from ecommerce_ab.io import DataStore
from ecommerce_ab.retention import run_retention


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ecommerce-ab",
        description="ShopVN E-Commerce Retention & A/B Testing Analytics CLI",
    )
    parser.add_argument(
        "--project-dir",
        type=Path,
        default=PACKAGE_ROOT,
        help="Root directory containing data/ and images/ (default: repo root).",
    )
    parser.add_argument(
        "--postgres",
        action="store_true",
        help="Sync tables with PostgreSQL via DATABASE_URL (default: CSV-only).",
    )
    parser.add_argument("--seed", type=int, default=42, help="Random seed (default: 42).")
    parser.add_argument(
        "--snapshot-date",
        default="2026-12-29",
        help="Analysis snapshot date YYYY-MM-DD (default: 2026-12-29).",
    )

    sub = parser.add_subparsers(dest="command", required=True)

    p_gen = sub.add_parser("generate", help="Generate synthetic raw datasets.")
    p_gen.add_argument("--n-users", type=int, default=5000)
    p_gen.add_argument("--n-sessions", type=int, default=10000)
    p_gen.add_argument(
        "--assignment-unit",
        choices=["user", "session"],
        default="user",
        help="Randomization unit for A/B test assignment (default: user).",
    )

    sub.add_parser("clean", help="Run raw -> clean data cleaning & build dim_date.")
    sub.add_parser("retention", help="Run retention diagnosis, cohort matrix & RFM.")
    sub.add_parser("ab-test", help="Run A/B hypothesis testing, Power/MDE & cluster bootstrap.")
    sub.add_parser("charts", help="Export all 4 analytics charts to images/.")

    p_all = sub.add_parser(
        "run-all",
        help="Run full pipeline (clean -> retention -> ab-test -> charts).",
    )
    p_all.add_argument(
        "--regenerate",
        action="store_true",
        help="Regenerate raw synthetic data before cleaning.",
    )
    p_all.add_argument(
        "--assignment-unit",
        choices=["user", "session"],
        default="user",
    )

    return parser


def _print_cleaning_report(audit: dict[str, dict[str, int | str]]) -> None:
    u = audit["users"]
    o = audit["orders"]
    a = audit["ab_test_events"]
    print("\n=== DATA CLEANING AUDIT ===")
    print(
        f"- users:          {u['raw_rows']:,} -> {u['clean_rows']:,} "
        f"(filled {u['missing_city_filled']:,} missing city -> 'Unknown', "
        f"dropped {u['dropped_rows']:,})"
    )
    print(
        f"- orders (all):   {o['raw_rows']:,} -> {o['clean_all_rows']:,} "
        f"(duplicates/null={o['dropped_duplicates_or_null_key']:,}, "
        f"invalid_status_or_amt={o['dropped_invalid_status_or_amount']:,}, "
        f"orphan/pre_signup={o['dropped_orphan_or_pre_signup']:,})"
    )
    print(
        f"- orders split:   completed={o['completed_rows']:,}, "
        f"cancelled={o['cancelled_rows']:,}, returned={o['returned_rows']:,}"
    )
    print(
        f"- ab_test_events: {a['raw_rows']:,} -> {a['clean_rows']:,} "
        f"(dropped={a['dropped_rows']:,}, unique_users={a['unique_users']:,}, "
        f"cross_group_users={a['cross_group_users']:,}, level={a['assignment_level']})"
    )


def _print_ab_report(res: dict) -> None:
    srm = res["srm"]
    bal = res["device_balance"]
    contam = res["contamination"]
    cvr = res["cvr"]
    aov = res["aov"]
    rps = res["rps"]

    print("\n=== A/B TESTING REPORT ===")
    print(
        f"1. SRM (alpha={srm['alpha']}): Control={srm['n_control']:,} ({srm['control_pct']}%), "
        f"Treatment={srm['n_treatment']:,} ({srm['treatment_pct']}%), "
        f"p={srm['p_value']:.4f} => {'PASS' if srm['passed'] else 'FAIL (SRM!)'}"
    )
    print(
        f"2. Device Balance: chi2={bal['chi2_stat']:.4f}, p={bal['p_value']:.4f} => "
        f"{'BALANCED' if bal['balanced'] else 'IMBALANCED'}"
    )
    print(
        f"3. Contamination: {contam['cross_group_users']:,}/{contam['unique_users']:,} "
        f"users ({contam['cross_group_pct']}%) in both arms"
    )
    pm = cvr["power_mde"]
    cb_cvr = cvr["cluster_bootstrap"]
    print(
        f"4. CVR: {cvr['p_control'] * 100:.2f}% -> {cvr['p_treatment'] * 100:.2f}% "
        f"(abs={cvr['abs_lift'] * 100:+.2f}pp, rel={cvr['rel_lift_pct']:+.2f}%, "
        f"z={cvr['z_stat']:.3f}, p={cvr['p_value']:.5f}, "
        f"95% CI=[{cvr['ci_low'] * 100:+.2f}%, {cvr['ci_high'] * 100:+.2f}%])"
    )
    print(
        f"   Power={pm['observed_power']:.3f} | "
        f"MDE={pm['mde_abs'] * 100:.2f}pp ({pm['mde_rel_pct']:.1f}% rel) | "
        f"Cluster Boot 95% CI=[{cb_cvr['ci_low'] * 100:+.2f}%, {cb_cvr['ci_high'] * 100:+.2f}%]"
    )

    aov_msg = {
        "reject_h0": "REJECT H0 (significant in both Welch t-test and Mann-Whitney U)",
        "fail_to_reject_h0": "FAIL TO REJECT H0 (no statistically significant change in AOV)",
        "discordant": "DISCORDANT (Welch t-test and Mann-Whitney U disagree; inspect skew)",
    }[aov["decision"]]
    print(
        f"5. AOV: {aov['control_mean']:,.0f} -> {aov['treatment_mean']:,.0f} VND "
        f"({aov['rel_lift_pct']:+.2f}%, p_welch={aov['welch_p']:.4f}, p_mwu={aov['mwu_p']:.4f}, "
        f"Boot 95% CI=[{aov['bootstrap_ci_low']:+,.0f}, {aov['bootstrap_ci_high']:+,.0f}]) "
        f"=> {aov_msg}"
    )
    cb_rps = rps["cluster_bootstrap"]
    print(
        f"6. RPS: {rps['control_mean']:,.0f} -> {rps['treatment_mean']:,.0f} VND/session "
        f"({rps['rel_lift_pct']:+.2f}%, p={rps['welch_p']:.5f}, "
        f"impact={rps['impact_per_10k_sessions']:+,.0f} VND / 10k sessions, "
        f"Cluster Boot 95% CI=[{cb_rps['ci_low']:+,.0f}, {cb_rps['ci_high']:+,.0f}])"
    )
    print("7. Device Subgroups (Bonferroni-adjusted):")
    for s in res["device_subgroups"]:
        status = "SIGNIFICANT" if s["significant"] else "NOT SIGNIFICANT"
        p_c = s["p_control"] * 100
        p_t = s["p_treatment"] * 100
        lift_pp = s["abs_lift"] * 100
        print(
            f"   - {s['subgroup']:7s}: {p_c:.2f}% -> {p_t:.2f}% "
            f"(lift={lift_pp:+.2f}pp, p={s['p_value']:.4f}, alpha_adj={s['alpha']:.3f}, "
            f"power={s['observed_power']:.2f}) => {status}"
        )


def main(argv: Sequence[str] | None = None) -> int:
    args = _build_parser().parse_args(argv)
    config = ProjectConfig(
        project_dir=args.project_dir.resolve(),
        seed=args.seed,
        snapshot_date=args.snapshot_date,
        use_postgres=args.postgres,
    )
    store = DataStore(config)

    if args.command == "generate":
        users, orders, ab_events = run_generate(
            store,
            n_users=args.n_users,
            n_sessions=args.n_sessions,
            assignment_unit=args.assignment_unit,
        )
        print(
            f"Generated raw datasets ({args.assignment_unit}-level): "
            f"{len(users):,} users, {len(orders):,} orders, {len(ab_events):,} A/B sessions."
        )
        return 0

    if args.command == "clean":
        res = run_cleaning(store)
        _print_cleaning_report(res.audit)
        return 0

    if args.command == "retention":
        ret = run_retention(store)
        print("\n=== RFM SEGMENT SUMMARY ===")
        print(ret.rfm_summary.to_string(index=False))
        print(f"\nSaved RFM segments to: {store.clean_path('rfm_segments')}")
        return 0

    if args.command == "ab-test":
        ab_df = store.read_clean("fact_ab_test")
        ab_res = run_ab_analysis(ab_df, config)
        _print_ab_report(ab_res)
        return 0

    if args.command == "charts":
        paths = generate_all_charts(store)
        print("Saved charts:")
        for p in paths:
            print(f" - {p}")
        return 0

    if args.command == "run-all":
        if args.regenerate:
            run_generate(store, assignment_unit=args.assignment_unit)
        clean_res = run_cleaning(store)
        _print_cleaning_report(clean_res.audit)
        ret_res = run_retention(store)
        print("\n=== RFM SEGMENT SUMMARY ===")
        print(ret_res.rfm_summary.to_string(index=False))
        ab_res = run_ab_analysis(clean_res.fact_ab_test, config)
        _print_ab_report(ab_res)
        paths = generate_all_charts(store, ab_result=ab_res, retention_result=ret_res)
        print(f"\nSaved {len(paths)} charts to: {config.images_dir}")
        return 0

    return 1


if __name__ == "__main__":
    raise SystemExit(main())
