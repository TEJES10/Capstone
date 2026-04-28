// Tiny fetch wrapper. Vite dev-proxies /api → http://localhost:8000.
const BASE = '/api'

async function request(path, opts = {}) {
  const res = await fetch(BASE + path, {
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', ...(opts.headers || {}) },
    ...opts,
  })
  let data = null
  try { data = await res.json() } catch { /* empty body */ }
  if (!res.ok) {
    const msg = (data && (data.detail || data.message)) || `Request failed (${res.status})`
    throw new Error(msg)
  }
  return data
}

export const api = {
  health: () => request('/health'),
  register: (payload) => request('/register', { method: 'POST', body: JSON.stringify(payload) }),
  login:    (payload) => request('/login',    { method: 'POST', body: JSON.stringify(payload) }),
  logout:   () => request('/logout', { method: 'POST' }),
  me:       () => request('/me'),
  dashboard: () => request('/dashboard'),
}
