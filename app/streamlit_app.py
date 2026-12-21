import base64
import html
import io
import os
import re
import sys
import tempfile
import uuid
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests
import streamlit as st

ROOT_DIR = Path(__file__).resolve().parents[1]
CHATBOT_DIR = ROOT_DIR / "src" / "chatbot"
for p in (str(ROOT_DIR), str(CHATBOT_DIR), str(Path(__file__).resolve().parent)):
    if p not in sys.path:
        sys.path.insert(0, p)

from alerts import build_alert_items, send_email_alert, send_whatsapp_alert
from assistant import gather_evidence, has_any_evidence
from dynamic_charts import detect_dashboard_request, render_smart_dashboard
from ollama_answer import OLLAMA_BASE_URL, OLLAMA_MODEL, REFUSAL, ask_ollama, evidence_text
from rag_index import build_index
from styles import inject_styles

API = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
VISION_MODEL = os.getenv("OLLAMA_VISION_MODEL", "qwen2.5vl:3b")
IMAGE_EXTS = {".png", ".jpg", ".jpeg", ".webp"}
DOC_EXTS = {".pdf", ".txt", ".csv", ".doc", ".docx"}

st.set_page_config(
    page_title="AI Supply Chain & Vendor Risk Intelligence System",
    page_icon="SC",
    layout="wide",
    initial_sidebar_state="expanded",
)
inject_styles()

