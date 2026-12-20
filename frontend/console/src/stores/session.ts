import { defineStore } from 'pinia'
import { HttpClient, type TokenSource } from '../api/http'

export const TOKEN_KEY = 'rt.token'

function readToken(): string | null {
  try {
    return localStorage.getItem(TOKEN_KEY)
  } catch {
    return null
  }
}

/**
 * The console's session: one admin token (12 h, no refresh yet), kept per browser. A 401 on any
 * request ends the session (the token source's `refresh` logs out and declines).
 */
export const useSession = defineStore('session', {
  state: () => ({ username: '' as string, loggedIn: false, token: readToken() as string | null }),
  actions: {
    /** The token source of the app's API client: a 401 ends the session (no refresh yet). */
    tokenSource(): TokenSource {
      return {
        accessToken: () => this.token,
        refresh: async () => {
          this.logout()
          return false
        },
      }
    },
    /** A client that does not log out on 401 (the login form's wrong password). */
    plainClient(): HttpClient {
      return new HttpClient({ accessToken: () => this.token, refresh: async () => false })
    },
    async restore() {
      if (!this.token) return
      try {
        const me = await this.plainClient().get<{ username: string }>('/api/admin/me')
        this.username = me.username
        this.loggedIn = true
      } catch {
        this.logout()
      }
    },
    async login(username: string, password: string) {
      const r = await this.plainClient().post<{ access_token: string; username: string }>('/api/auth/login', { username, password })
      this.token = r.access_token
      try {
        localStorage.setItem(TOKEN_KEY, r.access_token)
      } catch {
        // Storage blocked: logged in until the page reloads.
      }
      this.username = r.username
      this.loggedIn = true
    },
    logout() {
      try {
        localStorage.removeItem(TOKEN_KEY)
      } catch {
        // ignore
      }
      this.token = null
      this.loggedIn = false
      this.username = ''
    },
  },
})
