import pandas as pd
import requests
import streamlit as st

API = "http://127.0.0.1:8000"

st.set_page_config(page_title="Vendors (synthetic demo)", layout="wide")
st.title("Vendors")
st.caption("All vendors are SYNTHETIC demo data. Risk bands come from transparent rules on the metrics shown below.")

try:
    vendors = requests.get(f"{API}/vendors", timeout=10).json()
except requests.exceptions.ConnectionError:
    st.error("The API is not running. Start it in another terminal first.")
    st.stop()

names = {v["vendor_name"]: v["vendor_id"] for v in vendors}
choice = st.selectbox("Vendor", list(names))
v = requests.get(f"{API}/vendors/{names[choice]}", timeout=10).json()

st.subheader(f"{v['vendor_name']} ({v['category']}, {v['location']})")

c1, c2, c3, c4 = st.columns(4)
c1.metric("Risk band", v["risk_band"] or "n/a")
c2.metric("On-time rate (%)", v["on_time_rate"])
c3.metric("Average delay (days)", v["average_delay"])
c4.metric("Orders in period", v["order_count"])

if v["history_confidence"] == "low":
    st.warning("Low confidence: this vendor has few orders. A short history does not prove low risk or high risk.")
else:
    st.caption(f"History confidence: {v['history_confidence']}")

st.subheader("Orders")
orders = pd.DataFrame(requests.get(f"{API}/orders", params={"vendor_id": v["vendor_id"], "limit": 500}, timeout=10).json())
if orders.empty:
    st.info("No orders for this vendor.")
else:
    show = ["order_id", "quantity", "status", "original_promised_date", "latest_eta", "actual_delivery_date"]
    st.dataframe(orders[show], use_container_width=True)