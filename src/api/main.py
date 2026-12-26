import sys
import json
import asyncio
import requests

from datetime import date, datetime
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text

from src.assistant.routers.assistant import router as assistant_router

SRC = Path(__file__).resolve().parents[1]

for sub in ["database", "analytics"]:
    sys.path.insert(0, str(SRC / sub))

from db import get_engine
from vendor_risk import confidence, risk_band


AS_OF = date(2026, 12, 13)
PERIOD = "2025-2026"

app = FastAPI(
    title="Supply Chain and Vendor Risk API (portfolio prototype, SYNTHETIC data)"
)

# Register AI Assistant router.
from fastapi.middleware.cors import CORSMiddleware

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173", "https://chainiq-phi.vercel.app"],
    allow_origin_regex=r"https://chainiq.*\.vercel\.app",
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(assistant_router)

# Background scheduler reference.
alert_scheduler_task = None


# --------------------------------------------------
# STARTUP AND SHUTDOWN
# --------------------------------------------------

@app.on_event("startup")
async def initialise_assistant_database():
    global alert_scheduler_task

    from src.assistant.services.audit_service import create_audit_table
    from src.assistant.services.alert_service import create_alert_table
    from src.assistant.services.scheduler_service import automatic_alert_loop

    try:
        create_audit_table()
        create_alert_table()

        print("CHAINIQ AI Assistant database initialised.")

        alert_scheduler_task = asyncio.create_task(
            automatic_alert_loop()
        )

    except Exception as exc:
        print(f"AI Assistant initialisation failed: {exc}")


@app.on_event("shutdown")
async def stop_assistant_scheduler():
    global alert_scheduler_task

    if alert_scheduler_task is not None:
        alert_scheduler_task.cancel()

        try:
            await alert_scheduler_task
        except asyncio.CancelledError:
            pass

        alert_scheduler_task = None


# --------------------------------------------------
# DATABASE HELPERS
# --------------------------------------------------

def rows(sql, params=None):
    with get_engine().connect() as conn:
        return [
            dict(r._mapping)
            for r in conn.execute(
                text(sql),
                params or {}
            )
        ]


def with_risk(v):
    if v.get("on_time_rate") is None:
        v["risk_band"] = None
        v["history_confidence"] = None
    else:
        v["risk_band"] = risk_band(
            float(v["on_time_rate"]),
            float(v["average_delay"])
        )

        v["history_confidence"] = confidence(
            v["order_count"]
        )

    return v


VENDOR_SQL = (
    "SELECT v.vendor_id, v.vendor_name, v.location, v.category, "
    "v.active_status, v.is_synthetic, "
    "vp.order_count, vp.on_time_rate, vp.average_delay "
    "FROM vendors v "
    "LEFT JOIN vendor_performance vp "
    "ON vp.vendor_id = v.vendor_id AND vp.period = :p "
)


# --------------------------------------------------
# HEALTH
# --------------------------------------------------

@app.get("/health")
def health():
    return {
        "status": "ok",
        "data": "synthetic demo data",
        "as_of": str(AS_OF)
    }


# --------------------------------------------------
# VENDORS
# --------------------------------------------------

@app.get("/vendors")
def list_vendors():
    return [
        with_risk(v)
        for v in rows(
            VENDOR_SQL + "ORDER BY v.vendor_id",
            {"p": PERIOD}
        )
    ]


@app.get("/vendors/{vendor_id}")
def get_vendor(vendor_id: int):
    found = rows(
        VENDOR_SQL + "WHERE v.vendor_id = :v",
        {
            "p": PERIOD,
            "v": vendor_id
        }
    )

    if not found:
        raise HTTPException(
            status_code=404,
            detail=f"Vendor {vendor_id} not found"
        )

    return with_risk(found[0])


# --------------------------------------------------
# PURCHASE ORDERS
# --------------------------------------------------

@app.get("/orders")
def list_orders(
    status: Optional[str] = Query(
        None,
        pattern="^(open|delivered)$"
    ),
    vendor_id: Optional[int] = None,
    limit: int = Query(50, ge=1, le=500)
):
    sql = (
        "SELECT p.order_id, p.vendor_id, v.vendor_name, "
        "p.order_date, p.quantity, "
        "p.original_promised_date, s.latest_eta, "
        "d.actual_delivery_date, "
        "CASE WHEN d.delivery_id IS NULL "
        "THEN 'open' ELSE 'delivered' END AS status, "
        "p.is_synthetic "
        "FROM purchase_orders p "
        "JOIN vendors v ON v.vendor_id = p.vendor_id "
        "LEFT JOIN shipments s ON s.order_id = p.order_id "
        "LEFT JOIN delivery_records d ON d.order_id = p.order_id "
        "WHERE 1=1 "
    )

    params = {"limit": limit}

    if status == "open":
        sql += "AND d.delivery_id IS NULL "

    elif status == "delivered":
        sql += "AND d.delivery_id IS NOT NULL "

    if vendor_id is not None:
        sql += "AND p.vendor_id = :v "
        params["v"] = vendor_id

    return rows(
        sql + "ORDER BY p.order_id LIMIT :limit",
        params
    )


