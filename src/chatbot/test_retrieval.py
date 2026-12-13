from rag_index import build_index, search

ANSWERABLE = [
    ("How many days overdue before we request a revised written commitment?", "DEMO-POL-01"),
    ("What should the buyer do if no production update arrives for a week?", "DEMO-POL-01"),
    ("Should the original promised date and revised ETA be stored separately?", "DEMO-POL-01"),
    ("What percentage of the order must be complete to ask for partial delivery?", "DEMO-POL-02"),
    ("How many quotes do we need when an order is badly overdue?", "DEMO-POL-02"),
    ("Who approves switching to another supplier?", "DEMO-POL-02"),
    ("What on-time rate makes a supplier medium risk?", "DEMO-POL-03"),
    ("How often are high risk suppliers reviewed?", "DEMO-POL-03"),
    ("Is quality data always used in supplier scoring?", "DEMO-POL-03"),
]
UNANSWERABLE = [
    "What is the penalty for late invoice payment?",
    "What is the company holiday leave policy?",
    "Which carrier should we use for air freight?",
    "What are the warranty terms for defective parts?",
    "How do I reset my email password?",
    "What is the exchange rate from dollars to rupees?",
]

model, index, chunks = build_index()

ans_scores = []
print("ANSWERABLE questions")
for q, expected in ANSWERABLE:
    score, c = search(model, index, chunks, q, k=1)[0]
    ok = "PASS" if c["doc_id"] == expected else "FAIL"
    ans_scores.append((score, ok == "PASS"))
    print(f"  {score:.3f} {ok}  {c['doc_id']} | {c['section']}  <- {q}")

un_scores = []
print("\nUNANSWERABLE questions")
for q in UNANSWERABLE:
    score, c = search(model, index, chunks, q, k=1)[0]
    un_scores.append(score)
    print(f"  {score:.3f}       {c['doc_id']} | {c['section']}  <- {q}")

print(f"\nLowest answerable top score : {min(s for s, _ in ans_scores):.3f}")
print(f"Highest unanswerable top score: {max(un_scores):.3f}")

print("\nCutoff sweep (accept a result only if top score >= cutoff):")
print(f"{'cutoff':>7} {'answerable kept':>16} {'unanswerable refused':>21}")
for i in range(30, 66, 3):
    t = i / 100
    kept = sum(1 for s, ok in ans_scores if s >= t and ok)
    refused = sum(1 for s in un_scores if s < t)
    print(f"{t:>7.2f} {kept:>10}/{len(ans_scores)} {refused:>16}/{len(un_scores)}")