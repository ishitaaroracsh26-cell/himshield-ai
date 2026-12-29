import { API_BASE_URL } from './constants'

const TOKEN_STORAGE_KEY = 'himshield_access_token'

export function getStoredToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_STORAGE_KEY)
  } catch {
    return null
  }
}

export function setStoredToken(token: string | null): void {
  try {
    if (token) localStorage.setItem(TOKEN_STORAGE_KEY, token)
    else localStorage.removeItem(TOKEN_STORAGE_KEY)
  } catch {
    // ignore storage errors
  }
}

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

export async function apiFetch<T = any>(
  path: string,
  options: RequestInit & { token?: string | null } = {},
): Promise<T> {
  const { token, headers, body, ...rest } = options
  const effToken = token !== undefined ? token : getStoredToken()
  const reqHeaders = new Headers(headers || {})

  if (effToken) {
    reqHeaders.set('Authorization', `Bearer ${effToken}`)
  }
  if (body && !(body instanceof FormData) && !reqHeaders.has('Content-Type')) {
    reqHeaders.set('Content-Type', 'application/json')
  }

  const url = path.startsWith('http') ? path : `${API_BASE_URL}${path}`
  const resp = await fetch(url, {
    ...rest,
    headers: reqHeaders,
    body,
  })

  if (!resp.ok) {
    let msg = `Request failed (${resp.status})`
    try {
      const errData = await resp.json()
      if (typeof errData?.detail === 'string') msg = errData.detail
      else if (Array.isArray(errData?.detail)) msg = errData.detail.map((e: any) => e.msg || JSON.stringify(e)).join('; ')
    } catch {
      // keep fallback msg
    }
    throw new ApiError(msg, resp.status)
  }

  if (resp.status === 204) return undefined as T
  return resp.json() as Promise<T>
}
