const API_BASE = import.meta.env.VITE_API_BASE_URL || 'http://127.0.0.1:8000'
const API_TOKEN = import.meta.env.VITE_API_TOKEN || ''

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

function detailMessage(detail: unknown): string | null {
  if (typeof detail === 'string') return detail
  if (Array.isArray(detail)) {
    const parts = detail.map((item: unknown) => {
      if (typeof item !== 'object' || item === null) return null
      const entry = item as { loc?: unknown; msg?: unknown }
      const loc = Array.isArray(entry.loc) ? entry.loc.filter(Boolean).join('.') : ''
      const msg = typeof entry.msg === 'string' ? entry.msg : 'validasi gagal'
      return loc ? `${loc}: ${msg}` : msg
    })
    const messages = parts.filter((part): part is string => Boolean(part))
    if (messages.length) return messages.join('; ')
  }
  return null
}

async function readError(response: Response): Promise<string> {
  try {
    const body: unknown = await response.json()
    if (typeof body === 'object' && body !== null && 'detail' in body) {
      const message = detailMessage((body as { detail: unknown }).detail)
      if (message) return message
    }
  } catch {
    return response.statusText || `HTTP ${response.status}`
  }
  return `HTTP ${response.status}`
}

export function apiUrl(path: string): string {
  return `${API_BASE}${path}`
}

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers)
  if (init.body && !headers.has('Content-Type')) {
    headers.set('Content-Type', 'application/json')
  }
  if (API_TOKEN) {
    headers.set('Authorization', `Bearer ${API_TOKEN}`)
  }
  const response = await fetch(apiUrl(path), { ...init, headers })
  if (!response.ok) {
    throw new ApiError(await readError(response), response.status)
  }
  if (response.status === 204) {
    return undefined as T
  }
  const contentType = response.headers.get('content-type') ?? ''
  const body = contentType.includes('application/json')
    ? await response.json()
    : await response.text()
  return body as T
}

export function queryString(
  params: Record<string, string | number | boolean | null | undefined>,
): string {
  const search = new URLSearchParams()
  for (const [key, value] of Object.entries(params)) {
    if (value === null || value === undefined || value === '') continue
    search.set(key, String(value))
  }
  const encoded = search.toString()
  return encoded ? `?${encoded}` : ''
}
