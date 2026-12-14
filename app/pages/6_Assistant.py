import sys
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path

import streamlit as st

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src" / "chatbot"))

from answer import answer, REFUSAL
from assistant import QUESTIONS
from rag_index import build_index
from ollama_answer import ask_ollama

st.set_page_config(page_title="Assistant (synthetic demo)", layout="wide")
st.title("Supply Chain Assistant")
st.caption("SYNTHETIC demo data and DEMONSTRATION policies (not legal advice). "
           "Answers come only from database records and policy text. A human buyer decides.")


@st.cache_resource(show_spinner="Loading the policy index (first time only)...")
def load_index():
    return build_index()


def clean(x):
    if isinstance(x, (date, datetime, Decimal)):
        return str(x)
    if isinstance(x, dict):
        return {k: clean(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [clean(i) for i in x]
    return x


def show_evidence(evidence):
    with st.expander("Evidence used"):
        st.markdown("**Database records**")
        if not evidence["sql"]:
            st.caption("No database query matched this question.")
        for name, result in evidence["sql"]:
            st.code(name)
            st.write(clean(result) if result else "no record found")
        st.markdown("**Policy text (demonstration documents)**")
        if not evidence["policy"]:
            st.caption("No policy passage was similar enough.")
        for score, c in evidence["policy"]:
            st.markdown(f"*{c['doc_id']} | {c['section']} (similarity {score:.2f})*")
            st.write(c["text"])


embedder, index, chunks = load_index()

if "messages" not in st.session_state:
    st.session_state.messages = [{
        "role": "assistant",
        "content": "Hi! Ask me about overdue orders, production updates, shipments, "
                   "vendor performance or the demo policies. Try the examples on the left.",
        "evidence": None,
    }]

st.sidebar.header("Example questions")
clicked = None
for q in QUESTIONS:
    if st.sidebar.button(q, use_container_width=True):
        clicked = q
if st.sidebar.button("Clear chat"):
    st.session_state.messages = st.session_state.messages[:1]
    st.rerun()

for m in st.session_state.messages:
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m["evidence"] is not None:
            show_evidence(m["evidence"])

prompt = st.chat_input("Ask a question about orders, vendors or policies...") or clicked

if prompt:
    st.session_state.messages.append({"role": "user", "content": prompt, "evidence": None})
    with st.chat_message("user"):
        st.markdown(prompt)

    with st.chat_message("assistant"):
        try:
            text, evidence = answer(prompt.strip(), embedder, index, chunks)
        except Exception as e:
            text, evidence = f"The answer step failed: {type(e).__name__}: {str(e)[:300]}", None

        if text is None:
            try:
                with st.spinner("Writing the answer with the local model..."):
                    text = ask_ollama(prompt.strip(), evidence)
            except Exception as e:
                text = ("The local model is not available "
                        f"({type(e).__name__}). Here is the evidence I found.")
        st.markdown(text)
        if evidence is not None:
            show_evidence(evidence)

    st.session_state.messages.append({"role": "assistant", "content": text, "evidence": evidence})