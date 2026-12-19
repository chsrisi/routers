// Thin fetch wrapper: same origin, bearer token from the session, JSON in and out.
export const TOKEN_KEY = 'rt.token'

export class ApiError extends Error {
  constructor(
    public status: number,
    message: string,
  ) {
    super(message)
  }
}

export function token(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export async function api<T = unknown>(path: string, init: { method?: string; body?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = {}
  const t = token()
  if (t) headers.Authorization = `Bearer ${t}`
  if (init.body !== undefined) headers['Content-Type'] = 'application/json'
  const res = await fetch(path, {
    method: init.method ?? (init.body !== undefined ? 'POST' : 'GET'),
    headers,
    body: init.body !== undefined ? JSON.stringify(init.body) : undefined,
  })
  if (res.status === 401 && path !== '/api/auth/login') {
    localStorage.removeItem(TOKEN_KEY)
    window.dispatchEvent(new Event('rt-logout'))
  }
  if (!res.ok) {
    let msg = res.statusText
    try {
      const j = await res.json()
      msg = typeof j.detail === 'string' ? j.detail : JSON.stringify(j.detail)
    } catch {
      /* not JSON */
    }
    throw new ApiError(res.status, msg)
  }
  return (await res.json()) as T
}

export function photoUrl(id: number): string {
  return `/api/admin/photos/${id}?token=${encodeURIComponent(token() ?? '')}`
}
