import { defineStore } from 'pinia'
import { HttpClient, type TokenSource } from '../api/http'
import { asLang, setLanguage } from '../i18n'

export const TOKEN_KEY = 'rt.token'
export const REFRESH_KEY = 'rt.refresh'

interface TokenPair {
  access_token: string
  refresh_token: string
  username: string
}

function read(key: string): string | null {
  try {
    return localStorage.getItem(key)
  } catch {
    return null
  }
}

function write(key: string, value: string | null) {
  try {
    if (value === null) localStorage.removeItem(key)
    else localStorage.setItem(key, value)
  } catch {
    // Storage blocked: logged in until the page reloads.
  }
}

/** Runs `fn` once for every caller that asks while it is still running (parallel 401s share one
 *  refresh, so the single-use refresh token isn't spent twice). */
export function singleFlight<T>(fn: () => Promise<T>): () => Promise<T> {
  let running: Promise<T> | null = null
  return () => {
    running ??= fn().finally(() => {
      running = null
    })
    return running
  }
}

// One in-flight refresh per store instance (a module-level one would keep the first store).
const refreshers = new WeakMap<object, () => Promise<boolean>>()

/**
 * The console's session (UNIFIED_LOGIN_SPEC §8): a 15 min access token and a single-use 24 h
 * refresh token, kept per browser. A 401 refreshes once; a refused refresh ends the session.
 * The server checks the session on every request, so logging out ends it at once.
 */
export const useSession = defineStore('session', {
  state: () => ({
    username: '' as string,
    /** `admin` edits; `viewer` only reads (plan T2.2): editing controls are hidden. */
    role: 'admin' as 'admin' | 'viewer',
    loggedIn: false,
    token: read(TOKEN_KEY) as string | null,
    refreshToken: read(REFRESH_KEY) as string | null,
    /** Why the login handed over by order-checker failed; shown on the login page. */
    ssoError: '' as string,
  }),
  getters: {
    canEdit: (state) => state.role === 'admin',
  },
  actions: {
    /** The token source of the app's API client: a 401 refreshes once, then retries. */
    tokenSource(): TokenSource {
      return { accessToken: () => this.token, refresh: () => this.refresh() }
    },
    /** A client that neither refreshes nor logs out on 401 (the login form, the refresh call). */
    plainClient(): HttpClient {
      return new HttpClient({ accessToken: () => this.token, refresh: async () => false })
    },
    store(pair: TokenPair) {
      this.token = pair.access_token
      this.refreshToken = pair.refresh_token
      this.username = pair.username
      write(TOKEN_KEY, pair.access_token)
      write(REFRESH_KEY, pair.refresh_token)
    },
    /** A new token pair from the refresh token; false (and logged out) when the session is over. */
    refresh(): Promise<boolean> {
      let once = refreshers.get(this)
      once ??= singleFlight(async () => {
        const refreshToken = this.refreshToken
        if (!refreshToken) {
          this.clear()
          return false
        }
        try {
          const pair = await new HttpClient({ accessToken: () => null, refresh: async () => false }).post<TokenPair>('/api/auth/refresh', {
            refresh_token: refreshToken,
          })
          this.store(pair)
          return true
        } catch {
          this.clear()
          return false
        }
      })
      refreshers.set(this, once)
      return once()
    },
    async restore() {
      if (!this.token && !this.refreshToken) return
      try {
        await this.loadMe()
        this.loggedIn = true
      } catch {
        this.clear()
      }
    },
    async login(username: string, password: string) {
      const pair = await this.plainClient().post<TokenPair>('/api/auth/login', { username, password })
      this.store(pair)
      await this.loadMe()
      this.loggedIn = true
    },
    /** Signs in with the one-time code order-checker handed over (plan T2.4); takes over the
     *  user's order-checker language. A session already open here is ended first. */
    async sso(code: string) {
      if (this.token || this.refreshToken) await this.logout()
      const pair = await this.plainClient().post<TokenPair & { lang?: string }>('/api/auth/sso', { code })
      this.store(pair)
      if (pair.lang) setLanguage(asLang(pair.lang))
      await this.loadMe()
      this.ssoError = ''
      this.loggedIn = true
    },
    /** Who this session is and what it may do. */
    async loadMe() {
      const me = await new HttpClient(this.tokenSource()).get<{ username: string; role?: string }>('/api/admin/me')
      this.username = me.username
      this.role = me.role === 'viewer' ? 'viewer' : 'admin'
    },
    /** Ends this session on the server, then here (here even when the server can't be reached). */
    async logout() {
      try {
        await this.plainClient().post('/api/auth/logout')
      } catch {
        // already ended or offline: the local session ends anyway
      }
      this.clear()
    },
    /** Ends every session of this account (other browsers and phones too), then this one. */
    async logoutEverywhere() {
      try {
        await new HttpClient(this.tokenSource()).post('/api/auth/logout-all')
      } catch {
        // the local session ends anyway
      }
      this.clear()
    },
    /** Forgets the session here only. */
    clear() {
      write(TOKEN_KEY, null)
      write(REFRESH_KEY, null)
      this.token = null
      this.refreshToken = null
      this.loggedIn = false
      this.username = ''
      this.role = 'admin'
    },
  },
})
