"""Bước 2 (Thực hành): Chạy 4 bài toán Window Function điều tra "Vì sao khách hàng giảm?".

- Ưu tiên chạy trực tiếp 4 câu SQL trong `sql/02_retention_diagnosis_window_functions.sql` trên PostgreSQL.
- Nếu PostgreSQL chưa sẵn sàng (ví dụ Docker đang tắt/treo), tự động chạy logic tương đương
  trên `data/clean/*.csv` bằng Python để bạn xem kết quả & học phân tích ngay lập tức.
- Đồng thời xuất `data/clean/rfm_segments.csv` để đưa vào Power BI ở Bước 4.
"""

from pathlib import Path
import numpy as np
import pandas as pd
from sqlalchemy import text

from db import get_engine

PROJECT_DIR = Path(__file__).resolve().parent.parent
CLEAN_DIR = PROJECT_DIR / "data" / "clean"
SQL_PATH = PROJECT_DIR / "sql" / "02_retention_diagnosis_window_functions.sql"
SNAPSHOT_DATE = pd.Timestamp("2026-12-29")


def split_sql_statements(sql_text: str) -> list[str]:
    """Tách các câu SELECT trong file .sql (bỏ comment và khoảng trắng)."""
    statements = []
    for chunk in sql_text.split(";"):
        lines = [ln for ln in chunk.splitlines() if not ln.strip().startswith("--")]
        stmt = "\n".join(lines).strip()
        if stmt:
            statements.append(stmt)
    return statements


def run_on_postgres() -> bool:
    """Thử chạy trực tiếp 4 câu Window Function trên PostgreSQL."""
    try:
        engine = get_engine()
        with engine.connect() as conn:
            conn.execute(text("SELECT 1 FROM clean.fact_orders_completed LIMIT 1"))
    except Exception:
        return False

    print("=== ĐANG CHẠY TRỰC TIẾP TRÊN POSTGRESQL (schema `clean`) ===\n")
    stmts = split_sql_statements(SQL_PATH.read_text(encoding="utf-8"))
    titles = [
        "BÀI 2.1 (ROW_NUMBER): Ảnh hưởng của đơn hàng ĐẦU TIÊN đến tỷ lệ mua lại",
        "BÀI 2.2 (LAG + PERCENTILE_CONT): Khoảng cách ngày giữa các lần mua liên tiếp",
        "BÀI 2.3 (LAG + Window AVG): Top 10 khách hàng đang 'nguội dần' (Overdue Ratio cao nhất)",
        "BÀI 2.4 (NTILE + SUM OVER): Phân khúc RFM & Tỷ trọng đóng góp GMV",
    ]
    with engine.connect() as conn:
        for title, stmt in zip(titles, stmts):
            df = pd.read_sql_query(text(stmt), conn)
            print(f"--- {title} ---")
            print(df.head(10).to_string(index=False))
            print()
    return True


