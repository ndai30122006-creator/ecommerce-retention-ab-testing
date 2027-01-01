"""Unit tests for A/B testing statistical functions."""

from __future__ import annotations

import numpy as np
import pandas as pd

from ecommerce_ab.ab_testing import (
    check_contamination,
    check_srm,
    cluster_bootstrap_diff_metric,
    compute_power_and_mde,
    evaluate_aov,
    run_ab_analysis,
    subgroup_cvr_analysis,
    two_prop_ztest,
)
from ecommerce_ab.config import ProjectConfig


def test_srm_detects_balanced_and_imbalanced_splits() -> None:
    balanced = pd.DataFrame({"ab_group": ["control"] * 500 + ["treatment"] * 500})
    imbalanced = pd.DataFrame({"ab_group": ["control"] * 600 + ["treatment"] * 400})

    assert check_srm(balanced)["passed"] is True
    assert check_srm(imbalanced)["passed"] is False


def test_two_prop_ztest_and_power_mde() -> None:
    res = two_prop_ztest(100, 1000, 150, 1000, alpha=0.05)
    assert np.isclose(res["p_control"], 0.10)
    assert np.isclose(res["p_treatment"], 0.15)
    assert res["significant"] is True
    assert res["ci_low"] > 0

    pm = compute_power_and_mde(0.10, 0.15, 1000, 1000, alpha=0.05, target_power=0.80)
    assert pm["observed_power"] > 0.90
    assert pm["mde_abs"] > 0
    assert pm["mde_rel_pct"] > 0


def test_evaluate_aov_distinguishes_fail_to_reject_and_reject() -> None:
    rng = np.random.default_rng(123)
    same_c = rng.normal(350000, 50000, size=300)
    same_t = rng.normal(351000, 50000, size=300)
    res_null = evaluate_aov(same_c, same_t, n_boot=500, seed=1)
    assert res_null["decision"] == "fail_to_reject_h0"

    higher_t = rng.normal(450000, 50000, size=300)
    res_sig = evaluate_aov(same_c, higher_t, n_boot=500, seed=1)
    assert res_sig["decision"] == "reject_h0"


def test_cluster_bootstrap_and_subgroup_bonferroni() -> None:
    rng = np.random.default_rng(42)
    n_users = 400
    rows = []
    for i in range(n_users):
        arm = "control" if i < n_users // 2 else "treatment"
        p = 0.10 if arm == "control" else 0.25
        for _ in range(3):
            conv = int(rng.binomial(1, p))
            rows.append(
                {
                    "user_id": f"U{i:04d}",
                    "ab_group": arm,
                    "device": "Mobile" if i % 2 == 0 else "Desktop",
                    "converted": conv,
                    "order_value_vnd": int(rng.lognormal(np.log(300000), 0.3)) if conv else 0,
                }
            )
    df = pd.DataFrame(rows)

    contam = check_contamination(df)
    assert contam["is_user_level_clean"] is True
    assert contam["cross_group_users"] == 0

    cb = cluster_bootstrap_diff_metric(df, "converted", n_boot=500, seed=42)
    assert cb["diff"] > 0.08
    assert cb["significant"] is True

    subgroups = subgroup_cvr_analysis(df, column="device", alpha=0.05)
    assert len(subgroups) == 2
    assert all(np.isclose(s["alpha"], 0.025) for s in subgroups)
    assert all("control_ci_half" in s and "treatment_ci_half" in s for s in subgroups)

    full = run_ab_analysis(df, ProjectConfig(bootstrap_iterations=500, seed=42))
    assert full["srm"]["passed"] is True
    assert full["cvr"]["significant"] is True
    assert full["rps"]["significant"] is True
