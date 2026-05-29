// 统一 fetch 封装：把当前模拟用户身份注入到请求头。
const KEY = 'rag-demo-user'

const defaultUser = {
  user_id: 'alice',
  department: 'engineering',
  permission_level: 3,
}

export function loadUser() {
  try {
    const raw = localStorage.getItem(KEY)
    if (raw) return JSON.parse(raw)
  } catch {}
  return defaultUser
}

export function saveUser(u) {
  localStorage.setItem(KEY, JSON.stringify(u))
}

function authHeaders() {
  const u = loadUser()
  return {
    'X-User-Id': u.user_id,
    'X-User-Department': u.department,
    'X-User-Permission-Level': String(u.permission_level),
  }
}

async function handle(resp) {
  if (!resp.ok) {
    const text = await resp.text()
    throw new Error(`${resp.status}: ${text}`)
  }
  return resp.json()
}

export async function listDocuments() {
  const r = await fetch('/api/documents', { headers: { ...authHeaders() } })
  return handle(r)
}

export async function uploadDocument(file, meta) {
  const fd = new FormData()
  fd.append('file', file)
  fd.append('department', meta.department)
  fd.append('permission_level', String(meta.permission_level))
  fd.append('chunking_strategy', meta.chunking_strategy || 'recursive')
  const r = await fetch('/api/documents', {
    method: 'POST',
    headers: { ...authHeaders() },
    body: fd,
  })
  return handle(r)
}

export async function deleteDocument(id) {
  const r = await fetch(`/api/documents/${id}`, {
    method: 'DELETE',
    headers: { ...authHeaders() },
  })
  return handle(r)
}

export async function askQuery(query, top_k) {
  const r = await fetch('/api/query', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body: JSON.stringify({ query, top_k }),
  })
  return handle(r)
}

export async function listLogs(limit = 50) {
  const r = await fetch(`/api/logs?limit=${limit}`, { headers: { ...authHeaders() } })
  return handle(r)
}

export async function fetchSampleEvalCases() {
  const r = await fetch('/api/eval/sample', { headers: { ...authHeaders() } })
  return handle(r)
}

export async function runEval(cases) {
  const r = await fetch('/api/eval/run', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json', ...authHeaders() },
    body: JSON.stringify(cases),
  })
  return handle(r)
}

export async function listEvalRecords(run_id) {
  const r = await fetch(`/api/eval/runs?run_id=${encodeURIComponent(run_id)}`, {
    headers: { ...authHeaders() },
  })
  return handle(r)
}
