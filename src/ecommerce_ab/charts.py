"""Visualization module decoupled from statistical computation and I/O."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import seaborn as sns  # noqa: E402

from ecommerce_ab.ab_testing import run_ab_analysis  # noqa: E402
from ecommerce_ab.io import DataStore  # noqa: E402
from ecommerce_ab.retention import RetentionResult, run_retention  # noqa: E402

CONTROL_COLOR = "#64748b"
TREATMENT_COLOR = "#2563eb"


def plot_ab_cvr_ci(
    ab_df: pd.DataFrame,
    ab_result: dict[str, Any],
    output_dir: Path,
) -> Path:
    """Plot overall and device-level Conversion Rate with 95% CI error bars."""
    output_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    cvr = ab_result["cvr"]
    subgroups = ab_result["device_subgroups"]

    fig, axes = plt.subplots(1, 2, figsize=(11.5, 4.6))

    # Left: Overall CVR with 95% CI
    rates = [cvr["p_control"] * 100.0, cvr["p_treatment"] * 100.0]
    ns = [
        int((ab_df["ab_group"] == "control").sum()),
        int((ab_df["ab_group"] == "treatment").sum()),
    ]
    errs = [
        1.96 * np.sqrt((r / 100.0) * (1.0 - r / 100.0) / n) * 100.0
        for r, n in zip(rates, ns, strict=True)
    ]

    bars = axes[0].bar(
        ["Control\n(Old)", "Treatment\n(New Checkout)"],
        rates,
        yerr=errs,
        capsize=6,
        color=[CONTROL_COLOR, TREATMENT_COLOR],
        width=0.5,
    )
    axes[0].set_ylabel("Conversion Rate (%)")
    axes[0].set_title(f"Overall Conversion Rate (p = {cvr['p_value']:.4f})")
    axes[0].set_ylim(0, max(rates) + max(errs) + 3.5)
    for bar, r, err in zip(bars, rates, errs, strict=True):
        axes[0].text(
            bar.get_x() + bar.get_width() / 2.0,
            r + err + 0.4,
            f"{r:.2f}%",
            ha="center",
            fontweight="bold",
        )

    # Right: Device subgroups with 95% CI error bars
    labels = [s["subgroup"] for s in subgroups]
    x = np.arange(len(labels))
    width = 0.35

    ctrl_rates = [s["p_control"] * 100.0 for s in subgroups]
    trt_rates = [s["p_treatment"] * 100.0 for s in subgroups]
    ctrl_errs = [s["control_ci_half"] * 100.0 for s in subgroups]
    trt_errs = [s["treatment_ci_half"] * 100.0 for s in subgroups]

    b_ctrl = axes[1].bar(
        x - width / 2,
        ctrl_rates,
        width,
        yerr=ctrl_errs,
        capsize=5,
        label="control",
        color=CONTROL_COLOR,
    )
    b_trt = axes[1].bar(
        x + width / 2,
        trt_rates,
        width,
        yerr=trt_errs,
        capsize=5,
        label="treatment",
        color=TREATMENT_COLOR,
    )
    axes[1].set_xticks(x)
    axes[1].set_xticklabels(labels)
    axes[1].set_ylabel("Conversion Rate (%)")
    axes[1].set_xlabel("Device")
    axes[1].set_title("Conversion Rate by Device (with 95% CI)")
    max_y = max(
        [r + e for r, e in zip(ctrl_rates + trt_rates, ctrl_errs + trt_errs, strict=True)],
        default=10.0,
    )
    axes[1].set_ylim(0, max_y + 3.5)
    axes[1].legend(title="ab_group")

    for bars_grp, vals, err_vals in [(b_ctrl, ctrl_rates, ctrl_errs), (b_trt, trt_rates, trt_errs)]:
        for bar, r, err in zip(bars_grp, vals, err_vals, strict=True):
            axes[1].text(
                bar.get_x() + bar.get_width() / 2.0,
                r + err + 0.35,
                f"{r:.2f}%",
                ha="center",
                fontsize=9,
            )

    plt.tight_layout()
    out_path = output_dir / "ab_cvr_ci.png"
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_ab_aov_distribution(ab_df: pd.DataFrame, output_dir: Path) -> Path:
    """Plot right-skewed AOV distribution for converted sessions."""
    output_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    conv_df = ab_df[ab_df["converted"] == 1].copy()
    conv_df["order_value_k"] = conv_df["order_value_vnd"] / 1000.0

    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    sns.histplot(
        data=conv_df,
        x="order_value_k",
        hue="ab_group",
        kde=True,
        stat="density",
        common_norm=False,
        palette={"control": CONTROL_COLOR, "treatment": TREATMENT_COLOR},
        alpha=0.4,
        ax=ax,
    )
    for grp, col in [("control", "#334155"), ("treatment", "#1d4ed8")]:
        mean_val = conv_df.loc[conv_df["ab_group"] == grp, "order_value_k"].mean()
        ax.axvline(
            mean_val,
            color=col,
            linestyle="--",
            linewidth=1.8,
            label=f"Mean {grp}: {mean_val:.0f}k",
        )
    ax.set_xlabel("Order Value (thousand VND)")
    ax.set_ylabel("Density")
    ax.set_title("AOV Distribution (Right-Skewed) — Control vs Treatment")
    ax.legend()

    plt.tight_layout()
    out_path = output_dir / "ab_aov_distribution.png"
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_cohort_heatmap(cohort_retention: pd.DataFrame, output_dir: Path) -> Path:
    """Plot monthly cohort retention heatmap across all available cohort months."""
    output_dir.mkdir(parents=True, exist_ok=True)
    n_rows = max(6, len(cohort_retention))
    fig_height = max(6.0, min(12.0, n_rows * 0.42))

    fig, ax = plt.subplots(figsize=(11.5, fig_height))
    sns.heatmap(
        cohort_retention,
        annot=True,
        fmt=".1f",
        cmap="Blues",
        linewidths=0.4,
        cbar_kws={"label": "Retention Rate (%)"},
        ax=ax,
    )
    ax.set_title("Monthly Cohort Retention Rate (%) — All Cohorts")
    ax.set_xlabel("Months Since Signup (Cohort Index)")
    ax.set_ylabel("Signup Cohort Month")

    plt.tight_layout()
    out_path = output_dir / "cohort_retention_heatmap.png"
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def plot_rfm_segments(rfm_summary: pd.DataFrame, output_dir: Path) -> Path:
    """Plot RFM segment share of customers vs share of GMV."""
    output_dir.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    order = [
        "At Risk",
        "Champions",
        "Loyal Customers",
        "Potential Loyalists",
        "Hibernating / Lost",
    ]
    summary = rfm_summary.copy()
    summary["segment"] = pd.Categorical(summary["segment"], categories=order, ordered=True)
    summary = summary.sort_values("segment")

    melted = summary.melt(
        id_vars="segment",
        value_vars=["customer_pct", "gmv_pct"],
        var_name="Metric",
        value_name="Share (%)",
    )
    melted["Metric"] = melted["Metric"].replace(
        {"customer_pct": "% Customers", "gmv_pct": "% GMV"}
    )

    fig, ax = plt.subplots(figsize=(9.5, 4.8))
    sns.barplot(
        data=melted,
        x="segment",
        y="Share (%)",
        hue="Metric",
        palette={"% Customers": "#94a3b8", "% GMV": TREATMENT_COLOR},
        ax=ax,
    )
    ax.set_title("RFM Segments: Customer Share vs GMV Contribution")
    ax.set_xlabel("RFM Segment")
    ax.set_ylabel("Share (%)")
    ax.set_ylim(0, max(42.0, float(melted["Share (%)"].max()) + 6.0))
    for container in ax.containers:
        ax.bar_label(container, fmt="%.1f%%", padding=3, fontsize=9)

    plt.tight_layout()
    out_path = output_dir / "rfm_segments_gmv.png"
    plt.savefig(out_path, dpi=150)
    plt.close(fig)
    return out_path


def generate_all_charts(
    store: DataStore,
    *,
    ab_result: dict[str, Any] | None = None,
    retention_result: RetentionResult | None = None,
) -> list[Path]:
    """Generate all 4 portfolio charts and save them under `config.images_dir`."""
    ab_df = store.read_clean("fact_ab_test")
    ab_res = ab_result or run_ab_analysis(ab_df, store.config)
    ret_res = retention_result or run_retention(store)

    out_dir = store.config.images_dir
    return [
        plot_ab_cvr_ci(ab_df, ab_res, out_dir),
        plot_ab_aov_distribution(ab_df, out_dir),
        plot_cohort_heatmap(ret_res.cohort_retention, out_dir),
        plot_rfm_segments(ret_res.rfm_summary, out_dir),
    ]
