import re
import urllib.error

from ollama_answer import REFUSAL, ask_ollama
from rag_index import build_index, search
from sql_tools import (
    latest_production_update,
    latest_shipment_event,
    overdue_orders,
    vendor_on_time_rate,
)

CUTOFF = 0.30  # from the retrieval test: filters clearly unrelated questions


def find_order_id(q):
    m = re.search(r"(?:order|po)[\s#-]*(\d+)", q, re.I)
    return int(m.group(1)) if m else None


def find_vendor(q):
    m = re.search(r"vendor\s*0*(\d{1,2})", q, re.I)
    return f"Demo Vendor {int(m.group(1)):02d}" if m else None


def gather_evidence(question, model, index, chunks):
    q = question.lower()
    order_id, vendor = find_order_id(question), find_vendor(question)
    evidence = {"sql": [], "policy": []}

    if "overdue" in q:
        evidence["sql"].append(("overdue_orders()", overdue_orders()))
    if order_id and any(w in q for w in ["production", "progress", "completed", "update"]):
        evidence["sql"].append((f"latest_production_update({order_id})", latest_production_update(order_id)))
    if order_id and any(w in q for w in ["shipment", "tracking", "event", "dispatch"]):
        evidence["sql"].append((f"latest_shipment_event({order_id})", latest_shipment_event(order_id)))
    if vendor and any(w in q for w in ["on-time", "on time", "performance", "risk", "late"]):
        evidence["sql"].append((f"vendor_on_time_rate('{vendor}')", vendor_on_time_rate(vendor)))

    for score, chunk in search(model, index, chunks, question, k=2):
        if score >= CUTOFF:
            evidence["policy"].append((score, chunk))
    return evidence


def has_any_evidence(evidence) -> bool:
    for _, result in evidence.get("sql", []):
        if result:
            return True
    return bool(evidence.get("policy"))


def answer_question(question, model, index, chunks):
    evidence = gather_evidence(question, model, index, chunks)
    if not has_any_evidence(evidence):
        return REFUSAL, evidence
    try:
        reply = ask_ollama(question, evidence)
        return reply or REFUSAL, evidence
    except (urllib.error.URLError, TimeoutError, ValueError) as exc:
        return f"[Ollama unavailable: {exc}]", evidence


def show(question, evidence):
    print("\n" + "=" * 70)
    print("Q:", question)
    found = False
    for name, result in evidence["sql"]:
        print(f"\n[DATABASE] {name}")
        if not result:
            print("   no record found")
        elif isinstance(result, list):
            found = True
            for row in result:
                print("  ", row)
        else:
            found = True
            print("  ", result)
    for score, c in evidence["policy"]:
        found = True
        print(f"\n[POLICY - DEMO DOCUMENT] {c['doc_id']} | {c['section']}  (similarity {score:.2f})")
        print("   " + c["text"].replace("\n", "\n   "))
    if not found:
        print(f"\n{REFUSAL}")


QUESTIONS = [
    "Which orders are overdue?",
    "What is the latest production update for order 14?",
    "What is the latest shipment event for order 14?",
    "What is the on-time rate for Demo Vendor 02?",
    "When should the buyer ask for a revised commitment?",
    "Why is Vendor 18 high risk and what can we do?",
    "What is the latest production update for order 999999?",
    "What is the penalty for late invoice payment?",
    "How do I reset my email password?",
]

if __name__ == "__main__":
    model, index, chunks = build_index()
    for question in QUESTIONS:
        ev = gather_evidence(question, model, index, chunks)
        show(question, ev)
        if has_any_evidence(ev):
            print("\n[OLLAMA ANSWER]")
            print("  ", ask_ollama(question, ev))