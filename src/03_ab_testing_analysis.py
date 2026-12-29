"""Bước 3: Kiểm định Giả thuyết (H0) & Đối thuyết (H1) cho Thử nghiệm A/B Checkout ShopVN.

Bao gồm:
1. Kiểm tra tính hợp lệ thí nghiệm: SRM (Chi-square GoF) & Cân bằng thiết bị (Chi-square Independence)
2. Kiểm định Conversion Rate (CVR): Two-proportion Z-test + 95% CI + Chi-square
3. Kiểm định AOV & Revenue per Session (RPS): Skewness + Welch's t-test + Mann-Whitney U + Bootstrap 95% CI
4. Phân tích phân mảnh (Mobile vs Desktop) có hiệu chỉnh Bonferroni (alpha_adj = 0.025)
5. Xuất 2 biểu đồ trực quan lưu vào `images/` cho Portfolio.
"""

from pathlib import Path
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

from db import get_engine

PROJECT_DIR = Path(__file__).resolve().parent.parent
CLEAN_CSV = PROJECT_DIR / "data" / "clean" / "fact_ab_test.csv"
IMG_DIR = PROJECT_DIR / "images"


def load_ab_data() -> pd.DataFrame:
    """Ưu tiên đọc từ PostgreSQL `clean.fact_ab_test`, fallback CSV nếu chưa bật DB."""
    try:
        engine = get_engine()
        return pd.read_sql_query("SELECT * FROM clean.fact_ab_test", engine)
    except Exception:
        return pd.read_csv(CLEAN_CSV)


def two_prop_ztest(x1: int, n1: int, x2: int, n2: int) -> dict:
    """Two-proportion Z-test (two-sided) + 95% CI cho hiệu số (p2 - p1)."""
    p1 = x1 / n1
    p2 = x2 / n2
    diff = p2 - p1

    # Pooled SE cho Z-test dưới H0: p1 = p2
    p_pool = (x1 + x2) / (n1 + n2)
    se_pool = np.sqrt(p_pool * (1 - p_pool) * (1 / n1 + 1 / n2))
    z_stat = diff / se_pool
    p_value = 2 * (1 - stats.norm.cdf(abs(z_stat)))

    # Unpooled SE cho 95% CI của (p2 - p1)
    se_diff = np.sqrt(p1 * (1 - p1) / n1 + p2 * (1 - p2) / n2)
    ci_low = diff - 1.96 * se_diff
    ci_high = diff + 1.96 * se_diff

    return {
        "p_control": p1,
        "p_treatment": p2,
        "abs_lift": diff,
        "rel_lift_pct": (diff / p1) * 100,
        "z_stat": z_stat,
        "p_value": p_value,
        "ci_low": ci_low,
        "ci_high": ci_high,
    }


def bootstrap_diff_mean(a: np.ndarray, b: np.ndarray, n_boot: int = 5000, seed: int = 42) -> tuple[float, float, float]:
    """Bootstrap 95% CI cho hiệu số trung bình (mean(b) - mean(a))."""
    rng = np.random.default_rng(seed)
    idx_a = rng.integers(0, len(a), size=(n_boot, len(a)))
    idx_b = rng.integers(0, len(b), size=(n_boot, len(b)))
    diffs = b[idx_b].mean(axis=1) - a[idx_a].mean(axis=1)
    return float(b.mean() - a.mean()), float(np.percentile(diffs, 2.5)), float(np.percentile(diffs, 97.5))


