from datetime import datetime
from pathlib import Path

import joblib
import pandas as pd
import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
MODEL_PATH = ROOT / "models" / "delay_model_hgb.joblib"
DATA_PATH = ROOT / "data" / "processed" / "dataco_clean.csv"

CAT = ["Shipping Mode", "Market", "Order Region", "Customer Segment", "Type",
       "Department Name", "Category Name"]

st.set_page_config(page_title="AI Predictions (public dataset)", layout="wide")
st.title("AI Predictions: late-delivery risk")
st.warning("This model was trained on the public DataCo customer-order dataset. It does NOT predict "
           "risk for the synthetic vendor orders in the other pages. Use this page to explore what "
           "the model learned. It gives an estimate, not a guarantee, and a human decides.")


@st.cache_resource
def load_model():
    return joblib.load(MODEL_PATH)


@st.cache_data
def load_options():
    df = pd.read_csv(DATA_PATH, usecols=CAT + ["Order Item Quantity", "Product Price",
                                               "Order Item Discount Rate", "Late_delivery_risk"],
                     encoding="utf-8")
    opts = {c: sorted(df[c].dropna().unique().tolist()) for c in CAT}
    defaults = {"qty": int(df["Order Item Quantity"].median()),
                "price": float(df["Product Price"].median()),
                "disc": float(df["Order Item Discount Rate"].median())}
    mode_rate = df.groupby("Shipping Mode")["Late_delivery_risk"].mean().to_dict()
    return opts, defaults, mode_rate


try:
    bundle = load_model()
    opts, defaults, mode_rate = load_options()
except FileNotFoundError as e:
    st.error(f"A required file is missing: {e.filename}. The model file and the cleaned data file "
             "are needed on this laptop (the cleaned data is git-ignored).")
    st.stop()

pipeline, features = bundle["pipeline"], bundle["features"]

st.header("1. Describe an order (at the time it is placed)")
c1, c2, c3 = st.columns(3)
mode = c1.selectbox("Shipping Mode", opts["Shipping Mode"])
market = c2.selectbox("Market", opts["Market"])
region = c3.selectbox("Order Region", opts["Order Region"])

c4, c5, c6, c7 = st.columns(4)
segment = c4.selectbox("Customer Segment", opts["Customer Segment"])
ptype = c5.selectbox("Payment Type", opts["Type"])
dept = c6.selectbox("Department Name", opts["Department Name"])
cat = c7.selectbox("Category Name", opts["Category Name"])

c8, c9, c10, c11 = st.columns(4)
qty = c8.number_input("Order Item Quantity", min_value=1, value=defaults["qty"])
price = c9.number_input("Product Price", min_value=0.0, value=defaults["price"])
disc = c10.number_input("Discount rate (0 to 1)", min_value=0.0, max_value=1.0,
                        value=defaults["disc"], step=0.01)
order_date = c11.date_input("Order date", value=datetime(2017, 10, 1).date())
hour = st.slider("Order hour (0 to 23)", 0, 23, 10)

row = pd.DataFrame([{
    "Shipping Mode": mode, "Market": market, "Order Region": region,
    "Customer Segment": segment, "Type": ptype, "Department Name": dept,
    "Category Name": cat, "Order Item Quantity": qty, "Product Price": price,
    "Order Item Discount Rate": disc, "order_month": order_date.month,
    "order_weekday": order_date.weekday(), "order_hour": hour,
}])[features]

proba = float(pipeline.predict_proba(row)[0][1])

st.header("2. Estimated risk")
m1, m2 = st.columns(2)
m1.metric("Estimated probability of late delivery", f"{proba:.0%}")
m2.metric(f"Historical late rate for {mode} (all data)", f"{mode_rate.get(mode, float('nan')):.0%}")
st.caption("The probability is an estimate from patterns in the public dataset. "
           "Shipping Mode carries almost all of the signal.")
if mode == "Same Day":
    st.info("For Same Day orders, the order hour matters in this dataset: orders placed before 12:00 "
            "were never late and orders placed from 12:00 were always late. This looks artificial.")

st.header("3. How good is the model? (test set, Sep 2017 to Jan 2018)")
st.table(pd.DataFrame(
    [["Shipping-mode baseline", 0.697, 0.886, 0.539, 0.671, 0.746],
     ["Mode + same-day noon rule", 0.725, 0.895, 0.588, 0.710, 0.774],
     ["Gradient boosting (13 features)", 0.717, 0.856, 0.607, 0.710, 0.776]],
    columns=["Model", "Accuracy", "Precision", "Recall", "F1", "ROC-AUC"]).set_index("Model"))
st.caption("Late = positive class. The gradient boosting model matches the two-rule approach "
           "(F1 0.710 for both), so the other features add no measurable signal.")

st.header("4. Limits")
st.markdown(
    "- The public dataset looks partly artificial: First Class is always late and the same-day cutoff "
    "is perfectly clean. Real supplier data would not behave this way.\n"
    "- DataCo has customer orders, not vendor purchase orders. Vendors, production updates and "
    "tracking events in this project are synthetic.\n"
    "- Only information known when the order is placed is used (no leakage).\n"
    "- Predictions are estimates, not guarantees. A human buyer decides.")