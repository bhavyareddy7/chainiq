import random
import sys
from pathlib import Path

from sqlalchemy import text

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "database"))
from db import get_engine

SEED = 42
N_VENDORS = 20
CATEGORIES = ["Steel", "Electrical", "Fasteners", "Castings", "Packaging", "Machining"]
LOCATIONS = ["Hyderabad", "Pune", "Chennai", "Mumbai", "Ahmedabad", "Bengaluru", "Kolkata", "Jamshedpur"]

rng = random.Random(SEED)
engine = get_engine()

with engine.begin() as conn:
    existing = conn.execute(text("SELECT COUNT(*) FROM vendors")).scalar()
    if existing > 0:
        print("vendors table already has", existing, "rows. Nothing inserted.")
    else:
        for i in range(1, N_VENDORS + 1):
            conn.execute(
                text(
                    "INSERT INTO vendors (vendor_name, location, category, active_status, is_synthetic) "
                    "VALUES (:name, :loc, :cat, :active, 1)"
                ),
                {
                    "name": f"Demo Vendor {i:02d}",
                    "loc": rng.choice(LOCATIONS),
                    "cat": rng.choice(CATEGORIES),
                    "active": 1 if rng.random() < 0.9 else 0,
                },
            )
        print("Inserted", N_VENDORS, "synthetic vendors.")

with engine.connect() as conn:
    rows = conn.execute(text("SELECT vendor_id, vendor_name, location, category FROM vendors LIMIT 5")).fetchall()
    for r in rows:
        print(r)