st.markdown(
    """
    <style>
    .block-container {
        padding-top: 2.25rem !important;
        padding-bottom: 1.25rem !important;
    }
    [data-testid="stSidebar"] .stButton > button,
    .stButton > button,
    .stFormSubmitButton > button {
        color: #F8FAFC !important;
    }
    .stButton > button[kind="secondary"] {
        background-color: #1E293B !important;
        border: 1px solid #334155 !important;
        color: #E2E8F0 !important;
    }
    .stButton > button[kind="secondary"]:hover {
        background-color: #334155 !important;
        color: #FFFFFF !important;
    }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_resource(show_spinner=False)
def get_policy_index():
    return build_index()


@st.cache_resource(show_spinner=False)
def get_whisper():
    try:
        from faster_whisper import WhisperModel

        return WhisperModel("base", device="cpu", compute_type="int8")
    except Exception:
        return None


@st.cache_data(ttl=25, show_spinner=False)
def fetch_workspace_data():
    kpi = {}
    vendors_df = pd.DataFrame()
    orders_df = pd.DataFrame()
    try:
        r_kpi = requests.get(f"{API}/analytics/delivery", timeout=4)
        if r_kpi.ok:
            kpi = r_kpi.json()
        r_v = requests.get(f"{API}/vendors", timeout=4)
        if r_v.ok:
            vendors_df = pd.DataFrame(r_v.json())
        r_o = requests.get(f"{API}/orders", params={"limit": 200}, timeout=4)
        if r_o.ok:
            orders_df = pd.DataFrame(r_o.json())
    except requests.RequestException:
        pass
    return kpi, vendors_df, orders_df


def fetch_order_by_id(oid: int) -> dict | None:
    try:
        resp = requests.get(f"{API}/orders/{oid}", timeout=4)
        if resp.ok and isinstance(resp.json(), dict):
            return resp.json()
    except requests.RequestException:
        pass
    return None


def get_specific_order_evidence(question: str, orders_df: pd.DataFrame) -> tuple[list[dict], dict | None]:
    match = re.search(r"\b(?:order\s*#?|po-?)(\d+)\b", (question or "").lower())
    if not match:
        return [], None
    oid = int(match.group(1))

    detail = fetch_order_by_id(oid)
    if detail:
        return [detail], detail

    if orders_df is not None and not orders_df.empty and "order_id" in orders_df.columns:
        rows = orders_df[pd.to_numeric(orders_df["order_id"], errors="coerce") == oid]
        if not rows.empty:
            recs = rows.to_dict(orient="records")
            return recs, recs[0]
    return [], None


def ollama_is_up() -> bool:
    try:
        return requests.get(f"{OLLAMA_BASE_URL}/api/tags", timeout=1.5).status_code == 200
    except requests.RequestException:
        return False


def read_uploaded_doc(f) -> str:
    ext = Path(f.name).suffix.lower()
    raw = f.getvalue()
    if ext in {".txt", ".csv"}:
        return raw.decode("utf-8", errors="replace")
    if ext == ".pdf":
        from pypdf import PdfReader

        reader = PdfReader(io.BytesIO(raw))
        return "\n".join(page.extract_text() or "" for page in reader.pages)
    if ext == ".docx":
        try:
            import docx

            doc = docx.Document(io.BytesIO(raw))
            return "\n".join(p.text for p in doc.paragraphs if p.text.strip())
        except Exception:
            return ""
    return ""


def speech_to_text(audio_bytes: bytes) -> str:
    model = get_whisper()
    if model is None:
        return ""
    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as tf:
            tf.write(audio_bytes)
            tmp_path = tf.name
        segs, _ = model.transcribe(tmp_path)
        return " ".join(s.text for s in segs).strip()
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)


def ask_vision(question: str, images: list[bytes], ev: dict, doc_ctx: str) -> str:
    b64_imgs = [base64.b64encode(b).decode("utf-8") for b in images]
    ev_txt = evidence_text(ev)
    parts = []
    if ev_txt.strip():
        parts.append(f"EVIDENCE:\n{ev_txt}")
    if doc_ctx.strip():
        parts.append(f"FILE:\n{doc_ctx[:3500]}")
    ctx = "\n\n".join(parts) if parts else "No database or policy evidence attached."

    resp = requests.post(
        f"{OLLAMA_BASE_URL}/api/chat",
        json={
            "model": VISION_MODEL,
            "stream": False,
            "options": {"temperature": 0.1},
            "messages": [
                {
                    "role": "system",
                    "content": "You are a supply-chain assistant for a SYNTHETIC demo. Describe visible items, text, or defects and never invent facts.",
                },
                {"role": "user", "content": f"Question: {question}\n\n{ctx}", "images": b64_imgs},
            ],
        },
        timeout=180,
    )
    resp.raise_for_status()
    return (resp.json().get("message") or {}).get("content", "").strip() or REFUSAL


def make_decision_cards(question: str, ev: dict, vendors_df: pd.DataFrame) -> list[dict]:
    q = (question or "").lower()
    matched = any(k in q for k in ["delay", "overdue", "high-risk", "high risk", "order", "vendor", "late"]) or any(
        bool(r) for _, r in ev.get("sql", [])
    )
    if not matched:
        return []

    backup = "Alternate Vendor"
    rate_txt = "94%"
    if not vendors_df.empty and "on_time_rate" in vendors_df.columns:
        top = vendors_df.sort_values("on_time_rate", ascending=False).iloc[0]
        backup = str(top.get("vendor_name", backup))
        rate_txt = f"{float(pd.to_numeric(top.get('on_time_rate', 94), errors='coerce') or 94):.0f}%"

    return [
        {
            "title": "Wait on Primary Vendor",
            "sub": "Request revised ETA & monitor SLA",
            "btn": "Request Revised Commitment",
            "code": "REQUEST_REVISED_COMMITMENT",
        },
        {
            "title": "Partial Delivery Split",
            "sub": "Receive ready units now; split balance",
            "btn": "Initiate Split PO",
            "code": "INITIATE_SPLIT_PO",
        },
        {
            "title": f"Switch to {backup}",
            "sub": f"Backup option - On-time {rate_txt}",
            "btn": "View Quote & Switch",
            "code": "VIEW_QUOTE_AND_SWITCH",
        },
    ]


if "active_page" not in st.session_state:
    st.session_state.active_page = "AI Assistant & Chat"
if "bell_open" not in st.session_state:
    st.session_state.bell_open = False
if "decisions" not in st.session_state:
    st.session_state.decisions = []
if "threads" not in st.session_state:
    st.session_state.threads = {
        "t1": {"title": "Order #14 Vendor 02 Delay", "messages": [], "doc_ctx": ""},
        "t2": {"title": "Q4 Late-Delivery Assessment", "messages": [], "doc_ctx": ""},
        "t3": {"title": "Vendor Alternate Quote", "messages": [], "doc_ctx": ""},
        "t4": {"title": "Force Majeure Policy Review", "messages": [], "doc_ctx": ""},
    }
    st.session_state.current_tid = "t1"
if "quick_q" not in st.session_state:
    st.session_state.quick_q = ""

curr_thread = st.session_state.threads[st.session_state.current_tid]
curr_thread.setdefault("doc_ctx", "")

kpi_data, vendors_df, orders_df = fetch_workspace_data()
embedder, faiss_index, policy_chunks = get_policy_index()
ollama_up = ollama_is_up()

total_orders = int(kpi_data.get("delivered_orders", 0)) + int(kpi_data.get("open_orders", 0))
overdue_orders = int(kpi_data.get("overdue_orders", 0))
on_time_pct = kpi_data.get("on_time_rate", 0.0)
alert_list = build_alert_items(orders_df, vendors_df)

with st.sidebar:
    pages = [
        ("Overview & Risk Dashboard", "[01]"),
        ("Purchase Orders", "[02]"),
        ("Vendor Risk", "[03]"),
        ("AI Assistant & Chat", "[04]"),
        ("Decision Scenarios", "[05]"),
        ("Policy RAG Library", "[06]"),
    ]
    for pname, tag in pages:
        suffix = f" [{overdue_orders} Alert]" if pname == "Purchase Orders" else ""
        is_sel = st.session_state.active_page == pname
        if st.button(
            f"{tag} {pname}{suffix}",
            key=f"sb_nav_{pname}",
            type="primary" if is_sel else "secondary",
            use_container_width=True,
        ):
            st.session_state.active_page = pname
            st.rerun()

    st.divider()
    st.markdown("**CHAT HISTORY**")
    if st.button("+ New Risk Assessment", key="sb_new_chat", use_container_width=True):
        nid = uuid.uuid4().hex[:6]
        st.session_state.threads[nid] = {
            "title": f"Assessment #{len(st.session_state.threads) + 1}",
            "messages": [],
            "doc_ctx": "",
        }
        st.session_state.current_tid = nid
        st.session_state.active_page = "AI Assistant & Chat"
        st.rerun()

    for tid, th in list(st.session_state.threads.items()):
        label = th["title"] if len(th["title"]) <= 24 else th["title"][:22] + "..."
        prefix = "> " if tid == st.session_state.current_tid else "- "
        if st.button(f"{prefix}{label}", key=f"sb_th_{tid}", use_container_width=True):
            st.session_state.current_tid = tid
            st.session_state.active_page = "AI Assistant & Chat"
            st.rerun()

    st.divider()
    st.caption("User ID: procurement_admin_01")

hdr_left, hdr_bell = st.columns([8.5, 1.5])
with hdr_left:
    st.markdown(
        f"""
        <div class="navy-header">
            <div style="display:flex;align-items:center;gap:10px;">
                <div style="font-size:1.15rem;font-weight:700;color:#38BDF8;">SC</div>
                <div>
                    <div class="navy-title">
                        AI SUPPLY CHAIN &amp; VENDOR RISK INTELLIGENCE SYSTEM
                        <span class="live-badge">SYNTHETIC v1.0 &bull; Live</span>
                    </div>
                    <div class="navy-sub">Monitor Orders &bull; Predict Delivery Delays &bull; Compare Options &bull; Ask Grounded AI</div>
                </div>
            </div>
            <div class="health-chip">
                <span style="color:#22C55E;">&#9679;</span> MySQL &bull; FAISS ({len(policy_chunks)}) &bull; Ollama ({OLLAMA_MODEL}): {"Active" if ollama_up else "Offline"}
            </div>
            <div style="display:flex;align-items:center;gap:8px;">
                <div class="health-chip">Global Ops</div>
                <div class="user-chip">
                    <strong>Bhavya</strong>
                    <div style="font-size:0.67rem;color:#94A3B8;">Procurement Admin</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
with hdr_bell:
    st.markdown("<div style='height:12px;'></div>", unsafe_allow_html=True)
    if st.button(f"Alerts ({len(alert_list)})", key="top_bell_btn", use_container_width=True):
        st.session_state.bell_open = not st.session_state.bell_open
        st.rerun()

search_q = st.text_input(
    "Global search",
    placeholder="Search POs, vendors, policies...",
    label_visibility="collapsed",
)

if st.session_state.bell_open:
    with st.container(border=True):
        b_top1, b_top2 = st.columns([5, 1])
        b_top1.markdown("**Active Supply Chain Alerts & Email / WhatsApp Dispatch (SYNTHETIC Demo)**")
        if b_top2.button("Close", key="close_bell_btn", use_container_width=True):
            st.session_state.bell_open = False
            st.rerun()

        if alert_list:
            for item in alert_list:
                st.markdown(f"- **{html.escape(item['title'])}**: {html.escape(item['detail'])}")
            default_alert_msg = "\n".join(a["message"] for a in alert_list[:3])
        else:
            default_alert_msg = "[Supply Chain Alert] No active overdue order rows found."
            st.info("No order alerts available right now.")

        ch_col1, ch_col2 = st.columns(2)
        with ch_col1:
            email_to = st.text_input("Alert Email Address", placeholder="buyer@example.com", key="alert_email_to")
            if st.button("Send Email Alert", key="send_email_alert_btn", use_container_width=True):
                ok, info = send_email_alert(email_to, "Supply Chain Risk Alert", default_alert_msg)
                (st.success if ok else st.warning)(info)
        with ch_col2:
            wa_to = st.text_input("Alert WhatsApp Number", placeholder="+91XXXXXXXXXX", key="alert_wa_to")
            if st.button("Send WhatsApp Alert", key="send_wa_alert_btn", use_container_width=True):
                ok, info = send_whatsapp_alert(wa_to, default_alert_msg)
                (st.success if ok else st.warning)(info)

page = st.session_state.active_page

if page != "AI Assistant & Chat":
    with st.container(border=True):
        top_p1, top_p2 = st.columns([5, 1.2])
        top_p1.subheader(page)
        if top_p2.button("Chat View", key="return_chat_btn", use_container_width=True):
            st.session_state.active_page = "AI Assistant & Chat"
            st.rerun()
        st.caption("SYNTHETIC demo records. Human buyer makes final operational decisions.")

        if page == "Overview & Risk Dashboard":
            render_smart_dashboard("2026 supply chain dashboard", kpi_data, vendors_df, orders_df)
        elif page == "Purchase Orders":
            if not orders_df.empty:
                st.dataframe(orders_df, use_container_width=True, hide_index=True)
            else:
                st.info("No purchase order records returned from /orders.")
        elif page == "Vendor Risk":
            if not vendors_df.empty:
                st.dataframe(vendors_df, use_container_width=True, hide_index=True)
            else:
                st.info("No vendor records returned from /vendors.")
        elif page == "Decision Scenarios":
            if st.session_state.decisions:
                for d in reversed(st.session_state.decisions):
                    st.success(f"{d['label']} ({d['code']}) - {d['user']} @ {d['time']}")
            else:
                st.info("No decisions logged yet.")
        elif page == "Policy RAG Library":
            st.write(f"Indexed policy chunks: **{len(policy_chunks)}**")
            for ch in policy_chunks[:8]:
                st.markdown(f"**{html.escape(str(ch.get('doc_id', '')))} - {html.escape(str(ch.get('section', '')))}**")
                st.caption(str(ch.get("text", ""))[:360])
else:
    mon_col, chat_col = st.columns([1.22, 1.0], gap="medium")

    with mon_col:
        with st.container(border=True):
            st.markdown("#### 2026 High-Risk Supply Chain Monitor")
            st.caption("Real-time operational monitoring & late-delivery risk overview (SYNTHETIC demo records)")

            m1, m2, m3 = st.columns(3)
            m1.markdown(
                f'<div class="kpi-card"><div class="kpi-lbl">Active Orders</div><div class="kpi-num">{total_orders}</div><div class="kpi-note">Across {len(vendors_df)} demo vendors</div></div>',
                unsafe_allow_html=True,
            )
            m2.markdown(
                f'<div class="kpi-card"><div class="kpi-lbl">High-Risk Delays</div><div class="kpi-num-red">{overdue_orders} Orders</div><div class="kpi-note">Past original promised date</div></div>',
                unsafe_allow_html=True,
            )
            m3.markdown(
                f'<div class="kpi-card"><div class="kpi-lbl">On-Time Delivery Rate</div><div class="kpi-num">{on_time_pct}%</div><div class="kpi-note">{kpi_data.get("delivered_orders", 0)} delivered orders</div></div>',
                unsafe_allow_html=True,
            )

            st.markdown("##### Vendor Delay Risk (2026)")
            if not vendors_df.empty and "on_time_rate" in vendors_df.columns:
                v_sub = vendors_df.copy()
                v_sub["on_time_rate"] = pd.to_numeric(v_sub["on_time_rate"], errors="coerce").fillna(0)
                if search_q.strip():
                    filt = v_sub.apply(lambda r: search_q.lower() in str(r.to_dict()).lower(), axis=1)
                    if filt.any():
                        v_sub = v_sub[filt]
                for _, vr in v_sub.sort_values("on_time_rate", ascending=True).head(4).iterrows():
                    vname = vr.get("vendor_name", f"Vendor {vr.get('vendor_id', '')}")
                    vcat = vr.get("category", "")
                    risk_val = max(6, min(96, int(round(100 - float(vr["on_time_rate"])))))
                    if risk_val >= 65:
                        col, tag = "#EF4444", f"{risk_val}% - Delay Likely"
                    elif risk_val >= 40:
                        col, tag = "#F59E0B", f"{risk_val}% - Moderate Risk"
                    else:
                        col, tag = "#22C55E", f"{risk_val}% - Low Risk"

                    st.markdown(
                        f"""
                        <div class="risk-row">
                            <div class="risk-meta">
                                <span>{html.escape(str(vname))} <span style="color:#64748B;font-weight:400;">({html.escape(str(vcat))})</span></span>
                                <span style="color:{col};">{tag}</span>
                            </div>
                            <div class="risk-bg"><div class="risk-bar" style="width:{risk_val}%;background:{col};"></div></div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

            st.markdown("##### Flagged High-Risk Orders")
            if not orders_df.empty:
                o_sub = orders_df.copy()
                if search_q.strip():
                    filt_o = o_sub.apply(lambda r: search_q.lower() in str(r.to_dict()).lower(), axis=1)
                    if filt_o.any():
                        o_sub = o_sub[filt_o]
                open_rows = o_sub[o_sub["status"].astype(str).str.lower() == "open"] if "status" in o_sub.columns else o_sub
                show_rows = (open_rows if not open_rows.empty else o_sub).head(4)
                cols = [c for c in ["order_id", "vendor_id", "original_promised_date", "revised_eta", "status"] if c in show_rows.columns]
                st.dataframe(show_rows[cols or show_rows.columns], use_container_width=True, hide_index=True)

    with chat_col:
        with st.container(border=True):
            st.markdown("#### Grounded AI Supply Chain Assistant")
            st.caption(f"Answers grounded in MySQL records & procurement policy documents ({OLLAMA_MODEL})")

            stream_area = st.container(height=360, border=False)
            with stream_area:
                if not curr_thread["messages"]:
                    st.markdown(
                        """
                        <div class="b-card-wrap">
                            <div class="b-card">
                                <span class="src-pill">Sources: MySQL Order Records &bull; FAISS Policy RAG</span><br>
                                Ask about order 14, vendor performance, or policy rules - or ask to generate a dashboard.
                            </div>
                        </div>
                        """,
                        unsafe_allow_html=True,
                    )

                for m_idx, m in enumerate(curr_thread["messages"]):
                    if m["role"] == "user":
                        st.markdown(
                            f"""
                            <div class="u-bubble-wrap">
                                <div class="u-bubble">{html.escape(m['content'])}</div>
                            </div>
                            """,
                            unsafe_allow_html=True,
                        )
                        for img_b, img_n in m.get("images", []):
                            st.image(img_b, caption=img_n, width=180)
                    else:
                        src_html = f'<span class="src-pill">Sources: {html.escape(m["sources"])}</span><br>' if m.get("sources") else ""
                        st.markdown(
                            f'<div class="b-card-wrap"><div class="b-card">{src_html}{html.escape(m["content"])}</div></div>',
                            unsafe_allow_html=True,
                        )
                        if m.get("is_dashboard"):
                            render_smart_dashboard(
                                m.get("prompt", ""),
                                kpi_data,
                                vendors_df,
                                orders_df,
                                m.get("focused_order"),
                            )

                        for d_idx, dc in enumerate(m.get("cards", [])):
                            left_c, right_c = st.columns([1.45, 1.0])
                            left_c.markdown(
                                f'<div class="act-box"><div class="act-title">{html.escape(dc["title"])}</div><div class="act-sub">{html.escape(dc["sub"])}</div></div>',
                                unsafe_allow_html=True,
                            )
                            if right_c.button(dc["btn"], key=f"dec_{st.session_state.current_tid}_{m_idx}_{d_idx}", use_container_width=True):
                                ts = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                                st.session_state.decisions.append(
                                    {"time": ts, "user": "procurement_admin_01", "label": dc["title"], "code": dc["code"]}
                                )
                                curr_thread["messages"].append(
                                    {
                                        "role": "assistant",
                                        "sources": "Buyer Decision Log",
                                        "content": f"Recorded decision: {dc['title']} [{dc['code']}] by procurement_admin_01 at {ts}.",
                                    }
                                )
                                st.rerun()

            with st.form(key=f"inline_bar_{st.session_state.current_tid}", clear_on_submit=True):
                c_plus, c_txt, c_mic, c_send = st.columns([0.85, 3.1, 0.85, 0.95])
                with c_plus:
                    with st.popover("+ File", help="Attach CSV, PDF, DOC, DOCX, or image"):
                        up_files = st.file_uploader(
                            "Upload files",
                            type=["csv", "pdf", "doc", "docx", "png", "jpg", "jpeg", "webp"],
                            accept_multiple_files=True,
                            label_visibility="collapsed",
                        )
                with c_txt:
                    msg_box = st.text_input(
                        "Message",
                        placeholder="Ask about vendors, POs, shipment tracking, or policy documents...",
                        label_visibility="collapsed",
                    )
                with c_mic:
                    with st.popover("Voice", help="Record voice note"):
                        mic_box = st.audio_input("Voice input", label_visibility="collapsed")
                with c_send:
                    go_btn = st.form_submit_button("Send", type="primary", use_container_width=True)

            q1, q2, q3 = st.columns(3)
            if q1.button("Check overdue orders", key="qp_1", use_container_width=True):
                st.session_state.quick_q = "Which orders are overdue?"
                st.rerun()
            if q2.button("Summarize Vendor 02", key="qp_2", use_container_width=True):
                st.session_state.quick_q = "What is the on-time rate for Demo Vendor 02?"
                st.rerun()
            if q3.button("Policy lookup", key="qp_3", use_container_width=True):
                st.session_state.quick_q = "When should the buyer ask for a revised commitment?"
                st.rerun()

            prompt_final = ""
            if st.session_state.quick_q:
                prompt_final = st.session_state.quick_q
                st.session_state.quick_q = ""
            elif go_btn:
                prompt_final = (msg_box or "").strip()

            if go_btn and mic_box is not None:
                spoken = speech_to_text(mic_box.getvalue())
                if spoken:
                    prompt_final = f"{prompt_final} {spoken}".strip()

            img_list: list[tuple[bytes, str]] = []
            doc_texts: list[str] = []
            if go_btn and up_files:
                for f in up_files:
                    ext = Path(f.name).suffix.lower()
                    if ext in IMAGE_EXTS:
                        img_list.append((f.getvalue(), f.name))
                    elif ext in DOC_EXTS:
                        t = read_uploaded_doc(f)
                        if t.strip():
                            doc_texts.append(f"[{f.name}]\n{t}")

            if doc_texts:
                curr_thread["doc_ctx"] = (curr_thread["doc_ctx"] + "\n\n" + "\n\n".join(doc_texts))[-12000:]

            if prompt_final or img_list or doc_texts:
                q_run = prompt_final or "Analyze the attached file or image."
                ev = gather_evidence(q_run, embedder, faiss_index, policy_chunks)
                specific_orders, focused_order = get_specific_order_evidence(q_run, orders_df)
                want_dash = detect_dashboard_request(q_run)

                ev_use = dict(ev)
                ev_use["sql"] = list(ev.get("sql", []))
                if specific_orders:
                    ev_use["sql"].append(("order_details", specific_orders))
                if curr_thread["doc_ctx"].strip():
                    ev_use["policy"] = list(ev.get("policy", [])) + [
                        (1.0, {"doc_id": "UPLOAD", "section": "File", "text": curr_thread["doc_ctx"][:2500]})
                    ]

                has_ev = has_any_evidence(ev_use) or bool(curr_thread["doc_ctx"].strip()) or bool(specific_orders)

                try:
                    if img_list:
                        ans = ask_vision(q_run, [b for b, _ in img_list], ev_use, curr_thread["doc_ctx"])
                    elif not has_ev and not want_dash:
                        ans = REFUSAL
                    else:
                        ans = ask_ollama(q_run, ev_use) or REFUSAL
                except Exception as e:
                    ans = f"Ollama error: {e}"

                srcs = [f"SQL: {n}" for n, r in ev_use["sql"] if r] + [
                    f"{c.get('doc_id')} ({c.get('section')})" for _, c in ev.get("policy", [])
                ]
                if img_list:
                    srcs.append(f"Vision: {VISION_MODEL}")
                if want_dash:
                    srcs.append("Line / Risk Chart")

                curr_thread["messages"].append({"role": "user", "content": q_run, "images": img_list})
                curr_thread["messages"].append(
                    {
                        "role": "assistant",
                        "content": ans,
                        "sources": " | ".join(srcs) if srcs else "Grounded Check",
                        "is_dashboard": want_dash,
                        "prompt": q_run,
                        "focused_order": focused_order,
                        "cards": make_decision_cards(q_run, ev_use, vendors_df),
                    }
                )
                st.rerun()