# --------------------------------------------------
# DELIVERY ANALYTICS
# --------------------------------------------------

@app.get("/analytics/delivery")
def delivery_kpis():
    k = rows(
        "SELECT COUNT(*) AS delivered_orders, "
        "SUM(d.actual_delivery_date > p.original_promised_date) AS late_orders, "
        "ROUND(100 * AVG(d.actual_delivery_date <= p.original_promised_date), 2) AS on_time_rate, "
        "ROUND(AVG(GREATEST(DATEDIFF(d.actual_delivery_date, "
        "p.original_promised_date), 0)), 2) AS average_delay_days "
        "FROM purchase_orders p "
        "JOIN delivery_records d ON d.order_id = p.order_id"
    )[0]

    o = rows(
        "SELECT COUNT(*) AS open_orders, "
        "COALESCE(SUM(p.original_promised_date < :d), 0) AS overdue_orders "
        "FROM purchase_orders p "
        "LEFT JOIN delivery_records d ON d.order_id = p.order_id "
        "WHERE d.delivery_id IS NULL",
        {"d": AS_OF}
    )[0]

    return {
        **k,
        **o,
        "as_of": str(AS_OF),
        "data": "synthetic demo data"
    }


# --------------------------------------------------
# PRODUCTION UPDATES
# --------------------------------------------------

@app.get("/orders/{order_id}/production-updates")
def production_updates(order_id: int):
    order = rows(
        "SELECT order_id, quantity, original_promised_date "
        "FROM purchase_orders WHERE order_id = :o",
        {"o": order_id}
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail=f"Order {order_id} not found"
        )

    updates = rows(
        "SELECT update_id, update_date, quantity_completed, "
        "reported_status, delay_reason, source "
        "FROM production_updates "
        "WHERE order_id = :o "
        "ORDER BY update_date, update_id",
        {"o": order_id}
    )

    return {
        "order": order[0],
        "updates": updates,
        "data": "synthetic demo data"
    }


# --------------------------------------------------
# SHIPMENT TRACKING
# --------------------------------------------------

@app.get("/orders/{order_id}/shipment")
def shipment_events(order_id: int):
    if not rows(
        "SELECT order_id FROM purchase_orders WHERE order_id = :o",
        {"o": order_id}
    ):
        raise HTTPException(
            status_code=404,
            detail=f"Order {order_id} not found"
        )

    shipment = rows(
        "SELECT * FROM shipments WHERE order_id = :o",
        {"o": order_id}
    )

    if not shipment:
        return {
            "shipment": None,
            "events": [],
            "data": "synthetic demo data"
        }

    events = rows(
        "SELECT event_name, event_timestamp, event_source "
        "FROM tracking_events "
        "WHERE shipment_id = :s "
        "ORDER BY event_timestamp, event_id",
        {"s": shipment[0]["shipment_id"]}
    )

    return {
        "shipment": shipment[0],
        "events": events,
        "data": "synthetic demo data"
    }


ALLOWED_EVENTS = [
    "Processing",
    "Ready for dispatch",
    "Dispatched",
    "In transit",
    "Delivered"
]

ALLOWED_SOURCES = [
    "supplier",
    "carrier",
    "manual entry"
]

STATUS_FOR_EVENT = {
    "Processing": "Not dispatched",
    "Ready for dispatch": "Ready for dispatch",
    "Dispatched": "Dispatched",
    "In transit": "In transit",
    "Delivered": "Delivered"
}

STATUS_ORDER = [
    "Not dispatched",
    "Ready for dispatch",
    "Dispatched",
    "In transit",
    "Delivered"
]


class TrackingEventIn(BaseModel):
    event_name: str
    event_timestamp: datetime
    event_source: str = "manual entry"
    notes: Optional[str] = Field(None, max_length=200)


