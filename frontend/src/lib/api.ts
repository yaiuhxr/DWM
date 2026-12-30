const API_BASE = (import.meta.env.VITE_API_URL as string | undefined) || '/api/v1'

const TOKEN_KEY = 'retailiq_access_token'
const REFRESH_KEY = 'retailiq_refresh_token'

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function getStoredRefreshToken(): string | null {
  return localStorage.getItem(REFRESH_KEY)
}

export function setTokens(access: string, refresh: string) {
  localStorage.setItem(TOKEN_KEY, access)
  localStorage.setItem(REFRESH_KEY, refresh)
}

export function clearTokens() {
  localStorage.removeItem(TOKEN_KEY)
  localStorage.removeItem(REFRESH_KEY)
}

export class ApiError extends Error {
  status: number
  code: string
  details?: unknown

  constructor(message: string, status: number, code = 'API_ERROR', details?: unknown) {
    super(message)
    this.status = status
    this.code = code
    this.details = details
  }
}

let refreshPromise: Promise<string | null> | null = null

async function tryRefresh(): Promise<string | null> {
  const rt = getStoredRefreshToken()
  if (!rt) return null
  if (refreshPromise) return refreshPromise
  refreshPromise = (async () => {
    try {
      const res = await fetch(`${API_BASE}/auth/refresh`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ refresh_token: rt }),
      })
      if (!res.ok) {
        clearTokens()
        return null
      }
      const data = await res.json()
      setTokens(data.access_token, data.refresh_token)
      return data.access_token as string
    } catch {
      clearTokens()
      return null
    } finally {
      refreshPromise = null
    }
  })()
  return refreshPromise
}

export interface RequestOptions extends RequestInit {
  params?: Record<string, string | number | boolean | null | undefined>
  skipAuth?: boolean
}

function buildUrl(path: string, params?: RequestOptions['params']): string {
  const clean = path.startsWith('/') ? path : `/${path}`
  const url = `${API_BASE}${clean}`
  if (!params) return url
  const qs = new URLSearchParams()
  Object.entries(params).forEach(([k, v]) => {
    if (v !== undefined && v !== null && String(v).trim() !== '') {
      qs.set(k, String(v))
    }
  })
  const q = qs.toString()
  return q ? `${url}?${q}` : url
}

export async function apiFetch<T = unknown>(path: string, options: RequestOptions = {}): Promise<T> {
  const { params, skipAuth, headers, body, ...rest } = options
  const token = !skipAuth ? getStoredToken() : null
  const isFormData = body instanceof FormData

  const reqHeaders: Record<string, string> = {
    ...(headers as Record<string, string> | undefined),
  }
  if (!isFormData && !reqHeaders['Content-Type']) {
    reqHeaders['Content-Type'] = 'application/json'
  }
  if (token) {
    reqHeaders['Authorization'] = `Bearer ${token}`
  }

  let res = await fetch(buildUrl(path, params), { ...rest, headers: reqHeaders, body })

  if (res.status === 401 && !skipAuth && !path.includes('/auth/login') && !path.includes('/auth/refresh')) {
    const newToken = await tryRefresh()
    if (newToken) {
      reqHeaders['Authorization'] = `Bearer ${newToken}`
      res = await fetch(buildUrl(path, params), { ...rest, headers: reqHeaders, body })
    }
  }

  if (!res.ok) {
    let message = `Request failed (${res.status})`
    let code = `HTTP_${res.status}`
    let details: unknown
    try {
      const errBody = await res.json()
      if (errBody?.error) {
        message = errBody.error.message || message
        code = errBody.error.code || code
        details = errBody.error.details
      } else if (errBody?.detail) {
        message = typeof errBody.detail === 'string' ? errBody.detail : message
      }
    } catch {
      // non-JSON response
    }
    throw new ApiError(message, res.status, code, details)
  }

  const contentType = res.headers.get('content-type') || ''
  if (contentType.includes('application/json')) {
    return (await res.json()) as T
  }
  return (await res.text()) as unknown as T
}

export async function apiDownload(path: string, filename: string, params?: RequestOptions['params']): Promise<void> {
  const token = getStoredToken()
  const headers: Record<string, string> = {}
  if (token) headers['Authorization'] = `Bearer ${token}`
  const res = await fetch(buildUrl(path, params), { headers })
  if (!res.ok) {
    let msg = 'Download failed.'
    try {
      const err = await res.json()
      msg = err?.error?.message || msg
    } catch {}
    throw new ApiError(msg, res.status)
  }
  const blob = await res.blob()
  const url = URL.createObjectURL(blob)
  const a = document.createElement('a')
  a.href = url
  a.download = filename
  document.body.appendChild(a)
  a.click()
  a.remove()
  URL.revokeObjectURL(url)
}

export { API_BASE }
