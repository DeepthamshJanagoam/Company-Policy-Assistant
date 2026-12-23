import { Bot, User } from 'lucide-react'
import SourceList from './SourceList'

export default function MessageBubble({ m }) {
  const isUser = m.role === 'user'
  const muted = !isUser && m.category && m.category !== 'answered'
  return (
    <div className={`flex gap-3 ${isUser ? 'flex-row-reverse' : ''}`}>
      <div className={`grid h-8 w-8 shrink-0 place-items-center rounded-full ${isUser ? 'bg-slate-700 text-white' : 'bg-brand-600 text-white'}`}>
        {isUser ? <User size={16} /> : <Bot size={16} />}
      </div>
      <div className={`max-w-[85%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${isUser ? 'bg-brand-600 text-white' : muted ? 'border border-amber-200 bg-amber-50 text-slate-800' : 'border border-slate-200 bg-white text-slate-800 shadow-sm'}`}>
        <p className="whitespace-pre-wrap">{m.content}</p>
        {!isUser && <SourceList sources={m.sources} />}
      </div>
    </div>
  )
}
