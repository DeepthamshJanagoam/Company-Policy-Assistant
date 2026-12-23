import { FileText, MessageSquarePlus, MessageSquare, Settings, ShieldCheck, Trash2, X } from 'lucide-react'

export default function Sidebar({ view, setView, chat, open, onClose }) {
  const nav = (v) => { setView(v); onClose() }
  const item = (v) => `flex items-center gap-2 rounded-lg px-3 py-2 text-sm w-full text-left ${view === v ? 'bg-white/15 text-white' : 'text-slate-300 hover:bg-white/10'}`
  return (
    <>
      {open && <div className="fixed inset-0 z-20 bg-black/40 md:hidden" onClick={onClose} />}
      <aside className={`fixed z-30 inset-y-0 left-0 w-72 flex flex-col bg-brand-900 text-slate-200 transition-transform md:static md:translate-x-0 ${open ? 'translate-x-0' : '-translate-x-full'}`}>
        <div className="flex items-center gap-2 px-4 py-4">
          <div className="grid h-9 w-9 place-items-center rounded-lg bg-brand-500"><ShieldCheck size={20} className="text-white" /></div>
          <div className="leading-tight"><div className="font-semibold text-white">Policy Assistant</div><div className="text-xs text-slate-400">Company policies, answered</div></div>
          <button className="ml-auto md:hidden" onClick={onClose} aria-label="Close menu"><X size={18} /></button>
        </div>

        <div className="px-3">
          <button onClick={() => { chat.newChat(); nav('chat') }}
            className="flex w-full items-center gap-2 rounded-lg border border-white/20 px-3 py-2 text-sm font-medium text-white hover:bg-white/10">
            <MessageSquarePlus size={16} /> New chat
          </button>
        </div>

        <div className="mt-4 flex-1 overflow-y-auto px-3">
          <div className="px-1 pb-1 text-xs font-semibold uppercase tracking-wide text-slate-400">Previous conversations</div>
          {chat.conversations.length === 0 && <p className="px-1 py-2 text-xs text-slate-400">No conversations yet.</p>}
          <ul className="space-y-0.5">
            {chat.conversations.map((c) => (
              <li key={c.id} className={`group flex items-center rounded-lg ${chat.activeId === c.id && view === 'chat' ? 'bg-white/15' : 'hover:bg-white/10'}`}>
                <button className="flex min-w-0 flex-1 items-center gap-2 px-3 py-2 text-left text-sm" onClick={() => { chat.open(c.id); nav('chat') }}>
                  <MessageSquare size={14} className="shrink-0 text-slate-400" /><span className="truncate">{c.title}</span>
                </button>
                <button className="mr-2 hidden text-slate-400 hover:text-white group-hover:block" aria-label="Delete conversation" onClick={() => chat.removeConversation(c.id)}><Trash2 size={14} /></button>
              </li>
            ))}
          </ul>
        </div>

        <div className="space-y-0.5 border-t border-white/10 p-3">
          {chat.conversations.length > 0 && (
            <button className={item('')} onClick={() => { if (confirm('Delete all conversations?')) chat.clearAll() }}><Trash2 size={16} /> Clear chat history</button>
          )}
          <button className={item('documents')} onClick={() => nav('documents')}><FileText size={16} /> Document management</button>
          <button className={item('settings')} onClick={() => nav('settings')}><Settings size={16} /> Settings</button>
        </div>
      </aside>
    </>
  )
}
