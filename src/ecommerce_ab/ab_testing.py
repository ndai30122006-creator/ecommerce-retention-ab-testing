"""Statistical hypothesis testing, power/MDE, and cluster bootstrap for A/B experiments."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from scipy import stats

from ecommerce_ab.config import ProjectConfig


def check_srm(df: pd.DataFrame, *, alpha: float = 0.01) -> dict[str, Any]:
    """Chi-square goodness-of-fit test for 50/50 Sample Ratio Mismatch (SRM)."""
    n_control = int((df["ab_group"] == "control").sum())
    n_treatment = int((df["ab_group"] == "treatment").sum())
    total = n_control + n_treatment
    stat, p_value = stats.chisquare([n_control, n_treatment], f_exp=[total / 2, total / 2])
    return {
        "n_control": n_control,
        "n_treatment": n_treatment,
        "control_pct": round(n_control / total * 100, 2) if total else 0.0,
        "treatment_pct": round(n_treatment / total * 100, 2) if total else 0.0,
        "chi2_stat": float(stat),
        "p_value": float(p_value),
        "alpha": alpha,
        "passed": bool(p_value >= alpha),
    }


def check_balance(
    df: pd.DataFrame,
    *,
    column: str = "device",
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Chi-square test of independence between experiment arm and a covariate."""
    contingency = pd.crosstab(df["ab_group"], df[column])
    chi2, p_value, _, _ = stats.chi2_contingency(contingency)
    return {
        "column": column,
        "chi2_stat": float(chi2),
        "p_value": float(p_value),
        "alpha": alpha,
        "balanced": bool(p_value >= alpha),
    }


def check_contamination(df: pd.DataFrame) -> dict[str, Any]:
    """Measure cross-group user overlap (users observed in both control and treatment)."""
    user_arms = df.groupby("user_id")["ab_group"].nunique()
    unique_users = int(len(user_arms))
    cross_group_users = int((user_arms > 1).sum())
    return {
        "unique_users": unique_users,
        "cross_group_users": cross_group_users,
        "cross_group_pct": round(cross_group_users / unique_users * 100, 2)
        if unique_users
        else 0.0,
        "is_user_level_clean": cross_group_users == 0,
    }


def two_prop_ztest(
    x1: int,
    n1: int,
    x2: int,
    n2: int,
    *,
    alpha: float = 0.05,
) -> dict[str, float | bool]:
    """Two-sided two-proportion Z-test with unpooled (1 - alpha) confidence interval."""
    if n1 <= 0 or n2 <= 0:
        raise ValueError("Sample sizes n1 and n2 must be positive.")

    p1 = x1 / n1
    p2 = x2 / n2
    diff = p2 - p1

    p_pool = (x1 + x2) / (n1 + n2)
    se_pool = float(np.sqrt(p_pool * (1.0 - p_pool) * (1.0 / n1 + 1.0 / n2)))
    z_stat = 0.0 if se_pool == 0.0 else float(diff / se_pool)
    p_value = float(2.0 * (1.0 - stats.norm.cdf(abs(z_stat))))

    z_crit = float(stats.norm.ppf(1.0 - alpha / 2.0))
    se_diff = float(np.sqrt(p1 * (1.0 - p1) / n1 + p2 * (1.0 - p2) / n2))
    ci_low = float(diff - z_crit * se_diff)
    ci_high = float(diff + z_crit * se_diff)

    return {
        "p_control": float(p1),
        "p_treatment": float(p2),
        "abs_lift": float(diff),
        "rel_lift_pct": float((diff / p1) * 100.0) if p1 > 0 else 0.0,
        "z_stat": z_stat,
        "p_value": p_value,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "alpha": alpha,
        "significant": bool(p_value < alpha),
    }


