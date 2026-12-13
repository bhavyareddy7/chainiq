import os
import sys
from pathlib import Path

from dotenv import load_dotenv

from assistant import QUESTIONS, gather_evidence, show
from rag_index import build_index

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "analytics"))
from vendor_risk import confidence, risk_band

load_dotenv(Path(__file__).resolve().parents[2] / ".env")
LLM_MODEL = os.getenv("ANTHROPIC_MODEL", "claude-haiku-5-5")
REFUSAL = "I can't confirm this from the available records or policy documents."

SYSTEM = f"""You are a supply-chain assistant for a portfolio prototype. All vendors, orders, updates and quotes are SYNTHETIC demo data, and the policies are DEMONSTRATION documents, not legal advice.
Rules:
1. Use ONLY the evidence provided. Never use outside knowledge or invent dates, quantities, events, clauses or recommendations.
2. Keep two sections: "Recorded facts" (from DATABASE items) and "Policy text" (from POLICY items, cite the document id and section).
3. If the evidence does not answer the question, reply exactly: {REFUSAL}
4. Mention low confidence when a vendor has few orders.
5. Suggest options only if the policy text supports them, and say a human buyer decides.
Be concise."""


def add_risk_labels(evidence):
    for i, (name, result) in enumerate(evidence["sql"]):
        if isinstance(result, dict) and "on_time_rate" in result:
            band = risk_band(float(result["on_time_rate"]), float(result["average_delay"]))
            evidence["sql"][i] = (name, {**result, "risk_band_by_project_rules": band,
                                         "history_confidence": confidence(result["order_count"])})
    return evidence


def evidence_text(evidence):
    parts = []
    for name, result in evidence["sql"]:
        parts.append(f"[DATABASE: {name}]\n{result if result else 'no record found'}")
    for score, c in evidence["policy"]:
        parts.append(f"[POLICY {c['doc_id']} | {c['section']}]\n{c['text']}")
    return "\n\n".join(parts)


def answer(question, embedder, index, chunks):
    evidence = add_risk_labels(gather_evidence(question, embedder, index, chunks))
    if not (any(r for _, r in evidence["sql"]) or evidence["policy"]):
        return REFUSAL, evidence
    key = os.getenv("ANTHROPIC_API_KEY")
    if not key:
        return None, evidence
    import anthropic
    client = anthropic.Anthropic(api_key=key)
    msg = client.messages.create(
        model=LLM_MODEL, max_tokens=600, system=SYSTEM,
        messages=[{"role": "user", "content": f"Question: {question}\n\nEvidence:\n{evidence_text(evidence)}"}],
    )
    return msg.content[0].text, evidence


if __name__ == "__main__":
    embedder, index, chunks = build_index()
    for q in QUESTIONS:
        try:
            text, evidence = answer(q, embedder, index, chunks)
        except Exception as e:
            print("\n" + "=" * 70 + f"\nQ: {q}\nERROR: {type(e).__name__}: {str(e)[:200]}")
            continue
        if text is None:
            print("\n(LLM not configured: showing evidence only)")
            show(q, evidence)
        else:
            print("\n" + "=" * 70 + f"\nQ: {q}\n\n{text}")