/** Client for the API's /auth endpoints (see api/auth.py). */

export const API_BASE: string = import.meta.env.VITE_API_URL ?? '/api'
export const WORKSPACE_PATH = '/workspace'
const TOKEN_KEY = 'neuro.session'

export type User = {
  id: number
  email: string
  name: string
  organization: string
  role: string
  created_at: string
}

export const ROLES = ['Radiologist', 'Clinical reviewer', 'Researcher', 'Workspace admin'] as const

/* ---------- token storage ---------- */

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY) ?? sessionStorage.getItem(TOKEN_KEY)
}

function setToken(token: string, remember: boolean) {
  clearToken()
  ;(remember ? localStorage : sessionStorage).setItem(TOKEN_KEY, token)
}

export function clearToken() {
  localStorage.removeItem(TOKEN_KEY)
  sessionStorage.removeItem(TOKEN_KEY)
}

/* ---------- requests ---------- */

export class AuthError extends Error {
  status: number
  fields: Record<string, string>
  constructor(message: string, status: number, fields: Record<string, string> = {}) {
    super(message)
    this.status = status
    this.fields = fields
  }
}

/** Turn FastAPI error bodies (string detail or 422 validation list) into readable messages. */
async function toError(res: Response): Promise<AuthError> {
  const fallback =
    res.status === 502 || res.status === 503 || res.status === 504
      ? 'The Neuro API isn’t reachable right now. Check that it’s running and try again.'
      : `Something went wrong (HTTP ${res.status}). Please try again.`
  try {
    const body = (await res.json()) as { detail?: unknown }
    if (typeof body.detail === 'string') return new AuthError(body.detail, res.status)
    if (Array.isArray(body.detail)) {
      const fields: Record<string, string> = {}
      for (const d of body.detail as { loc?: unknown[]; msg?: string; type?: string; ctx?: { min_length?: number } }[]) {
        const field = String(d.loc?.[d.loc.length - 1] ?? 'form')
        let msg = (d.msg ?? 'Invalid value').replace(/^Value error, /, '')
        if (d.type === 'string_too_short' && field === 'password') msg = `Use at least ${d.ctx?.min_length ?? 10} characters.`
        if (d.type === 'string_too_short' && field === 'name') msg = 'Enter your full name.'
        fields[field] = msg
      }
      return new AuthError('Please fix the highlighted fields.', res.status, fields)
    }
  } catch {
    // non-JSON body (proxy error page)
  }
  return new AuthError(fallback, res.status)
}

async function post<T>(path: string, body: unknown): Promise<T> {
  let res: Response
  try {
    res = await fetch(`${API_BASE}${path}`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    })
  } catch {
    throw new AuthError('Can’t reach the Neuro API. Check your connection and that the API is running.', 0)
  }
  if (!res.ok) throw await toError(res)
  return (await res.json()) as T
}

export type SignupInput = {
  name: string
  email: string
  password: string
  organization: string
  role: string
  accept_terms: boolean
}

export async function signup(input: SignupInput): Promise<User> {
  const { token, user } = await post<{ token: string; user: User }>('/auth/signup', input)
  setToken(token, true)
  return user
}

export async function login(email: string, password: string, remember: boolean): Promise<User> {
  const { token, user } = await post<{ token: string; user: User }>('/auth/login', { email, password, remember })
  setToken(token, remember)
  return user
}

/** The signed-in user, or null if there is no valid session. Throws AuthError if the API is unreachable. */
export async function fetchMe(): Promise<User | null> {
  const token = getToken()
  if (!token) return null
  let res: Response
  try {
    res = await fetch(`${API_BASE}/auth/me`, { headers: { Authorization: `Bearer ${token}` } })
  } catch {
    throw new AuthError('Can’t reach the Neuro API.', 0)
  }
  if (res.status === 401) {
    clearToken()
    return null
  }
  if (!res.ok) throw await toError(res)
  return (await res.json()) as User
}

export async function logout(): Promise<void> {
  const token = getToken()
  clearToken()
  if (token) {
    await fetch(`${API_BASE}/auth/logout`, { method: 'POST', headers: { Authorization: `Bearer ${token}` } }).catch(() => undefined)
  }
}

/** Only allow same-site relative redirects after sign-in (no open redirects). */
export function safeNext(next: string | null): string {
  return next && next.startsWith('/') && !next.startsWith('//') ? next : WORKSPACE_PATH
}

/**
 * Attach the session token to every request the workspace makes to the API,
 * and send the user back to sign in if the session expires mid-use.
 * This keeps the existing workspace (App.tsx) unchanged.
 */
export function installAuthFetch() {
  const original = window.fetch.bind(window)
  window.fetch = async (input: RequestInfo | URL, init?: RequestInit) => {
    const url = typeof input === 'string' ? input : input instanceof URL ? input.href : input.url
    const path = url.startsWith(window.location.origin) ? url.slice(window.location.origin.length) : url
    const isApi = path.startsWith(API_BASE) && !path.startsWith(`${API_BASE}/auth/`)
    const token = getToken()
    if (!isApi || !token) return original(input, init)
    const headers = new Headers(init?.headers ?? (input instanceof Request ? input.headers : undefined))
    if (!headers.has('Authorization')) headers.set('Authorization', `Bearer ${token}`)
    const res = await original(input, { ...init, headers })
    if (res.status === 401) {
      clearToken()
      window.location.assign(`/login?expired=1&next=${encodeURIComponent(window.location.pathname)}`)
    }
    return res
  }
}