@app.post(
    "/shipments/{shipment_id}/events",
    status_code=201
)
def add_tracking_event(
    shipment_id: int,
    body: TrackingEventIn
):
    if body.event_name not in ALLOWED_EVENTS:
        raise HTTPException(
            status_code=422,
            detail=f"event_name must be one of {ALLOWED_EVENTS}"
        )

    if body.event_source not in ALLOWED_SOURCES:
        raise HTTPException(
            status_code=422,
            detail=f"event_source must be one of {ALLOWED_SOURCES}"
        )

    if body.event_timestamp > datetime.now():
        raise HTTPException(
            status_code=422,
            detail="event_timestamp cannot be in the future"
        )

    current = rows(
        "SELECT current_status, dispatch_date "
        "FROM shipments WHERE shipment_id = :s",
        {"s": shipment_id}
    )

    if not current:
        raise HTTPException(
            status_code=404,
            detail=f"Shipment {shipment_id} not found"
        )

    old_status = current[0]["current_status"]
    new_status = STATUS_FOR_EVENT[body.event_name]

    if (
        old_status in STATUS_ORDER
        and STATUS_ORDER.index(new_status)
        < STATUS_ORDER.index(old_status)
    ):
        raise HTTPException(
            status_code=422,
            detail=f"Shipment is already '{old_status}'. "
                   f"Cannot record '{body.event_name}' after it."
        )

    with get_engine().begin() as conn:

        # Corrected statement: only one assignment.
        result = conn.execute(
            text(
                "INSERT INTO tracking_events "
                "(shipment_id, event_name, event_timestamp, event_source, notes) "
                "VALUES (:s, :n, :t, :src, :notes)"
            ),
            {
                "s": shipment_id,
                "n": body.event_name,
                "t": body.event_timestamp,
                "src": body.event_source,
                "notes": body.notes
            }
        )

        event_id = result.lastrowid

        conn.execute(
            text(
                "UPDATE shipments SET current_status = :st "
                "WHERE shipment_id = :s"
            ),
            {
                "st": new_status,
                "s": shipment_id
            }
        )

        if (
            body.event_name == "Dispatched"
            and current[0]["dispatch_date"] is None
        ):
            conn.execute(
                text(
                    "UPDATE shipments SET dispatch_date = :d "
                    "WHERE shipment_id = :s"
                ),
                {
                    "d": body.event_timestamp.date(),
                    "s": shipment_id
                }
            )

    return {
        "event_id": event_id,
        "saved": True,
        "new_status": new_status
    }


# --------------------------------------------------
# DECISION SUPPORT
# --------------------------------------------------

STALE_UPDATE_DAYS = 7


def reliability_text(n, rate, delay):
    if n is None or rate is None:
        return "no delivery history"

    return (
        f"{risk_band(float(rate), float(delay))} risk, "
        f"on-time {float(rate):.0f}%, "
        f"avg delay {float(delay):.1f} days, "
        f"{n} orders (confidence {confidence(n)})"
    )


