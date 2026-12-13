import pandas as pd
import requests
import streamlit as st

API = "http://127.0.0.1:8000"

st.set_page_config(page_title="Production (synthetic demo)", layout="wide")
st.title("Production Progress")
st.caption("SYNTHETIC demo data. Progress is reported by the supplier and is not independently verified.")

try:
    orders = requests.get(f"{API}/orders", params={"status": "open", "limit": 500}, timeout=10).json()
    as_of = pd.to_datetime(requests.get(f"{API}/health", timeout=10).json()["as_of"])
except requests.exceptions.ConnectionError:
    st.error("The API is not running. Start it in another terminal first.")
    st.stop()

if not orders:
    st.info("There are no open orders.")
    st.stop()

labels = {f"Order {o['order_id']} - {o['vendor_name']}": o["order_id"] for o in orders}
choice = st.selectbox("Open order", list(labels))
max_gap = st.slider("Alert if no update for this many days", 1, 14, 3)

data = requests.get(f"{API}/orders/{labels[choice]}/production-updates", timeout=10).json()
order, updates = data["order"], pd.DataFrame(data["updates"])

if updates.empty:
    st.warning("No production updates have been recorded for this order. The system cannot confirm any progress.")
    st.stop()

updates["update_date"] = pd.to_datetime(updates["update_date"])
latest = updates.iloc[-1]
ordered = int(order["quantity"])
done = int(latest["quantity_completed"])
days_since = (as_of - latest["update_date"]).days

c1, c2, c3, c4 = st.columns(4)
c1.metric("Ordered quantity", ordered)
c2.metric("Completed (latest report)", done)
c3.metric("Share completed (%)", round(100 * done / ordered, 1))
c4.metric("Latest reported status", latest["reported_status"])

if days_since >= max_gap:
    st.error(f"No update for {days_since} days (limit {max_gap}). Last update: {latest['update_date'].date()}.")
else:
    st.success(f"Last update was {days_since} days ago, within the {max_gap}-day limit.")

if pd.notna(latest["delay_reason"]) and latest["delay_reason"]:
    st.warning(f"Supplier-reported delay reason: {latest['delay_reason']}")

st.subheader("Reported quantity over time")
st.line_chart(updates.set_index("update_date")["quantity_completed"])

st.subheader("All updates")
st.dataframe(updates[["update_date", "quantity_completed", "reported_status", "delay_reason", "source"]],
             use_container_width=True)