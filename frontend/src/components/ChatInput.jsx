import { useEffect, useRef, useState } from 'react'
import { SendHorizonal } from 'lucide-react'

export default function ChatInput({ onSend, disabled, restore }) {
  const [text, setText] = useState('')
  const ref = useRef(null)
  useEffect(() => { if (restore) setText(restore) }, [restore])
  useEffect(() => { const el = ref.current; if (el) { el.style.height = 'auto'; el.style.height = Math.min(el.scrollHeight, 160) + 'px' } }, [text])

  const submit = async () => {
    const q = text.trim()
    if (!q || disabled) return
    setText('')
    const failed = await onSend(q)
    if (failed) setText(failed)
  }
  return (
    <div className="border-t border-slate-200 bg-white px-4 py-3">
      <div className="mx-auto flex max-w-3xl items-end gap-2 rounded-2xl border border-slate-300 bg-white px-3 py-2 focus-within:border-brand-500 focus-within:ring-2 focus-within:ring-brand-100">
        <textarea ref={ref} rows={1} value={text} maxLength={1500} placeholder="Ask a question about company policies…"
          className="max-h-40 flex-1 resize-none bg-transparent py-1.5 text-sm outline-none"
          onChange={(e) => setText(e.target.value)}
          onKeyDown={(e) => { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit() } }} />
        <button onClick={submit} disabled={disabled || !text.trim()} aria-label="Send"
          className="grid h-9 w-9 place-items-center rounded-xl bg-brand-600 text-white transition hover:bg-brand-700 disabled:cursor-not-allowed disabled:bg-slate-300">
          <SendHorizonal size={16} />
        </button>
      </div>
      <p className="mx-auto mt-1.5 max-w-3xl text-center text-[11px] text-slate-400">Answers come only from the uploaded policy documents. Check the sources and contact HR for important decisions.</p>
    </div>
  )
}
