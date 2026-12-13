from sqlalchemy import text

from db import get_engine

with get_engine().begin() as conn:
    conn.execute(text("DELETE FROM delivery_records"))
    conn.execute(text("DELETE FROM purchase_orders"))
    conn.execute(text("ALTER TABLE delivery_records AUTO_INCREMENT = 1"))
    conn.execute(text("ALTER TABLE purchase_orders AUTO_INCREMENT = 1"))
print("Orders and delivery records cleared. Vendors kept.")