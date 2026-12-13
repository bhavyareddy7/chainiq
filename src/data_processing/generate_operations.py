import random
import sys
from datetime import date, datetime, time, timedelta
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "database"))
from db import get_engine

SEED = 44
AS_OF = date(2026, 12, 13)
REASONS = ["Raw-material shortage", "Machine breakdown", "Labour shortage", "Quality rework", "Power outage"]

rng = random.Random(SEED)
engine = get_engine()


def add_update(conn, order_id, d, qty_done, status, reason):
    conn.execute(
        text(
            "INSERT INTO production_updates "
            "(order_id, update_date, quantity_completed, reported_status, delay_reason, source, is_synthetic) "
            "VALUES (:o, :d, :q, :s, :r, :src, 1)"
        ),
        {"o": order_id, "d": d, "q": qty_done, "s": status, "r": reason,
         "src": "supplier" if rng.random() < 0.85 else "manual entry"},
    )


def add_event(conn, shipment_id, name, ts, source):
    conn.execute(
        text(
            "INSERT INTO tracking_events "
            "(shipment_id, event_name, event_timestamp, event_source, is_synthetic) "
            "VALUES (:s, :n, :t, :src, 1)"
        ),
        {"s": shipment_id, "n": name, "t": ts, "src": source},
    )


with engine.begin() as conn:
    if conn.execute(text("SELECT COUNT(*) FROM shipments")).scalar() > 0:
        print("shipments already has rows. Nothing inserted.")
        sys.exit()

    orders = conn.execute(text(
        "SELECT p.order_id, p.order_date, p.quantity, p.original_promised_date, d.actual_delivery_date "
        "FROM purchase_orders p LEFT JOIN delivery_records d ON d.order_id = p.order_id "
        "ORDER BY p.order_id"
    )).fetchall()

    for order_id, order_date, qty, promised, actual in orders:
        if actual is not None:
            # Delivered order: full history
            dispatch = actual - timedelta(days=rng.randint(1, 4))
            late = actual > promised
            delay_k = rng.randint(2, 3) if late else None
            for k in range(1, 5):
                d = max(order_date + timedelta(days=1),
                        order_date + timedelta(days=int((dispatch - order_date).days * k / 4)))
                done = qty if k == 4 else int(qty * k / 4)
                reason = rng.choice(REASONS) if k == delay_k else None
                add_update(conn, order_id, d, done, "Completed" if k == 4 else "In production", reason)

            ship = conn.execute(
                text("INSERT INTO shipments (order_id, dispatch_date, current_status, latest_eta, is_synthetic) "
                     "VALUES (:o, :d, 'Delivered', :eta, 1)"),
                {"o": order_id, "d": dispatch, "eta": actual},
            )
            sid = ship.lastrowid
            add_event(conn, sid, "Processing", datetime.combine(order_date + timedelta(days=1), time(9, 0)), "supplier")
            add_event(conn, sid, "Ready for dispatch", datetime.combine(dispatch, time(9, 0)), "supplier")
            add_event(conn, sid, "Dispatched", datetime.combine(dispatch, time(14, 0)), "supplier")
            add_event(conn, sid, "In transit", datetime.combine(dispatch, time(20, 0)), "carrier")
            add_event(conn, sid, "Delivered", datetime.combine(actual, time(11, 0)), "carrier")
        else:
            # Open order: partial progress
            elapsed = max(1, (AS_OF - order_date).days)
            planned = max(1, (promised - order_date).days)
            frac = min(0.95, (elapsed / planned) * rng.uniform(0.5, 1.0))
            total_done = int(qty * frac)
            n = min(4, max(1, elapsed // 7))
            last_date = max(order_date + timedelta(days=1), AS_OF - timedelta(days=rng.randint(0, 6)))
            overdue = promised < AS_OF
            for k in range(1, n + 1):
                d = max(order_date + timedelta(days=1),
                        order_date + timedelta(days=int((last_date - order_date).days * k / n)))
                is_last = k == n
                delayed = is_last and (overdue or rng.random() < 0.25)
                add_update(conn, order_id, d, int(total_done * k / n),
                           "Delayed" if delayed else "In production",
                           rng.choice(REASONS) if delayed else None)

            dispatched = frac >= 0.85 and rng.random() < 0.5
            revised_eta = promised + timedelta(days=rng.randint(0, 12))
            ship = conn.execute(
                text("INSERT INTO shipments (order_id, dispatch_date, current_status, latest_eta, is_synthetic) "
                     "VALUES (:o, :d, :s, :eta, 1)"),
                {"o": order_id, "d": AS_OF - timedelta(days=1) if dispatched else None,
                 "s": "In transit" if dispatched else "Not dispatched", "eta": revised_eta},
            )
            sid = ship.lastrowid
            add_event(conn, sid, "Processing", datetime.combine(order_date + timedelta(days=1), time(9, 0)), "supplier")
            if dispatched:
                add_event(conn, sid, "Ready for dispatch", datetime.combine(AS_OF - timedelta(days=1), time(9, 0)), "supplier")
                add_event(conn, sid, "Dispatched", datetime.combine(AS_OF - timedelta(days=1), time(14, 0)), "supplier")
                add_event(conn, sid, "In transit", datetime.combine(AS_OF - timedelta(days=1), time(20, 0)), "carrier")

with engine.connect() as conn:
    for table in ["production_updates", "shipments", "tracking_events"]:
        print(table, conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar())
    print(conn.execute(text("SELECT current_status, COUNT(*) FROM shipments GROUP BY current_status")).fetchall())