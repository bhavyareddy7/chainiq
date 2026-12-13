import random
import sys
from datetime import date, timedelta
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "database"))
from db import get_engine

SEED = 43
N_ORDERS = 300
AS_OF = date(2026, 12, 13)
START = date(2025, 1, 1)
END = date(2026, 10, 31)

rng = random.Random(SEED)
engine = get_engine()

with engine.begin() as conn:
    if conn.execute(text("SELECT COUNT(*) FROM purchase_orders")).scalar() > 0:
        print("purchase_orders already has rows. Nothing inserted.")
        sys.exit()

    vendor_ids = [r[0] for r in conn.execute(text("SELECT vendor_id FROM vendors ORDER BY vendor_id"))]
    late_prob = {v: rng.uniform(0.10, 0.60) for v in vendor_ids}
    span_days = (END - START).days
    delivered = 0

    for _ in range(N_ORDERS):
        vendor = rng.choice(vendor_ids)
        order_date = START + timedelta(days=rng.randint(0, span_days))
        quantity = rng.randint(10, 500) * 10
        unit_cost = round(rng.uniform(5, 500), 2)
        promised = order_date + timedelta(days=rng.randint(7, 45))

        result = conn.execute(
            text(
                "INSERT INTO purchase_orders "
                "(vendor_id, order_date, quantity, unit_cost, original_promised_date, is_synthetic) "
                "VALUES (:v, :od, :q, :c, :pd, 1)"
            ),
            {"v": vendor, "od": order_date, "q": quantity, "c": unit_cost, "pd": promised},
        )
        order_id = result.lastrowid

        if rng.random() < late_prob[vendor]:
            delay, outcome = rng.randint(1, 15), "late"
        else:
            delay, outcome = rng.randint(-2, 0), "on_time"
        actual = promised + timedelta(days=delay)

        if actual <= AS_OF:
            qty_delivered = quantity if rng.random() < 0.9 else int(quantity * rng.uniform(0.8, 0.99))
            conn.execute(
                text(
                    "INSERT INTO delivery_records "
                    "(order_id, actual_delivery_date, delivered_quantity, outcome, is_synthetic) "
                    "VALUES (:o, :a, :dq, :out, 1)"
                ),
                {"o": order_id, "a": actual, "dq": qty_delivered, "out": outcome},
            )
            delivered += 1

print("Inserted", N_ORDERS, "synthetic orders;", delivered, "delivered,", N_ORDERS - delivered, "still open.")

with engine.connect() as conn:
    row = conn.execute(
        text("SELECT COUNT(*), SUM(outcome = 'late') FROM delivery_records")
    ).fetchone()
    print("Delivered orders:", row[0], "| late:", row[1])