def compute_power_and_mde(
    p_control: float,
    p_treatment: float,
    n_control: int,
    n_treatment: int,
    *,
    alpha: float = 0.05,
    target_power: float = 0.80,
) -> dict[str, float]:
    """Compute observed statistical power and Minimum Detectable Effect (MDE) for two proportions."""
    if n_control <= 0 or n_treatment <= 0:
        raise ValueError("Sample sizes n_control and n_treatment must be positive.")

    z_alpha = float(stats.norm.ppf(1.0 - alpha / 2.0))
    z_beta = float(stats.norm.ppf(target_power))

    # MDE (two-sided, baseline variance under p_control)
    se_baseline = float(np.sqrt(p_control * (1.0 - p_control) * (1.0 / n_control + 1.0 / n_treatment)))
    mde_abs = (z_alpha + z_beta) * se_baseline
    mde_rel_pct = (mde_abs / p_control * 100.0) if p_control > 0 else 0.0

    # Observed power at the observed effect size
    se_alt = float(
        np.sqrt(
            p_control * (1.0 - p_control) / n_control
            + p_treatment * (1.0 - p_treatment) / n_treatment
        )
    )
    if se_alt == 0.0:
        observed_power = 1.0 if p_treatment != p_control else alpha
    else:
        effect = abs(p_treatment - p_control)
        observed_power = float(
            stats.norm.cdf(effect / se_alt - z_alpha)
            + stats.norm.cdf(-effect / se_alt - z_alpha)
        )

    return {
        "observed_power": round(observed_power, 4),
        "target_power": target_power,
        "mde_abs": round(mde_abs, 6),
        "mde_rel_pct": round(mde_rel_pct, 2),
    }


def bootstrap_diff_mean(
    a: np.ndarray,
    b: np.ndarray,
    *,
    n_boot: int = 5000,
    seed: int = 42,
    alpha: float = 0.05,
) -> tuple[float, float, float]:
    """Bootstrap (1 - alpha) percentile CI for difference in means: mean(b) - mean(a)."""
    rng = np.random.default_rng(seed)
    idx_a = rng.integers(0, len(a), size=(n_boot, len(a)))
    idx_b = rng.integers(0, len(b), size=(n_boot, len(b)))
    diffs = b[idx_b].mean(axis=1) - a[idx_a].mean(axis=1)
    lo_pct = (alpha / 2.0) * 100.0
    hi_pct = (1.0 - alpha / 2.0) * 100.0
    return (
        float(b.mean() - a.mean()),
        float(np.percentile(diffs, lo_pct)),
        float(np.percentile(diffs, hi_pct)),
    )


def cluster_bootstrap_diff_metric(
    df: pd.DataFrame,
    value_col: str,
    *,
    cluster_col: str = "user_id",
    n_boot: int = 2000,
    seed: int = 42,
    alpha: float = 0.05,
) -> dict[str, float | bool]:
    """User-level cluster bootstrap for session-level ratio metrics (e.g. CVR, RPS).

    Resamples clusters (`cluster_col`) with replacement within each experiment arm,
    computing sum(value) / sum(sessions) per replicate to account for intra-user correlation.
    """
    rng = np.random.default_rng(seed)

    def _arm_cluster_stats(arm_df: pd.DataFrame) -> tuple[np.ndarray, np.ndarray]:
        agg = arm_df.groupby(cluster_col, as_index=False).agg(
            total_val=(value_col, "sum"),
            n_obs=(value_col, "count"),
        )
        return agg["total_val"].to_numpy(dtype=float), agg["n_obs"].to_numpy(dtype=float)

    ctrl_vals, ctrl_n = _arm_cluster_stats(df[df["ab_group"] == "control"])
    trt_vals, trt_n = _arm_cluster_stats(df[df["ab_group"] == "treatment"])

    obs_ctrl = float(ctrl_vals.sum() / ctrl_n.sum())
    obs_trt = float(trt_vals.sum() / trt_n.sum())
    obs_diff = obs_trt - obs_ctrl

    idx_c = rng.integers(0, len(ctrl_vals), size=(n_boot, len(ctrl_vals)))
    idx_t = rng.integers(0, len(trt_vals), size=(n_boot, len(trt_vals)))

    boot_ctrl = ctrl_vals[idx_c].sum(axis=1) / ctrl_n[idx_c].sum(axis=1)
    boot_trt = trt_vals[idx_t].sum(axis=1) / trt_n[idx_t].sum(axis=1)
    boot_diffs = boot_trt - boot_ctrl

    lo_pct = (alpha / 2.0) * 100.0
    hi_pct = (1.0 - alpha / 2.0) * 100.0
    ci_low = float(np.percentile(boot_diffs, lo_pct))
    ci_high = float(np.percentile(boot_diffs, hi_pct))

    # Two-sided bootstrap p-value centered around zero
    p_value = float(2.0 * min(np.mean(boot_diffs <= 0.0), np.mean(boot_diffs >= 0.0)))
    p_value = min(1.0, p_value)

    return {
        "control_mean": obs_ctrl,
        "treatment_mean": obs_trt,
        "diff": obs_diff,
        "ci_low": ci_low,
        "ci_high": ci_high,
        "p_value": p_value,
        "significant": bool(ci_low > 0.0 or ci_high < 0.0),
    }


