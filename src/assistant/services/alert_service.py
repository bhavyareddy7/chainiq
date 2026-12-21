from datetime import datetime
import hashlib
import json

from sqlalchemy import bindparam, text

from src.database.db import get_engine
from src.assistant.config import AUTOMATIC_ALERTS_ENABLED
from src.assistant.services.email_service import send_email


def create_alert_table():
    engine = get_engine()

    with engine.begin() as conn:
        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS ai_alerts (
                alert_id BIGINT AUTO_INCREMENT PRIMARY KEY,
                fingerprint VARCHAR(64) NOT NULL UNIQUE,
                alert_type VARCHAR(100) NOT NULL,
                severity VARCHAR(30) NOT NULL,
                title VARCHAR(255) NOT NULL,
                description TEXT,
                related_record VARCHAR(150),
                status VARCHAR(30) DEFAULT 'Open',
                email_sent BOOLEAN DEFAULT FALSE,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    ON UPDATE CURRENT_TIMESTAMP
            )
        """))

        conn.execute(text("""
            CREATE TABLE IF NOT EXISTS ai_alert_settings (
                setting_id INT PRIMARY KEY,
                enabled BOOLEAN DEFAULT FALSE,
                recipient_email VARCHAR(255),
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    ON UPDATE CURRENT_TIMESTAMP
            )
        """))


def _fingerprint(alert_type, related_record, description):
    value = (
        f"{alert_type}|{related_record}|{description}"
    )

    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()


def _save_alert(
    alert_type,
    severity,
    title,
    description,
    related_record,
):
    engine = get_engine()

    fingerprint = _fingerprint(
        alert_type,
        related_record,
        description,
    )

    with engine.begin() as conn:
        existing = conn.execute(
            text("""
                SELECT alert_id
                FROM ai_alerts
                WHERE fingerprint = :fingerprint
            """),
            {"fingerprint": fingerprint},
        ).first()

        if existing:
            return None

        result = conn.execute(
            text("""
                INSERT INTO ai_alerts (
                    fingerprint,
                    alert_type,
                    severity,
                    title,
                    description,
                    related_record
                )
                VALUES (
                    :fingerprint,
                    :alert_type,
                    :severity,
                    :title,
                    :description,
                    :related_record
                )
            """),
            {
                "fingerprint": fingerprint,
                "alert_type": alert_type,
                "severity": severity,
                "title": title,
                "description": description,
                "related_record": str(related_record),
            },
        )

        return result.lastrowid


def configure_alert_settings(
    enabled: bool,
    recipient_email: str = "",
):
    from src.assistant.services.email_service import validate_email

    if enabled and not validate_email(recipient_email):
        raise ValueError(
            "A valid alert recipient email is required."
        )

    engine = get_engine()

    with engine.begin() as conn:
        conn.execute(
            text("""
                INSERT INTO ai_alert_settings (
                    setting_id,
                    enabled,
                    recipient_email
                )
                VALUES (
                    1,
                    :enabled,
                    :recipient_email
                )
                ON DUPLICATE KEY UPDATE
                    enabled = VALUES(enabled),
                    recipient_email = VALUES(recipient_email)
            """),
            {
                "enabled": enabled,
                "recipient_email": recipient_email.strip(),
            },
        )

    return {
        "enabled": enabled,
        "recipient_email": recipient_email.strip(),
    }


def get_alert_settings():
    engine = get_engine()

    with engine.connect() as conn:
        row = conn.execute(
            text("""
                SELECT enabled, recipient_email
                FROM ai_alert_settings
                WHERE setting_id = 1
            """)
        ).mappings().first()

    if not row:
        return {
            "enabled": False,
            "recipient_email": "",
        }

    return dict(row)


def _get_table_rows(table_name):
    allowed_tables = {
        "vendors",
        "purchase_orders",
        "vendor_performance",
        "shipments",
    }

    if table_name not in allowed_tables:
        raise ValueError("Unsupported table.")

    engine = get_engine()

    with engine.connect() as conn:
        return [
            dict(row)
            for row in conn.execute(
                text(f"SELECT * FROM `{table_name}`")
            ).mappings().all()
        ]


def _first_value(row, candidates):
    for key in candidates:
        if key in row and row[key] is not None:
            return row[key]

    return None


def scan_supply_chain_alerts():
    create_alert_table()

    created_alerts = []

    # Detect overdue purchase orders.
    try:
        orders = _get_table_rows("purchase_orders")

        for order in orders:
            status = str(
                _first_value(
                    order,
                    ["status", "order_status"],
                ) or ""
            ).lower()

            due_date = _first_value(
                order,
                [
                    "original_promised_date",
                    "promised_delivery_date",
                    "expected_delivery_date",
                    "delivery_date",
                    "promised_date",
                ],
            )

            order_id = _first_value(
                order,
                ["order_id", "po_id", "id"],
            )

            if not due_date or not order_id:
                continue

            if hasattr(due_date, "date"):
                due_date = due_date.date()

            if isinstance(due_date, str):
                try:
                    due_date = datetime.fromisoformat(
                        due_date
                    ).date()
                except ValueError:
                    continue

            from datetime import date

            if (
                due_date < date.today()
                and status not in {
                    "delivered",
                    "completed",
                    "closed",
                    "cancelled",
                }
            ):
                alert_id = _save_alert(
                    "Overdue Purchase Order",
                    "High",
                    f"Purchase order {order_id} is overdue",
                    (
                        f"Purchase order {order_id} has a "
                        f"commitment date of {due_date} "
                        "and is not marked completed."
                    ),
                    order_id,
                )

                if alert_id:
                    created_alerts.append(alert_id)

    except Exception as exc:
        print("Purchase order alert scan:", str(exc))

    # Detect high-risk vendors where risk information exists.
    try:
        vendors = _get_table_rows("vendors") + _get_table_rows("vendor_performance")

        for vendor in vendors:
            risk = _first_value(
                vendor,
                [
                    "risk_level",
                    "risk_band",
                    "risk_category",
                ],
            )

            vendor_id = _first_value(
                vendor,
                ["vendor_id", "id"],
            )

            if not vendor_id or not risk:
                continue

            if str(risk).lower() in {
                "high",
                "critical",
                "very high",
            }:
                alert_id = _save_alert(
                    "High-Risk Vendor",
                    "Critical",
                    f"Vendor {vendor_id} requires attention",
                    (
                        f"Vendor {vendor_id} has a recorded "
                        f"risk classification of {risk}."
                    ),
                    vendor_id,
                )

                if alert_id:
                    created_alerts.append(alert_id)

    except Exception as exc:
        print("Vendor alert scan:", str(exc))

    return {
        "created_count": len(created_alerts),
        "alert_ids": created_alerts,
    }


def get_alerts(limit: int = 100):
    engine = get_engine()

    limit = max(1, min(limit, 500))

    with engine.connect() as conn:
        rows = conn.execute(
            text("""
                SELECT *
                FROM ai_alerts
                ORDER BY created_at DESC
                LIMIT :limit
            """),
            {"limit": limit},
        ).mappings().all()

    return [dict(row) for row in rows]


def send_pending_alert_email():
    settings = get_alert_settings()

    if not settings["enabled"]:
        return {
            "sent": False,
            "reason": "Automatic email alerts are disabled.",
        }

    if not AUTOMATIC_ALERTS_ENABLED:
        return {
            "sent": False,
            "reason": "Automatic alerts are disabled in .env.",
        }

    recipient = settings["recipient_email"]

    engine = get_engine()

    with engine.connect() as conn:
        alerts = conn.execute(
            text("""
                SELECT *
                FROM ai_alerts
                WHERE status = 'Open'
                  AND email_sent = FALSE
                ORDER BY created_at DESC
                LIMIT 20
            """)
        ).mappings().all()

    if not alerts:
        return {
            "sent": False,
            "reason": "No pending alerts.",
        }

    lines = [
        "CHAINIQ Supply Chain Alert Summary",
        "",
    ]

    for alert in alerts:
        lines.extend([
            f"Severity: {alert['severity']}",
            f"Alert: {alert['title']}",
            f"Details: {alert['description']}",
            "",
        ])

    result = send_email(
        recipient=recipient,
        subject="CHAINIQ - Supply Chain Risk Alerts",
        body="\n".join(lines),
    )

    alert_ids = [alert["alert_id"] for alert in alerts]

    with engine.begin() as conn:
        conn.execute(
            text("""
                UPDATE ai_alerts
                SET email_sent = TRUE
                WHERE alert_id IN :alert_ids
            """).bindparams(bindparam("alert_ids", expanding=True)),
            {"alert_ids": list(alert_ids)},
        )

    return {
        "sent": True,
        "recipient": recipient,
        "alert_count": len(alerts),
        "email_result": result,
    }