// @ts-nocheck
import { useEffect, useState } from 'react'

const api = async (path, method = 'GET', body) => {
  const res = await fetch('/api' + path, {
    method,
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  })
  const data = await res.json()
  if (!res.ok) throw new Error(JSON.stringify(data.detail ?? data))
  return data
}

export default function Settings() {
  const [email, setEmail] = useState('')
  const [enabled, setEnabled] = useState(false)
  const [status, setStatus] = useState('Checking...')
  const [note, setNote] = useState('')
  const [busy, setBusy] = useState(false)
  const [loaded, setLoaded] = useState(false)

  useEffect(() => {
    api('/health').then(() => setStatus('Connected')).catch(() => setStatus('Not reachable'))
    api('/assistant/alerts/settings')
      .then((d) => { setEmail(d.recipient_email || ''); setEnabled(!!d.enabled); setLoaded(true) })
      .catch((e) => setNote(e.message))
  }, [])

  const run = async (fn) => {
    setBusy(true)
    setNote('Working...')
    try { setNote(await fn()) } catch (e) { setNote('Failed: ' + e.message) }
    setBusy(false)
  }

  const save = () => run(async () => {
    await api('/assistant/alerts/settings', 'POST', { enabled, recipient_email: email })
    return 'Saved.'
  })

  const send = () => run(async () => {
    const scan = await api('/assistant/alerts/scan', 'POST')
    const r = await api('/assistant/alerts/send-pending', 'POST')
    return `${scan.created_count} new alert(s). ` + (r.sent ? `Emailed ${r.alert_count}.` : r.reason)
  })

  const card = { background: '#fff', border: '1px solid #e6eaf2', borderRadius: 12, padding: 20, marginBottom: 16, maxWidth: 560 }
  const input = { display: 'block', width: '100%', boxSizing: 'border-box', padding: 10, margin: '6px 0 12px', border: '1px solid #c5d0dc', borderRadius: 8 }
  const btn = { padding: '9px 16px', marginRight: 8, border: 0, borderRadius: 8, background: '#2f6df6', color: '#fff', cursor: 'pointer' }

  return (
    <div style={{ padding: 32, color: '#1c2740' }}>
      <h1>Settings</h1>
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
      <div style={card}>
        <h3>System</h3>
        <p>Backend: {status}</p>
      </div>
    </div>
  )
}
