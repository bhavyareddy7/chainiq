import sys
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "database"))
from db import get_engine

PERIOD = "2025-2026"

SQL = """
SELECT p.vendor_id,
       COUNT(*) AS order_count,
       ROUND(100 * AVG(d.actual_delivery_date <= p.original_promised_date), 2) AS on_time_rate,
       ROUND(AVG(GREATEST(DATEDIFF(d.actual_delivery_date, p.original_promised_date), 0)), 2) AS average_delay
FROM purchase_orders p
JOIN delivery_records d ON d.order_id = p.order_id
GROUP BY p.vendor_id
"""

engine = get_engine()
with engine.begin() as conn:
    rows = conn.execute(text(SQL)).fetchall()
    conn.execute(text("DELETE FROM vendor_performance WHERE period = :p"), {"p": PERIOD})
    for vendor_id, order_count, on_time_rate, average_delay in rows:
        conn.execute(
            text(
                "INSERT INTO vendor_performance "
                "(vendor_id, period, order_count, on_time_rate, average_delay, quality_metric, is_synthetic) "
                "VALUES (:v, :p, :n, :r, :a, NULL, 1)"
            ),
            {"v": vendor_id, "p": PERIOD, "n": order_count, "r": on_time_rate, "a": average_delay},
        )
print("Saved performance for", len(rows), "vendors.")

with engine.connect() as conn:
    worst = conn.execute(text(
        "SELECT v.vendor_name, vp.order_count, vp.on_time_rate, vp.average_delay "
        "FROM vendor_performance vp JOIN vendors v ON v.vendor_id = vp.vendor_id "
        "ORDER BY vp.on_time_rate ASC LIMIT 5"
    )).fetchall()
    print("Lowest on-time rates:")
    for r in worst:
        print(r)