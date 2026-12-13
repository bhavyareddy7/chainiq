import pandas as pd
import requests
import streamlit as st

API = "http://127.0.0.1:8000"

st.set_page_config(page_title="Decision Support (synthetic demo)", layout="wide")
st.title("Decision Support")
st.caption("SYNTHETIC demo data. The system shows the evidence only. A human buyer makes the decision.")

try:
    orders = requests.get(f"{API}/orders", params={"status": "open", "limit": 500}, timeout=10).json()
except requests.exceptions.ConnectionError:
    st.error("The API is not running. Start it in another terminal first.")
    st.stop()

if not orders:
    st.info("There are no open orders.")
    st.stop()

labels = {f"Order {o['order_id']} - {o['vendor_name']}": o["order_id"] for o in orders}
choice = st.selectbox("Choose an open order", list(labels),
                      index=list(labels.values()).index(14) if 14 in labels.values() else 0)
order_id = labels[choice]

d = requests.get(f"{API}/orders/{order_id}/decision-support", timeout=10).json()
o = d["order"]
qty = o["quantity"]

# ---------- 1. The situation ----------
st.header("1. What is the situation?")
c1, c2, c3 = st.columns(3)
c1.metric("Promised date", o["original_promised_date"])
c2.metric("Latest ETA", o["latest_eta"],
          f"{o['days_vs_promised']:+d} days later" if o["days_vs_promised"] else None,
          delta_color="inverse")
c3.metric("Shipment status", o["shipment_status"])

if d["alerts"]:
    st.warning("**Alerts:** " + "  |  ".join(d["alerts"]))

# ---------- 2. Compare the options ----------
st.header("2. Compare the options")

op1 = d["option_1_continue"]
op2 = d["option_2_revised_commitment"]
op3 = d["option_3_partial_delivery"]

eta_text = f"{op1['latest_eta']} ({o['days_vs_promised']:+d} days vs promised)" \
    if o["days_vs_promised"] is not None else str(op1["latest_eta"])

table = [
    {
        "Option": f"A. Continue with {o['vendor_name']}",
        "Delivery timing": eta_text,
        "Quantity you get": f"{qty} (full order)",
        "Cost": f"{o['unit_cost']} per unit (extra cost not recorded)",
        "Vendor reliability": op1["vendor_evidence"],
    },
    {
        "Option": "B. Ask for a revised commitment",
        "Delivery timing": f"ETA on file: {op2['current_revised_eta']}. Supplier confirmation: "
                           f"{op2['supplier_confirmation_status']}",
        "Quantity you get": f"{qty} (full order)",
        "Cost": "not recorded",
        "Vendor reliability": op1["vendor_evidence"],
    },
]

if "note" in op3:
    table.append({
        "Option": "C. Ask for partial delivery",
        "Delivery timing": "unknown",
        "Quantity you get": op3["note"],
        "Cost": op3["split_shipment_cost"],
        "Vendor reliability": op1["vendor_evidence"],
    })
else:
    table.append({
        "Option": "C. Ask for partial delivery",
        "Delivery timing": f"Part now. Date for the remaining {op3['remaining_quantity']} units: not recorded",
        "Quantity you get": f"{op3['quantity_completed']} of {qty} reported complete "
                            f"(supplier report of {op3['last_update_date']}, status '{op3['reported_status']}')",
        "Cost": f"split-shipment cost {op3['split_shipment_cost']}",
        "Vendor reliability": op1["vendor_evidence"],
    })

for i, a in enumerate(d["option_4_alternatives"]):
    table.append({
        "Option": f"D{i + 1}. Use {a['vendor_name']}",
        "Delivery timing": f"Lead time {a['estimated_lead_time_days']} days",
        "Quantity you get": f"{a['available_quantity']} of {qty} ({a['share_of_order_pct']}%)",
        "Cost": f"{a['quoted_unit_cost']} per unit (total {a['quoted_cost']:,.0f})",
        "Vendor reliability": a["reliability"],
    })

st.table(pd.DataFrame(table).set_index("Option"))
st.caption("Costs for options A to C are 'not recorded' because the data has no figures for them. "
           "Alternative quotes are synthetic. Production progress is reported by the supplier and is not independently verified.")

# ---------- 3. Decision ----------
st.header("3. Record the buyer's decision")
st.caption("The system does not recommend anything. Choose what the buyer decided.")

option_names = [row["Option"] for row in table]
with st.form("decision"):
    picked = st.selectbox("Option chosen", option_names)
    reason = st.text_input("Reason (short)", max_chars=120)
    go = st.form_submit_button("Save decision")

if go:
    text_in = f"{picked}: {reason}".strip(": ")[:200]
    r = requests.post(f"{API}/orders/{order_id}/decisions",
                      json={"employee_decision": text_in}, timeout=10)
    if r.status_code == 201:
        st.success(f"Decision saved (id {r.json()['decision_id']}).")
    else:
        st.error("Could not save: " + str(r.json().get("detail", "invalid input")))