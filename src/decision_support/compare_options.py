import argparse
import sys
from datetime import date
from pathlib import Path

from sqlalchemy import text

SRC = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(SRC / "database"))
sys.path.insert(0, str(SRC / "analytics"))
from db import get_engine
from vendor_risk import risk_band, confidence

AS_OF = date(2026, 12, 13)
PERIOD = "2025-2026"
STALE_UPDATE_DAYS = 7  # configurable alert threshold


def reliability(n, rate, delay):
    if n is None:
        return "no delivery history"
    return (f"{risk_band(float(rate), float(delay))} risk, on-time {float(rate):.0f}%, "
            f"avg delay {float(delay):.1f} days, {n} orders (confidence {confidence(n)})")


def list_open_orders(conn):
    rows = conn.execute(text(
        "SELECT p.order_id, v.vendor_name, p.quantity, p.original_promised_date, s.latest_eta "
        "FROM purchase_orders p JOIN vendors v ON v.vendor_id = p.vendor_id "
        "JOIN shipments s ON s.order_id = p.order_id "
        "LEFT JOIN delivery_records d ON d.order_id = p.order_id "
        "WHERE d.delivery_id IS NULL ORDER BY p.order_id"
    )).fetchall()
    print(f"{'Order':>6}  {'Vendor':<16}{'Qty':>6}  {'Promised':<11}{'Revised ETA':<12}Flag")
    for oid, vendor, qty, promised, eta in rows:
        flag = "OVERDUE" if promised < AS_OF else ("ETA later than promised" if eta > promised else "")
        print(f"{oid:>6}  {vendor:<16}{qty:>6}  {promised!s:<11}{eta!s:<12}{flag}")


def compare(conn, order_id):
    order = conn.execute(text(
        "SELECT p.vendor_id, v.vendor_name, p.quantity, p.unit_cost, p.original_promised_date, "
        "s.latest_eta, s.current_status "
        "FROM purchase_orders p JOIN vendors v ON v.vendor_id = p.vendor_id "
        "JOIN shipments s ON s.order_id = p.order_id "
        "LEFT JOIN delivery_records d ON d.order_id = p.order_id "
        "WHERE p.order_id = :o AND d.delivery_id IS NULL"), {"o": order_id}).fetchone()
    if order is None:
        print("Order", order_id, "is not an open order. Run without a number to list open orders.")
        return None
    vendor_id, vendor, qty, unit_cost, promised, eta, ship_status = order

    upd = conn.execute(text(
        "SELECT update_date, quantity_completed, reported_status, delay_reason, source "
        "FROM production_updates WHERE order_id = :o ORDER BY update_date DESC, update_id DESC LIMIT 1"),
        {"o": order_id}).fetchone()
    perf = conn.execute(text(
        "SELECT order_count, on_time_rate, average_delay FROM vendor_performance "
        "WHERE vendor_id = :v AND period = :p"), {"v": vendor_id, "p": PERIOD}).fetchone()
    quotes = conn.execute(text(
        "SELECT v.vendor_name, q.available_quantity, q.quoted_cost, q.estimated_lead_time, "
        "vp.order_count, vp.on_time_rate, vp.average_delay "
        "FROM alternative_quotes q JOIN vendors v ON v.vendor_id = q.alternative_vendor_id "
        "LEFT JOIN vendor_performance vp ON vp.vendor_id = q.alternative_vendor_id AND vp.period = :p "
        "WHERE q.order_id = :o ORDER BY q.estimated_lead_time"), {"o": order_id, "p": PERIOD}).fetchall()

    print(f"=== Order {order_id} | {vendor} | qty {qty} | unit cost {float(unit_cost):.2f} (SYNTHETIC DATA) ===")
    print(f"Original promised date : {promised}")
    print(f"Revised ETA            : {eta}  ({(eta - promised).days:+d} days vs promised)")
    print(f"Actual delivery date   : not delivered yet")
    print(f"Shipment status        : {ship_status}")

    print("\nAlerts:")
    alerts = []
    if promised < AS_OF:
        alerts.append(f"Overdue by {(AS_OF - promised).days} days")
    if eta > promised:
        alerts.append("Revised ETA is later than the original promised date")
    if upd is None:
        alerts.append("No production update recorded")
    elif (AS_OF - upd[0]).days > STALE_UPDATE_DAYS:
        alerts.append(f"No production update for {(AS_OF - upd[0]).days} days (limit {STALE_UPDATE_DAYS})")
    for a in alerts or ["none"]:
        print(" -", a)

    print("\nOption 1: Continue with", vendor)
    print(f"  Latest ETA {eta}; expected delay exposure {max((eta - promised).days, 0)} days past promise")
    print("  Vendor evidence:", reliability(*perf) if perf else "no delivery history")
    print("  Extra cost: not recorded")

    print("\nOption 2: Request revised commitment")
    print(f"  Current revised ETA on file: {eta}")
    print("  Supplier confirmation status: not recorded")

    print("\nOption 3: Request partial delivery")
    if upd:
        done = upd[1]
        print(f"  Last update {upd[0]} ({upd[4]}): {done} of {qty} completed, status '{upd[2]}'"
              + (f", reason: {upd[3]}" if upd[3] else ""))
        print(f"  Remaining quantity: {qty - done}")
    else:
        print("  No production update, available quantity unknown")
    print("  Split-shipment cost: not recorded")

    print("\nOption 4: Evaluate alternative vendors")
    if not quotes:
        print("  No quotes on file")
    for name, avail, cost, lead, n, rate, delay in quotes:
        unit = float(cost) / avail
        print(f"  {name}: can supply {avail} of {qty} ({100 * avail / qty:.0f}%), "
              f"quoted {float(cost):,.2f} ({unit:.2f}/unit vs {float(unit_cost):.2f} current), "
              f"lead time {lead} days")
        print(f"      reliability: {reliability(n, rate, delay)}")

    print("\nThis comparison is advisory. A human buyer records the final decision.")
    return len(quotes)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("order_id", nargs="?", type=int)
    parser.add_argument("--decide", help="Record the buyer's decision text for this order")
    args = parser.parse_args()

    engine = get_engine()
    if args.order_id is None:
        with engine.connect() as conn:
            list_open_orders(conn)
    else:
        with engine.connect() as conn:
            n_quotes = compare(conn, args.order_id)
        if args.decide and n_quotes is not None:
            with engine.begin() as conn:
                conn.execute(text(
                    "INSERT INTO decision_records (order_id, options_compared, recommendation, "
                    "employee_decision, is_synthetic) VALUES (:o, :opts, NULL, :d, 1)"),
                    {"o": args.order_id,
                     "opts": f"Continue; revised commitment; partial delivery; {n_quotes} alternative quotes",
                     "d": args.decide})
            print("Decision recorded:", args.decide)