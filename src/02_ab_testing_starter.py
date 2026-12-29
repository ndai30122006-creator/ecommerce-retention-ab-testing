"""Bước 2 & 3 (Khung thực hành): EDA & A/B Testing với Python.

Hãy hoàn thành các phần TODO bên dưới khi bạn chuyển sang Bước 2 & 3.
"""

import sqlite3
from pathlib import Path
import pandas as pd
from scipy import stats

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "ecommerce.db"


def load_ab_data() -> pd.DataFrame:
    with sqlite3.connect(DB_PATH) as conn:
        return pd.read_sql_query("SELECT * FROM ab_test_events", conn)


def main() -> None:
    df = load_ab_data()
    print("Kích thước bảng A/B:", df.shape)
    print(df.head())

    # TODO 1: Kiểm tra Sample Ratio Mismatch (SRM)
    # Gợi ý: Đếm số session ở nhóm 'control' và 'treatment', dùng stats.chisquare() với tỷ lệ kỳ vọng 50/50.

    # TODO 2: So sánh Conversion Rate giữa 'control' và 'treatment'
    # Gợi ý: Tính tỷ lệ chuyển đổi mỗi nhóm và kiểm định ý nghĩa thống kê (Chi-square hoặc Z-test 2 tỷ lệ).

    # TODO 3: So sánh Order Value (AOV) của những đơn đã chuyển đổi (converted == 1)
    # Gợi ý: Kiểm tra phân phối (histogram/skewness), chọn t-test (Welch) hoặc Mann-Whitney U test.


if __name__ == "__main__":
    main()