@app.get("/orders/{order_id}/decision-support")
def decision_support(order_id: int):
    found = rows(
        "SELECT p.vendor_id, v.vendor_name, p.quantity, p.unit_cost, "
        "p.original_promised_date, s.latest_eta, s.current_status "
        "FROM purchase_orders p "
        "JOIN vendors v ON v.vendor_id = p.vendor_id "
        "JOIN shipments s ON s.order_id = p.order_id "
        "LEFT JOIN delivery_records d ON d.order_id = p.order_id "
        "WHERE p.order_id = :o AND d.delivery_id IS NULL",
        {"o": order_id}
    )

    if not found:
        raise HTTPException(
            status_code=404,
            detail=f"Order {order_id} is not an open order"
        )

    o = found[0]

    qty = o["quantity"]
    promised = o["original_promised_date"]
    eta = o["latest_eta"]

    upd = rows(
        "SELECT update_date, quantity_completed, reported_status, "
        "delay_reason, source "
        "FROM production_updates "
        "WHERE order_id = :o "
        "ORDER BY update_date DESC, update_id DESC LIMIT 1",
        {"o": order_id}
    )

    upd = upd[0] if upd else None

    perf = rows(
        "SELECT order_count, on_time_rate, average_delay "
        "FROM vendor_performance "
        "WHERE vendor_id = :v AND period = :p",
        {
            "v": o["vendor_id"],
            "p": PERIOD
        }
    )

    perf = perf[0] if perf else None

    quotes = rows(
        "SELECT v.vendor_name, q.available_quantity, q.quoted_cost, "
        "q.estimated_lead_time, vp.order_count, "
        "vp.on_time_rate, vp.average_delay "
        "FROM alternative_quotes q "
        "JOIN vendors v ON v.vendor_id = q.alternative_vendor_id "
        "LEFT JOIN vendor_performance vp "
        "ON vp.vendor_id = q.alternative_vendor_id AND vp.period = :p "
        "WHERE q.order_id = :o "
        "ORDER BY q.estimated_lead_time",
        {
            "o": order_id,
            "p": PERIOD
        }
    )

    days_vs_promised = (eta - promised).days if eta else None

    alerts = []

    if promised < AS_OF:
        alerts.append(
            f"Overdue by {(AS_OF - promised).days} days"
        )

    if eta and eta > promised:
        alerts.append(
            "Revised ETA is later than the original promised date"
        )

    if upd is None:
        alerts.append("No production update recorded")

    elif (AS_OF - upd["update_date"]).days > STALE_UPDATE_DAYS:
        alerts.append(
            f"No production update for "
            f"{(AS_OF - upd['update_date']).days} days "
            f"(limit {STALE_UPDATE_DAYS})"
        )

    alternatives = []

    for q in quotes:
        avail = q["available_quantity"]

        alternatives.append({
            "vendor_name": q["vendor_name"],
            "available_quantity": avail,
            "share_of_order_pct": round(100 * avail / qty) if avail else 0,
            "quoted_cost": float(q["quoted_cost"]),
            "quoted_unit_cost": (
                round(float(q["quoted_cost"]) / avail, 2)
                if avail else None
            ),
            "estimated_lead_time_days": q["estimated_lead_time"],
            "reliability": reliability_text(
                q["order_count"],
                q["on_time_rate"],
                q["average_delay"]
            )
        })

    if upd:
        partial = {
            "last_update_date": upd["update_date"],
            "source": upd["source"],
            "quantity_completed": upd["quantity_completed"],
            "remaining_quantity": qty - upd["quantity_completed"],
            "reported_status": upd["reported_status"],
            "delay_reason": upd["delay_reason"],
            "split_shipment_cost": "not recorded"
        }

    else:
        partial = {
            "note": "No production update, available quantity unknown",
            "split_shipment_cost": "not recorded"
        }

    return {
        "order": {
            "order_id": order_id,
            "vendor_name": o["vendor_name"],
            "quantity": qty,
            "unit_cost": float(o["unit_cost"]),
            "original_promised_date": promised,
            "latest_eta": eta,
            "days_vs_promised": days_vs_promised,
            "actual_delivery_date": None,
            "shipment_status": o["current_status"]
        },
        "alerts": alerts,
        "option_1_continue": {
            "latest_eta": eta,
            "expected_delay_days": (
                max(days_vs_promised, 0)
                if days_vs_promised is not None else None
            ),
            "vendor_evidence": (
                reliability_text(
                    perf["order_count"],
                    perf["on_time_rate"],
                    perf["average_delay"]
                )
                if perf else "no delivery history"
            ),
            "extra_cost": "not recorded"
        },
        "option_2_revised_commitment": {
            "current_revised_eta": eta,
            "supplier_confirmation_status": "not recorded"
        },
        "option_3_partial_delivery": partial,
        "option_4_alternatives": alternatives,
        "note": "Advisory only. A human buyer records the final decision.",
        "data": "synthetic demo data"
    }


# --------------------------------------------------
# BUYER DECISIONS
# --------------------------------------------------

ALLOWED_STRATEGIES = [
    "Continue current order",
    "Revised commitment",
    "Partial delivery",
    "Alternative vendors",
    "Not specified"
]

ALLOWED_DECISION_STATUSES = [
    "Planned",
    "In Progress",
    "Completed",
    "Cancelled"
]


class DecisionIn(BaseModel):
    selected_strategy: str = Field(
        default="Not specified",
        min_length=3,
        max_length=200
    )

    employee_decision: str = Field(
        ...,
        min_length=3,
        max_length=200
    )

    recommendation: Optional[str] = Field(
        None,
        max_length=200
    )

    options_compared: Optional[str] = Field(
        None,
        max_length=2000
    )

    decision_reason: Optional[str] = Field(
        None,
        max_length=5000
    )

    planned_action_date: Optional[date] = None

    decision_status: str = Field(
        default="Planned",
        min_length=3,
        max_length=40
    )


def validate_decision_fields(body):
    if body.selected_strategy not in ALLOWED_STRATEGIES:
        raise HTTPException(
            status_code=422,
            detail="Invalid procurement strategy."
        )

    if body.decision_status not in ALLOWED_DECISION_STATUSES:
        raise HTTPException(
            status_code=422,
            detail="Invalid decision status."
        )


def find_active_decision(order_id, decision_id):
    decision = rows(
        "SELECT decision_id, order_id "
        "FROM decision_records "
        "WHERE decision_id = :d "
        "AND order_id = :o "
        "AND deleted_at IS NULL",
        {
            "d": decision_id,
            "o": order_id
        }
    )

    if not decision:
        raise HTTPException(
            status_code=404,
            detail="Decision not found."
        )

    return decision[0]


