import { useEffect, useState } from 'react'
import { AlertTriangle, Menu } from 'lucide-react'
import Sidebar from './components/Sidebar'
import ChatPage from './pages/ChatPage'
import DocumentsPage from './pages/DocumentsPage'
import SettingsPage from './pages/SettingsPage'
import { useChat } from './hooks/useChat'
import { api } from './services/api'

export default function App() {
  const [view, setView] = useState('chat')
  const [menu, setMenu] = useState(false)
  const [status, setStatus] = useState(null)
  const chat = useChat()

  useEffect(() => { api.health().then(setStatus).catch(() => setStatus({ status: 'down' })) }, [view])

  let banner = null
  if (status?.status === 'down') banner = 'The backend is not reachable. Start the API server (see README).'
  else if (status && !status.ollama.available) banner = 'Ollama is not running. Start Ollama to get answers.'
  else if (status && status.models.chat?.installed === false) banner = `Model ${status.models.chat.name} is not installed. Run: ollama pull ${status.models.chat.name}`
  else if (status && status.models.embedding?.installed === false) banner = `Model ${status.models.embedding.name} is not installed. Run: ollama pull ${status.models.embedding.name}`
  else if (status && !status.vector_store.available) banner = 'The vector database is unavailable.'

  return (
    <div className="flex h-full">
      <Sidebar view={view} setView={setView} chat={chat} open={menu} onClose={() => setMenu(false)} />
      <main className="flex min-w-0 flex-1 flex-col">
        <header className="flex items-center gap-2 border-b border-slate-200 px-3 py-2 md:hidden">
          <button onClick={() => setMenu(true)} aria-label="Open menu"><Menu size={20} /></button>
          <span className="font-semibold">Policy Assistant</span>
        </header>
        {banner && <div className="flex items-center gap-2 bg-amber-50 px-4 py-2 text-sm text-amber-900"><AlertTriangle size={16} />{banner}</div>}
        <div className="min-h-0 flex-1">
          {view === 'chat' && <ChatPage chat={chat} />}
          {view === 'documents' && <DocumentsPage />}
          {view === 'settings' && <SettingsPage />}
        </div>
      </main>
    </div>
  )
}
