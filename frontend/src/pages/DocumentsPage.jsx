import { useCallback, useEffect, useRef, useState } from 'react'
import { AlertTriangle, CheckCircle2, Loader2, LogOut, RefreshCw, Trash2, Upload } from 'lucide-react'
import AdminLogin from '../components/AdminLogin'
import { api, auth } from '../services/api'

const STATUS = {
  indexed: ['Indexed', 'bg-emerald-50 text-emerald-700'],
  processing: ['Processing', 'bg-amber-50 text-amber-700'],
  failed: ['Failed', 'bg-red-50 text-red-700'],
}

export default function DocumentsPage() {
  const [admin, setAdmin] = useState(auth.token ? '…' : null)
  const [docs, setDocs] = useState([])
  const [busy, setBusy] = useState(null) // 'upload' or a document id
  const [msg, setMsg] = useState(null) // { type: 'error' | 'ok', text }
  const [replace, setReplace] = useState(false)
  const fileRef = useRef(null)

  const load = useCallback(async () => {
    try { setDocs(await api.documents()); setAdmin((a) => (a === '…' ? 'admin' : a)) }
    catch (e) { if (e.status === 401) setAdmin(null); else setMsg({ type: 'error', text: e.message }) }
  }, [])
  useEffect(() => { if (auth.token) load() }, [load, admin])

  if (!admin) return <div className="h-full overflow-y-auto px-4"><AdminLogin onLoggedIn={(u) => { setAdmin(u) }} /></div>

  const run = async (key, fn, okText) => {
    setBusy(key); setMsg(null)
    try { await fn(); setMsg({ type: 'ok', text: okText }) } catch (e) { setMsg({ type: 'error', text: e.message }) }
    setBusy(null); load()
  }
  const onFiles = async (e) => {
    const files = [...e.target.files]; e.target.value = ''
    for (const f of files) await run('upload', () => api.upload(f, replace), `Uploaded and indexed ${f.name}.`)
  }

  return (
    <div className="h-full overflow-y-auto">
      <div className="mx-auto max-w-4xl px-4 py-8">
        <div className="flex flex-wrap items-center gap-3">
          <h1 className="text-xl font-semibold">Document management</h1>
          <button onClick={() => { auth.token = null; setAdmin(null) }} className="ml-auto flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"><LogOut size={14} /> Log out</button>
        </div>
        <p className="mt-1 text-sm text-slate-500">Upload PDF or DOCX policy documents. They are split into chunks, embedded locally with Ollama and stored in the vector database.</p>

        <div className="mt-5 flex flex-wrap items-center gap-4 rounded-xl border border-dashed border-slate-300 bg-slate-50 p-4">
          <input ref={fileRef} type="file" multiple accept=".pdf,.docx" className="hidden" onChange={onFiles} />
          <button onClick={() => fileRef.current.click()} disabled={busy === 'upload'}
            className="flex items-center gap-2 rounded-lg bg-brand-600 px-4 py-2 text-sm font-medium text-white hover:bg-brand-700 disabled:bg-slate-400">
            {busy === 'upload' ? <Loader2 size={16} className="animate-spin" /> : <Upload size={16} />} {busy === 'upload' ? 'Processing…' : 'Upload documents'}
          </button>
          <label className="flex items-center gap-2 text-sm text-slate-600">
            <input type="checkbox" checked={replace} onChange={(e) => setReplace(e.target.checked)} /> Replace existing document with the same file name
          </label>
        </div>

        {msg && (
          <div className={`mt-4 flex items-start gap-2 rounded-lg border px-3 py-2 text-sm ${msg.type === 'error' ? 'border-red-200 bg-red-50 text-red-800' : 'border-emerald-200 bg-emerald-50 text-emerald-800'}`}>
            {msg.type === 'error' ? <AlertTriangle size={16} className="mt-0.5 shrink-0" /> : <CheckCircle2 size={16} className="mt-0.5 shrink-0" />}{msg.text}
          </div>
        )}

        <div className="mt-6 overflow-x-auto rounded-xl border border-slate-200">
          <table className="w-full text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr><th className="px-4 py-2">Document</th><th className="px-4 py-2">Status</th><th className="px-4 py-2">Pages</th><th className="px-4 py-2">Chunks</th><th className="px-4 py-2 text-right">Actions</th></tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {docs.length === 0 && <tr><td colSpan={5} className="px-4 py-8 text-center text-slate-400">No documents uploaded yet.</td></tr>}
              {docs.map((d) => {
                const [label, cls] = STATUS[d.status] || [d.status, 'bg-slate-100']
                return (
                  <tr key={d.id} className="align-top">
                    <td className="px-4 py-3"><div className="font-medium">{d.filename}</div><div className="text-xs text-slate-400">{(d.file_size / 1024).toFixed(0)} KB · updated {new Date(d.updated_at).toLocaleString()}</div>
                      {d.error && <div className="mt-1 text-xs text-red-600">{d.error}</div>}</td>
                    <td className="px-4 py-3"><span className={`rounded-full px-2 py-0.5 text-xs font-medium ${cls}`}>{label}</span></td>
                    <td className="px-4 py-3">{d.page_count || '–'}</td>
                    <td className="px-4 py-3">{d.chunk_count}</td>
                    <td className="px-4 py-3">
                      <div className="flex justify-end gap-1">
                        <button title="Re-index" disabled={!!busy} onClick={() => run(d.id, () => api.reindex(d.id), `Re-indexed ${d.filename}.`)} className="rounded-lg p-2 text-slate-500 hover:bg-slate-100 disabled:opacity-40">
                          {busy === d.id ? <Loader2 size={16} className="animate-spin" /> : <RefreshCw size={16} />}</button>
                        <button title="Delete" disabled={!!busy} onClick={() => confirm(`Delete ${d.filename} and its indexed chunks?`) && run(d.id, () => api.deleteDocument(d.id), `Deleted ${d.filename}.`)} className="rounded-lg p-2 text-red-500 hover:bg-red-50 disabled:opacity-40"><Trash2 size={16} /></button>
                      </div>
                    </td>
                  </tr>
                )
              })}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  )
}