@app.post("/orders/{order_id}/decisions", status_code=201)
def record_decision(order_id: int, body: DecisionIn):
    order = rows(
        "SELECT p.order_id FROM purchase_orders p "
        "LEFT JOIN delivery_records d ON d.order_id = p.order_id "
        "WHERE p.order_id = :o "
        "AND d.delivery_id IS NULL",
        {"o": order_id}
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail=f"Order {order_id} is not an open order."
        )

    validate_decision_fields(body)

    with get_engine().begin() as conn:
        result = conn.execute(
            text(
                "INSERT INTO decision_records "
                "("
                "order_id, options_compared, recommendation, "
                "employee_decision, decision_reason, "
                "planned_action_date, decision_status, is_synthetic"
                ") "
                "VALUES "
                "(:o, :opts, :rec, :employee, :reason, :action_date, :status, 1)"
            ),
            {
                "o": order_id,
                "opts": body.options_compared or (
                    "Continue current order; Revised commitment; "
                    "Partial delivery; Alternative vendors"
                ),
                "rec": body.selected_strategy,
                "employee": body.employee_decision.strip(),
                "reason": body.decision_reason,
                "action_date": body.planned_action_date,
                "status": body.decision_status
            }
        )

        decision_id = result.lastrowid

    return {
        "saved": True,
        "decision_id": decision_id,
        "order_id": order_id,
        "selected_strategy": body.selected_strategy,
        "employee_decision": body.employee_decision.strip(),
        "decision_reason": body.decision_reason,
        "planned_action_date": body.planned_action_date,
        "decision_status": body.decision_status,
        "message": "Buyer decision recorded successfully."
    }


@app.get("/orders/{order_id}/decisions")
def get_decision_history(order_id: int):
    order = rows(
        "SELECT order_id FROM purchase_orders WHERE order_id = :o",
        {"o": order_id}
    )

    if not order:
        raise HTTPException(
            status_code=404,
            detail=f"Order {order_id} not found."
        )

    history = rows(
        "SELECT decision_id, order_id, options_compared, "
        "recommendation, employee_decision, decision_reason, "
        "planned_action_date, decision_status, final_outcome, "
        "created_at, updated_at "
        "FROM decision_records "
        "WHERE order_id = :o AND deleted_at IS NULL "
        "ORDER BY created_at DESC, decision_id DESC",
        {"o": order_id}
    )

    return {
        "order_id": order_id,
        "total_decisions": len(history),
        "decisions": history,
        "data": "synthetic demo data"
    }


@app.get("/orders/{order_id}/decisions/{decision_id}")
def get_single_decision(order_id: int, decision_id: int):
    find_active_decision(order_id, decision_id)

    decision = rows(
        "SELECT decision_id, order_id, options_compared, "
        "recommendation, employee_decision, decision_reason, "
        "planned_action_date, decision_status, final_outcome, "
        "created_at, updated_at "
        "FROM decision_records "
        "WHERE decision_id = :d AND order_id = :o "
        "AND deleted_at IS NULL",
        {
            "d": decision_id,
            "o": order_id
        }
    )

    return {
        "decision": decision[0],
        "data": "synthetic demo data"
    }


@app.put("/orders/{order_id}/decisions/{decision_id}")
def update_decision(
    order_id: int,
    decision_id: int,
    body: DecisionIn
):
    find_active_decision(order_id, decision_id)
    validate_decision_fields(body)

    with get_engine().begin() as conn:
        conn.execute(
            text(
                "UPDATE decision_records SET "
                "options_compared = :opts, "
                "recommendation = :rec, "
                "employee_decision = :employee, "
                "decision_reason = :reason, "
                "planned_action_date = :action_date, "
                "decision_status = :status, "
                "updated_at = CURRENT_TIMESTAMP "
                "WHERE decision_id = :d "
                "AND order_id = :o "
                "AND deleted_at IS NULL"
            ),
            {
                "opts": body.options_compared or (
                    "Continue current order; Revised commitment; "
                    "Partial delivery; Alternative vendors"
                ),
                "rec": body.selected_strategy,
                "employee": body.employee_decision.strip(),
                "reason": body.decision_reason,
                "action_date": body.planned_action_date,
                "status": body.decision_status,
                "d": decision_id,
                "o": order_id
            }
        )

    return {
        "saved": True,
        "updated": True,
        "decision_id": decision_id,
        "order_id": order_id,
        "selected_strategy": body.selected_strategy,
        "employee_decision": body.employee_decision.strip(),
        "decision_status": body.decision_status,
        "message": "Decision updated successfully."
    }