def run_on_csv_fallback() -> None:
    """Chạy logic tương đương 100% với 4 câu Window Function trên data/clean/*.csv."""
    print("=== POSTGRESQL CHƯA SẴN SÀNG -> CHẠY LOGIC TƯƠNG ĐƯƠNG TRÊN data/clean/*.csv ===\n")
    orders_all = pd.read_csv(CLEAN_DIR / "fact_orders_all.csv", parse_dates=["order_date"])
    orders_done = pd.read_csv(CLEAN_DIR / "fact_orders_completed.csv", parse_dates=["order_date"])
    users = pd.read_csv(CLEAN_DIR / "dim_users.csv", parse_dates=["signup_date"])

    # --- BÀI 2.1: Trải nghiệm đơn đầu tiên (ROW_NUMBER) ---
    oa = orders_all.sort_values(["user_id", "order_date", "order_id"]).copy()
    oa["order_seq"] = oa.groupby("user_id").cumcount() + 1
    oa["total_orders_all"] = oa.groupby("user_id")["order_id"].transform("count")
    first_ord = oa[oa["order_seq"] == 1].copy()
    first_ord["has_repeat"] = (first_ord["total_orders_all"] >= 2).astype(int)

    res_21 = (
        first_ord.groupby("status", as_index=False)
        .agg(
            total_users=("user_id", "count"),
            repeat_users=("has_repeat", "sum"),
            repeat_rate_pct=("has_repeat", lambda s: round(s.mean() * 100, 2)),
        )
        .rename(columns={"status": "first_order_status"})
        .sort_values("repeat_rate_pct", ascending=False)
    )
    print("--- BÀI 2.1 (ROW_NUMBER): Ảnh hưởng của đơn hàng ĐẦU TIÊN đến tỷ lệ mua lại ---")
    print(res_21.to_string(index=False))
    print()

    # --- BÀI 2.2: Khoảng cách giữa các lần mua liên tiếp (LAG) ---
    od = orders_done.sort_values(["user_id", "order_date", "order_id"]).copy()
    od["prev_order_date"] = od.groupby("user_id")["order_date"].shift(1)
    od["completed_seq"] = od.groupby("user_id").cumcount() + 1
    od["gap_days"] = (od["order_date"] - od["prev_order_date"]).dt.days

    gaps = od[od["prev_order_date"].notna() & (od["completed_seq"] <= 5)]
    res_22 = (
        gaps.groupby("completed_seq", as_index=False)
        .agg(
            order_count=("order_id", "count"),
            avg_days_since_prev=("gap_days", lambda s: round(s.mean(), 1)),
            median_days_since_prev=("gap_days", lambda s: round(s.median(), 1)),
        )
    )
    print("--- BÀI 2.2 (LAG + PERCENTILE_CONT): Khoảng cách ngày giữa các lần mua liên tiếp ---")
    print(res_22.to_string(index=False))
    print()

    # --- BÀI 2.3: Phát hiện khách hàng đang 'nguội dần' (Slowdown Detection) ---
    user_rhythm = (
        od.groupby("user_id", as_index=False)
        .agg(
            completed_orders=("order_id", "count"),
            last_order_date=("order_date", "max"),
            avg_purchase_cycle_days=("gap_days", lambda s: round(s.mean(), 1)),
        )
    )
    user_rhythm = user_rhythm[user_rhythm["completed_orders"] >= 3].copy()
    user_rhythm["days_since_last_order"] = (SNAPSHOT_DATE - user_rhythm["last_order_date"]).dt.days
    user_rhythm["overdue_ratio"] = np.where(
        user_rhythm["avg_purchase_cycle_days"] > 0,
        (user_rhythm["days_since_last_order"] / user_rhythm["avg_purchase_cycle_days"]).round(2),
        np.nan,
    )
    slowdown = user_rhythm[
        user_rhythm["days_since_last_order"] > user_rhythm["avg_purchase_cycle_days"] * 2
    ].sort_values("overdue_ratio", ascending=False)

    print(f"--- BÀI 2.3 (LAG + Window AVG): Khách hàng đang 'nguội dần' (tổng {len(slowdown):,} / {len(user_rhythm):,} khách >=3 đơn) ---")
    print(slowdown.head(10).to_string(index=False))
    print()

    # --- BÀI 2.4: Phân khúc RFM (NTILE(5)) & Tỷ trọng GMV ---
    rfm = (
        od.groupby("user_id", as_index=False)
        .agg(
            last_order_date=("order_date", "max"),
            frequency=("order_id", "count"),
            monetary=("amount_vnd", "sum"),
        )
    )
    rfm["recency_days"] = (SNAPSHOT_DATE - rfm["last_order_date"]).dt.days

    # NTILE(5) tương đương PostgreSQL: xếp hạng trước để chia đều 5 nhóm không lỗi trùng biên
    rfm["r_score"] = pd.qcut(rfm["recency_days"].rank(method="first", ascending=False), q=5, labels=[1, 2, 3, 4, 5]).astype(int)
    rfm["f_score"] = pd.qcut(rfm["frequency"].rank(method="first", ascending=True), q=5, labels=[1, 2, 3, 4, 5]).astype(int)
    rfm["m_score"] = pd.qcut(rfm["monetary"].rank(method="first", ascending=True), q=5, labels=[1, 2, 3, 4, 5]).astype(int)

    def label_segment(row: pd.Series) -> str:
        r, f = row["r_score"], row["f_score"]
        if r >= 4 and f >= 4:
            return "Champions"
        if r >= 3 and f >= 3:
            return "Loyal Customers"
        if r >= 4 and f <= 2:
            return "Potential Loyalists"
        if r <= 2 and f >= 3:
            return "At Risk"
        return "Hibernating / Lost"

    rfm["segment"] = rfm.apply(label_segment, axis=1)

    # Xuất bảng RFM sạch cho Power BI (Bước 4)
    rfm_export = rfm[["user_id", "recency_days", "frequency", "monetary", "r_score", "f_score", "m_score", "segment"]]
    rfm_export.to_csv(CLEAN_DIR / "rfm_segments.csv", index=False)

    res_24 = (
        rfm.groupby("segment", as_index=False)
        .agg(
            customer_count=("user_id", "count"),
            total_gmv=("monetary", "sum"),
            avg_recency_days=("recency_days", lambda s: round(s.mean(), 1)),
            avg_frequency=("frequency", lambda s: round(s.mean(), 2)),
        )
        .sort_values("total_gmv", ascending=False)
    )
    res_24["customer_pct"] = (res_24["customer_count"] * 100 / res_24["customer_count"].sum()).round(2)
    res_24["gmv_pct"] = (res_24["total_gmv"] * 100 / res_24["total_gmv"].sum()).round(2)
    res_24 = res_24[
        ["segment", "customer_count", "customer_pct", "total_gmv", "gmv_pct", "avg_recency_days", "avg_frequency"]
    ]
    print("--- BÀI 2.4 (NTILE + SUM OVER): Phân khúc RFM & Tỷ trọng đóng góp GMV ---")
    print(res_24.to_string(index=False))

    # --- BONUS: Kiểm tra tỷ lệ khách mua 0 hoặc 1 đơn theo kênh (acquisition_channel) ---
    u_ord = users.merge(
        od.groupby("user_id", as_index=False).agg(completed_orders=("order_id", "count")),
        on="user_id",
        how="left",
    )
    u_ord["completed_orders"] = u_ord["completed_orders"].fillna(0).astype(int)
    u_ord["is_zero_or_one"] = (u_ord["completed_orders"] <= 1).astype(int)
    ch = (
        u_ord.groupby("acquisition_channel", as_index=False)
        .agg(
            total_users=("user_id", "count"),
            zero_order_users=("completed_orders", lambda s: (s == 0).sum()),
            one_time_users=("completed_orders", lambda s: (s == 1).sum()),
            repeat_2plus_pct=("completed_orders", lambda s: round((s >= 2).mean() * 100, 2)),
        )
        .sort_values("repeat_2plus_pct", ascending=False)
    )
    print("\n--- BONUS: Chất lượng khách hàng theo Kênh thu hút (Acquisition Channel) ---")
    print(ch.to_string(index=False))
    print(f"\nĐã xuất bảng RFM sạch cho Power BI tại: {CLEAN_DIR / 'rfm_segments.csv'}")


def main() -> None:
    if not run_on_postgres():
        run_on_csv_fallback()


if __name__ == "__main__":
    main()
