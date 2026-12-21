// @ts-nocheck
import { useMemo, useRef, useState, useEffect } from "react";

const POLICIES = [
  {
    id: "P-101",
    title: "Vendor Onboarding and Due Diligence",
    category: "Procurement",
    owner: "Procurement Office",
    updated: "12 Nov 2026",
    status: "Active",
    summary:
      "All new vendors must pass a financial, compliance and sanctions check before the first purchase order is issued. Strategic vendors need a site audit within 90 days.",
  },
  {
    id: "P-102",
    title: "Purchase Order Approval Limits",
    category: "Procurement",
    owner: "Finance Control",
    updated: "03 Oct 2026",
    status: "Active",
    summary:
      "Orders up to ₹5 lakh are approved by the department head. Orders from ₹5 lakh to ₹50 lakh need Finance approval. Above ₹50 lakh requires the Operations Director.",
  },
  {
    id: "P-203",
    title: "Supplier Quality and Rejection Handling",
    category: "Quality",
    owner: "Quality Assurance",
    updated: "21 Sep 2026",
    status: "Active",
    summary:
      "Incoming lots are inspected within 48 hours of receipt. Lots with a defect rate above 2% are quarantined, and the vendor must submit a corrective action report within 7 days.",
  },
  {
    id: "P-305",
    title: "Shipment Delay Escalation",
    category: "Logistics",
    owner: "Logistics Desk",
    updated: "30 Aug 2026",
    status: "Active",
    summary:
      "Delays over 24 hours are flagged to the planner. Delays over 72 hours on critical materials are escalated to the Operations Manager and the customer is informed.",
  },
  {
    id: "P-307",
    title: "Safety Stock and Reorder Levels",
    category: "Inventory",
    owner: "Supply Planning",
    updated: "15 Jul 2026",
    status: "Under review",
    summary:
      "Safety stock is set at 14 days of average demand for A-class items and 7 days for B-class items. Levels are reviewed every quarter.",
  },
  {
    id: "P-410",
    title: "Data Access and Retention",
    category: "Compliance",
    owner: "Information Security",
    updated: "02 Jun 2026",
    status: "Active",
    summary:
      "Supplier and order records are kept for 7 years. Access is role based and reviewed every 6 months. Exports of vendor data need written approval.",
  },
];

const CATEGORIES = ["All", ...Array.from(new Set(POLICIES.map((p) => p.category)))];

const SUGGESTIONS = [
  "Who approves a ₹20 lakh purchase order?",
  "What happens when a shipment is delayed 3 days?",
  "How long do we keep supplier records?",
];

/* TODO: connect to your backend.
   const res = await fetch("/api/policy-assistant", {
     method: "POST",
     headers: { "Content-Type": "application/json" },
     body: JSON.stringify({ question }),
   });
   return await res.json(); // { answer: string, sources: ["P-102"] }
*/
async function askPolicyAssistant(question) {
  const res = await fetch("/api/policy-answer", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ question, policies: POLICIES }),
  });
  if (!res.ok) throw new Error("Request failed");
  return await res.json();
}

