import sys
from datetime import date, datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text

SRC = Path(__file__).resolve().parents[1]
for sub in ["database", "analytics"]:
    sys.path.insert(0, str(SRC / sub))

from db import get_engine
from vendor_risk import confidence, risk_band

AS_OF = date(2026, 12, 13)
PERIOD = "2025-2026"

app = FastAPI(title="Supply Chain and Vendor Risk API (portfolio prototype, SYNTHETIC data)")


def rows(sql, params=None):
    with get_engine().connect() as conn:
        return [dict(r._mapping) for r in conn.execute(text(sql), params or {})]


def with_risk(v):
    if v.get("on_time_rate") is None:
        v["risk_band"], v["history_confidence"] = None, None
    else:
        v["risk_band"] = risk_band(float(v["on_time_rate"]), float(v["average_delay"]))
        v["history_confidence"] = confidence(v["order_count"])
    return v


VENDOR_SQL = (
    "SELECT v.vendor_id, v.vendor_name, v.location, v.category, v.active_status, v.is_synthetic, "
    "vp.order_count, vp.on_time_rate, vp.average_delay "
    "FROM vendors v LEFT JOIN vendor_performance vp ON vp.vendor_id = v.vendor_id AND vp.period = :p "
)


@app.get("/health")
def health():
    return {"status": "ok", "data": "synthetic demo data", "as_of": str(AS_OF)}


@app.get("/vendors")
def list_vendors():
    return [with_risk(v) for v in rows(VENDOR_SQL + "ORDER BY v.vendor_id", {"p": PERIOD})]


@app.get("/vendors/{vendor_id}")
def get_vendor(vendor_id: int):
    found = rows(VENDOR_SQL + "WHERE v.vendor_id = :v", {"p": PERIOD, "v": vendor_id})
    if not found:
        raise HTTPException(status_code=404, detail=f"Vendor {vendor_id} not found")
    return with_risk(found[0])


@app.get("/orders")
def list_orders(status: Optional[str] = Query(None, pattern="^(open|delivered)$"),
                vendor_id: Optional[int] = None, limit: int = Query(50, ge=1, le=500)):
    sql = (
        "SELECT p.order_id, p.vendor_id, v.vendor_name, p.order_date, p.quantity, "
        "p.original_promised_date, s.latest_eta, d.actual_delivery_date, "
        "CASE WHEN d.delivery_id IS NULL THEN 'open' ELSE 'delivered' END AS status, p.is_synthetic "
        "FROM purchase_orders p JOIN vendors v ON v.vendor_id = p.vendor_id "
        "LEFT JOIN shipments s ON s.order_id = p.order_id "
        "LEFT JOIN delivery_records d ON d.order_id = p.order_id WHERE 1=1 "
    )
    params = {"limit": limit}
    if status == "open":
        sql += "AND d.delivery_id IS NULL "
    elif status == "delivered":
        sql += "AND d.delivery_id IS NOT NULL "
    if vendor_id is not None:
        sql += "AND p.vendor_id = :v "
        params["v"] = vendor_id
    return rows(sql + "ORDER BY p.order_id LIMIT :limit", params)


@app.get("/analytics/delivery")
def delivery_kpis():
    k = rows(
        "SELECT COUNT(*) AS delivered_orders, "
        "SUM(d.actual_delivery_date > p.original_promised_date) AS late_orders, "
        "ROUND(100 * AVG(d.actual_delivery_date <= p.original_promised_date), 2) AS on_time_rate, "
        "ROUND(AVG(GREATEST(DATEDIFF(d.actual_delivery_date, p.original_promised_date), 0)), 2) AS average_delay_days "
        "FROM purchase_orders p JOIN delivery_records d ON d.order_id = p.order_id"
    )[0]
    o = rows(
        "SELECT COUNT(*) AS open_orders, COALESCE(SUM(p.original_promised_date < :d), 0) AS overdue_orders "
        "FROM purchase_orders p LEFT JOIN delivery_records d ON d.order_id = p.order_id "
        "WHERE d.delivery_id IS NULL", {"d": AS_OF})[0]
    return {**k, **o, "as_of": str(AS_OF), "data": "synthetic demo data"}


@app.get("/orders/{order_id}/production-updates")
def production_updates(order_id: int):
    order = rows("SELECT order_id, quantity, original_promised_date FROM purchase_orders WHERE order_id = :o",
                 {"o": order_id})
    if not order:
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found")
    updates = rows(
        "SELECT update_id, update_date, quantity_completed, reported_status, delay_reason, source "
        "FROM production_updates WHERE order_id = :o ORDER BY update_date, update_id",
        {"o": order_id},
    )
    return {"order": order[0], "updates": updates, "data": "synthetic demo data"}


