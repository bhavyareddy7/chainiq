import os
import smtplib
from email.mime.text import MIMEText
import pandas as pd
import requests


def build_alert_items(orders_df: pd.DataFrame, vendors_df: pd.DataFrame) -> list[dict]:
    alerts: list[dict] = []
    if orders_df is not None and not orders_df.empty:
        df = orders_df.copy()
        if "status" in df.columns:
            open_df = df[df["status"].astype(str).str.lower() == "open"]
            if not open_df.empty:
                df = open_df
        for _, row in df.head(5).iterrows():
            oid = row.get("order_id", "N/A")
            vid = row.get("vendor_id", "N/A")
            promised = row.get("original_promised_date", "N/A")
            eta = row.get("revised_eta") or promised
            alerts.append(
                {
                    "title": f"Order #{oid} (Vendor {vid})",
                    "detail": f"Promised {promised} -> ETA {eta}",
                    "message": f"[Supply Chain Alert] Order #{oid} (Vendor {vid}): Promised {promised}, ETA {eta}.",
                }
            )
    if not alerts and vendors_df is not None and not vendors_df.empty:
        for _, vrow in vendors_df.head(3).iterrows():
            vname = vrow.get("vendor_name", "Vendor")
            ot = vrow.get("on_time_rate", "N/A")
            alerts.append(
                {
                    "title": f"{vname}",
                    "detail": f"On-time delivery rate: {ot}%",
                    "message": f"[Supply Chain Alert] {vname} on-time rate is {ot}%.",
                }
            )
    return alerts


def send_email_alert(recipient: str, subject: str, body: str) -> tuple[bool, str]:
    host = os.getenv("SMTP_HOST", "").strip()
    port = int(os.getenv("SMTP_PORT", "587"))
    user = os.getenv("SMTP_USER", "").strip()
    password = os.getenv("SMTP_PASSWORD", "").strip()
    sender = os.getenv("SMTP_SENDER", user).strip()

    if not recipient.strip():
        return False, "Enter a recipient email address."
    if not host or not user or not password:
        return False, "Configure SMTP_HOST, SMTP_USER, and SMTP_PASSWORD in environment variables to send real emails."

    msg = MIMEText(body)
    msg["Subject"] = subject
    msg["From"] = sender
    msg["To"] = recipient.strip()

    with smtplib.SMTP(host, port, timeout=10) as server:
        server.starttls()
        server.login(user, password)
        server.sendmail(sender, [recipient.strip()], msg.as_string())
    return True, f"Email alert sent to {recipient.strip()}."


def send_whatsapp_alert(phone_or_id: str, body: str) -> tuple[bool, str]:
    webhook_url = os.getenv("WHATSAPP_WEBHOOK_URL", "").strip()
    if not phone_or_id.strip():
        return False, "Enter a WhatsApp recipient number."
    if not webhook_url:
        return False, "Configure WHATSAPP_WEBHOOK_URL in environment variables to send real WhatsApp alerts."

    resp = requests.post(
        webhook_url,
        json={"to": phone_or_id.strip(), "message": body},
        timeout=10,
    )
    resp.raise_for_status()
    return True, f"WhatsApp alert dispatched to {phone_or_id.strip()}."
