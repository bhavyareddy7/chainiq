import pandas as pd
import requests
import streamlit as st

API = "http://127.0.0.1:8000"

st.set_page_config(page_title="Supply Chain Risk (synthetic demo)", layout="wide")
st.title("Supply Chain and Vendor Risk Dashboard")
st.caption("All vendors, orders and updates are SYNTHETIC demo data.")

try:
    kpi = requests.get(f"{API}/analytics/delivery", timeout=10).json()
    vendors = pd.DataFrame(requests.get(f"{API}/vendors", timeout=10).json())
except requests.exceptions.ConnectionError:
    st.error("The API is not running. Start it in another terminal first.")
    st.stop()

c1, c2, c3, c4 = st.columns(4)
c1.metric("Delivered orders", kpi["delivered_orders"])
c2.metric("On-time rate (%)", kpi["on_time_rate"])
c3.metric("Open orders", kpi["open_orders"])
c4.metric("Overdue orders", kpi["overdue_orders"])

st.subheader("Vendors")
cols = ["vendor_name", "location", "category", "order_count",
        "on_time_rate", "average_delay", "risk_band", "history_confidence"]
st.dataframe(vendors[cols], use_container_width=True)