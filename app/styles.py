import streamlit as st

CUSTOM_CSS = """
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');

html, body, [class*="css"] {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
}
.stApp {
    background-color: #F8FAFC;
    color: #0F172A;
}
.block-container {
    padding-top: 0.7rem !important;
    padding-bottom: 1.2rem !important;
    padding-left: 1.1rem !important;
    padding-right: 1.1rem !important;
    max-width: 100% !important;
}
header[data-testid="stHeader"] {
    background: transparent;
    height: 0.5rem;
}
[data-testid="stSidebarNav"] {
    display: none !important;
}

/* Dark Slate Sidebar (#1E293B) */
section[data-testid="stSidebar"] {
    background-color: #1E293B !important;
    width: 252px !important;
    min-width: 252px !important;
    max-width: 252px !important;
    border-right: 1px solid #334155;
}
section[data-testid="stSidebar"] * {
    color: #E2E8F0;
}
section[data-testid="stSidebar"] .stButton > button {
    background-color: transparent;
    border: 1px solid transparent;
    color: #E2E8F0 !important;
    border-radius: 8px;
    text-align: left !important;
    justify-content: flex-start !important;
    font-size: 0.82rem;
    font-weight: 500;
    padding: 0.44rem 0.7rem;
}
section[data-testid="stSidebar"] .stButton > button:hover {
    background-color: #334155;
    color: #FFFFFF !important;
}
section[data-testid="stSidebar"] .stButton > button[kind="primary"] {
    background-color: #2563EB !important;
    border-color: #2563EB !important;
    color: #FFFFFF !important;
    font-weight: 600;
}

/* Top Navy Header (#0F172A) */
.navy-header {
    background-color: #0F172A;
    color: #FFFFFF;
    min-height: 64px;
    padding: 10px 18px;
    border-radius: 12px;
    margin-bottom: 10px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 12px;
    flex-wrap: wrap;
}
.navy-title {
    font-size: 1.02rem;
    font-weight: 700;
    color: #FFFFFF;
    line-height: 1.2;
}
.navy-sub {
    font-size: 0.74rem;
    color: #94A3B8;
}
.live-badge {
    background: #064E3B;
    color: #34D399;
    border: 1px solid #059669;
    font-size: 0.68rem;
    font-weight: 700;
    padding: 1px 7px;
    border-radius: 5px;
    margin-left: 8px;
}
.health-chip {
    background: #1E293B;
    border: 1px solid #334155;
    color: #E2E8F0;
    border-radius: 999px;
    padding: 6px 13px;
    font-size: 0.74rem;
    white-space: nowrap;
}
.user-chip {
    background: #1E293B;
    border: 1px solid #334155;
    border-radius: 10px;
    padding: 5px 11px;
    font-size: 0.75rem;
    color: #FFFFFF;
    line-height: 1.25;
}

/* Cards & Metrics */
div[data-testid="stVerticalBlockBorderWrapper"] {
    background-color: #FFFFFF;
    border: 1px solid #E2E8F0 !important;
    border-radius: 12px !important;
    box-shadow: 0 1px 4px rgba(15, 23, 42, 0.04);
}
.kpi-card {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 12px 14px;
}
.kpi-lbl {
    font-size: 0.76rem;
    font-weight: 600;
    color: #475569;
}
.kpi-num {
    font-size: 1.5rem;
    font-weight: 700;
    color: #0F172A;
    margin: 3px 0;
}
.kpi-num-red {
    font-size: 1.5rem;
    font-weight: 700;
    color: #DC2626;
    margin: 3px 0;
}
.kpi-note {
    font-size: 0.71rem;
    color: #64748B;
}

/* Risk Bars */
.risk-row {
    margin-bottom: 10px;
}
.risk-meta {
    display: flex;
    justify-content: space-between;
    font-size: 0.81rem;
    font-weight: 600;
    margin-bottom: 4px;
}
.risk-bg {
    width: 100%;
    height: 8px;
    background: #E2E8F0;
    border-radius: 999px;
    overflow: hidden;
}
.risk-bar {
    height: 100%;
    border-radius: 999px;
}

/* Chat Stream */
.u-bubble-wrap {
    display: flex;
    justify-content: flex-end;
    align-items: flex-start;
    gap: 8px;
    margin: 8px 0;
}
.u-bubble {
    background: #F1F5F9;
    border: 1px solid #CBD5E1;
    color: #0F172A;
    border-radius: 12px 12px 2px 12px;
    padding: 9px 13px;
    max-width: 82%;
    font-size: 0.84rem;
}
.b-card-wrap {
    display: flex;
    justify-content: flex-start;
    align-items: flex-start;
    gap: 8px;
    margin: 8px 0;
}
.b-card {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 12px;
    padding: 11px 13px;
    width: 100%;
    font-size: 0.84rem;
    color: #1E293B;
}
.src-pill {
    display: inline-block;
    background: #EFF6FF;
    color: #1D4ED8;
    border: 1px solid #BFDBFE;
    font-size: 0.72rem;
    font-weight: 600;
    padding: 2px 9px;
    border-radius: 6px;
    margin-bottom: 6px;
}
.act-box {
    background: #FFFFFF;
    border: 1px solid #E2E8F0;
    border-radius: 9px;
    padding: 8px 11px;
    margin-bottom: 6px;
}
.act-title {
    font-size: 0.80rem;
    font-weight: 700;
    color: #0F172A;
}
.act-sub {
    font-size: 0.72rem;
    color: #64748B;
}

/* Compact inline composer line: [ + | msg | mic | send ] */
div[data-testid="stPopover"] > button {
    border-radius: 10px !important;
    font-weight: 700 !important;
    padding: 0.42rem 0.65rem !important;
}
</style>
"""


def inject_styles():
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
