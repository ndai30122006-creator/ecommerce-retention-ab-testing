"""Bước 4 (Chuẩn bị Power BI & Biểu đồ Portfolio):
1. Tạo bảng lịch `data/clean/dim_date.csv` (2025-01-01 -> 2026-12-31) cho Power BI Star Schema.
2. Tạo biểu đồ Cohort Retention Heatmap (`images/cohort_retention_heatmap.png`).
3. Tạo biểu đồ RFM Segments vs % GMV (`images/rfm_segments_gmv.png`).
"""

from pathlib import Path
import pandas as pd
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import seaborn as sns

PROJECT_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_DIR / "data" / "clean"
IMG_DIR = PROJECT_DIR / "images"


def build_dim_date() -> pd.DataFrame:
    dates = pd.date_range("2025-01-01", "2026-12-31", freq="D")
    dim_date = pd.DataFrame(
        {
            "date": dates.strftime("%Y-%m-%d"),
            "year": dates.year,
            "quarter": "Q" + dates.quarter.astype(str),
            "month": dates.month,
            "month_name": dates.strftime("%b"),
            "year_month": dates.strftime("%Y-%m"),
            "day_of_week": dates.strftime("%a"),
        }
    )
    dim_date.to_csv(CLEAN_DIR / "dim_date.csv", index=False)
    return dim_date


def plot_cohort_heatmap() -> None:
    users = pd.read_csv(CLEAN_DIR / "dim_users.csv", parse_dates=["signup_date"])
    orders = pd.read_csv(CLEAN_DIR / "fact_orders_completed.csv", parse_dates=["order_date"])

    users["cohort_month"] = users["signup_date"].dt.to_period("M")
    orders["order_month"] = orders["order_date"].dt.to_period("M")

    # Chỉ lấy các cohort trong năm 2025 để bảng Heatmap gọn đẹp và đủ độ dài theo dõi 12 tháng
    users_2025 = users[users["cohort_month"].dt.year == 2025].copy()
    cohort_sizes = users_2025.groupby("cohort_month")["user_id"].nunique()

    merged = orders.merge(users_2025[["user_id", "cohort_month"]], on="user_id", how="inner")
    merged["cohort_index"] = (
        (merged["order_month"].dt.year - merged["cohort_month"].dt.year) * 12
        + (merged["order_month"].dt.month - merged["cohort_month"].dt.month)
    )
    merged = merged[(merged["cohort_index"] >= 0) & (merged["cohort_index"] <= 11)]

    cohort_counts = (
        merged.groupby(["cohort_month", "cohort_index"])["user_id"]
        .nunique()
        .unstack(fill_value=0)
    )
    retention = cohort_counts.divide(cohort_sizes, axis=0) * 100
    retention.index = retention.index.astype(str)

    plt.figure(figsize=(11.5, 6))
    sns.heatmap(
        retention,
        annot=True,
        fmt=".1f",
        cmap="Blues",
        linewidths=0.4,
        cbar_kws={"label": "Retention Rate (%)"},
    )
    plt.title("Cohort Retention Rate (%) theo Tháng Đăng Ký (Cohorts 2025 — Theo dõi 12 tháng)")
    plt.xlabel("Số tháng kể từ tháng đăng ký (Cohort Index)")
    plt.ylabel("Tháng đăng ký (Cohort Month)")
    plt.tight_layout()
    plt.savefig(IMG_DIR / "cohort_retention_heatmap.png", dpi=150)
    plt.close()


def plot_rfm_segments() -> None:
    rfm = pd.read_csv(CLEAN_DIR / "rfm_segments.csv")
    summary = (
        rfm.groupby("segment", as_index=False)
        .agg(customers=("user_id", "count"), gmv=("monetary", "sum"))
    )
    summary["% Khách hàng"] = summary["customers"] * 100 / summary["customers"].sum()
    summary["% Doanh thu (GMV)"] = summary["gmv"] * 100 / summary["gmv"].sum()
    order = ["At Risk", "Champions", "Loyal Customers", "Potential Loyalists", "Hibernating / Lost"]
    summary["segment"] = pd.Categorical(summary["segment"], categories=order, ordered=True)
    summary = summary.sort_values("segment")

    melted = summary.melt(
        id_vars="segment",
        value_vars=["% Khách hàng", "% Doanh thu (GMV)"],
        var_name="Metric",
        value_name="Tỷ trọng (%)",
    )

    sns.set_theme(style="whitegrid")
    plt.figure(figsize=(9.5, 4.8))
    ax = sns.barplot(
        data=melted,
        x="segment",
        y="Tỷ trọng (%)",
        hue="Metric",
        palette={"% Khách hàng": "#94a3b8", "% Doanh thu (GMV)": "#2563eb"},
    )
    ax.set_title("Phân khúc RFM: Tỷ trọng Khách hàng vs Tỷ trọng Đóng góp GMV")
    ax.set_xlabel("Phân khúc khách hàng (RFM Segment)")
    ax.set_ylabel("Tỷ trọng (%)")
    ax.set_ylim(0, 42)
    for container in ax.containers:
        ax.bar_label(container, fmt="%.1f%%", padding=3, fontsize=9)
    plt.tight_layout()
    plt.savefig(IMG_DIR / "rfm_segments_gmv.png", dpi=150)
    plt.close()


def main() -> None:
    IMG_DIR.mkdir(parents=True, exist_ok=True)
    dim_date = build_dim_date()
    plot_cohort_heatmap()
    plot_rfm_segments()
    print(f"Đã tạo dim_date.csv ({len(dim_date)} ngày) tại: {CLEAN_DIR / 'dim_date.csv'}")
    print(f"Đã xuất Cohort Heatmap & RFM Chart tại: {IMG_DIR}")


if __name__ == "__main__":
    main()
