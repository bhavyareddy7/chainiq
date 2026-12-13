import random
import sys
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "database"))
from db import get_engine

SEED = 45
rng = random.Random(SEED)
engine = get_engine()

with engine.begin() as conn:
    if conn.execute(text("SELECT COUNT(*) FROM alternative_quotes")).scalar() > 0:
        print("alternative_quotes already has rows. Nothing inserted.")
        sys.exit()

    vendors = conn.execute(text(
        "SELECT vendor_id, category FROM vendors WHERE active_status = 1"
    )).fetchall()

    open_orders = conn.execute(text(
        "SELECT p.order_id, p.vendor_id, p.quantity, p.unit_cost, v.category "
        "FROM purchase_orders p "
        "JOIN vendors v ON v.vendor_id = p.vendor_id "
        "LEFT JOIN delivery_records d ON d.order_id = p.order_id "
        "WHERE d.delivery_id IS NULL ORDER BY p.order_id"
    )).fetchall()

    total = 0
    for order_id, vendor_id, qty, unit_cost, category in open_orders:
        same_cat = [v for v, c in vendors if c == category and v != vendor_id]
        others = [v for v, c in vendors if v != vendor_id]
        pool = same_cat if len(same_cat) >= 2 else others
        for alt in rng.sample(pool, min(rng.randint(2, 3), len(pool))):
            avail = int(qty * rng.uniform(0.4, 1.0))
            cost = round(avail * float(unit_cost) * rng.uniform(0.95, 1.25), 2)
            conn.execute(
                text(
                    "INSERT INTO alternative_quotes "
                    "(order_id, alternative_vendor_id, available_quantity, quoted_cost, "
                    "estimated_lead_time, is_synthetic) VALUES (:o, :v, :a, :c, :l, 1)"
                ),
                {"o": order_id, "v": alt, "a": avail, "c": cost, "l": rng.randint(5, 30)},
            )
            total += 1

print("Open orders:", len(open_orders), "| quotes inserted:", total)

with engine.connect() as conn:
    for r in conn.execute(text(
        "SELECT order_id, alternative_vendor_id, available_quantity, quoted_cost, estimated_lead_time "
        "FROM alternative_quotes ORDER BY order_id LIMIT 5"
    )).fetchall():
        print(r)