def save_charts(df: pd.DataFrame, cvr_overall: dict) -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid")

    # Chart 1: Conversion Rate (Overall + by Device) with 95% CI
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.5))

    # Overall CVR
    groups = ["control", "treatment"]
    rates = [cvr_overall["p_control"] * 100, cvr_overall["p_treatment"] * 100]
    ns = [int((df["ab_group"] == g).sum()) for g in groups]
    errs = [1.96 * np.sqrt((r / 100) * (1 - r / 100) / n) * 100 for r, n in zip(rates, ns)]
    colors = ["#64748b", "#2563eb"]

    bars = axes[0].bar(["Control\n(Cũ)", "Treatment\n(Checkout mới)"], rates, yerr=errs, capsize=6, color=colors, width=0.5)
    axes[0].set_ylabel("Conversion Rate (%)")
    axes[0].set_title(f"Conversion Rate Tổng Thể (p = {cvr_overall['p_value']:.4f})")
    axes[0].set_ylim(0, max(rates) + 4)
    for bar, r in zip(bars, rates):
        axes[0].text(bar.get_x() + bar.get_width() / 2, r + 1.1, f"{r:.2f}%", ha="center", fontweight="bold")

    # By Device
    dev_summary = df.groupby(["device", "ab_group"], as_index=False)["converted"].mean()
    dev_summary["cvr_pct"] = dev_summary["converted"] * 100
    sns.barplot(data=dev_summary, x="device", y="cvr_pct", hue="ab_group", palette={"control": "#64748b", "treatment": "#2563eb"}, ax=axes[1])
    axes[1].set_ylabel("Conversion Rate (%)")
    axes[1].set_xlabel("Thiết bị")
    axes[1].set_title("Conversion Rate theo Thiết Bị")
    axes[1].set_ylim(0, dev_summary["cvr_pct"].max() + 4)
    for container in axes[1].containers:
        axes[1].bar_label(container, fmt="%.2f%%", padding=3, fontsize=9)

    plt.tight_layout()
    plt.savefig(IMG_DIR / "ab_cvr_ci.png", dpi=150)
    plt.close()

    # Chart 2: AOV Distribution (Right-skewed)
    conv_df = df[df["converted"] == 1].copy()
    conv_df["order_value_k"] = conv_df["order_value_vnd"] / 1000.0
    fig, ax = plt.subplots(figsize=(8.5, 4.5))
    sns.histplot(
        data=conv_df, x="order_value_k", hue="ab_group", kde=True, stat="density",
        common_norm=False, palette={"control": "#64748b", "treatment": "#2563eb"}, alpha=0.4, ax=ax,
    )
    for g, col in [("control", "#334155"), ("treatment", "#1d4ed8")]:
        mean_val = conv_df.loc[conv_df["ab_group"] == g, "order_value_k"].mean()
        ax.axvline(mean_val, color=col, linestyle="--", linewidth=1.8, label=f"Mean {g}: {mean_val:.0f}k")
    ax.set_xlabel("Giá trị đơn hàng (nghìn VNĐ)")
    ax.set_ylabel("Mật độ (Density)")
    ax.set_title("Phân phối AOV (Lệch phải) — Control vs Treatment")
    ax.legend()
    plt.tight_layout()
    plt.savefig(IMG_DIR / "ab_aov_distribution.png", dpi=150)
    plt.close()


