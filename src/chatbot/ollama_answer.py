import json
import urllib.request

OLLAMA_URL = "http://127.0.0.1:11434/api/chat"
OLLAMA_MODEL = "llama3.2:3b"
REFUSAL = "I can't confirm this from the available records or policy documents."

SYSTEM = f"""You are a supply-chain assistant for a portfolio prototype. All vendors, orders, updates and quotes are SYNTHETIC demo data, and the policies are DEMONSTRATION documents, not legal advice.
Rules:
1. Use ONLY the evidence provided. Never use outside knowledge. Never invent dates, quantities, events, clauses or recommendations.
2. Write 2 to 5 short sentences in plain English. Copy numbers and dates exactly as given.
3. If the evidence does not answer the question, reply exactly: {REFUSAL}
4. Mention low confidence when a vendor has few orders.
5. Suggest options only if the policy text supports them, and say a human buyer decides."""


def evidence_text(evidence):
    parts = []
    for name, result in evidence["sql"]:
        parts.append(f"[DATABASE: {name}]\n{result if result else 'no record found'}")
    for score, c in evidence["policy"]:
        parts.append(f"[POLICY {c['doc_id']} | {c['section']}]\n{c['text']}")
    return "\n\n".join(parts)


def ask_ollama(question, evidence, timeout=180):
    body = {
        "model": OLLAMA_MODEL,
        "stream": False,
        "options": {"temperature": 0.1},
        "messages": [
            {"role": "system", "content": SYSTEM},
            {"role": "user",
             "content": f"Question: {question}\n\nEvidence:\n{evidence_text(evidence)}"},
        ],
    }
    req = urllib.request.Request(OLLAMA_URL, data=json.dumps(body).encode("utf-8"),
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.loads(r.read())["message"]["content"].strip()