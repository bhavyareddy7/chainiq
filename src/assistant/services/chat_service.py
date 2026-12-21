import json
import requests

from sqlalchemy import text

from src.database.db import get_engine
from src.assistant.config import (
    OLLAMA_URL,
    OLLAMA_CHAT_MODEL,
)

AS_OF = "2026-12-13"
PERIOD = "2025-2026"


def get_supply_chain_context():
    """Retrieve current supply-chain information from MySQL."""

    with get_engine().connect() as conn:

        orders = conn.execute(
            text("""
                SELECT
                    p.order_id,
                    p.vendor_id,
                    v.vendor_name,
                    p.quantity,
                    p.original_promised_date,
                    s.latest_eta,
                    s.current_status
                FROM purchase_orders p
                JOIN vendors v
                    ON v.vendor_id = p.vendor_id
                LEFT JOIN shipments s
                    ON s.order_id = p.order_id
                LEFT JOIN delivery_records d
                    ON d.order_id = p.order_id
                WHERE d.delivery_id IS NULL
                ORDER BY p.order_id
                LIMIT 100
            """)
        )

        open_orders = [
            dict(row._mapping)
            for row in orders
        ]

        vendors = conn.execute(
            text("""
                SELECT
                    v.vendor_name,
                    v.category,
                    vp.order_count,
                    vp.on_time_rate,
                    vp.average_delay
                FROM vendors v
                LEFT JOIN vendor_performance vp
                    ON vp.vendor_id = v.vendor_id
                    AND vp.period = :period
                ORDER BY v.vendor_id
            """),
            {"period": PERIOD}
        )

        vendor_performance = [
            dict(row._mapping)
            for row in vendors
        ]

        analytics = conn.execute(
            text("""
                SELECT
                    COUNT(*) AS delivered_orders,
                    SUM(
                        d.actual_delivery_date >
                        p.original_promised_date
                    ) AS late_orders,
                    ROUND(
                        100 * AVG(
                            d.actual_delivery_date <=
                            p.original_promised_date
                        ), 2
                    ) AS on_time_rate,
                    ROUND(
                        AVG(
                            GREATEST(
                                DATEDIFF(
                                    d.actual_delivery_date,
                                    p.original_promised_date
                                ), 0
                            )
                        ), 2
                    ) AS average_delay_days
                FROM purchase_orders p
                JOIN delivery_records d
                    ON d.order_id = p.order_id
            """)
        ).first()

        open_stats = conn.execute(
            text("""
                SELECT
                    COUNT(*) AS open_orders,
                    COALESCE(
                        SUM(
                            p.original_promised_date < :as_of
                        ), 0
                    ) AS overdue_orders
                FROM purchase_orders p
                LEFT JOIN delivery_records d
                    ON d.order_id = p.order_id
                WHERE d.delivery_id IS NULL
            """),
            {"as_of": AS_OF}
        ).first()

    return {
        "open_purchase_orders": open_orders,
        "vendor_performance": vendor_performance,
        "delivery_analytics": (
            dict(analytics._mapping)
            if analytics else {}
        ),
        "open_order_analytics": (
            dict(open_stats._mapping)
            if open_stats else {}
        ),
        "data_type": "synthetic demonstration data",
        "as_of": AS_OF,
    }


def generate_ai_response(
    message: str,
    conversation_id: int,
    document_context: str = "",
):
    """Generate a database-grounded response using Ollama."""

    if not message or not message.strip():
        raise ValueError("Message cannot be empty.")

    with get_engine().connect() as conn:
        history = conn.execute(
            text("""
                SELECT role, content
                FROM ai_chat_messages
                WHERE conversation_id = :conversation_id
                ORDER BY message_id DESC
                LIMIT 10
            """),
            {"conversation_id": conversation_id}
        )

        previous_messages = [
            dict(row._mapping)
            for row in history
        ]

    previous_messages.reverse()

    context = get_supply_chain_context()

    system_prompt = f"""
You are CHAINIQ, an intelligent supply-chain and vendor-risk
management assistant.

You can help with:
- Vendor risk and performance.
- Purchase orders and overdue orders.
- Shipment tracking.
- Production updates.
- Procurement decisions.
- Delivery analytics.
- Uploaded document analysis.
- Operational recommendations.

DATABASE CONTEXT:
{json.dumps(context, default=str)}

UPLOADED DOCUMENT CONTEXT:
{document_context[:6000]}

RULES:
1. Use actual supplied database information.
2. Never invent vendor names, order IDs, quantities or dates.
3. Distinguish facts from recommendations.
4. Explain when information is unavailable.
5. Identify relevant order IDs and vendors.
6. Do not claim to have saved decisions or sent emails.
7. The database contains synthetic demonstration data.
8. Keep answers clear, useful and professional.
"""

    messages = [
        {
            "role": "system",
            "content": system_prompt,
        }
    ]

    for item in previous_messages:
        if item["role"] in ("user", "assistant"):
            messages.append({
                "role": item["role"],
                "content": item["content"],
            })

    messages.append({
        "role": "user",
        "content": message.strip(),
    })

    from os import getenv
    groq_key = getenv("GEMINI_API_KEY")

    if groq_key:
        model_used = "gemini-3.5-flash-lite"
        response = requests.post(
            "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            headers={"Authorization": f"Bearer {groq_key}"},
            json={
                "model": model_used,
                "messages": messages,
                "temperature": 0.2,
                "max_tokens": 1024,
            },
            timeout=30,
        )
        response.raise_for_status()
        answer = (response.json()["choices"][0]["message"].get("content") or "").strip()
    else:
        model_used = OLLAMA_CHAT_MODEL
        response = requests.post(
            f"{OLLAMA_URL}/api/chat",
            json={
                "model": model_used,
                "messages": messages,
                "stream": False,
                "keep_alive": "10m",
                "options": {"num_ctx": 4096, "num_predict": 300, "temperature": 0.2},
            },
            timeout=240,
        )
        response.raise_for_status()
        answer = response.json().get("message", {}).get("content", "").strip()

    if not answer:
        raise RuntimeError(
            "Ollama returned an empty response."
        )

    return {
        "answer": answer,
        "model": model_used,
        "conversation_id": conversation_id,
        "data": "synthetic demonstration data",
    }
