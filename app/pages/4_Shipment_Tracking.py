import pandas as pd
import requests
import streamlit as st

API = "http://127.0.0.1:8000"

st.set_page_config(page_title="Shipment Tracking (synthetic demo)", layout="wide")
st.title("Shipment Tracking")
st.caption("SYNTHETIC demo data. These are recorded events from the supplier, carrier or manual entry. "
           "This is not live GPS tracking.")

try:
    orders = requests.get(f"{API}/orders", params={"limit": 500}, timeout=10).json()
except requests.exceptions.ConnectionError:
    st.error("The API is not running. Start it in another terminal first.")
    st.stop()

labels = {f"Order {o['order_id']} - {o['vendor_name']} ({o['status']})": o["order_id"] for o in orders}
choice = st.selectbox("Order", list(labels))
order = next(o for o in orders if o["order_id"] == labels[choice])

data = requests.get(f"{API}/orders/{labels[choice]}/shipment", timeout=10).json()
if not data["shipment"]:
    st.warning("No shipment record exists for this order. The system cannot confirm any shipment status.")
    st.stop()

c1, c2, c3 = st.columns(3)
c1.metric("Original promised date", str(order["original_promised_date"]))
c2.metric("Latest ETA", str(data["shipment"].get("latest_eta")))
c3.metric("Actual delivery", str(order["actual_delivery_date"]) if order["actual_delivery_date"] else "not delivered")

if data["shipment"].get("latest_eta") and data["shipment"]["latest_eta"] > str(order["original_promised_date"]):
    st.warning("The latest ETA is later than the original promised date.")

st.subheader("Shipment record")
st.json(data["shipment"])

st.subheader("Timestamped events")
events = pd.DataFrame(data["events"])
if events.empty:
    st.info("No tracking events have been recorded for this shipment.")
else:
    st.dataframe(events, use_container_width=True)
    st.caption(f"Latest event: {events.iloc[-1]['event_name']} at {events.iloc[-1]['event_timestamp']} "
               f"(source: {events.iloc[-1]['event_source']})")


               # --- Record a new tracking event (manual entry) ---
from datetime import datetime

st.subheader("Record a new tracking event")
st.caption("Saved with source 'manual entry'. In this demo database all records stay marked as synthetic.")
EVENTS = ["Processing", "Ready for dispatch", "Dispatched", "In transit", "Delivered"]

with st.form("new_event"):
    f1, f2, f3 = st.columns(3)
    event_name = f1.selectbox("Event", EVENTS)
    event_date = f2.date_input("Date", value=datetime.now().date())
    event_time = f3.time_input("Time", value=datetime.now().time().replace(second=0, microsecond=0))
    notes = st.text_input("Notes (optional)", max_chars=200)
    submitted = st.form_submit_button("Save event")

if submitted:
    payload = {
        "event_name": event_name,
        "event_timestamp": datetime.combine(event_date, event_time).isoformat(),
        "event_source": "manual entry",
        "notes": notes or None,
    }
    r = requests.post(f"{API}/shipments/{data['shipment']['shipment_id']}/events", json=payload, timeout=10)
    if r.status_code == 201:
        st.toast(f"Saved event {r.json()['event_id']}")
        st.rerun()
    else:
        st.error(r.json().get("detail", "Could not save the event."))