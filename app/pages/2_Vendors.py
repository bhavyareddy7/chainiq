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

    
# --- Why this band, and the rules behind it ---
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "src" / "analytics"))
import vendor_risk as vr

if v["risk_band"]:
    rate, delay = float(v["on_time_rate"]), float(v["average_delay"])
    why = []
    if v["risk_band"] == "High":
        if rate < vr.HIGH_ON_TIME_BELOW:
            why.append(f"on-time rate {rate}% is below {vr.HIGH_ON_TIME_BELOW}%")
        if delay > vr.HIGH_DELAY_ABOVE:
            why.append(f"average delay {delay} days is above {vr.HIGH_DELAY_ABOVE} days")
    elif v["risk_band"] == "Medium":
        if rate < vr.MEDIUM_ON_TIME_BELOW:
            why.append(f"on-time rate {rate}% is below {vr.MEDIUM_ON_TIME_BELOW}%")
        if delay > vr.MEDIUM_DELAY_ABOVE:
            why.append(f"average delay {delay} days is above {vr.MEDIUM_DELAY_ABOVE} days")
    else:
        why.append("on-time rate and average delay are both within the Low-risk limits")
    st.info(f"Why {v['risk_band']}: " + " and ".join(why) + ".")

with st.expander("How the risk band is decided"):
    st.markdown(
        f"- **High:** on-time rate below {vr.HIGH_ON_TIME_BELOW}% or average delay above {vr.HIGH_DELAY_ABOVE} days\n"
        f"- **Medium:** on-time rate below {vr.MEDIUM_ON_TIME_BELOW}% or average delay above {vr.MEDIUM_DELAY_ABOVE} days\n"
        f"- **Low:** neither of the above\n"
        f"- **History confidence:** low under {vr.LOW_CONFIDENCE_BELOW} orders, "
        f"medium under {vr.MEDIUM_CONFIDENCE_BELOW}, high from {vr.MEDIUM_CONFIDENCE_BELOW}\n\n"
        "A short history means low confidence, not automatically low risk. "
        "These thresholds are project rules, not industry standards."
    )