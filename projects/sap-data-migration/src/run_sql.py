"""Run the SQL files in sql/ with DuckDB and save each result to outputs/sql/.

Run from the project folder after the pipeline:  python src/run_sql.py
"""
from pathlib import Path
import duckdb

ROOT = Path(__file__).resolve().parents[1]
(ROOT / "outputs" / "sql").mkdir(parents=True, exist_ok=True)
con = duckdb.connect()
con.execute(f"SET file_search_path = '{ROOT}'")
for f in sorted((ROOT / "sql").glob("*.sql")):
    sql = f.read_text()
    if f.name.startswith("00_"):
        con.execute(sql)
        continue
    df = con.sql(sql).df()
    df.to_csv(ROOT / "outputs" / "sql" / f"{f.stem}.csv", index=False)
    print(f"\n== {f.stem} ({len(df)} rows)\n{df.head(14).to_string(index=False)}")
