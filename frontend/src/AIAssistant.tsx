import { useEffect, useMemo, useRef, useState, useSyncExternalStore } from 'react';
import { Bar, BarChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import './AIAssistantPanel.css';

const BASE = 'https://chainiq-r7j9.onrender.com';
const MAX_MB = 15;
const ACCEPT = '.pdf,.docx,.txt,.csv,.xlsx,.xls,.css,.png,.jpg,.jpeg,.webp';
const ANSWER_KEYS = ['reply', 'response', 'answer', 'message', 'content', 'text', 'result'];
const JSON_H = { 'Content-Type': 'application/json' };
const IMG_RE = /\.(png|jpe?g|webp)$/i;

type Msg = { id: number; role: 'user' | 'assistant'; text: string; data?: any; error?: boolean; q?: string };
type FileInfo = { id: string | number; name: string; isImage: boolean };
type State = {
  messages: Msg[];
  pending: boolean;
  convId: string | null;
  file: FileInfo | null;
  staged: File | null;
  label: string;
};
type Vals = { text?: string; convId?: string | null; kind?: string; fileId?: string | number };

let nextId = 1;
let state: State = {
  messages: [
    {
      id: 0,
      role: 'assistant',
      text: 'Hi! Ask about vendors, orders or delivery. Use + to attach a PDF, document or image, the mic to speak, or say "show vendor dashboard".',
    },
  ],
  pending: false,
  convId: null,
  file: null,
  staged: null,
  label: '',
};
const listeners = new Set<() => void>();
const setState = (p: Partial<State>) => {
  state = { ...state, ...p };
  listeners.forEach((l) => l());
};
const subscribe = (l: () => void) => {
  listeners.add(l);
  return () => listeners.delete(l);
};
const getState = () => state;
const addMsg = (m: Omit<Msg, 'id'>) => setState({ messages: [...state.messages, { ...m, id: nextId++ }] });

const pick = (o: any, keys: string[]) => {
  for (const k of keys) if (o && o[k] != null) return o[k];
  return undefined;
};
const isObj = (v: any) => v && typeof v === 'object' && !Array.isArray(v);

async function request(url: string, init?: RequestInit, retry504 = false): Promise<any> {
  const res = await fetch(url, init);
  const raw = await res.text();
  let data: any = raw;
  try {
    data = JSON.parse(raw);
  } catch {
    /* plain text */
  }
  if (res.status === 504 && retry504) {
    setState({ label: 'Model was still loading, trying again...' });
    return request(url, init, false);
  }
  if (res.status === 404 && /openapi\.json|\/assistant\//.test(url)) {
    throw new Error('This feature needs the live backend, which runs only on my laptop. Dashboards work in this demo.');
  }
  if (!res.ok) {
    const d = data?.detail;
    let msg: string;
    if (typeof d === 'string') msg = d;
    else if (Array.isArray(d)) msg = d.map((x: any) => `${(x.loc ?? []).join('.')}: ${x.msg}`).join('; ');
    else msg = raw.slice(0, 300);
    throw new Error(`${msg} (HTTP ${res.status})`);
  }
  return data;
}

let specPromise: Promise<any> | null = null;
const getSpec = () => {
  if (!specPromise) {
    specPromise = request(`${BASE}/openapi.json`).catch((e) => {
      specPromise = null;
      throw e;
    });
  }
  return specPromise;
};
const deref = (spec: any, s: any): any => {
  let o = s;
  let n = 0;
  while (o && o.$ref && n++ < 10) o = o.$ref.replace(/^#\//, '').split('/').reduce((a: any, k: string) => a?.[k], spec);
  return o;
};
const unwrap = (spec: any, s: any): any => {
  let o = deref(spec, s);
  if (o?.anyOf) {
    const c = o.anyOf.find((x: any) => x.type !== 'null');
    if (c) o = deref(spec, c);
  }
  if (o?.allOf?.length) o = deref(spec, o.allOf[0]);
  return o;
};
function findOp(spec: any, re: RegExp, methods: string[]) {
  for (const [path, item] of Object.entries<any>(spec.paths ?? {})) {
    if (!re.test(path)) continue;
    for (const m of methods) if (item[m]) return { path, method: m, op: item[m] };
  }
  return null;
}
function fillField(spec: any, name: string, raw: any, v: Vals, required: boolean): any {
  const s = unwrap(spec, raw);
  const n = name.toLowerCase();
  if (/^(message|question|prompt|text|query|content|user_message|input)$/.test(n) && v.text !== undefined) return v.text;
  if (/conversation/.test(n)) return v.convId ?? undefined;
  if (/file_?id/.test(n) && v.fileId !== undefined) return v.fileId;
  if (/(dashboard|^type$|kind|view)/.test(n) && v.kind) {
    if (s?.enum) return s.enum.find((e: any) => String(e).startsWith(v.kind!)) ?? s.enum[0];
    return v.kind;
  }
  if (s?.type === 'object' || s?.properties) return fillSchema(spec, s, v);
  if (!required) return undefined;
  if (s && 'default' in s) return s.default;
  if (s?.enum) return s.enum[0];
  switch (s?.type) {
    case 'integer':
    case 'number':
      return s.minimum ?? 0;
    case 'boolean':
      return false;
    case 'array':
      return [];
    default:
      return '';
  }
}
function fillSchema(spec: any, schema: any, v: Vals): any {
  const s = unwrap(spec, schema);
  const out: any = {};
  const req: string[] = s?.required ?? [];
  for (const [name, raw] of Object.entries<any>(s?.properties ?? {})) {
    const val = fillField(spec, name, raw, v, req.includes(name));
    if (val !== undefined) out[name] = val;
  }
  return out;
}
function buildQuery(spec: any, op: any, v: Vals) {
  const p = new URLSearchParams();
  for (const prm of op.parameters ?? []) {
    const q = deref(spec, prm);
    if (q.in !== 'query') continue;
    const val = fillField(spec, q.name, q.schema ?? {}, v, !!q.required);
    if (val !== undefined && val !== '') p.set(q.name, String(val));
  }
  const s = p.toString();
  return s ? `?${s}` : '';
}
async function invoke(re: RegExp, methods: string[], v: Vals, opts: { form?: FormData; retry?: boolean } = {}) {
  const spec = await getSpec();
  const hit = findOp(spec, re, methods);
  if (!hit) throw new Error(`Backend route not found (${re}). Open /docs and check the assistant router is included.`);
  let url = BASE + hit.path.replace(/\{[^}]+\}/g, () => encodeURIComponent(String(v.fileId ?? '')));
  const init: RequestInit = { method: hit.method.toUpperCase() };
  if (hit.method === 'get') url += buildQuery(spec, hit.op, v);
  else if (opts.form) { init.body = opts.form; url += buildQuery(spec, hit.op, v); }
  else {
    const content = hit.op.requestBody?.content?.['application/json'];
    init.headers = JSON_H;
    init.body = JSON.stringify(content ? fillSchema(spec, content.schema, v) : {});
  }
  return request(url, init, !!opts.retry);
}

const answerOf = (d: any): string => {
  if (typeof d === 'string') return d;
  const k = pick(d, ANSWER_KEYS);
  if (typeof k === 'string') return k;
  if (k && typeof k === 'object') return answerOf(k);
  let best = '';
  const walk = (o: any) => {
    if (typeof o === 'string') {
      if (o.length > best.length) best = o;
    } else if (o && typeof o === 'object') Object.values(o).forEach(walk);
  };
  walk(d);
  return best || JSON.stringify(d, null, 2);
};

const group = (rows: any[], re: RegExp, name: string) => {
  const k = Object.keys(rows[0] ?? {}).find((c) => re.test(c));
  if (!k) return null;
  const m: Record<string, number> = {};
  rows.forEach((r) => {
    const v = String(r[k] ?? 'unknown');
    m[v] = (m[v] ?? 0) + 1;
  });
  return Object.entries(m).map(([label, count]) => ({ [name]: label, count }));
};
const arr = (d: any): any[] => (Array.isArray(d) ? d : (Object.values(d ?? {}).find(Array.isArray) as any[]) ?? []);
const safe = async (p: string) => {
  try {
    return await request(BASE + p);
  } catch {
    return null;
  }
};
async function restDashboard(kind: string) {
  const out: any = {};
  if (kind === 'vendor' || kind === 'overview') {
    const vendors = arr(await safe('/vendors'));
    out.total_vendors = vendors.length;
    const g = vendors.length ? group(vendors, /risk/i, 'risk_level') : null;
    if (g) out.vendors_by_risk = g;
    if (vendors.length) out.vendors = vendors.slice(0, 25);
  }
  if (kind !== 'vendor') {
    const orders = arr(await safe('/orders'));
    out.total_orders = orders.length;
    const g = orders.length ? group(orders, /status/i, 'status') : null;
    if (g) out.orders_by_status = g;
  }
  if (kind === 'delivery' || kind === 'overview') {
    const d = await safe('/analytics/delivery');
    if (isObj(d)) Object.assign(out, d);
    else if (d) out.delivery = d;
  }
  if (Object.keys(out).length === 0) throw new Error('No data came back from /vendors, /orders or /analytics/delivery.');
  return out;
}
async function getDashboard(kind: string) {
  try {
    return await invoke(/\/dashboard$/, ['post', 'get'], { kind });
  } catch {
    return restDashboard(kind);
  }
}

async function shrinkImage(file: File, max = 800): Promise<File> {
  if (!/^image\/(png|jpe?g|webp)$/i.test(file.type)) return file;
  try {
    const bmp = await createImageBitmap(file);
    const scale = Math.min(1, max / Math.max(bmp.width, bmp.height));
    if (scale === 1 && file.size < 400_000) return file;
    const c = document.createElement('canvas');
    c.width = Math.round(bmp.width * scale);
    c.height = Math.round(bmp.height * scale);
    c.getContext('2d')!.drawImage(bmp, 0, 0, c.width, c.height);
    const blob: Blob | null = await new Promise((r) => c.toBlob(r, 'image/jpeg', 0.85));
    if (!blob) return file;
    return new File([blob], file.name.replace(/\.\w+$/, '') + '.jpg', { type: 'image/jpeg' });
  } catch {
    return file;
  }
}

async function exec(q: string, fn: () => Promise<void>) {
  setState({ pending: true, label: 'Thinking...' });
  try {
    await fn();
  } catch (e: any) {
    addMsg({ role: 'assistant', text: `Could not complete that: ${e.message}`, error: true, q });
  } finally {
    setState({ pending: false, label: '' });
  }
}

async function askFile(file: FileInfo, question: string) {
  setState({ label: file.isImage ? 'Analysing image (first run can take a minute)...' : 'Reading document...' });
  const d = await invoke(/\/files\/\{[^}]+\}\/ask$/, ['post'], { text: question, fileId: file.id, convId: state.convId }, { retry: true });
  addMsg({ role: 'assistant', text: answerOf(d), q: question });
}

