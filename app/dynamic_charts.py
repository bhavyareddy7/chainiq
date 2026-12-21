import re
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st


def detect_dashboard_request(question: str) -> bool:
    q = (question or "").lower()
    return any(
        w in q
        for w in [
            "dashboard",
            "chart",
            "graph",
            "boxplot",
            "box plot",
            "plot",
            "high risk",
            "high-risk",
            "order 14",
            "order #14",
            "po-14",
            "2026",
        ]
    )


def choose_chart_type(question: str, df: pd.DataFrame) -> str:
    q = (question or "").lower()
    if "box" in q:
        return "box"
    if "line" in q or "trend" in q or "time" in q or "2026" in q:
        return "line"
    if "pie" in q or "donut" in q or "share" in q or "status" in q:
        return "pie"
    if df is not None and not df.empty and len(df.columns) >= 2:
        return "bar"
    return "table"


def render_smart_dashboard(
    question: str,
    kpi: dict,
    vendors_df: pd.DataFrame,
    orders_df: pd.DataFrame,
    focused_order: dict | None = None,
):
    st.markdown("#### Generated Supply Chain Dashboard (SYNTHETIC Demo)")

    c1, c2, c3 = st.columns(3)
    total_ord = int(kpi.get("delivered_orders", 0)) + int(kpi.get("open_orders", 0))
    overdue_ord = int(kpi.get("overdue_orders", 0))
    ot_rate = kpi.get("on_time_rate", "N/A")

    c1.markdown(
        f'<div class="kpi-card"><div class="kpi-lbl">Total Orders</div><div class="kpi-num">{total_ord}</div><div class="kpi-note">{kpi.get("open_orders", 0)} open</div></div>',
        unsafe_allow_html=True,
    )
    c2.markdown(
        f'<div class="kpi-card"><div class="kpi-lbl">Overdue / High-Risk</div><div class="kpi-num-red">{overdue_ord}</div><div class="kpi-note">Past promised date</div></div>',
        unsafe_allow_html=True,
    )
    c3.markdown(
        f'<div class="kpi-card"><div class="kpi-lbl">On-Time Rate</div><div class="kpi-num">{ot_rate}%</div><div class="kpi-note">{kpi.get("delivered_orders", 0)} delivered</div></div>',
        unsafe_allow_html=True,
    )

    working_df = orders_df.copy() if (orders_df is not None and not orders_df.empty) else pd.DataFrame()
    v_df = vendors_df.copy() if (vendors_df is not None and not vendors_df.empty) else pd.DataFrame()

    oid_match = re.search(r"\b(?:order\s*#?|po-?)(\d+)\b", (question or "").lower())
    if oid_match:
        target_oid = int(oid_match.group(1))
        if not working_df.empty and "order_id" in working_df.columns:
            matched_df = working_df[pd.to_numeric(working_df["order_id"], errors="coerce") == target_oid]
            if not matched_df.empty:
                working_df = matched_df
        if working_df.empty and isinstance(focused_order, dict) and focused_order:
            working_df = pd.DataFrame([focused_order])

    chart_kind = choose_chart_type(question, working_df if not working_df.empty else v_df)

    if chart_kind == "box":
        num_cols = [c for c in working_df.select_dtypes(include="number").columns if "id" not in c.lower()]
        if not working_df.empty and num_cols:
            y_col = num_cols[0]
            x_col = "status" if "status" in working_df.columns else ("vendor_id" if "vendor_id" in working_df.columns else None)
            fig = px.box(working_df, x=x_col, y=y_col, title=f"Box Plot: {y_col} Distribution")
            fig.update_layout(height=250, margin=dict(l=10, r=10, t=40, b=20))
            st.plotly_chart(fig, use_container_width=True)
        elif not v_df.empty and "on_time_rate" in v_df.columns:
            v_df["on_time_rate"] = pd.to_numeric(v_df["on_time_rate"], errors="coerce")
            fig = px.box(v_df, y="on_time_rate", title="Box Plot: Vendor On-Time Rate (%)")
            fig.update_layout(height=250, margin=dict(l=10, r=10, t=40, b=20))
            st.plotly_chart(fig, use_container_width=True)

    elif chart_kind == "pie" and not working_df.empty and "status" in working_df.columns:
        status_counts = working_df["status"].astype(str).value_counts().reset_index()
        status_counts.columns = ["status", "count"]
        fig = px.pie(status_counts, names="status", values="count", hole=0.45, title="Orders by Status")
        fig.update_layout(height=250, margin=dict(l=10, r=10, t=40, b=20))
        st.plotly_chart(fig, use_container_width=True)

    elif chart_kind == "line" and not working_df.empty:
        date_col = next(
            (c for c in ["order_date", "original_promised_date", "revised_eta"] if c in working_df.columns),
            None,
        )
        num_cols = [c for c in working_df.select_dtypes(include="number").columns if "id" not in c.lower()]
        if len(working_df) > 1 and date_col and num_cols:
            line_df = working_df.dropna(subset=[date_col]).sort_values(date_col).head(25)
            fig = px.line(line_df, x=date_col, y=num_cols[0], markers=True, title=f"Trend: {num_cols[0]} over {date_col}")
            fig.update_layout(height=250, margin=dict(l=10, r=10, t=40, b=20))
            st.plotly_chart(fig, use_container_width=True)
        elif num_cols:
            row_vals = working_df.iloc[0][num_cols].dropna()
            chart_frame = pd.DataFrame(
                {"metric": row_vals.index.astype(str), "value": pd.to_numeric(row_vals.values, errors="coerce")}
            ).dropna()
            oid_label = working_df.iloc[0].get("order_id", "")
            fig = px.line(
                chart_frame,
                x="metric",
                y="value",
                markers=True,
                title=f"Order #{oid_label} Numeric Metrics Line Chart",
            )
            fig.update_layout(height=250, margin=dict(l=10, r=10, t=40, b=20))
            st.plotly_chart(fig, use_container_width=True)

    if not v_df.empty and "on_time_rate" in v_df.columns:
        v_df["on_time_rate"] = pd.to_numeric(v_df["on_time_rate"], errors="coerce").fillna(0)
        v_df["delay_risk"] = v_df["on_time_rate"].apply(lambda r: max(5, min(98, int(round(100 - r)))))
        v_show = v_df.sort_values("delay_risk", ascending=True).tail(5)
        bar_colors = ["#EF4444" if x >= 65 else ("#F59E0B" if x >= 40 else "#22C55E") for x in v_show["delay_risk"]]
        fig = go.Figure(
            go.Bar(
                x=v_show["delay_risk"],
                y=v_show["vendor_name"] if "vendor_name" in v_show.columns else v_show.index.astype(str),
                orientation="h",
                marker_color=bar_colors,
                text=[f"{x}%" for x in v_show["delay_risk"]],
                textposition="outside",
            )
        )
        fig.update_layout(
            title="Vendor Delay Exposure (%)",
            xaxis=dict(range=[0, 108]),
            height=220,
            margin=dict(l=10, r=25, t=36, b=20),
        )
        st.plotly_chart(fig, use_container_width=True)

    if not working_df.empty:
        st.dataframe(working_df.head(6), use_container_width=True, hide_index=True)