@app.delete("/orders/{order_id}/decisions/{decision_id}")
def delete_decision(order_id: int, decision_id: int):
    find_active_decision(order_id, decision_id)

    with get_engine().begin() as conn:
        conn.execute(
            text(
                "UPDATE decision_records "
                "SET deleted_at = CURRENT_TIMESTAMP, "
                "updated_at = CURRENT_TIMESTAMP "
                "WHERE decision_id = :d "
                "AND order_id = :o "
                "AND deleted_at IS NULL"
            ),
            {
                "d": decision_id,
                "o": order_id
            }
        )

    return {
        "deleted": True,
        "decision_id": decision_id,
        "order_id": order_id,
        "message": (
            "Decision deleted from active history. "
            "Audit record preserved."
        )
    }


# --------------------------------------------------
# AI CHAT HISTORY
# --------------------------------------------------

@app.post("/assistant/conversations", status_code=201)
def create_conversation():
    with get_engine().begin() as conn:
        result = conn.execute(
            text(
                "INSERT INTO ai_conversations (title) "
                "VALUES ('New Chat')"
            )
        )

        conversation_id = result.lastrowid

    return {
        "conversation_id": conversation_id,
        "title": "New Chat",
        "created": True
    }


@app.get("/assistant/conversations")
def list_conversations():
    conversations = rows(
        "SELECT conversation_id, title, created_at, updated_at "
        "FROM ai_conversations "
        "ORDER BY updated_at DESC"
    )

    return {
        "conversations": conversations
    }


@app.get("/assistant/conversations/{conversation_id}")
def get_conversation(conversation_id: int):
    conversations = rows(
        "SELECT conversation_id, title, created_at, updated_at "
        "FROM ai_conversations "
        "WHERE conversation_id = :id",
        {"id": conversation_id}
    )

    if not conversations:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    messages = rows(
        "SELECT message_id, role, content, created_at "
        "FROM ai_chat_messages "
        "WHERE conversation_id = :id "
        "ORDER BY message_id",
        {"id": conversation_id}
    )

    return {
        "conversation": conversations[0],
        "messages": messages
    }


# --------------------------------------------------
# AI ASSISTANT - OLLAMA
# --------------------------------------------------

class AssistantChatIn(BaseModel):
    message: str = Field(
        ...,
        min_length=1,
        max_length=4000
    )

    history: list = Field(default_factory=list)

    conversation_id: Optional[int] = None


@app.post("/assistant/chat")
def assistant_chat(body: AssistantChatIn):
    conversation_id = body.conversation_id

    if conversation_id is None:
        with get_engine().begin() as conn:
            result = conn.execute(
                text(
                    "INSERT INTO ai_conversations (title) "
                    "VALUES ('New Chat')"
                )
            )

            conversation_id = result.lastrowid

    conversation = rows(
        "SELECT conversation_id "
        "FROM ai_conversations "
        "WHERE conversation_id = :id",
        {"id": conversation_id}
    )

    if not conversation:
        raise HTTPException(
            status_code=404,
            detail="Conversation not found."
        )

    previous_messages = rows(
        "SELECT role, content "
        "FROM ai_chat_messages "
        "WHERE conversation_id = :id "
        "ORDER BY message_id DESC LIMIT 8",
        {"id": conversation_id}
    )

    previous_messages.reverse()

    try:
        orders = rows(
            "SELECT p.order_id, v.vendor_name, p.quantity, "
            "p.original_promised_date, s.latest_eta, s.current_status "
            "FROM purchase_orders p "
            "JOIN vendors v ON v.vendor_id = p.vendor_id "
            "LEFT JOIN shipments s ON s.order_id = p.order_id "
            "LEFT JOIN delivery_records d ON d.order_id = p.order_id "
            "WHERE d.delivery_id IS NULL "
            "ORDER BY p.order_id LIMIT 30"
        )

        vendors = rows(
            "SELECT v.vendor_name, v.category, "
            "vp.order_count, vp.on_time_rate, vp.average_delay "
            "FROM vendors v "
            "LEFT JOIN vendor_performance vp "
            "ON vp.vendor_id = v.vendor_id AND vp.period = :p "
            "ORDER BY v.vendor_id LIMIT 30",
            {"p": PERIOD}
        )

        analytics = delivery_kpis()

        context = {
            "open_purchase_orders": orders,
            "vendor_performance": vendors,
            "delivery_analytics": analytics,
            "data_type": "synthetic demo data"
        }

    except Exception as exc:
        raise HTTPException(
            status_code=500,
            detail=f"Could not retrieve supply-chain data: {str(exc)}"
        )

    system_prompt = f"""
You are CHAINIQ, an AI Supply Chain Intelligence Assistant.

You help users understand:
- Purchase orders
- Vendor performance and risk
- Delivery delays
- Shipment status
- Supply chain operations
- Procurement decisions
- Supply chain analytics

DATABASE INFORMATION:
{json.dumps(context, default=str, indent=2)}

IMPORTANT RULES:
1. Answer clearly and professionally.
2. Use the supplied database information.
3. Never invent purchase orders, vendors, dates or statistics.
4. If information is unavailable, say so.
5. Identify relevant order IDs and vendor names.
6. Give practical recommendations where appropriate.
7. Distinguish facts from recommendations.
8. The database contains synthetic demonstration data.
9. Do not claim to have performed actions in the database.
"""

    messages = [
        {
            "role": "system",
            "content": system_prompt
        }
    ]

    for item in previous_messages:
        if item["role"] in ["user", "assistant"]:
            messages.append({
                "role": item["role"],
                "content": item["content"]
            })

    messages.append({
        "role": "user",
        "content": body.message
    })

    try:
        response = llm_post(
            "http://localhost:11434/api/chat",
            json={
                "model": "llama3.2:3b",
                "messages": messages,
                "stream": False
            },
            timeout=120
        )

        response.raise_for_status()

        result = response.json()

        answer = result.get(
            "message", {}
        ).get("content", "")

        if not answer:
            raise HTTPException(
                status_code=502,
                detail="Ollama returned an empty response."
            )

        with get_engine().begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO ai_chat_messages "
                    "(conversation_id, role, content) "
                    "VALUES (:id, 'user', :content)"
                ),
                {
                    "id": conversation_id,
                    "content": body.message
                }
            )

            conn.execute(
                text(
                    "INSERT INTO ai_chat_messages "
                    "(conversation_id, role, content) "
                    "VALUES (:id, 'assistant', :content)"
                ),
                {
                    "id": conversation_id,
                    "content": answer
                }
            )

            conn.execute(
                text(
                    "UPDATE ai_conversations "
                    "SET title = CASE "
                    "WHEN title = 'New Chat' THEN :title "
                    "ELSE title END "
                    "WHERE conversation_id = :id"
                ),
                {
                    "id": conversation_id,
                    "title": body.message[:60]
                }
            )

        return {
            "conversation_id": conversation_id,
            "answer": answer,
            "model": "llama3.2:3b",
            "data": "synthetic demo data"
        }

    except requests.exceptions.ConnectionError:
        raise HTTPException(
            status_code=503,
            detail="Ollama is not running. Please start Ollama."
        )

    except requests.exceptions.Timeout:
        raise HTTPException(
            status_code=504,
            detail="The AI model took too long to respond."
        )

    except requests.exceptions.RequestException as exc:
        raise HTTPException(
            status_code=502,
            detail=f"Ollama request failed: {str(exc)}"
        )