export default function PolicyLibrary() {
  const [query, setQuery] = useState("");
  const [category, setCategory] = useState("All");
  const [openId, setOpenId] = useState(null);

  const [messages, setMessages] = useState([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const chatEnd = useRef(null);

  useEffect(() => {
    chatEnd.current?.scrollIntoView({ behavior: "smooth", block: "end" });
  }, [messages, loading]);

  const filtered = useMemo(() => {
    const q = query.trim().toLowerCase();
    return POLICIES.filter(
      (p) =>
        (category === "All" || p.category === category) &&
        (!q || `${p.title} ${p.summary} ${p.id}`.toLowerCase().includes(q))
    );
  }, [query, category]);

  async function send(text) {
    const question = (text ?? input).trim();
    if (!question || loading) return;
    setInput("");
    setMessages((m) => [...m, { role: "user", text: question }]);
    setLoading(true);
    try {
      const res = await askPolicyAssistant(question);
      setMessages((m) => [...m, { role: "assistant", ...res }]);
    } catch {
      setMessages((m) => [
        ...m,
        {
          role: "assistant",
          text: "The assistant could not be reached. Check your connection and try again.",
          error: true,
        },
      ]);
    } finally {
      setLoading(false);
    }
  }

  function openPolicy(id) {
    setCategory("All");
    setQuery("");
    setOpenId(id);
    setTimeout(
      () =>
        document
          .getElementById(`policy-${id}`)
          ?.scrollIntoView({ behavior: "smooth", block: "center" }),
      50
    );
  }

  return (
    <div className="pl">
      <style>{css}</style>

      <header className="pl-head">
        <h1>Policy Library</h1>
        <p>Find company policies, or ask the assistant a question and get an answer with its source.</p>
      </header>

      <div className="pl-grid">
        <section className="pl-card" aria-label="Policies">
          <div className="pl-tools">
            <input
              className="pl-search"
              type="search"
              placeholder="Search policies by title or keyword"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              aria-label="Search policies"
            />
            <div className="pl-chips" role="group" aria-label="Filter by category">
              {CATEGORIES.map((c) => (
                <button
                  key={c}
                  className={`pl-chip ${category === c ? "on" : ""}`}
                  onClick={() => setCategory(c)}
                  aria-pressed={category === c}
                >
                  {c}
                </button>
              ))}
            </div>
          </div>

          {filtered.length === 0 ? (
            <div className="pl-empty">
              <strong>No policies match your search</strong>
              <span>Clear the search or pick another category.</span>
              <button
                className="pl-link"
                onClick={() => {
                  setQuery("");
                  setCategory("All");
                }}
              >
                Clear filters
              </button>
            </div>
          ) : (
            <ul className="pl-list">
              {filtered.map((p) => {
                const open = openId === p.id;
                return (
                  <li key={p.id} id={`policy-${p.id}`} className={open ? "open" : ""}>
                    <button
                      className="pl-row"
                      onClick={() => setOpenId(open ? null : p.id)}
                      aria-expanded={open}
                    >
                      <span className="pl-row-main">
                        <span className="pl-title">{p.title}</span>
                        <span className="pl-meta">
                          {p.id} &nbsp;|&nbsp; {p.category} &nbsp;|&nbsp; Updated {p.updated}
                        </span>
                      </span>
                      <span className={`pl-status ${p.status === "Active" ? "ok" : "warn"}`}>
                        {p.status}
                      </span>
                      <svg
                        className="pl-caret"
                        width="16"
                        height="16"
                        viewBox="0 0 24 24"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="2"
                        strokeLinecap="round"
                        strokeLinejoin="round"
                      >
                        <path d="m6 9 6 6 6-6" />
                      </svg>
                    </button>
                    {open && (
                      <div className="pl-detail">
                        <p>{p.summary}</p>
                        <dl>
                          <div>
                            <dt>Owner</dt>
                            <dd>{p.owner}</dd>
                          </div>
                          <div>
                            <dt>Last updated</dt>
                            <dd>{p.updated}</dd>
                          </div>
                        </dl>
                        <button className="pl-link" onClick={() => send(`Summarise ${p.title}`)}>
                          Ask the assistant about this policy
                        </button>
                      </div>
                    )}
                  </li>
                );
              })}
            </ul>
          )}
        </section>

        <aside className="pl-card pl-chat" aria-label="Policy assistant">
          <div className="pl-chat-head">
            <strong>Policy assistant</strong>
            <span>Answers come from the policies in this library.</span>
          </div>

          <div className="pl-msgs" aria-live="polite">
            {messages.length === 0 && (
              <div className="pl-suggest">
                <span>Try asking</span>
                {SUGGESTIONS.map((s) => (
                  <button key={s} onClick={() => send(s)}>
                    {s}
                  </button>
                ))}
              </div>
            )}

            {messages.map((m, i) =>
              m.role === "user" ? (
                <div key={i} className="msg user">
                  {m.text}
                </div>
              ) : (
                <div key={i} className={`msg bot ${m.error ? "err" : ""}`}>
                  <p>{m.answer ?? m.text}</p>
                  {m.sources?.length > 0 && (
                    <div className="src">
                      Source:
                      {m.sources.map((id) => (
                        <button key={id} onClick={() => openPolicy(id)}>
                          {id} {POLICIES.find((p) => p.id === id)?.title}
                        </button>
                      ))}
                    </div>
                  )}
                </div>
              )
            )}

            {loading && <div className="msg bot typing">Searching policies…</div>}
            <div ref={chatEnd} />
          </div>

          <form
            className="pl-input"
            onSubmit={(e) => {
              e.preventDefault();
              send();
            }}
          >
            <input
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask about a policy"
              aria-label="Ask about a policy"
            />
            <button type="submit" disabled={!input.trim() || loading}>
              Ask
            </button>
          </form>
        </aside>
      </div>
    </div>
  );
}

const css = `
.pl{--navy:#0f1b33;--ink:#1c2740;--mute:#6b7690;--line:#e6eaf2;--blue:#2f6df6;--blue-soft:#eaf0ff;--ok:#16794c;--ok-bg:#e5f6ed;--warn:#9a5b00;--warn-bg:#fff2dc;
  padding:32px 40px 48px;color:var(--ink);font-family:inherit}
.pl *{box-sizing:border-box}
.pl-head h1{margin:0 0 6px;font-size:30px;font-weight:700;letter-spacing:-.02em;color:var(--navy)}
.pl-head p{margin:0 0 24px;color:var(--mute);font-size:14px}
.pl-grid{display:grid;grid-template-columns:minmax(0,1fr) 380px;gap:20px;align-items:start}
.pl-card{background:#fff;border:1px solid var(--line);border-radius:12px}
.pl-tools{padding:16px;border-bottom:1px solid var(--line);display:grid;gap:12px}
.pl-search{width:100%;height:40px;border:1px solid var(--line);border-radius:8px;padding:0 12px;font-size:14px;background:#f8f9fc;color:var(--ink)}
.pl-search:focus,.pl-input input:focus{outline:2px solid var(--blue);outline-offset:1px;background:#fff}
.pl-chips{display:flex;flex-wrap:wrap;gap:8px}
.pl-chip{border:1px solid var(--line);background:#fff;color:var(--mute);border-radius:999px;padding:5px 12px;font-size:13px;cursor:pointer}
.pl-chip:hover{border-color:var(--blue);color:var(--blue)}
.pl-chip.on{background:var(--navy);border-color:var(--navy);color:#fff}
.pl-list{list-style:none;margin:0;padding:0}
.pl-list li{border-bottom:1px solid var(--line)}
.pl-list li:last-child{border-bottom:0}
.pl-list li.open{background:#fafbfe}
.pl-row{width:100%;display:flex;align-items:center;gap:14px;padding:16px;background:none;border:0;text-align:left;cursor:pointer;color:inherit;font:inherit}
.pl-row:hover .pl-title{color:var(--blue)}
.pl-row:focus-visible,.pl-chip:focus-visible,.pl-link:focus-visible,.msg button:focus-visible,.pl-suggest button:focus-visible,.pl-input button:focus-visible{outline:2px solid var(--blue);outline-offset:2px}
.pl-row-main{flex:1;min-width:0;display:grid;gap:4px}
.pl-title{font-weight:600;font-size:15px;color:var(--navy)}
.pl-meta{font-size:12.5px;color:var(--mute)}
.pl-status{font-size:12px;font-weight:600;padding:3px 10px;border-radius:999px}
.pl-status.ok{background:var(--ok-bg);color:var(--ok)}
.pl-status.warn{background:var(--warn-bg);color:var(--warn)}
.pl-caret{color:var(--mute);transition:transform .15s}
.open .pl-caret{transform:rotate(180deg)}
.pl-detail{padding:0 16px 18px;display:grid;gap:12px}
.pl-detail p{margin:0;font-size:14px;line-height:1.6;max-width:70ch}
.pl-detail dl{display:flex;gap:32px;margin:0}
.pl-detail dt{font-size:12px;color:var(--mute)}
.pl-detail dd{margin:2px 0 0;font-size:14px;font-weight:500}
.pl-link{background:none;border:0;padding:0;color:var(--blue);font-size:13.5px;font-weight:600;cursor:pointer;justify-self:start}
.pl-link:hover{text-decoration:underline}
.pl-empty{display:grid;gap:6px;justify-items:center;text-align:center;padding:48px 16px;color:var(--mute);font-size:14px}
.pl-empty strong{color:var(--navy)}
.pl-chat{display:flex;flex-direction:column;height:calc(100vh - 220px);min-height:460px;position:sticky;top:24px}
.pl-chat-head{padding:16px;border-bottom:1px solid var(--line);display:grid;gap:2px}
.pl-chat-head strong{color:var(--navy);font-size:15px}
.pl-chat-head span{font-size:12.5px;color:var(--mute)}
.pl-msgs{flex:1;overflow-y:auto;padding:16px;display:flex;flex-direction:column;gap:12px}
.pl-suggest{display:grid;gap:8px}
.pl-suggest span{font-size:12.5px;color:var(--mute)}
.pl-suggest button{text-align:left;background:var(--blue-soft);color:var(--navy);border:0;border-radius:8px;padding:10px 12px;font-size:13.5px;cursor:pointer}
.pl-suggest button:hover{background:#dbe6ff}
.msg{max-width:92%;padding:10px 12px;border-radius:10px;font-size:14px;line-height:1.55}
.msg p{margin:0}
.msg.user{align-self:flex-end;background:var(--navy);color:#fff;border-bottom-right-radius:3px}
.msg.bot{align-self:flex-start;background:#f2f4f9;border-bottom-left-radius:3px}
.msg.err{background:#fdeceb;color:#9b1c1c}
.msg.typing{color:var(--mute)}
.src{margin-top:8px;padding-top:8px;border-top:1px solid var(--line);font-size:12.5px;color:var(--mute);display:grid;gap:4px}
.src button{background:none;border:0;padding:0;text-align:left;color:var(--blue);font-size:12.5px;font-weight:600;cursor:pointer}
.src button:hover{text-decoration:underline}
.pl-input{display:flex;gap:8px;padding:12px;border-top:1px solid var(--line)}
.pl-input input{flex:1;height:40px;border:1px solid var(--line);border-radius:8px;padding:0 12px;font-size:14px;background:#f8f9fc}
.pl-input button{height:40px;padding:0 18px;border:0;border-radius:8px;background:var(--blue);color:#fff;font-weight:600;font-size:14px;cursor:pointer}
.pl-input button:disabled{background:#b8c6ec;cursor:not-allowed}
@media (max-width:1100px){.pl-grid{grid-template-columns:1fr}.pl-chat{position:static;height:520px}}
@media (max-width:640px){.pl{padding:20px 16px 32px}}
@media (prefers-reduced-motion:reduce){.pl-caret{transition:none}}
`;