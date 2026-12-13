import sys
from datetime import date
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "database"))
from db import get_engine

AS_OF = date(2026, 12, 13)
PERIOD = "2025-2026"


def _rows(sql, params=None):
    with get_engine().connect() as conn:
        result = conn.execute(text(sql), params or {})
        return [dict(r._mapping) for r in result]


def overdue_orders(as_of=AS_OF):
    """Open orders whose original promised date has passed."""
    return _rows(
        "SELECT p.order_id, v.vendor_name, p.quantity, p.original_promised_date, "
        "s.latest_eta, DATEDIFF(:d, p.original_promised_date) AS days_overdue "
        "FROM purchase_orders p JOIN vendors v ON v.vendor_id = p.vendor_id "
        "JOIN shipments s ON s.order_id = p.order_id "
        "LEFT JOIN delivery_records d ON d.order_id = p.order_id "
        "WHERE d.delivery_id IS NULL AND p.original_promised_date < :d "
        "ORDER BY days_overdue DESC",
        {"d": as_of},
    )


def latest_production_update(order_id):
    rows = _rows(
        "SELECT order_id, update_date, quantity_completed, reported_status, delay_reason, source "
        "FROM production_updates WHERE order_id = :o "
        "ORDER BY update_date DESC, update_id DESC LIMIT 1",
        {"o": order_id},
    )
    return rows[0] if rows else None


def vendor_on_time_rate(vendor_name, period=PERIOD):
    rows = _rows(
        "SELECT v.vendor_name, vp.period, vp.order_count, vp.on_time_rate, vp.average_delay "
        "FROM vendor_performance vp JOIN vendors v ON v.vendor_id = vp.vendor_id "
        "WHERE v.vendor_name = :n AND vp.period = :p",
        {"n": vendor_name, "p": period},
    )
    return rows[0] if rows else None


def latest_shipment_event(order_id):
    rows = _rows(
        "SELECT s.order_id, t.event_name, t.event_timestamp, t.event_source "
        "FROM tracking_events t JOIN shipments s ON s.shipment_id = t.shipment_id "
        "WHERE s.order_id = :o ORDER BY t.event_timestamp DESC, t.event_id DESC LIMIT 1",
        {"o": order_id},
    )
    return rows[0] if rows else None


if __name__ == "__main__":
    print("Overdue orders:")
    for r in overdue_orders():
        print("  ", r)
    print("\nLatest production update, order 14:", latest_production_update(14))
    print("Vendor on-time rate, Demo Vendor 02:", vendor_on_time_rate("Demo Vendor 02"))
    print("Latest shipment event, order 14:", latest_shipment_event(14))
    print("Order 999999 (does not exist):", latest_production_update(999999))