@app.delete("/assistant/conversations/{conversation_id}")
def delete_conversation(conversation_id: int):
    from sqlalchemy import text
    from src.database.db import get_engine

    params = {"id": conversation_id}
    with get_engine().begin() as db:
        for table in ("ai_chat_messages", "ai_uploaded_files", "ai_conversations"):
            db.execute(text(f"DELETE FROM {table} WHERE conversation_id = :id"), params)
    return {"deleted": conversation_id}


@app.post("/assistant/email-report")
def email_report(body: dict):
    import io, smtplib
    from email.message import EmailMessage
    from docx import Document
    from fastapi import HTTPException
    from src.assistant import config
    from src.assistant.services.alert_service import get_alert_settings

    to = get_alert_settings()["recipient_email"]
    if not to:
        raise HTTPException(400, "No alert email address is saved.")

    title = body.get("title") or "CHAINIQ Report"
    doc = Document()
    doc.add_heading(title, 0)
    doc.add_paragraph(body.get("content") or "")

    def add(name, value):
        label = name.replace("_", " ").title()
        if isinstance(value, dict):
            for k, v in value.items():
                add(k, v)
        elif isinstance(value, list) and value and isinstance(value[0], dict):
            keys = list(value[0])[:6]
            doc.add_heading(label, 1)
            table = doc.add_table(rows=1, cols=len(keys))
            table.style = "Light Grid Accent 1"
            for cell, k in zip(table.rows[0].cells, keys):
                cell.text = k.replace("_", " ").title()
            for row in value[:30]:
                for cell, k in zip(table.add_row().cells, keys):
                    cell.text = str(row.get(k, ""))
        elif not isinstance(value, list):
            doc.add_paragraph(f"{label}: {value}")

    for k, v in (body.get("data") or {}).items():
        add(k, v)

    file = io.BytesIO()
    doc.save(file)
    msg = EmailMessage()
    msg["Subject"], msg["From"], msg["To"] = title, config.EMAIL_FROM, to
    msg.set_content("Your CHAINIQ report is attached.")
    msg.add_attachment(file.getvalue(), maintype="application",
        subtype="vnd.openxmlformats-officedocument.wordprocessingml.document",
        filename="CHAINIQ_Report.docx")
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=30) as server:
        server.starttls()
        server.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
        server.send_message(msg)
    return {"sent": True, "recipient": to}


