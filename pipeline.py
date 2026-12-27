"""Data pipeline: raw CSV files -> cleaning and margin (queries.sql) -> one clean file for the dashboard.
Run: python pipeline.py"""
import os
from pathlib import Path
import duckdb

os.chdir(Path(__file__).parent)
sql = Path("queries.sql").read_text(encoding="utf-8")
sql = sql.replace("data/orders.csv", "data/orders.csv.gz")                    # raw file is zipped
sql = sql.replace("'orders_clean.csv'", "'data/orders_clean.csv.gz'")         # pipeline output

con = duckdb.connect()
for statement in duckdb.extract_statements(sql):
    con.execute(statement)

rows = con.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
print(f"Pipeline finished: {rows:,} clean delivered orders saved to data/orders_clean.csv.gz")