async function route(text: string) {
  const wantsMail = /\bto (my )?(e-?mail|mail|gmail)\b|\b(e-?mail|mail) (me|this|it|that)\b/i.test(text);
  if (/\balerts?\b/i.test(text)) {
    setState({ label: 'Checking alerts...' });
    const post = (p: string) => request(`${BASE}/assistant/alerts/${p}`, { method: 'POST' });
    const scan = await post('scan');
    let note = `Scan done: ${scan.created_count} new alert(s).`;
    if (/\b(send|e-?mail|mail)\b/i.test(text)) {
      const r = await post('send-pending');
      note += r.sent ? ` Emailed ${r.alert_count} alert(s) to ${r.recipient}.` : ` Not sent: ${r.reason}`;
    }
    const list = await request(`${BASE}/assistant/alerts?limit=20`);
    const alerts = (list.alerts ?? []).map((x: any) => ({ severity: x.severity, title: x.title, status: x.status }));
    addMsg({ role: 'assistant', text: note, data: { alerts }, q: text });
    return;
  }
  const plainMail = text.match(/^\s*(?:please\s+)?(?:send|email|mail|say)\s+(.+?)\s+to\s+(?:my\s+)?(?:e-?mail|mail|gmail)\s*$/i);
  if (plainMail && !/report|document|doc\b|dashboard|alert|summary|file|word/i.test(plainMail[1])) {
    setState({ label: 'Sending email...' });
    const r = await request(`${BASE}/assistant/send-email`, {
      method: 'POST',
      headers: JSON_H,
      body: JSON.stringify({ subject: 'Message from CHAINIQ', message: plainMail[1] }),
    });
    addMsg({ role: 'assistant', text: `Emailed "${plainMail[1]}" to ${r.recipient}.` });
    return;
  }
  if (wantsMail) {
    setState({ label: 'Preparing your report...' });
    let content = '';
    let data: any = null;
    if (/dashboard|chart|graph/i.test(text)) {
      const kind = /vendor|risk/i.test(text) ? 'vendor' : /deliver/i.test(text) ? 'delivery' : 'overview';
      data = await getDashboard(kind);
      content = `CHAINIQ ${kind} dashboard`;
    } else if (/\b(this|it|that|last|above|previous)\b/i.test(text)) {
      const prev = [...state.messages].reverse().find((m) => m.role === 'assistant' && !m.error && m.q !== undefined);
      if (!prev) throw new Error('There is no earlier answer to send yet.');
      content = prev.text;
      data = prev.data ?? null;
    } else {
      const ask = `Write only the document content for this request, without mentioning email: ${text}`;
      const d = await invoke(/\/chat$/, ['post'], { text: ask, convId: state.convId }, { retry: true });
      const cid = pick(d, ['conversation_id']);
      if (cid != null) setState({ convId: String(cid) });
      content = answerOf(d);
    }
    setState({ label: 'Sending email...' });
    const r = await request(`${BASE}/assistant/email-report`, {
      method: 'POST',
      headers: JSON_H,
      body: JSON.stringify({ title: 'CHAINIQ Report', content, data }),
    });
    addMsg({ role: 'assistant', text: `Emailed the Word report to ${r.recipient}.` });
    return;
  }
  if (/dashboard|chart|graph|visuali[sz]/i.test(text)) {
    const kind = /vendor|risk/i.test(text) ? 'vendor' : /deliver/i.test(text) ? 'delivery' : /shipment/i.test(text) ? 'shipment' : 'overview';
    setState({ label: 'Building dashboard...' });
    const data = await getDashboard(kind);
    addMsg({ role: 'assistant', text: `Here is the ${kind} dashboard.`, data, q: text });
  } else if (state.file) {
    await askFile(state.file, text);
  } else {
    const d = await invoke(/\/chat$/, ['post'], { text, convId: state.convId }, { retry: true });
    const cid = pick(d, ['conversation_id', 'conversationId']);
    if (cid != null) setState({ convId: String(cid) });
    addMsg({ role: 'assistant', text: answerOf(d), q: text });
  }
}

