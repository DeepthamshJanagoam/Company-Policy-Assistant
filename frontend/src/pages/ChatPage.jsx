import { useEffect, useRef } from 'react'
import { AlertTriangle, Bot, Eraser, ShieldCheck, X } from 'lucide-react'
import MessageBubble from '../components/MessageBubble'
import ChatInput from '../components/ChatInput'

const SUGGESTIONS = [
  'What is the leave policy?',
  'How does the work-from-home policy work?',
  'What is the reimbursement procedure?',
  'What are the employee code of conduct guidelines?',
  "What are the company's information security rules?",
]

export default function ChatPage({ chat }) {
  const { messages, loading, error, setError, send, clearCurrent } = chat
  const endRef = useRef(null)
  useEffect(() => { endRef.current?.scrollIntoView({ behavior: 'smooth' }) }, [messages, loading])

  return (
    <div className="flex h-full flex-col">
      {messages.length > 0 && (
        <div className="flex justify-end border-b border-slate-100 px-4 py-2">
          <button onClick={clearCurrent} className="flex items-center gap-1 text-xs text-slate-500 hover:text-slate-800"><Eraser size={14} /> Clear this conversation</button>
        </div>
      )}
      <div className="flex-1 overflow-y-auto">
        {messages.length === 0 ? (
          <div className="mx-auto flex h-full max-w-2xl flex-col items-center justify-center px-6 py-10 text-center">
            <div className="mb-4 grid h-14 w-14 place-items-center rounded-2xl bg-brand-50 text-brand-600"><ShieldCheck size={30} /></div>
            <h1 className="text-2xl font-semibold text-slate-900">Company Policy Assistant</h1>
            <p className="mt-2 max-w-md text-sm text-slate-500">Ask about leave, working from home, travel expenses, conduct or IT security. Answers are based only on the company's policy documents and always show their sources.</p>
            <div className="mt-6 grid w-full gap-2 sm:grid-cols-2">
              {SUGGESTIONS.map((s) => (
                <button key={s} onClick={() => send(s)} disabled={loading}
                  className="rounded-xl border border-slate-200 px-4 py-3 text-left text-sm text-slate-700 transition hover:border-brand-500 hover:bg-brand-50 disabled:opacity-50">{s}</button>
              ))}
            </div>
          </div>
        ) : (
          <div className="mx-auto max-w-3xl space-y-5 px-4 py-6">
            {messages.map((m) => <MessageBubble key={m.id} m={m} />)}
            {loading && (
              <div className="flex gap-3">
                <div className="grid h-8 w-8 place-items-center rounded-full bg-brand-600 text-white"><Bot size={16} /></div>
                <div className="flex items-center gap-1.5 rounded-2xl border border-slate-200 bg-white px-4 py-4 shadow-sm" aria-label="Assistant is thinking">
                  <span className="dot h-2 w-2 rounded-full bg-brand-500" /><span className="dot h-2 w-2 rounded-full bg-brand-500" /><span className="dot h-2 w-2 rounded-full bg-brand-500" />
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>
        )}
      </div>
      {error && (
        <div className="mx-auto mb-2 flex w-full max-w-3xl items-start gap-2 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-800">
          <AlertTriangle size={16} className="mt-0.5 shrink-0" /><span className="flex-1">{error}</span>
          <button onClick={() => setError(null)} aria-label="Dismiss"><X size={16} /></button>
        </div>
      )}
      <ChatInput onSend={send} disabled={loading} />
    </div>
  )
}
