import pandas as pd
import requests
import streamlit as st

API = "http://127.0.0.1:8000"

st.set_page_config(page_title="Purchase Orders (synthetic demo)", layout="wide")
st.title("Purchase Orders")
st.caption("All orders are SYNTHETIC demo data. Promised date, latest ETA and actual delivery are separate fields.")

try:
    vendors = requests.get(f"{API}/vendors", timeout=10).json()
except requests.exceptions.ConnectionError:
    st.error("The API is not running. Start it in another terminal first.")
    st.stop()

names = {v["vendor_name"]: v["vendor_id"] for v in vendors}
c1, c2 = st.columns(2)
status = c1.selectbox("Status", ["all", "open", "delivered"])
vendor = c2.selectbox("Vendor", ["all"] + list(names))

params = {"limit": 500}
if status != "all":
    params["status"] = status
if vendor != "all":
    params["vendor_id"] = names[vendor]

orders = pd.DataFrame(requests.get(f"{API}/orders", params=params, timeout=10).json())
if orders.empty:
    st.info("No orders match these filters.")
    st.stop()

for col in ["original_promised_date", "latest_eta", "actual_delivery_date"]:
    orders[col] = pd.to_datetime(orders[col])
orders["eta_later_than_promised"] = orders["latest_eta"] > orders["original_promised_date"]

st.write(f"{len(orders)} orders")
show = ["order_id", "vendor_name", "quantity", "status", "original_promised_date",
        "latest_eta", "actual_delivery_date", "eta_later_than_promised"]
st.dataframe(orders[show], use_container_width=True)