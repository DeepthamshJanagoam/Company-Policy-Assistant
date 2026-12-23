import { useState } from 'react'
import { ChevronDown, FileText } from 'lucide-react'

// Sources come straight from the backend's retrieval metadata - the frontend never builds citations itself.
export default function SourceList({ sources }) {
  const [openIdx, setOpenIdx] = useState(null)
  if (!sources?.length) return null
  return (
    <div className="mt-3 border-t border-slate-200 pt-2">
      <div className="mb-1 text-xs font-semibold uppercase tracking-wide text-slate-500">Sources</div>
      <ul className="space-y-1">
        {sources.map((s, i) => {
          const loc = s.page != null ? `Page ${s.page}` : s.section ? `Section: ${s.section}` : null
          return (
            <li key={i}>
              <button onClick={() => setOpenIdx(openIdx === i ? null : i)}
                className="flex w-full items-center gap-2 rounded-md bg-slate-50 px-2 py-1.5 text-left text-xs text-slate-700 hover:bg-brand-50">
                <span className="grid h-4 w-4 shrink-0 place-items-center rounded bg-brand-100 text-[10px] font-semibold text-brand-700">{i + 1}</span>
                <FileText size={13} className="shrink-0 text-brand-600" />
                <span className="truncate font-medium">{s.filename}</span>
                {loc && <span className="shrink-0 text-slate-500">· {loc}</span>}
                <ChevronDown size={14} className={`ml-auto shrink-0 transition ${openIdx === i ? 'rotate-180' : ''}`} />
              </button>
              {openIdx === i && <blockquote className="mt-1 whitespace-pre-wrap rounded-md border-l-4 border-brand-500 bg-white px-3 py-2 text-xs text-slate-600">{s.snippet}</blockquote>}
            </li>
          )
        })}
      </ul>
    </div>
  )
}
