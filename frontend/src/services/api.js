// REST client for the FastAPI backend. All errors are normalised to ApiError with a readable message.
const TOKEN_KEY = 'cpa_admin_token'

export class ApiError extends Error {
  constructor(message, status, code) {
    super(message)
    this.status = status
    this.code = code
  }
}

// Each browser gets a random private id so conversations stay private to it. Sent as X-Client-Id.
// This separates employees' chat histories; it is not a login (SSO comes later).
const CLIENT_KEY = 'cpa_client_id'
function clientId() {
  let id = localStorage.getItem(CLIENT_KEY)
  if (!id) {
    if (crypto.randomUUID) id = crypto.randomUUID()
    else id = [...crypto.getRandomValues(new Uint8Array(24))].map((b) => b.toString(16).padStart(2, '0')).join('')
    localStorage.setItem(CLIENT_KEY, id)
  }
  return id
}

export const auth = {
  get token() { return sessionStorage.getItem(TOKEN_KEY) },
  set token(v) { v ? sessionStorage.setItem(TOKEN_KEY, v) : sessionStorage.removeItem(TOKEN_KEY) },
}

async function request(path, { method = 'GET', body, form, admin = false } = {}) {
  const headers = { 'X-Client-Id': clientId() }
  if (admin && auth.token) headers.Authorization = `Bearer ${auth.token}`
  let payload
  if (form) payload = form
  else if (body !== undefined) { headers['Content-Type'] = 'application/json'; payload = JSON.stringify(body) }

  let res
  try {
    res = await fetch(`/api${path}`, { method, headers, body: payload })
  } catch {
    throw new ApiError('Cannot reach the backend. Make sure the API server is running on port 8000.', 0, 'backend_unreachable')
  }
  const data = await res.json().catch(() => null)
  if (!res.ok) {
    let msg = data?.detail
    if (Array.isArray(msg)) msg = 'The request was invalid.'
    if (res.status === 401 && admin) auth.token = null
    if (res.status === 429 && !msg) msg = 'Too many requests. Please wait a moment and try again.'
    throw new ApiError(msg || `Request failed (HTTP ${res.status}).`, res.status, data?.code)
  }
  return data
}

export const api = {
  health: () => request('/health'),
  chat: (question, conversation_id) => request('/chat', { method: 'POST', body: { question, conversation_id } }),
  conversations: () => request('/conversations'),
  conversation: (id) => request(`/conversations/${id}`),
  deleteConversation: (id) => request(`/conversations/${id}`, { method: 'DELETE' }),
  clearConversation: (id) => request(`/conversations/${id}/clear`, { method: 'POST' }),
  clearAllConversations: () => request('/conversations', { method: 'DELETE' }),
  login: (username, password) => request('/auth/login', { method: 'POST', body: { username, password } }),
  me: () => request('/auth/me', { admin: true }),
  documents: () => request('/documents', { admin: true }),
  upload: (file, replace) => {
    const form = new FormData()
    form.append('file', file)
    form.append('replace', replace ? 'true' : 'false')
    return request('/documents/upload', { method: 'POST', form, admin: true })
  },
  deleteDocument: (id) => request(`/documents/${id}`, { method: 'DELETE', admin: true }),
  reindex: (id) => request(`/documents/${id}/reindex`, { method: 'POST', admin: true }),
}
