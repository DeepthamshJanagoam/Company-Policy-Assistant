import { useState } from 'react'
import { Lock } from 'lucide-react'
import { api, auth } from '../services/api'

export default function AdminLogin({ onLoggedIn }) {
  const [u, setU] = useState('')
  const [p, setP] = useState('')
  const [err, setErr] = useState(null)
  const [busy, setBusy] = useState(false)

  const submit = async (e) => {
    e.preventDefault()
    setBusy(true); setErr(null)
    try { const r = await api.login(u, p); auth.token = r.token; onLoggedIn(r.username) }
    catch (ex) { setErr(ex.message) } finally { setBusy(false) }
  }
  const field = 'w-full rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-brand-500 focus:ring-2 focus:ring-brand-100'
  return (
    <form onSubmit={submit} className="mx-auto mt-16 w-full max-w-sm space-y-3 rounded-2xl border border-slate-200 p-6 shadow-sm">
      <div className="flex items-center gap-2 text-lg font-semibold"><Lock size={18} /> Administrator login</div>
      <p className="text-xs text-slate-500">Only administrators can manage policy documents. Employees can only ask questions.</p>
      <input className={field} placeholder="Username" autoComplete="username" value={u} onChange={(e) => setU(e.target.value)} />
      <input className={field} placeholder="Password" type="password" autoComplete="current-password" value={p} onChange={(e) => setP(e.target.value)} />
      {err && <p className="text-sm text-red-600">{err}</p>}
      <button disabled={busy || !u || !p} className="w-full rounded-lg bg-brand-600 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:bg-slate-300">{busy ? 'Signing in…' : 'Sign in'}</button>
      <p className="text-[11px] text-slate-400">Prototype login only; not production-grade authentication.</p>
    </form>
  )
}