@app.get("/orders/{order_id}/shipment")
def shipment_events(order_id: int):
    if not rows("SELECT order_id FROM purchase_orders WHERE order_id = :o", {"o": order_id}):
        raise HTTPException(status_code=404, detail=f"Order {order_id} not found")
    shipment = rows("SELECT * FROM shipments WHERE order_id = :o", {"o": order_id})
    if not shipment:
        return {"shipment": None, "events": [], "data": "synthetic demo data"}
    events = rows(
        "SELECT event_name, event_timestamp, event_source FROM tracking_events "
        "WHERE shipment_id = :s ORDER BY event_timestamp, event_id",
        {"s": shipment[0]["shipment_id"]},
    )
    return {"shipment": shipment[0], "events": events, "data": "synthetic demo data"}


ALLOWED_EVENTS = ["Processing", "Ready for dispatch", "Dispatched", "In transit", "Delivered"]
ALLOWED_SOURCES = ["supplier", "carrier", "manual entry"]

STATUS_FOR_EVENT = {
    "Processing": "Not dispatched",
    "Ready for dispatch": "Ready for dispatch",
    "Dispatched": "Dispatched",
    "In transit": "In transit",
    "Delivered": "Delivered",
}
STATUS_ORDER = ["Not dispatched", "Ready for dispatch", "Dispatched", "In transit", "Delivered"]


class TrackingEventIn(BaseModel):
    event_name: str
    event_timestamp: datetime
    event_source: str = "manual entry"
    notes: Optional[str] = Field(None, max_length=200)


@app.post("/shipments/{shipment_id}/events", status_code=201)
def add_tracking_event(shipment_id: int, body: TrackingEventIn):
    if body.event_name not in ALLOWED_EVENTS:
        raise HTTPException(status_code=422, detail=f"event_name must be one of {ALLOWED_EVENTS}")
    if body.event_source not in ALLOWED_SOURCES:
        raise HTTPException(status_code=422, detail=f"event_source must be one of {ALLOWED_SOURCES}")
    if body.event_timestamp > datetime.now():
        raise HTTPException(status_code=422, detail="event_timestamp cannot be in the future")
    current = rows("SELECT current_status, dispatch_date FROM shipments WHERE shipment_id = :s",
                   {"s": shipment_id})
    if not current:
        raise HTTPException(status_code=404, detail=f"Shipment {shipment_id} not found")

    old_status = current[0]["current_status"]
    new_status = STATUS_FOR_EVENT[body.event_name]
    if old_status in STATUS_ORDER and STATUS_ORDER.index(new_status) < STATUS_ORDER.index(old_status):
        raise HTTPException(
            status_code=422,
            detail=f"Shipment is already '{old_status}'. Cannot record '{body.event_name}' after it.",
        )

    with get_engine().begin() as conn:
        result = conn.execute(
            text("INSERT INTO tracking_events (shipment_id, event_name, event_timestamp, event_source, notes) "
                 "VALUES (:s, :n, :t, :src, :notes)"),
            {"s": shipment_id, "n": body.event_name, "t": body.event_timestamp,
             "src": body.event_source, "notes": body.notes},
        )
        conn.execute(
            text("UPDATE shipments SET current_status = :st WHERE shipment_id = :s"),
            {"st": new_status, "s": shipment_id},
        )
        if body.event_name == "Dispatched" and current[0]["dispatch_date"] is None:
            conn.execute(
                text("UPDATE shipments SET dispatch_date = :d WHERE shipment_id = :s"),
                {"d": body.event_timestamp.date(), "s": shipment_id},
            )
    return {"event_id": result.lastrowid, "saved": True, "new_status": new_status}

STALE_UPDATE_DAYS = 7  # configurable alert threshold


def reliability_text(n, rate, delay):
    if n is None or rate is None:
        return "no delivery history"
    return (f"{risk_band(float(rate), float(delay))} risk, on-time {float(rate):.0f}%, "
            f"avg delay {float(delay):.1f} days, {n} orders (confidence {confidence(n)})")


