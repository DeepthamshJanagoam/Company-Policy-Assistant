import { useCallback, useEffect, useState } from 'react'
import { api } from '../services/api'

export function useChat() {
  const [conversations, setConversations] = useState([])
  const [activeId, setActiveId] = useState(null)
  const [messages, setMessages] = useState([])
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState(null)

  const refresh = useCallback(async () => {
    try { setConversations(await api.conversations()) } catch (e) { setError(e.message) }
  }, [])

  useEffect(() => { refresh() }, [refresh])

  const open = useCallback(async (id) => {
    setError(null)
    try {
      const c = await api.conversation(id)
      setActiveId(id)
      setMessages(c.messages)
    } catch (e) { setError(e.message) }
  }, [])

  const newChat = useCallback(() => { setActiveId(null); setMessages([]); setError(null) }, [])

  const send = useCallback(async (text) => {
    const question = text.trim()
    if (!question || loading) return
    setError(null)
    setMessages((m) => [...m, { id: `tmp-${Date.now()}`, role: 'user', content: question, sources: [] }])
    setLoading(true)
    try {
      const r = await api.chat(question, activeId)
      setActiveId(r.conversation_id)
      setMessages((m) => [...m, { id: r.message_id, role: 'assistant', content: r.answer, category: r.category, sources: r.sources }])
      refresh()
    } catch (e) {
      setError(e.message)
      setMessages((m) => m.filter((x) => !String(x.id).startsWith('tmp-')))
      return question // let the caller restore the text in the input box
    } finally { setLoading(false) }
  }, [activeId, loading, refresh])

  const removeConversation = useCallback(async (id) => {
    await api.deleteConversation(id)
    if (id === activeId) newChat()
    refresh()
  }, [activeId, newChat, refresh])

  const clearCurrent = useCallback(async () => {
    if (!activeId) return newChat()
    await api.clearConversation(activeId)
    setMessages([])
    refresh()
  }, [activeId, newChat, refresh])

  const clearAll = useCallback(async () => {
    await api.clearAllConversations()
    newChat()
    refresh()
  }, [newChat, refresh])

  return { conversations, activeId, messages, loading, error, setError, open, newChat, send, removeConversation, clearCurrent, clearAll }
}
