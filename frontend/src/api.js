const BASE = import.meta.env.VITE_API_BASE || '/api'

async function request(path, options = {}) {
  let res
  try {
    res = await fetch(`${BASE}${path}`, options)
  } catch {
    throw new Error('Cannot reach the ContractLens API. Is the backend running on port 8000?')
  }
  let data = null
  try {
    data = await res.json()
  } catch {
    data = null
  }
  if (!res.ok) {
    let msg = data && (data.detail || data.message)
    if (msg && typeof msg !== 'string') msg = JSON.stringify(msg)
    throw new Error(msg || `Request failed (${res.status})`)
  }
  return data
}

const jsonHeaders = { 'Content-Type': 'application/json' }

export const api = {
  get: (path) => request(path),
  post: (path, body) => request(path, { method: 'POST', headers: jsonHeaders, body: JSON.stringify(body || {}) }),
  patch: (path, body) => request(path, { method: 'PATCH', headers: jsonHeaders, body: JSON.stringify(body || {}) }),
  del: (path) => request(path, { method: 'DELETE' }),
  upload: (formData) => request('/contracts/upload', { method: 'POST', body: formData }),
}