def evaluate_aov(
    ctrl_aov: np.ndarray,
    trt_aov: np.ndarray,
    *,
    alpha: float = 0.05,
    n_boot: int = 5000,
    seed: int = 42,
) -> dict[str, Any]:
    """Evaluate AOV on converted sessions with Welch's t-test, Mann-Whitney U, and Bootstrap."""
    t_stat, p_welch = stats.ttest_ind(trt_aov, ctrl_aov, equal_var=False)
    u_stat, p_mwu = stats.mannwhitneyu(trt_aov, ctrl_aov, alternative="two-sided")
    diff, ci_low, ci_high = bootstrap_diff_mean(
        ctrl_aov, trt_aov, n_boot=n_boot, seed=seed, alpha=alpha
    )

    welch_sig = bool(p_welch < alpha)
    mwu_sig = bool(p_mwu < alpha)
    if welch_sig and mwu_sig:
        decision = "reject_h0"
    elif (not welch_sig) and (not mwu_sig):
        decision = "fail_to_reject_h0"
    else:
        decision = "discordant"

    return {
        "control_mean": float(ctrl_aov.mean()),
        "control_median": float(np.median(ctrl_aov)),
        "control_skew": float(stats.skew(ctrl_aov)),
        "control_n": int(len(ctrl_aov)),
        "treatment_mean": float(trt_aov.mean()),
        "treatment_median": float(np.median(trt_aov)),
        "treatment_skew": float(stats.skew(trt_aov)),
        "treatment_n": int(len(trt_aov)),
        "diff_mean": diff,
        "rel_lift_pct": float(diff / ctrl_aov.mean() * 100.0) if ctrl_aov.mean() else 0.0,
        "welch_t": float(t_stat),
        "welch_p": float(p_welch),
        "mwu_u": float(u_stat),
        "mwu_p": float(p_mwu),
        "bootstrap_ci_low": ci_low,
        "bootstrap_ci_high": ci_high,
        "decision": decision,
    }


def evaluate_rps(
    ctrl_rps: np.ndarray,
    trt_rps: np.ndarray,
    *,
    alpha: float = 0.05,
    n_boot: int = 5000,
    seed: int = 42,
) -> dict[str, Any]:
    """Evaluate Revenue per Session (RPS) with Welch's t-test and Bootstrap CI."""
    t_stat, p_welch = stats.ttest_ind(trt_rps, ctrl_rps, equal_var=False)
    diff, ci_low, ci_high = bootstrap_diff_mean(
        ctrl_rps, trt_rps, n_boot=n_boot, seed=seed, alpha=alpha
    )
    return {
        "control_mean": float(ctrl_rps.mean()),
        "treatment_mean": float(trt_rps.mean()),
        "diff_mean": diff,
        "rel_lift_pct": float(diff / ctrl_rps.mean() * 100.0) if ctrl_rps.mean() else 0.0,
        "impact_per_10k_sessions": float(diff * 10000.0),
        "welch_t": float(t_stat),
        "welch_p": float(p_welch),
        "bootstrap_ci_low": ci_low,
        "bootstrap_ci_high": ci_high,
        "significant": bool(p_welch < alpha),
    }


