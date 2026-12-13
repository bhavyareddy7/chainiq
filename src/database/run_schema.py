from pathlib import Path

from sqlalchemy import text

from db import get_engine

sql_file = Path(__file__).resolve().parents[2] / "database" / "schema.sql"
sql = sql_file.read_text(encoding="utf-8")
statements = [s.strip() for s in sql.split(";") if s.strip()]

engine = get_engine()
with engine.begin() as conn:
    for stmt in statements:
        conn.execute(text(stmt))

with engine.connect() as conn:
    tables = [row[0] for row in conn.execute(text("SHOW TABLES"))]
print("Tables:", tables)