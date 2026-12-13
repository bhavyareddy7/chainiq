from sqlalchemy import text

from db import get_engine

checks = {
    "Orders without a shipment": "SELECT COUNT(*) FROM purchase_orders p LEFT JOIN shipments s ON s.order_id = p.order_id WHERE s.shipment_id IS NULL",
    "Delivered before ordered": "SELECT COUNT(*) FROM purchase_orders p JOIN delivery_records d ON d.order_id = p.order_id WHERE d.actual_delivery_date < p.order_date",
    "Updates dated before order": "SELECT COUNT(*) FROM production_updates u JOIN purchase_orders p ON p.order_id = u.order_id WHERE u.update_date < p.order_date",
    "Updates dated after today (13 Dec 2026)": "SELECT COUNT(*) FROM production_updates WHERE update_date > '2026-12-13'",
    "Open orders with revised ETA later than promised": "SELECT COUNT(*) FROM purchase_orders p JOIN shipments s ON s.order_id = p.order_id LEFT JOIN delivery_records d ON d.order_id = p.order_id WHERE d.delivery_id IS NULL AND s.latest_eta > p.original_promised_date",
    "Overdue open orders": "SELECT COUNT(*) FROM purchase_orders p LEFT JOIN delivery_records d ON d.order_id = p.order_id WHERE d.delivery_id IS NULL AND p.original_promised_date < '2026-12-13'",
    "Rows not marked synthetic": "SELECT (SELECT COUNT(*) FROM vendors WHERE is_synthetic = 0) + (SELECT COUNT(*) FROM purchase_orders WHERE is_synthetic = 0)",
}

with get_engine().connect() as conn:
    for name, sql in checks.items():
        print(f"{name}: {conn.execute(text(sql)).scalar()}")