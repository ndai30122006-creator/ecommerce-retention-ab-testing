"""Bước 1 (Thực hành): Kiểm tra và làm sạch toàn bộ dữ liệu ShopVN trên PostgreSQL.

Quy trình chuẩn DA (Raw -> Clean):
- Đọc từ schema `raw` trên PostgreSQL (nếu chưa có DB đang chạy, có thể fallback đọc từ `data/*.csv`).
- Xuất dữ liệu sạch ra schema `clean` trên PostgreSQL (với kiểu DATE chuẩn)
  và lưu CSV sạch ra `data/clean/*.csv` cho Power BI.
"""

from pathlib import Path
import pandas as pd
from sqlalchemy import Date
from sqlalchemy.exc import OperationalError

from db import ensure_schemas, get_engine

PROJECT_DIR = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_DIR / "data"
CLEAN_DIR = DATA_DIR / "clean"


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

    df["signup_date"] = pd.to_datetime(df["signup_date"], errors="coerce")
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
    df = df.merge(user_signup.rename(columns={"signup_date": "signup_dt"}), on="user_id", how="inner")
    df = df[df["order_date"] >= df["signup_dt"]].drop(columns=["signup_dt"])

    df = df.reset_index(drop=True)
    df_completed = df[df["status"] == "completed"].reset_index(drop=True)
    return df, df_completed


def clean_ab_events(ab_raw: pd.DataFrame, valid_users: pd.DataFrame) -> pd.DataFrame:
    """Làm sạch bảng ab_test_events: chuẩn hóa ký hiệu, kiểm tra logic converted vs order_value."""
    df = ab_raw.copy()
    df["session_id"] = standardize_text(df["session_id"])
    df["user_id"] = standardize_text(df["user_id"])
    df["ab_group"] = standardize_text(df["ab_group"]).str.lower()
    df["device"] = standardize_text(df["device"]).str.title()
    df["session_date"] = pd.to_datetime(df["session_date"], errors="coerce")

    df = df.dropna(subset=["session_id", "session_date"]).drop_duplicates(subset=["session_id"], keep="first")
    df = df[df["user_id"].isin(valid_users["user_id"])]
    df = df[df["ab_group"].isin(["control", "treatment"])]
    df = df[df["device"].isin(["Mobile", "Desktop"])]
    df = df[df["converted"].isin([0, 1])]

    valid_logic = ((df["converted"] == 1) & (df["order_value_vnd"] > 0)) | (
        (df["converted"] == 0) & (df["order_value_vnd"] == 0)
    )
    return df[valid_logic].reset_index(drop=True)


def main() -> None:
    CLEAN_DIR.mkdir(parents=True, exist_ok=True)
    engine = get_engine()
    db_connected = False

    try:
        users_raw = pd.read_sql_query("SELECT * FROM raw.users", engine)
        orders_raw = pd.read_sql_query("SELECT * FROM raw.orders", engine)
        ab_raw = pd.read_sql_query("SELECT * FROM raw.ab_test_events", engine)
        db_connected = True
        print("Đang đọc dữ liệu thô từ PostgreSQL (schema `raw`)...")
    except Exception:
        print("Chưa đọc được từ PostgreSQL `raw.*` -> đang đọc tạm từ file CSV trong `data/`...")
        users_raw = pd.read_csv(DATA_DIR / "users.csv")
        orders_raw = pd.read_csv(DATA_DIR / "orders.csv")
        ab_raw = pd.read_csv(DATA_DIR / "ab_test_events.csv")

    users_clean = clean_users(users_raw)
    orders_clean, orders_completed = clean_orders(orders_raw, users_clean)
    ab_clean = clean_ab_events(ab_raw, users_clean)

    # Ghi vào PostgreSQL schema `clean` nếu kết nối được DB
    if db_connected:
        try:
            ensure_schemas(engine)
            users_clean.to_sql(
                "dim_users", engine, schema="clean", if_exists="replace", index=False,
                dtype={"signup_date": Date()}, chunksize=1000,
            )
            orders_clean.to_sql(
                "fact_orders_all", engine, schema="clean", if_exists="replace", index=False,
                dtype={"order_date": Date()}, chunksize=1000,
            )
            orders_completed.to_sql(
                "fact_orders_completed", engine, schema="clean", if_exists="replace", index=False,
                dtype={"order_date": Date()}, chunksize=1000,
            )
            ab_clean.to_sql(
                "fact_ab_test", engine, schema="clean", if_exists="replace", index=False,
                dtype={"session_date": Date()}, chunksize=1000,
            )
            print("Đã lưu 4 bảng sạch vào PostgreSQL schema `clean`.")
        except OperationalError as exc:
            print(f"[CHÚ Ý] Không ghi được vào PostgreSQL: {exc.orig}")

    # Xuất CSV sạch ra data/clean/ cho Python & Power BI (format ngày YYYY-MM-DD)
    for df, col, fname in [
        (users_clean, "signup_date", "dim_users.csv"),
        (orders_clean, "order_date", "fact_orders_all.csv"),
        (orders_completed, "order_date", "fact_orders_completed.csv"),
        (ab_clean, "session_date", "fact_ab_test.csv"),
    ]:
        out = df.copy()
        out[col] = pd.to_datetime(out[col]).dt.strftime("%Y-%m-%d")
        out.to_csv(CLEAN_DIR / fname, index=False)

    print("\n=== BÁO CÁO LÀM SẠCH DỮ LIỆU (BEFORE -> AFTER) ===")
    print(f"- users:          {len(users_raw):,} -> {len(users_clean):,} dòng (đã điền {(users_raw['city'].isna()).sum()} city NULL thành 'Unknown')")
    print(f"- orders (all):   {len(orders_raw):,} -> {len(orders_clean):,} dòng (đã loại {len(orders_raw) - len(orders_clean):,} dòng trùng order_id)")
    print(f"- orders (done):  {len(orders_completed):,} đơn 'completed' hợp lệ (đã tách khỏi cancelled/returned)")
    print(f"- ab_test_events: {len(ab_raw):,} -> {len(ab_clean):,} dòng (hợp lệ 100%, chú ý: random theo session)")
    print(f"Đã lưu file CSV sạch tại: {CLEAN_DIR}")


if __name__ == "__main__":
    main()
