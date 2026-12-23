import { useEffect, useState } from 'react'
import { CheckCircle2, RefreshCw, XCircle } from 'lucide-react'
import { api } from '../services/api'

const Row = ({ ok, label, detail }) => (
  <div className="flex items-start gap-3 py-2.5">
    {ok ? <CheckCircle2 size={18} className="mt-0.5 text-emerald-600" /> : <XCircle size={18} className="mt-0.5 text-red-500" />}
    <div><div className="text-sm font-medium">{label}</div><div className="text-xs text-slate-500">{detail}</div></div>
  </div>
)

export default function SettingsPage() {
  const [h, setH] = useState(null)
  const [err, setErr] = useState(null)
  const load = () => { setErr(null); api.health().then(setH).catch((e) => { setH(null); setErr(e.message) }) }
  useEffect(load, [])
  const m = h?.models
  return (
    <div className="h-full overflow-y-auto"><div className="mx-auto max-w-2xl px-4 py-8">
      <div className="flex items-center"><h1 className="text-xl font-semibold">Settings & system status</h1>
        <button onClick={load} className="ml-auto flex items-center gap-1 text-sm text-slate-500 hover:text-slate-800"><RefreshCw size={14} /> Refresh</button></div>
      {err && <p className="mt-4 rounded-lg border border-red-200 bg-red-50 p-3 text-sm text-red-800">{err}</p>}
      {h && (
        <div className="mt-4 divide-y divide-slate-100 rounded-xl border border-slate-200 px-4">
          <Row ok label="Backend API" detail="Running" />
          <Row ok={h.ollama.available} label="Ollama" detail={h.ollama.available ? `Connected at ${h.ollama.base_url} (v${h.ollama.version})` : `Not reachable at ${h.ollama.base_url}. Start Ollama.`} />
          <Row ok={m.chat.installed} label={`Chat model: ${m.chat.name}`} detail={m.chat.installed ? 'Installed' : `Not installed. Run: ollama pull ${m.chat.name}`} />
          <Row ok={m.embedding.installed} label={`Embedding model: ${m.embedding.name}`} detail={m.embedding.installed ? 'Installed' : `Not installed. Run: ollama pull ${m.embedding.name}`} />
          <Row ok={h.vector_store.available} label="Vector database (ChromaDB)" detail={h.vector_store.available ? `${h.vector_store.chunk_count} chunks from ${h.documents.indexed} indexed document(s)` : 'Unavailable'} />
        </div>
      )}
      <p className="mt-6 text-xs text-slate-500">Models, chunk sizes, retrieval thresholds and admin credentials are configured in <code>backend/.env</code> (see the README). Restart the backend after changing them.</p>
    </div></div>
  )
}
