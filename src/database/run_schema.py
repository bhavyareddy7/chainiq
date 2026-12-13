from pathlib import Path

from sqlalchemy import text

from db import get_engine

db_folder = Path(__file__).resolve().parents[2] / "database"
engine = get_engine()

# Runs schema.sql first, then schema_part2.sql
for sql_file in sorted(db_folder.glob("schema*.sql")):
    sql = sql_file.read_text(encoding="utf-8")
    statements = [s.strip() for s in sql.split(";") if s.strip()]
    with engine.begin() as conn:
        for stmt in statements:
            conn.execute(text(stmt))
    print("Ran:", sql_file.name)

with engine.connect() as conn:
    tables = [row[0] for row in conn.execute(text("SHOW TABLES"))]
print("Tables:", tables)