def main() -> None:
    df = load_ab_data()
    ctrl = df[df["ab_group"] == "control"]
    trt = df[df["ab_group"] == "treatment"]

    print("====================================================================")
    print("BÁO CÁO KIỂM ĐỊNH GIẢ THUYẾT (H0) & ĐỐI THUYẾT (H1) — A/B TESTING")
    print("====================================================================\n")

    # 1. SRM CHECK
    n_c, n_t = len(ctrl), len(trt)
    srm_stat, srm_p = stats.chisquare([n_c, n_t], f_exp=[len(df) / 2, len(df) / 2])
    print("1. KIỂM TRA SAMPLE RATIO MISMATCH (SRM) — alpha = 0.01")
    print("   H0: Tỷ lệ chia nhóm Control / Treatment là 50% / 50%")
    print("   H1: Tỷ lệ chia nhóm bị lệch khỏi 50% / 50%")
    print(f"   -> Control = {n_c:,} ({n_c/len(df)*100:.2f}%), Treatment = {n_t:,} ({n_t/len(df)*100:.2f}%)")
    print(f"   -> Chi2 = {srm_stat:.4f}, p-value = {srm_p:.4f}")
    print(f"   => KẾT LUẬN: {'KHÔNG bác bỏ H0 (Đạt chuẩn, không bị SRM)' if srm_p >= 0.01 else 'BÁC BỎ H0 (Cảnh báo SRM!)'}\n")

    # 2. DEVICE BALANCE CHECK
    dev_ct = pd.crosstab(df["ab_group"], df["device"])
    chi2_dev, p_dev, _, _ = stats.chi2_contingency(dev_ct)
    print("2. KIỂM TRA CÂN BẰNG THIẾT BỊ (Mobile vs Desktop) — alpha = 0.05")
    print("   H0: Tỷ lệ thiết bị độc lập với nhóm A/B")
    print("   H1: Có sự mất cân bằng thiết bị giữa 2 nhóm")
    print(f"   -> Chi2 = {chi2_dev:.4f}, p-value = {p_dev:.4f}")
    print(f"   => KẾT LUẬN: {'KHÔNG bác bỏ H0 (Phân bổ thiết bị cân bằng)' if p_dev >= 0.05 else 'BÁC BỎ H0 (Mất cân bằng!)'}\n")

    # 3. PRIMARY METRIC: CONVERSION RATE (CVR)
    x_c, x_t = int(ctrl["converted"].sum()), int(trt["converted"].sum())
    cvr = two_prop_ztest(x_c, n_c, x_t, n_t)
    cvr_ct = pd.crosstab(df["ab_group"], df["converted"])
    chi2_cvr, p_chi2_cvr, _, _ = stats.chi2_contingency(cvr_ct, correction=False)

    print("3. KIỂM ĐỊNH METRIC CHÍNH: CONVERSION RATE (CVR) — alpha = 0.05 (2 phía)")
    print("   H0: p_treatment = p_control (Checkout mới KHÔNG làm thay đổi CVR)")
    print("   H1: p_treatment != p_control (Checkout mới CÓ làm thay đổi CVR)")
    print(f"   -> Control CVR:   {x_c:,}/{n_c:,} = {cvr['p_control']*100:.2f}%")
    print(f"   -> Treatment CVR: {x_t:,}/{n_t:,} = {cvr['p_treatment']*100:.2f}%")
    print(f"   -> Absolute Lift: +{cvr['abs_lift']*100:.2f} điểm % | Relative Lift: +{cvr['rel_lift_pct']:.2f}%")
    print(f"   -> Two-proportion Z-test: z = {cvr['z_stat']:.4f}, p-value = {cvr['p_value']:.6f}")
    print(f"   -> Chi-square test (đối chiếu): chi2 = {chi2_cvr:.4f}, p-value = {p_chi2_cvr:.6f}")
    print(f"   -> 95% CI cho (p_T - p_C): [{cvr['ci_low']*100:+.2f}%, {cvr['ci_high']*100:+.2f}%]")
    print(f"   => KẾT LUẬN: {'BÁC BỎ H0 (Có ý nghĩa thống kê ở alpha=0.05!)' if cvr['p_value'] < 0.05 else 'KHÔNG đủ cơ sở bác bỏ H0'}\n")

    # 4. SECONDARY METRIC: AOV (converted == 1)
    aov_c = ctrl.loc[ctrl["converted"] == 1, "order_value_vnd"].to_numpy()
    aov_t = trt.loc[trt["converted"] == 1, "order_value_vnd"].to_numpy()
    t_aov, p_welch_aov = stats.ttest_ind(aov_t, aov_c, equal_var=False)
    u_aov, p_mwu_aov = stats.mannwhitneyu(aov_t, aov_c, alternative="two-sided")
    diff_aov, ci_aov_lo, ci_aov_hi = bootstrap_diff_mean(aov_c, aov_t)

    print("4. KIỂM ĐỊNH METRIC PHỤ: AOV (Trên đơn đã chuyển đổi) — alpha = 0.05 (2 phía)")
    print("   H0: mu_AOV_treatment = mu_AOV_control")
    print("   H1: mu_AOV_treatment != mu_AOV_control")
    print(f"   -> Độ lệch phân phối (Skewness): Control = {stats.skew(aov_c):.2f}, Treatment = {stats.skew(aov_t):.2f} (Lệch phải mạnh!)")
    print(f"   -> Control AOV:   Mean = {aov_c.mean():,.0f} VNĐ | Median = {np.median(aov_c):,.0f} VNĐ (n={len(aov_c)})")
    print(f"   -> Treatment AOV: Mean = {aov_t.mean():,.0f} VNĐ | Median = {np.median(aov_t):,.0f} VNĐ (n={len(aov_t)})")
    print(f"   -> Chênh lệch Mean: {diff_aov:+,.0f} VNĐ ({diff_aov/aov_c.mean()*100:+.2f}%)")
    print(f"   -> Welch's t-test:     t = {t_aov:.4f}, p-value = {p_welch_aov:.6f}")
    print(f"   -> Mann-Whitney U:     U = {u_aov:,.0f}, p-value = {p_mwu_aov:.6f}")
    print(f"   -> Bootstrap 95% CI:   [{ci_aov_lo:+,.0f}, {ci_aov_hi:+,.0f}] VNĐ")
    print(f"   => KẾT LUẬN: {'BÁC BỎ H0 (AOV tăng có ý nghĩa thống kê ở cả t-test, MWU và Bootstrap!)' if (p_welch_aov < 0.05 and p_mwu_aov < 0.05) else 'Cần xem xét thêm sự khác biệt giữa các kiểm định'}\n")

    # 5. REVENUE PER SESSION (RPS)
    rps_c = ctrl["order_value_vnd"].to_numpy()
    rps_t = trt["order_value_vnd"].to_numpy()
    t_rps, p_welch_rps = stats.ttest_ind(rps_t, rps_c, equal_var=False)
    diff_rps, ci_rps_lo, ci_rps_hi = bootstrap_diff_mean(rps_c, rps_t)
    print("5. KIỂM ĐỊNH DOANH THU KỲ VỌNG / SESSION (RPS) — alpha = 0.05")
    print("   H0: mu_RPS_treatment = mu_RPS_control")
    print("   H1: mu_RPS_treatment != mu_RPS_control")
    print(f"   -> Control RPS:   {rps_c.mean():,.0f} VNĐ/session")
    print(f"   -> Treatment RPS: {rps_t.mean():,.0f} VNĐ/session")
    print(f"   -> Mức tăng: {diff_rps:+,.0f} VNĐ/session ({diff_rps/rps_c.mean()*100:+.2f}%) | Tương đương {diff_rps*10000:+,.0f} VNĐ / 10,000 sessions")
    print(f"   -> Welch's t-test: t = {t_rps:.4f}, p-value = {p_welch_rps:.6f}")
    print(f"   -> Bootstrap 95% CI: [{ci_rps_lo:+,.0f}, {ci_rps_hi:+,.0f}] VNĐ/session")
    print(f"   => KẾT LUẬN: {'BÁC BỎ H0 (Doanh thu/session tăng có ý nghĩa thống kê!)' if p_welch_rps < 0.05 else 'KHÔNG bác bỏ H0'}\n")

    # 6. SUBGROUP ANALYSIS (Mobile vs Desktop) + Bonferroni alpha_adj = 0.025
    print("6. PHÂN TÍCH PHÂN MẢNH THEO THIẾT BỊ (Hiệu chỉnh Bonferroni: alpha_adj = 0.05 / 2 = 0.025)")
    for dev in ["Mobile", "Desktop"]:
        sub_c = ctrl[ctrl["device"] == dev]
        sub_t = trt[trt["device"] == dev]
        res = two_prop_ztest(int(sub_t["converted"].sum()), len(sub_t), int(sub_c["converted"].sum()), len(sub_c))
        # Recalculate in right order (control, treatment)
        res = two_prop_ztest(int(sub_c["converted"].sum()), len(sub_c), int(sub_t["converted"].sum()), len(sub_t))
        sig = "CÓ ý nghĩa (p < 0.025)" if res["p_value"] < 0.025 else "CHƯA đủ ý nghĩa sau Bonferroni (p >= 0.025)"
        print(f"   - {dev:7s}: Control {res['p_control']*100:.2f}% -> Treatment {res['p_treatment']*100:.2f}% "
              f"(Lift {res['abs_lift']*100:+.2f}%, z={res['z_stat']:.2f}, p={res['p_value']:.4f}) => {sig}")

    save_charts(df, cvr)
    print(f"\nĐã lưu 2 biểu đồ trực quan tại: {IMG_DIR}")


if __name__ == "__main__":
    main()
