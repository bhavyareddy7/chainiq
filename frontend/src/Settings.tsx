// @ts-nocheck
import { useEffect, useState } from 'react'

const call = async (path, method = 'GET', body) => {
  const res = await fetch('/api' + path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  })
  const text = await res.text()
  let data = text
  try { data = JSON.parse(text) } catch {}
  if (!res.ok) throw new Error(typeof data === 'object' ? JSON.stringify(data.detail ?? data) : text)
  return data
}
const rowsOf = (d) => (Array.isArray(d) ? d : Object.values(d ?? {}).find(Array.isArray) ?? [])

const card = { background: '#fff', border: '1px solid #e6eaf2', borderRadius: 12, padding: 20, marginBottom: 16, maxWidth: 760 }
const input = { display: 'block', width: '100%', boxSizing: 'border-box', padding: 10, margin: '6px 0 12px', border: '1px solid #c5d0dc', borderRadius: 8 }
const btn = { padding: '9px 16px', marginRight: 8, border: 0, borderRadius: 8, background: '#2f6df6', color: '#fff', cursor: 'pointer' }
const danger = { ...btn, background: '#d92d20' }
const th = { textAlign: 'left', padding: '6px 8px', background: '#f3f6fa', textTransform: 'capitalize', whiteSpace: 'nowrap' }
const td = { padding: '6px 8px', borderBottom: '1px solid #eef1f6' }

const Table = ({ rows }) => {
  if (!rows.length) return <p style={{ color: '#6b7a90' }}>Nothing to show yet.</p>
  const keys = Object.keys(rows[0]).filter((k) => !/(^id$|_id$)/i.test(k) && typeof rows[0][k] !== 'object').slice(0, 5)
  return (
    <div style={{ overflowX: 'auto' }}>
      <table style={{ borderCollapse: 'collapse', width: '100%', fontSize: 13 }}>
        <thead><tr>{keys.map((k) => <th key={k} style={th}>{k.replace(/_/g, ' ')}</th>)}</tr></thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>{keys.map((k) => <td key={k} style={td}>{String(r[k] ?? '').slice(0, 80)}</td>)}</tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

export default function Settings() {
  const [tab, setTab] = useState('Alerts')
  const [email, setEmail] = useState('')
  const [enabled, setEnabled] = useState(false)
  const [loaded, setLoaded] = useState(false)
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [alerts, setAlerts] = useState([])
  const [activity, setActivity] = useState([])
  const [chats, setChats] = useState([])
  const [backend, setBackend] = useState('Checking...')

  const load = () => {
    call('/health').then(() => setBackend('Connected')).catch(() => setBackend('Not reachable'))
    call('/assistant/alerts/settings')
      .then((d) => { setEmail(d.recipient_email || ''); setEnabled(!!d.enabled); setLoaded(true) })
      .catch((e) => setNote(e.message))
    call('/assistant/alerts?limit=10').then((d) => setAlerts(rowsOf(d))).catch(() => {})
    call('/assistant/activity?limit=15').then((d) => setActivity(rowsOf(d))).catch(() => {})
    call('/assistant/conversations').then((d) => setChats(rowsOf(d))).catch(() => {})
  }
  useEffect(load, [])

  const run = async (fn) => {
    setBusy(true)
    setNote('Working...')
    try { setNote(await fn()) } catch (e) { setNote('Failed: ' + e.message) }
    setBusy(false)
  }
  const save = () => run(async () => {
    await call('/assistant/alerts/settings', 'POST', { enabled, recipient_email: email })
    return 'Saved.'
  })
  const send = () => run(async () => {
    const scan = await call('/assistant/alerts/scan', 'POST')
    const r = await call('/assistant/alerts/send-pending', 'POST')
    load()
    return `${scan.created_count} new alert(s). ` + (r.sent ? `Emailed ${r.alert_count}.` : r.reason)
  })
  const deleteAll = () => {
    if (!window.confirm(`Delete all ${chats.length} assistant chats permanently?`)) return
    run(async () => {
      for (const c of chats) await call('/assistant/conversations/' + (c.conversation_id ?? c.id), 'DELETE')
      setChats([])
      return 'All chats deleted.'
    })
  }

  return (
    <div style={{ padding: 32, color: '#1c2740' }}>
      <h1>Settings</h1>
      <div style={{ marginBottom: 16 }}>
        {['Alerts', 'Activity', 'System', 'Data'].map((t) => (
          <button key={t} onClick={() => setTab(t)}
            style={{ ...btn, background: tab === t ? '#2f6df6' : '#e8eef9', color: tab === t ? '#fff' : '#1c2740' }}>{t}</button>
        ))}
      </div>

      {tab === 'Alerts' && (
        <>
          <div style={card}>
            <h3>Email alerts</h3>
            <label>Alert email
              <input style={input} type="email" value={email} onChange={(e) => setEmail(e.target.value)} />
            </label>
            <label style={{ display: 'block', marginBottom: 12 }}>
              <input type="checkbox" checked={enabled} onChange={(e) => setEnabled(e.target.checked)} /> Enable email alerts
            </label>
            <button style={btn} disabled={busy || !loaded} onClick={save}>Save</button>
            <button style={btn} disabled={busy || !loaded} onClick={send}>Scan and send now</button>
            <p role="status">{note}</p>
          </div>
          <div style={card}><h3>Recent alerts</h3><Table rows={alerts} /></div>
        </>
      )}

      {tab === 'Activity' && (
        <div style={card}>
          <h3>Assistant activity</h3>
          <button style={btn} onClick={load}>Refresh</button>
          <Table rows={activity} />
        </div>
      )}

      {tab === 'System' && (
        <div style={card}>
          <h3>System status</h3>
          <p>Backend: {backend}</p>
          <p>Email alerts: {enabled ? 'On' : 'Off'} ({email || 'no address saved'})</p>
          <p>Saved assistant chats: {chats.length}</p>
          <p>Stored alerts shown: {alerts.length}</p>
          <p style={{ color: '#6b7a90' }}>All data in this app is synthetic demonstration data.</p>
        </div>
      )}

      {tab === 'Data' && (
        <div style={card}>
          <h3>Assistant data</h3>
          <p>You have {chats.length} saved chat(s). Deleting also removes their uploaded files and cannot be undone.</p>
          <button style={danger} disabled={busy || !chats.length} onClick={deleteAll}>Delete all chats</button>
          <p role="status">{note}</p>
        </div>
      )}
    </div>
  )
}