async function send(raw: string) {
  const text = raw.trim();
  if (!text || state.pending) return;
  addMsg({ role: 'user', text });
  await exec(text, () => route(text));
}

async function regenerate(m: Msg) {
  if (state.pending || !m.q) return;
  setState({ messages: state.messages.filter((x) => x.id !== m.id) });
  await exec(m.q, () => route(m.q!));
}

function stageFile(f: File) {
  if (!ACCEPT.split(',').some((e) => f.name.toLowerCase().endsWith(e))) {
    addMsg({ role: 'assistant', text: `${f.name} is not a supported type. Use PDF, DOCX, TXT, CSV, XLSX, XLS, CSS or an image.`, error: true });
    return;
  }
  if (f.size > MAX_MB * 1024 * 1024) {
    addMsg({ role: 'assistant', text: `${f.name} is larger than ${MAX_MB} MB. Choose a smaller file.`, error: true });
    return;
  }
  setState({ staged: f });
}

async function uploadStaged(file: File): Promise<FileInfo> {
  const spec = await getSpec();
  const hit = findOp(spec, /\/upload$/, ['post']);
  const schema = unwrap(spec, hit?.op.requestBody?.content?.['multipart/form-data']?.schema);
  let field = 'file';
  for (const [k, raw] of Object.entries<any>(schema?.properties ?? {})) {
    const s = unwrap(spec, raw);
    if (s?.format === 'binary' || s?.items?.format === 'binary') {
      field = k;
      break;
    }
  }
  const fd = new FormData();
  fd.append(field, file);
  if (!state.convId) {
    const c = await invoke(/\/conversations$/, ['post'], {});
    const cid = pick(c, ['conversation_id', 'id']) ?? pick(c?.conversation, ['conversation_id', 'id']);
    if (cid == null) throw new Error('Could not create a conversation.');
    setState({ convId: String(cid) });
  }
  fd.append('conversation_id', state.convId!);
  const d = await invoke(/\/upload$/, ['post'], { convId: state.convId }, { form: fd });
  const id = pick(d, ['file_id', 'id']) ?? pick(d?.file, ['file_id', 'id']);
  if (id == null) throw new Error('Upload worked but no file id came back.');
  return { id, name: file.name, isImage: IMG_RE.test(file.name) };
}

