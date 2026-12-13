import json
import re
from pathlib import Path

import faiss
from sentence_transformers import SentenceTransformer

ROOT = Path(__file__).resolve().parents[2]
DOCS = ROOT / "documents" / "demo_policies"
OUT = ROOT / "data" / "processed" / "rag"
MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


def load_chunks():
    """One chunk per policy section, with source metadata."""
    chunks = []
    for path in sorted(DOCS.glob("*.txt")):
        text = path.read_text(encoding="utf-8")
        title = text.splitlines()[0].strip()
        doc_id = title.split(":")[0]
        parts = re.split(r"\n(?=Section \d+\.)", text)
        for part in parts[1:]:  # parts[0] is the title + demo label
            body = part.strip()
            chunks.append({
                "doc_id": doc_id,
                "file": path.name,
                "section": body.splitlines()[0].strip(),
                "text": body,
                "embed_text": f"{title}. {body}",
            })
    return chunks


def build_index():
    chunks = load_chunks()
    model = SentenceTransformer(MODEL_NAME)
    emb = model.encode([c["embed_text"] for c in chunks],
                       normalize_embeddings=True, convert_to_numpy=True).astype("float32")
    index = faiss.IndexFlatIP(emb.shape[1])  # inner product on normalised vectors = cosine similarity
    index.add(emb)
    OUT.mkdir(parents=True, exist_ok=True)
    faiss.write_index(index, str(OUT / "policies.faiss"))
    (OUT / "chunks.json").write_text(json.dumps(chunks, indent=2), encoding="utf-8")
    return model, index, chunks


def search(model, index, chunks, question, k=3):
    q = model.encode([question], normalize_embeddings=True, convert_to_numpy=True).astype("float32")
    scores, ids = index.search(q, k)
    return [(float(s), chunks[i]) for s, i in zip(scores[0], ids[0])]


TESTS = [
    ("When should the buyer ask the supplier for a revised commitment?", "DEMO-POL-01"),
    ("Can we accept a partial delivery?", "DEMO-POL-02"),
    ("How is a high risk supplier defined?", "DEMO-POL-03"),
    ("What do we do if a supplier has very few completed orders?", "DEMO-POL-02"),
    ("What is the penalty for late invoice payment?", None),  # not covered by any policy
]

if __name__ == "__main__":
    model, index, chunks = build_index()
    print("Chunks indexed:", len(chunks))
    for question, expected in TESTS:
        results = search(model, index, chunks, question)
        top_score, top = results[0]
        verdict = "" if expected is None else ("PASS" if top["doc_id"] == expected else "FAIL")
        print(f"\nQ: {question}   [expected: {expected or 'no answer in policies'}] {verdict}")
        for score, c in results:
            print(f"   {score:.3f}  {c['doc_id']} | {c['section']}")