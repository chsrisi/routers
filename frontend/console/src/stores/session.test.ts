import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it, vi } from 'vitest'
import { REFRESH_KEY, singleFlight, TOKEN_KEY, useSession } from './session'

function json(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), { status, headers: { 'Content-Type': 'application/json' } })
}

describe('session', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    vi.unstubAllGlobals()
  })

  it('shares one run between parallel callers', async () => {
    let runs = 0
    const once = singleFlight(async () => ++runs)
    expect(await Promise.all([once(), once(), once()])).toEqual([1, 1, 1])
    expect(await once()).toBe(2)
  })

  it('keeps both tokens after login', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => json(200, { access_token: 'A', refresh_token: 'R', username: 'admin' })))
    const s = useSession()
    await s.login('admin', 'pw')
    expect([s.token, s.refreshToken, s.loggedIn]).toEqual(['A', 'R', true])
    expect([localStorage.getItem(TOKEN_KEY), localStorage.getItem(REFRESH_KEY)]).toEqual(['A', 'R'])
  })

  it('spends the refresh token once for parallel 401s', async () => {
    const fetch = vi.fn(async () => json(200, { access_token: 'A2', refresh_token: 'R2', username: 'admin' }))
    vi.stubGlobal('fetch', fetch)
    const s = useSession()
    s.store({ access_token: 'A', refresh_token: 'R', username: 'admin' })
    expect(await Promise.all([s.refresh(), s.refresh()])).toEqual([true, true])
    expect(fetch).toHaveBeenCalledOnce()
    expect(s.token).toBe('A2')
    expect(s.refreshToken).toBe('R2')
  })

  it('ends the session when the refresh is refused', async () => {
    vi.stubGlobal('fetch', vi.fn(async () => json(401, { detail: 'invalid refresh token', code: 'invalid_refresh_token' })))
    const s = useSession()
    s.store({ access_token: 'A', refresh_token: 'R', username: 'admin' })
    s.loggedIn = true
    expect(await s.refresh()).toBe(false)
    expect([s.token, s.refreshToken, s.loggedIn]).toEqual([null, null, false])
    expect(localStorage.getItem(REFRESH_KEY)).toBeNull()
  })

  it('logs out on the server and here, even when the server is unreachable', async () => {
    const fetch = vi.fn(async () => {
      throw new TypeError('offline')
    })
    vi.stubGlobal('fetch', fetch)
    const s = useSession()
    s.store({ access_token: 'A', refresh_token: 'R', username: 'admin' })
    await s.logout()
    expect(fetch).toHaveBeenCalledWith('/api/auth/logout', expect.objectContaining({ method: 'POST' }))
    expect(s.token).toBeNull()
  })
})

describe('session role', () => {
  beforeEach(() => {
    localStorage.clear()
    setActivePinia(createPinia())
    vi.unstubAllGlobals()
  })

  it('a viewer session cannot edit (plan T2.2)', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn(async (url: string) =>
        url === '/api/admin/me' ? json(200, { username: 'oc-viewer', role: 'viewer' }) : json(200, { access_token: 'A', refresh_token: 'R', username: 'oc-viewer' }),
      ),
    )
    const s = useSession()
    await s.login('oc-viewer', 'pw')
    expect(s.role).toBe('viewer')
    expect(s.canEdit).toBe(false)
    s.clear()
    expect(s.canEdit).toBe(true)
  })

  it('an admin session edits', async () => {
    vi.stubGlobal('fetch', vi.fn(async (url: string) => (url === '/api/admin/me' ? json(200, { username: 'admin', role: 'admin' }) : json(200, { access_token: 'A', refresh_token: 'R', username: 'admin' }))))
    const s = useSession()
    await s.login('admin', 'pw')
    expect(s.canEdit).toBe(true)
  })
})