def subgroup_cvr_analysis(
    df: pd.DataFrame,
    *,
    column: str = "device",
    alpha: float = 0.05,
) -> list[dict[str, Any]]:
    """Run Bonferroni-adjusted CVR Z-tests, 95% CIs, and Power/MDE per subgroup."""
    levels = sorted(df[column].dropna().unique().tolist())
    alpha_adj = alpha / max(1, len(levels))
    z_95 = float(stats.norm.ppf(0.975))

    results: list[dict[str, Any]] = []
    for level in levels:
        sub = df[df[column] == level]
        sub_c = sub[sub["ab_group"] == "control"]
        sub_t = sub[sub["ab_group"] == "treatment"]
        n_c, n_t = len(sub_c), len(sub_t)
        x_c, x_t = int(sub_c["converted"].sum()), int(sub_t["converted"].sum())

        zres = two_prop_ztest(x_c, n_c, x_t, n_t, alpha=alpha_adj)
        power_mde = compute_power_and_mde(
            float(zres["p_control"]),
            float(zres["p_treatment"]),
            n_c,
            n_t,
            alpha=alpha_adj,
        )
        p_c = float(zres["p_control"])
        p_t = float(zres["p_treatment"])
        se_c = float(np.sqrt(p_c * (1.0 - p_c) / n_c))
        se_t = float(np.sqrt(p_t * (1.0 - p_t) / n_t))

        results.append(
            {
                "subgroup": level,
                "n_control": n_c,
                "n_treatment": n_t,
                "control_ci_half": z_95 * se_c,
                "treatment_ci_half": z_95 * se_t,
                **zres,
                **power_mde,
            }
        )
    return results


def run_ab_analysis(
    df: pd.DataFrame,
    config: ProjectConfig | None = None,
) -> dict[str, Any]:
    """Run complete A/B statistical evaluation without side effects or plotting."""
    cfg = config or ProjectConfig()
    ctrl = df[df["ab_group"] == "control"]
    trt = df[df["ab_group"] == "treatment"]

    n_c, n_t = len(ctrl), len(trt)
    x_c, x_t = int(ctrl["converted"].sum()), int(trt["converted"].sum())

    cvr = two_prop_ztest(x_c, n_c, x_t, n_t, alpha=cfg.ab_alpha)
    cvr_ct = pd.crosstab(df["ab_group"], df["converted"])
    chi2_cvr, p_chi2_cvr, _, _ = stats.chi2_contingency(cvr_ct, correction=False)
    cvr["chi2_stat"] = float(chi2_cvr)
    cvr["chi2_p_value"] = float(p_chi2_cvr)
    cvr["power_mde"] = compute_power_and_mde(
        float(cvr["p_control"]),
        float(cvr["p_treatment"]),
        n_c,
        n_t,
        alpha=cfg.ab_alpha,
    )
    cvr["cluster_bootstrap"] = cluster_bootstrap_diff_metric(
        df,
        "converted",
        n_boot=min(2000, cfg.bootstrap_iterations),
        seed=cfg.seed,
        alpha=cfg.ab_alpha,
    )

    aov = evaluate_aov(
        ctrl.loc[ctrl["converted"] == 1, "order_value_vnd"].to_numpy(dtype=float),
        trt.loc[trt["converted"] == 1, "order_value_vnd"].to_numpy(dtype=float),
        alpha=cfg.ab_alpha,
        n_boot=cfg.bootstrap_iterations,
        seed=cfg.seed,
    )
    rps = evaluate_rps(
        ctrl["order_value_vnd"].to_numpy(dtype=float),
        trt["order_value_vnd"].to_numpy(dtype=float),
        alpha=cfg.ab_alpha,
        n_boot=cfg.bootstrap_iterations,
        seed=cfg.seed,
    )
    rps["cluster_bootstrap"] = cluster_bootstrap_diff_metric(
        df,
        "order_value_vnd",
        n_boot=min(2000, cfg.bootstrap_iterations),
        seed=cfg.seed,
        alpha=cfg.ab_alpha,
    )

    return {
        "srm": check_srm(df, alpha=cfg.srm_alpha),
        "device_balance": check_balance(df, column="device", alpha=cfg.ab_alpha),
        "contamination": check_contamination(df),
        "cvr": cvr,
        "aov": aov,
        "rps": rps,
        "device_subgroups": subgroup_cvr_analysis(df, column="device", alpha=cfg.ab_alpha),
    }