def llm_post(url, **kwargs):
    import os
    import requests
    from src.assistant import config

    key = os.getenv("GEMINI_API_KEY")
    if not key or not url.endswith("/api/chat"):
        return requests.post(url, **kwargs)

    reply = requests.post(
        "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
        headers={"Authorization": f"Bearer {key}"},
        json={"model": "gemini-3.5-flash-lite", "messages": kwargs["json"]["messages"]},
        timeout=30,
    )
    reply.raise_for_status()
    answer = reply.json()["choices"][0]["message"]["content"]
    print("Answered by Gemini")

    class Result:
        status_code = 200
        ok = True
        text = answer

        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": answer}}

    return Result()


@app.post("/assistant/send-email")
def send_plain_email(body: dict):
    import smtplib
    from email.message import EmailMessage
    from fastapi import HTTPException
    from src.assistant import config
    from src.assistant.services.alert_service import get_alert_settings

    to = get_alert_settings()["recipient_email"]
    if not to:
        raise HTTPException(400, "No alert email address is saved.")
    msg = EmailMessage()
    msg["Subject"] = body.get("subject") or "Message from CHAINIQ"
    msg["From"], msg["To"] = config.EMAIL_FROM, to
    msg.set_content(body.get("message") or "")
    with smtplib.SMTP(config.SMTP_HOST, config.SMTP_PORT, timeout=30) as server:
        server.starttls()
        server.login(config.SMTP_USERNAME, config.SMTP_PASSWORD)
        server.send_message(msg)
    return {"sent": True, "recipient": to}


@app.patch("/assistant/conversations/{conversation_id}")
def rename_conversation(conversation_id: int, body: dict):
    from sqlalchemy import text
    from fastapi import HTTPException
    from src.database.db import get_engine

    title = (body.get("title") or "").strip()[:100]
    if not title:
        raise HTTPException(400, "Title is empty.")
    with get_engine().begin() as db:
        db.execute(
            text("UPDATE ai_conversations SET title = :t WHERE conversation_id = :id"),
            {"t": title, "id": conversation_id},
        )
    return {"title": title}


@app.post("/assistant/conversations/{conversation_id}/auto-title")
def auto_title(conversation_id: int):
    import os
    from sqlalchemy import text
    from src.database.db import get_engine

    with get_engine().connect() as db:
        rows = db.execute(
            text("SELECT content FROM ai_chat_messages WHERE conversation_id = :id AND role = 'user' LIMIT 2"),
            {"id": conversation_id},
        ).fetchall()
    if len(rows) != 1:
        return {"titled": False}

    first = str(rows[0][0]).split("\n[Attached:")[0].strip()
    title = first[:40]
    if os.getenv("GEMINI_API_KEY"):
        try:
            prompt = "Write a 3 to 5 word title for a chat that starts with this message. Reply with the title only, no quotes: " + first[:300]
            r = llm_post("http://x/api/chat", json={"messages": [{"role": "user", "content": prompt}]}, timeout=30)
            t = r.json()["message"]["content"].strip().strip("\"'*#. ")
            if t:
                title = t[:60]
        except Exception:
            pass
    with get_engine().begin() as db:
        db.execute(
            text("UPDATE ai_conversations SET title = :t WHERE conversation_id = :id"),
            {"t": title or "New chat", "id": conversation_id},
        )
    return {"titled": True, "title": title}


@app.post("/policy-answer")
def policy_answer(body: dict):
    policies = body.get("policies", [])
    context = "\n".join(f"{p['id']} {p['title']}: {p['summary']}" for p in policies)
    rules = ("Answer only from these policies, briefly. Name the policy ID you used. "
             "If none covers the question, say so.\n\n" + context)
    reply = llm_post("http://127.0.0.1:11434/api/chat", json={
        "model": "llama3.2:3b", "stream": False,
        "messages": [{"role": "system", "content": rules},
                     {"role": "user", "content": body.get("question", "")}],
    }, timeout=120)
    reply.raise_for_status()
    answer = reply.json()["message"]["content"]
    return {"answer": answer, "sources": [p["id"] for p in policies if p["id"] in answer]}


def auto_alerts():
    import time
    from src.assistant import config
    from src.assistant.services import alert_service

    time.sleep(60)
    while True:
        try:
            alert_service.scan_supply_chain_alerts()
            print("Auto alerts:", alert_service.send_pending_alert_email())
        except Exception as exc:
            print("Auto alerts failed:", exc)
        time.sleep(max(config.ALERT_CHECK_INTERVAL_MINUTES, 5) * 60)

import threading
threading.Thread(target=auto_alerts, daemon=True).start()