@app.get("/orders/{order_id}/decision-support")
def decision_support(order_id: int):
    found = rows(
        "SELECT p.vendor_id, v.vendor_name, p.quantity, p.unit_cost, p.original_promised_date, "
        "s.latest_eta, s.current_status "
        "FROM purchase_orders p JOIN vendors v ON v.vendor_id = p.vendor_id "
        "JOIN shipments s ON s.order_id = p.order_id "
        "LEFT JOIN delivery_records d ON d.order_id = p.order_id "
        "WHERE p.order_id = :o AND d.delivery_id IS NULL", {"o": order_id})
    if not found:
        raise HTTPException(status_code=404, detail=f"Order {order_id} is not an open order")
    o = found[0]
    qty, promised, eta = o["quantity"], o["original_promised_date"], o["latest_eta"]

    upd = rows(
        "SELECT update_date, quantity_completed, reported_status, delay_reason, source "
        "FROM production_updates WHERE order_id = :o ORDER BY update_date DESC, update_id DESC LIMIT 1",
        {"o": order_id})
    upd = upd[0] if upd else None
    perf = rows("SELECT order_count, on_time_rate, average_delay FROM vendor_performance "
                "WHERE vendor_id = :v AND period = :p", {"v": o["vendor_id"], "p": PERIOD})
    perf = perf[0] if perf else None
    quotes = rows(
        "SELECT v.vendor_name, q.available_quantity, q.quoted_cost, q.estimated_lead_time, "
        "vp.order_count, vp.on_time_rate, vp.average_delay "
        "FROM alternative_quotes q JOIN vendors v ON v.vendor_id = q.alternative_vendor_id "
        "LEFT JOIN vendor_performance vp ON vp.vendor_id = q.alternative_vendor_id AND vp.period = :p "
        "WHERE q.order_id = :o ORDER BY q.estimated_lead_time", {"o": order_id, "p": PERIOD})

    days_vs_promised = (eta - promised).days if eta else None
    alerts = []
    if promised < AS_OF:
        alerts.append(f"Overdue by {(AS_OF - promised).days} days")
    if eta and eta > promised:
        alerts.append("Revised ETA is later than the original promised date")
    if upd is None:
        alerts.append("No production update recorded")
    elif (AS_OF - upd["update_date"]).days > STALE_UPDATE_DAYS:
        alerts.append(f"No production update for {(AS_OF - upd['update_date']).days} days "
                      f"(limit {STALE_UPDATE_DAYS})")

    alternatives = []
    for q in quotes:
        avail = q["available_quantity"]
        alternatives.append({
            "vendor_name": q["vendor_name"],
            "available_quantity": avail,
            "share_of_order_pct": round(100 * avail / qty) if avail else 0,
            "quoted_cost": float(q["quoted_cost"]),
            "quoted_unit_cost": round(float(q["quoted_cost"]) / avail, 2) if avail else None,
            "estimated_lead_time_days": q["estimated_lead_time"],
            "reliability": reliability_text(q["order_count"], q["on_time_rate"], q["average_delay"]),
        })

    if upd:
        partial = {
            "last_update_date": upd["update_date"], "source": upd["source"],
            "quantity_completed": upd["quantity_completed"],
            "remaining_quantity": qty - upd["quantity_completed"],
            "reported_status": upd["reported_status"], "delay_reason": upd["delay_reason"],
            "split_shipment_cost": "not recorded",
        }
    else:
        partial = {"note": "No production update, available quantity unknown",
                   "split_shipment_cost": "not recorded"}

    return {
        "order": {
            "order_id": order_id, "vendor_name": o["vendor_name"], "quantity": qty,
            "unit_cost": float(o["unit_cost"]), "original_promised_date": promised,
            "latest_eta": eta, "days_vs_promised": days_vs_promised,
            "actual_delivery_date": None, "shipment_status": o["current_status"],
        },
        "alerts": alerts,
        "option_1_continue": {
            "latest_eta": eta,
            "expected_delay_days": max(days_vs_promised, 0) if days_vs_promised is not None else None,
            "vendor_evidence": reliability_text(perf["order_count"], perf["on_time_rate"],
                                                perf["average_delay"]) if perf else "no delivery history",
            "extra_cost": "not recorded",
        },
        "option_2_revised_commitment": {"current_revised_eta": eta,
                                        "supplier_confirmation_status": "not recorded"},
        "option_3_partial_delivery": partial,
        "option_4_alternatives": alternatives,
        "note": "Advisory only. A human buyer records the final decision.",
        "data": "synthetic demo data",
    }


class DecisionIn(BaseModel):
    employee_decision: str = Field(..., min_length=3, max_length=200)


@app.post("/orders/{order_id}/decisions", status_code=201)
def record_decision(order_id: int, body: DecisionIn):
    if not rows("SELECT p.order_id FROM purchase_orders p "
                "LEFT JOIN delivery_records d ON d.order_id = p.order_id "
                "WHERE p.order_id = :o AND d.delivery_id IS NULL", {"o": order_id}):
        raise HTTPException(status_code=404, detail=f"Order {order_id} is not an open order")
    n_quotes = rows("SELECT COUNT(*) AS n FROM alternative_quotes WHERE order_id = :o",
                    {"o": order_id})[0]["n"]
    with get_engine().begin() as conn:
        result = conn.execute(
            text("INSERT INTO decision_records (order_id, options_compared, recommendation, "
                 "employee_decision, is_synthetic) VALUES (:o, :opts, NULL, :d, 1)"),
            {"o": order_id,
             "opts": f"Continue; revised commitment; partial delivery; {n_quotes} alternative quotes",
             "d": body.employee_decision.strip()},
        )
    return {"saved": True, "decision_id": result.lastrowid}