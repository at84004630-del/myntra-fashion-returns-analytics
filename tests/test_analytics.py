"""Unit and integration tests for fashion returns & RTO analytics pipeline."""

from pathlib import Path
import sqlite3
import openpyxl
import pandas as pd

import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from generate_data import generate_fashion_dataset
from run_analysis import load_into_sqlite, execute_sql_suite, export_excel_report


def test_end_to_end_pipeline(tmp_path: Path):
    data_files = generate_fashion_dataset(tmp_path, n_orders=1200, n_customers=300, seed=7)
    orders_df = pd.read_csv(data_files["orders"])
    assert len(orders_df) == 1200
    assert (orders_df["net_revenue"] <= orders_df["selling_price"]).all()

    db_path = tmp_path / "test_retail.db"
    conn = sqlite3.connect(db_path)
    schema_sql = (Path(__file__).resolve().parents[1] / "sql" / "01_schema.sql").read_text(encoding="utf-8")
    conn.executescript(schema_sql)
    for t in ("customers", "products", "orders"):
        pd.read_csv(data_files[t], keep_default_na=False).to_sql(t, conn, if_exists="append", index=False)

    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM orders")
    assert cur.fetchone()[0] == 1200
    conn.close()