async function sendStaged(raw: string) {
  const file = state.staged;
  if (!file || state.pending) return;
  const isImage = IMG_RE.test(file.name);
  const q =
    raw.trim() ||
    (isImage
      ? 'Describe this image in detail and explain what it shows for a supply chain context.'
      : 'Summarise this document and list the key points, numbers and any risks.');
  setState({ staged: null });
  addMsg({ role: 'user', text: raw.trim() ? `${raw.trim()}\n[Attached: ${file.name}]` : `[Attached: ${file.name}]` });
  await exec(q, async () => {
    setState({ label: isImage ? 'Preparing image...' : 'Uploading...' });
    const small = await shrinkImage(file);
    setState({ label: 'Uploading...' });
    const info = await uploadStaged(small);
    info.name = file.name;
    setState({ file: info });
    await askFile(info, q);
  });
}

const submitText = (t: string) => (state.staged ? sendStaged(t) : send(t));

const nice = (k: string) => k.replace(/_/g, ' ');
const isId = (k: string) => /(^id$|_id$|^id_)/i.test(k);
const valueKeyOf = (row: any) => {
  const nums = Object.keys(row).filter((k) => typeof row[k] === 'number' && !isId(k));
  return nums.find((k) => /(rate|score|percent|pct|amount|value|count|total|delay|price|qty|quantity)/i.test(k)) ?? nums[0];
};
const labelKeyOf = (row: any) => {
  const strs = Object.keys(row).filter((k) => typeof row[k] === 'string');
  return strs.find((k) => /(name|vendor|status|level|category|label)/i.test(k)) ?? strs[0];
};

