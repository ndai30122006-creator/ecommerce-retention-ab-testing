"""Bước 1 (Thực hành): Kiểm tra và làm sạch toàn bộ dữ liệu ShopVN.

Quy trình chuẩn DA (Raw -> Clean):
- Giữ nguyên bảng thô (`users`, `orders`, `ab_test_events`) trong `ecommerce.db`.
- Xuất dữ liệu sạch ra `data/clean/*.csv` (cho Power BI / Python)
  và lưu thêm các bảng `clean_*` vào `data/ecommerce.db`.
"""

from pathlib import Path
import sqlite3
import pandas as pd

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
CLEAN_DIR = DATA_DIR / "clean"
DB_PATH = DATA_DIR / "ecommerce.db"


def standardize_text(series: pd.Series) -> pd.Series:
    """Chuẩn hóa chuỗi: xóa khoảng trắng thừa ở hai đầu nếu không null."""
    return series.where(series.isna(), series.astype(str).str.strip())


def clean_users(users_raw: pd.DataFrame) -> pd.DataFrame:
    """Làm sạch bảng users: khử trùng user_id, chuẩn hóa text, xử lý NULL ở city."""
    df = users_raw.copy()
    df["user_id"] = standardize_text(df["user_id"])
    df["acquisition_channel"] = standardize_text(df["acquisition_channel"])
    df["city"] = standardize_text(df["city"]).replace({"": None, "None": None, "nan": None})

    # Điền giá trị thiếu ở city thành 'Unknown' để không bị mất dòng khi JOIN/Group By
    df["city"] = df["city"].fillna("Unknown")

    # Chuẩn hóa định dạng ngày YYYY-MM-DD
    df["signup_date"] = pd.to_datetime(df["signup_date"], errors="coerce").dt.strftime("%Y-%m-%d")
    df = df.dropna(subset=["user_id", "signup_date"]).drop_duplicates(subset=["user_id"], keep="first")
    return df.reset_index(drop=True)


def clean_orders(orders_raw: pd.DataFrame, valid_users: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Làm sạch bảng orders: khử trùng order_id, chuẩn hóa ký hiệu, kiểm tra logic ngày & số tiền."""
    df = orders_raw.copy()
    df["order_id"] = standardize_text(df["order_id"])
    df["user_id"] = standardize_text(df["user_id"])
    df["category"] = standardize_text(df["category"])
    df["status"] = standardize_text(df["status"]).str.lower()
    df["order_date"] = pd.to_datetime(df["order_date"], errors="coerce")

    # 1. Khử trùng lặp theo khóa chính order_id
    df = df.sort_values(["order_id", "order_date"]).drop_duplicates(subset=["order_id"], keep="first")

    # 2. Chỉ giữ status hợp lệ và amount_vnd > 0
    valid_statuses = {"completed", "cancelled", "returned"}
    df = df[df["status"].isin(valid_statuses) & (df["amount_vnd"] > 0)].copy()

    # 3. Kiểm tra toàn vẹn khóa ngoại và logic order_date >= signup_date
    user_signup = valid_users[["user_id", "signup_date"]].copy()
    user_signup["signup_dt"] = pd.to_datetime(user_signup["signup_date"])
    df = df.merge(user_signup[["user_id", "signup_dt"]], on="user_id", how="inner")
    df = df[df["order_date"] >= df["signup_dt"]].drop(columns=["signup_dt"])

    df["order_date"] = df["order_date"].dt.strftime("%Y-%m-%d")
    df = df.reset_index(drop=True)

    # Tách riêng bảng đơn hàng hoàn thành để tính GMV / Retention / RFM
    df_completed = df[df["status"] == "completed"].reset_index(drop=True)
    return df, df_completed


def clean_ab_events(ab_raw: pd.DataFrame, valid_users: pd.DataFrame) -> pd.DataFrame:
    """Làm sạch bảng ab_test_events: chuẩn hóa ký hiệu, kiểm tra logic converted vs order_value."""
    df = ab_raw.copy()
    df["session_id"] = standardize_text(df["session_id"])
    df["user_id"] = standardize_text(df["user_id"])
    df["ab_group"] = standardize_text(df["ab_group"]).str.lower()
    df["device"] = standardize_text(df["device"]).str.title()
    df["session_date"] = pd.to_datetime(df["session_date"], errors="coerce").dt.strftime("%Y-%m-%d")

    df = df.drop_duplicates(subset=["session_id"], keep="first")
    df = df[df["user_id"].isin(valid_users["user_id"])]
    df = df[df["ab_group"].isin(["control", "treatment"])]
    df = df[df["device"].isin(["Mobile", "Desktop"])]
    df = df[df["converted"].isin([0, 1])]

    # Kiểm tra tính nhất quán giữa converted và order_value_vnd
    valid_logic = ((df["converted"] == 1) & (df["order_value_vnd"] > 0)) | (
        (df["converted"] == 0) & (df["order_value_vnd"] == 0)
    )
    df = df[valid_logic].reset_index(drop=True)
    return df


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)

    with sqlite3.connect(DB_PATH) as conn:
        users_raw = pd.read_sql_query("SELECT * FROM users", conn)
        orders_raw = pd.read_sql_query("SELECT * FROM orders", conn)
        ab_raw = pd.read_sql_query("SELECT * FROM ab_test_events", conn)

        users_clean = clean_users(users_raw)
        orders_clean, orders_completed = clean_orders(orders_raw, users_clean)
        ab_clean = clean_ab_events(ab_raw, users_clean)

        # Lưu bảng sạch vào SQLite để dùng lại trong SQL
        users_clean.to_sql("clean_users", conn, if_exists="replace", index=False)
        orders_clean.to_sql("clean_orders", conn, if_exists="replace", index=False)
        orders_completed.to_sql("clean_orders_completed", conn, if_exists="replace", index=False)
        ab_clean.to_sql("clean_ab_test_events", conn, if_exists="replace", index=False)

    # Xuất CSV sạch ra data/clean/ cho Python & Power BI
    users_clean.to_csv(CLEAN_DIR / "dim_users.csv", index=False)
    orders_clean.to_csv(CLEAN_DIR / "fact_orders_all.csv", index=False)
    orders_completed.to_csv(CLEAN_DIR / "fact_orders_completed.csv", index=False)
    ab_clean.to_csv(CLEAN_DIR / "fact_ab_test.csv", index=False)

    print("=== BÁO CÁO LÀM SẠCH DỮ LIỆU (BEFORE -> AFTER) ===")
    print(f"- users:          {len(users_raw):,} -> {len(users_clean):,} dòng (đã điền {(users_raw['city'].isna()).sum()} city NULL thành 'Unknown')")
    print(f"- orders (all):   {len(orders_raw):,} -> {len(orders_clean):,} dòng (đã loại {len(orders_raw) - len(orders_clean):,} dòng trùng order_id)")
    print(f"- orders (done):  {len(orders_completed):,} đơn 'completed' hợp lệ (đã tách khỏi cancelled/returned)")
    print(f"- ab_test_events: {len(ab_raw):,} -> {len(ab_clean):,} dòng (hợp lệ 100%, chú ý: random theo session)")
    print(f"\nĐã lưu file CSV sạch tại: {CLEAN_DIR}")


if __name__ == "__main__":
    main()