function Dashboard({ data }: { data: any }) {
  const kpis: [string, any][] = [];
  const lists: [string, any[]][] = [];
  const walk = (obj: any, depth: number) => {
    Object.entries(obj ?? {}).forEach(([k, v]) => {
      if (isId(k)) return;
      if (typeof v === 'number' || (typeof v === 'string' && v.length < 28)) kpis.push([k, v]);
      else if (Array.isArray(v) && v.length && isObj(v[0])) lists.push([k, v]);
      else if (isObj(v) && depth < 2) walk(v, depth + 1);
    });
  };
  walk(data, 0);
  return (
    <div className="aid-dash">
      {kpis.length > 0 && (
        <div className="aid-kpis">
          {kpis.slice(0, 12).map(([k, v], i) => (
            <div className="aid-kpi" key={k + i}>
              <span>{nice(k)}</span>
              <strong>{typeof v === 'number' ? Number(v.toFixed(2)).toLocaleString() : v}</strong>
            </div>
          ))}
        </div>
      )}
      {lists.map(([k, rows]) => {
        const keys = Object.keys(rows[0]);
        const labelKey = labelKeyOf(rows[0]);
        const valueKey = valueKeyOf(rows[0]);
        return (
          <section key={k} className="aid-block">
            <h4>{nice(k)}</h4>
            {labelKey && valueKey && rows.length > 1 && (
              <div className="aid-chart">
                <ResponsiveContainer width="100%" height={230}>
                  <BarChart data={rows.slice(0, 12)}>
                    <CartesianGrid strokeDasharray="3 3" />
                    <XAxis dataKey={labelKey} tick={{ fontSize: 11 }} interval={0} angle={-20} textAnchor="end" height={60} />
                    <YAxis tick={{ fontSize: 11 }} />
                    <Tooltip />
                    <Bar dataKey={valueKey} fill="#1f5fd1" radius={[3, 3, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
            <div className="aid-table-wrap">
              <table>
                <thead>
                  <tr>{keys.slice(0, 6).map((c) => <th key={c}>{nice(c)}</th>)}</tr>
                </thead>
                <tbody>
                  {rows.slice(0, 8).map((r, i) => (
                    <tr key={i}>{keys.slice(0, 6).map((c) => <td key={c}>{isObj(r[c]) ? '...' : String(r[c] ?? '')}</td>)}</tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
        );
      })}
      {kpis.length === 0 && lists.length === 0 && <pre className="aid-raw">{JSON.stringify(data, null, 2)}</pre>}
    </div>
  );
}

const Ico = ({ children, size = 18 }: { children: React.ReactNode; size?: number }) => (
  <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round">
    {children}
  </svg>
);

const QUICK = ['Show vendor dashboard', 'Show delivery dashboard', 'Which purchase orders are delayed?', 'Which vendors are high risk?'];

const titled = new Set<string>();

const PencilIcon = () => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 20h4L19 9l-4-4L4 16z" /></svg>
);
const TrashIcon = () => (
  <svg width="14" height="14" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2" strokeLinecap="round" strokeLinejoin="round"><path d="M4 7h16M9 7V4h6v3M6 7l1 13h10l1-13" /></svg>
);

function HistoryPanel() {
  const s = useSyncExternalStore(subscribe, getState);
  const [chats, setChats] = useState<any[]>([]);
  const [err, setErr] = useState('');

  const load = () =>
    invoke(/\/conversations$/, ['get'], {})
      .then((d) => { setChats(arr(d)); setErr(''); })
      .catch((e) => setErr(e.message));

  useEffect(() => {
    if (s.pending) return;
    const id = s.convId;
    if (id && !titled.has(id)) {
      titled.add(id);
      request(`${BASE}/assistant/conversations/${id}/auto-title`, { method: 'POST' })
        .catch(() => {})
        .finally(load);
    } else {
      load();
    }
  }, [s.pending, s.convId]);

  const newChat = () => setState({ messages: state.messages.slice(0, 1), convId: null, file: null, staged: null });

  const open = async (id: any) => {
    try {
      const d = await invoke(/\/conversations\/\{[^}]+\}$/, ['get'], { fileId: id });
      const rows: any[] = d?.messages ?? arr(d);
      const msgs: Msg[] = rows.map((m) => ({
        id: nextId++,
        role: m.role === 'user' ? 'user' : 'assistant',
        text: String(pick(m, ['content', 'message', 'text']) ?? ''),
      }));
      titled.add(String(id));
      setState({ messages: [state.messages[0], ...msgs], convId: String(id), file: null, staged: null });
      setErr('');
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const rename = async (id: any, old: string) => {
    const t = window.prompt('Rename chat', old);
    if (!t || !t.trim()) return;
    try {
      await request(`${BASE}/assistant/conversations/${id}`, { method: 'PATCH', headers: JSON_H, body: JSON.stringify({ title: t.trim() }) });
      load();
    } catch (e: any) {
      setErr(e.message);
    }
  };

  const remove = async (id: any) => {
    if (!window.confirm('Delete this chat permanently?')) return;
    try {
      await request(`${BASE}/assistant/conversations/${id}`, { method: 'DELETE' });
      setChats((list) => list.filter((c) => pick(c, ['conversation_id', 'id']) !== id));
      if (String(id) === state.convId) newChat();
      setErr('');
    } catch (e: any) {
      setErr(e.message);
    }
  };

  return (
    <aside className="aid-side">
      <button className="aid-new" disabled={s.pending} onClick={newChat}>+ New chat</button>
      {err && <div className="aid-miceerr">{err}</div>}
      {chats.map((c) => {
        const id = pick(c, ['conversation_id', 'id']);
        const title = String(pick(c, ['title', 'name']) ?? 'Chat');
        return (
          <div key={id} className="aid-row">
            <button className={String(id) === s.convId ? 'on' : ''} disabled={s.pending} onClick={() => open(id)}>{title}</button>
            <button className="ic" title="Rename chat" aria-label="Rename chat" disabled={s.pending} onClick={() => rename(id, title)}><PencilIcon /></button>
            <button className="ic" title="Delete chat" aria-label="Delete chat" disabled={s.pending} onClick={() => remove(id)}><TrashIcon /></button>
          </div>
        );
      })}
    </aside>
  );
}

export default function AIAssistant() {
  return (
    <div className="aid-layout">
      <HistoryPanel />
      <ChatPanel />
    </div>
  );
}

function ChatPanel() {
  const s = useSyncExternalStore(subscribe, getState);
  const [input, setInput] = useState('');
  const [listening, setListening] = useState(false);
  const [micError, setMicError] = useState('');
  const [secs, setSecs] = useState(0);
  const [speakingId, setSpeakingId] = useState<number | null>(null);
  const [copiedId, setCopiedId] = useState<number | null>(null);
  const fileRef = useRef<HTMLInputElement>(null);
  const endRef = useRef<HTMLDivElement>(null);
  const recRef = useRef<any>(null);

  const preview = useMemo(() => (s.staged && s.staged.type.startsWith('image/') ? URL.createObjectURL(s.staged) : null), [s.staged]);
  useEffect(() => () => {
    if (preview) URL.revokeObjectURL(preview);
  }, [preview]);

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [s.messages.length, s.pending]);

  useEffect(() => {
    if (!s.pending) {
      setSecs(0);
      return;
    }
    const t = setInterval(() => setSecs((x) => x + 1), 1000);
    return () => clearInterval(t);
  }, [s.pending]);

  useEffect(() => {
    getSpec().catch(() => undefined);
    return () => {
      recRef.current?.stop?.();
      if ('speechSynthesis' in window) window.speechSynthesis.cancel();
    };
  }, []);

  const submit = () => {
    const t = input;
    setInput('');
    submitText(t);
  };

  const toggleSpeak = (m: Msg) => {
    if (!('speechSynthesis' in window)) return;
    const ss = window.speechSynthesis;
    if (speakingId === m.id) {
      ss.cancel();
      setSpeakingId(null);
      return;
    }
    ss.cancel();
    const u = new SpeechSynthesisUtterance(m.text.slice(0, 1500));
    u.lang = 'en-IN';
    u.onend = u.onerror = () => setSpeakingId((cur) => (cur === m.id ? null : cur));
    setSpeakingId(m.id);
    ss.speak(u);
  };

  const copy = async (m: Msg) => {
    try {
      await navigator.clipboard.writeText(m.text);
      setCopiedId(m.id);
      setTimeout(() => setCopiedId((c) => (c === m.id ? null : c)), 1500);
    } catch {
      /* clipboard blocked */
    }
  };

  const toggleMic = () => {
    setMicError('');
    if (listening) {
      recRef.current?.finish();
      return;
    }
    const SR = (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition;
    if (!SR) {
      setMicError('Voice input needs Microsoft Edge or Chrome.');
      return;
    }
    const rec = new SR();
    rec.lang = 'en-IN';
    rec.continuous = true;
    rec.interimResults = true;
    let done = false;
    let base = '';
    let latest = '';
    let timer: any;
    const close = () => {
      done = true;
      clearTimeout(timer);
      rec.abort();
      setListening(false);
    };
    const finish = () => {
      if (done) return;
      close();
      if (latest && !state.pending) {
        setInput('');
        submitText(latest);
      }
    };
    const wait = (ms: number) => {
      clearTimeout(timer);
      timer = setTimeout(finish, ms);
    };
    rec.onresult = (e: any) => {
      const said = Array.from(e.results).map((r: any) => r[0].transcript).join(' ');
      latest = `${base} ${said}`.replace(/\s+/g, ' ').trim();
      setInput(latest);
      wait(3000);
    };
    rec.onerror = (e: any) => {
      if (e.error === 'no-speech' || e.error === 'aborted') return;
      close();
      setMicError(`Voice error: ${e.error}`);
    };
    rec.onend = () => {
      if (done) return;
      base = latest;
      try {
        rec.start();
      } catch {
        finish();
      }
    };
    recRef.current = { finish, stop: close };
    rec.start();
    setListening(true);
    wait(10000);
  };

  return (
    <div className="aid-root">
      <header className="aid-head">
        <div>
          <h2>AI Assistant</h2>
          <p>Runs on your computer. Replies keep working if you open another page.</p>
        </div>
        {s.pending && <span className="aid-badge">Working {secs}s</span>}
      </header>

      <div className="aid-feed" aria-live="polite">
        {s.messages.map((m) => (
          <div key={m.id} className={`aid-msg ${m.role}${m.error ? ' err' : ''}`}>
            <div className="aid-bubble">
              <div className="aid-text">{m.text}</div>
              {m.role === 'user' && (
                <div className="aid-actions">
                  <button className="aid-act" title="Copy" aria-label="Copy message" onClick={() => copy(m)}>
                    {copiedId === m.id ? <Ico><path d="M5 12l5 5 9-10" /></Ico> : <Ico><rect x="9" y="9" width="11" height="11" rx="2" /><path d="M5 15V6a2 2 0 0 1 2-2h9" /></Ico>}
                  </button>
                  <button className="aid-act" title="Edit" aria-label="Edit message" onClick={() => setInput(m.text.split('\n[Attached:')[0])}>
                    <Ico><path d="M4 20h4L19 9l-4-4L4 16z" /></Ico>
                  </button>
                </div>
              )}
              {m.data && <Dashboard data={m.data} />}
              {m.role === 'assistant' && m.q !== undefined && (
                <div className="aid-actions">
                  <button className="aid-act" title={copiedId === m.id ? 'Copied' : 'Copy'} aria-label="Copy reply" onClick={() => copy(m)}>
                      {copiedId === m.id ? <Ico><path d="M5 12l5 5 9-10" /></Ico> : <Ico><rect x="9" y="9" width="11" height="11" rx="2" /><path d="M5 15V6a2 2 0 0 1 2-2h9" /></Ico>}
                    </button>
                  <button className={`aid-act${speakingId === m.id ? ' on' : ''}`} title={speakingId === m.id ? 'Stop reading' : 'Read aloud'} aria-label="Read aloud" onClick={() => toggleSpeak(m)}>
                      {speakingId === m.id ? <Ico><rect x="6" y="6" width="12" height="12" rx="2" /></Ico> : <Ico><path d="M11 5 6 9H3v6h3l5 4z" /><path d="M15.5 8.5a5 5 0 0 1 0 7M18.5 5.5a9 9 0 0 1 0 13" /></Ico>}
                    </button>
                  <button className="aid-act" title="Regenerate" aria-label="Regenerate reply" disabled={s.pending} onClick={() => regenerate(m)}>
                    <Ico><path d="M20 12a8 8 0 1 1-2.4-5.7M20 4v5h-5" /></Ico>
                  </button>
                </div>
              )}
            </div>
          </div>
        ))}
        {s.pending && (
          <div className="aid-msg assistant">
            <div className="aid-bubble aid-wait">
              <span className="aid-dots"><i /><i /><i /></span> {s.label}
            </div>
          </div>
        )}
        <div ref={endRef} />
      </div>

      <div className="aid-quick">
        {QUICK.map((q) => (
          <button key={q} disabled={s.pending} onClick={() => send(q)}>{q}</button>
        ))}
      </div>

      {s.staged && (
        <div className="aid-chip">
          {preview ? <img src={preview} alt="" className="aid-thumb" /> : <Ico><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" /><path d="M14 3v5h5" /></Ico>}
          <span>
            <b>{s.staged.name}</b> ready. Type your question, then press Send.
          </span>
          <button aria-label="Remove attachment" onClick={() => setState({ staged: null })}>x</button>
        </div>
      )}
      {!s.staged && s.file && (
        <div className="aid-chip">
          Asking about: <b>{s.file.name}</b>
          <button aria-label="Stop asking about this file" onClick={() => setState({ file: null })}>x</button>
        </div>
      )}
      {micError && <div className="aid-miceerr">{micError}</div>}

      <div className="aid-composer">
        <input
          ref={fileRef}
          type="file"
          accept={ACCEPT}
          hidden
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) stageFile(f);
            e.target.value = '';
          }}
        />
        <button className="aid-icon" aria-label="Attach file" title="Attach PDF, document or image" disabled={s.pending} onClick={() => fileRef.current?.click()}>
          <Ico size={20}><path d="M12 5v14M5 12h14" /></Ico>
        </button>
        <button className={`aid-icon${listening ? ' live' : ''}`} aria-label={listening ? 'Stop listening' : 'Speak'} title={listening ? 'Listening... tap to stop' : 'Speak'} onClick={toggleMic}>
          <Ico size={20}><rect x="9" y="3" width="6" height="11" rx="3" /><path d="M5 11a7 7 0 0 0 14 0M12 18v3" /></Ico>
        </button>
        <input
          className="aid-input"
          value={input}
          placeholder={s.staged ? 'Ask about this file, or press Send to summarise it...' : s.file ? `Ask about ${s.file.name}...` : 'Ask anything about your supply chain...'}
          onChange={(e) => setInput(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && submit()}
        />
        <button className="aid-send" disabled={s.pending || (!input.trim() && !s.staged)} onClick={submit}>
          Send
        </button>
      </div>
    </div>
  );
}
