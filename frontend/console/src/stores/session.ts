import { defineStore } from 'pinia'
import { api, TOKEN_KEY, token } from '../api'

export const useSession = defineStore('session', {
  state: () => ({ username: '' as string, loggedIn: false }),
  actions: {
    async restore() {
      if (!token()) return
      try {
        const me = await api<{ username: string }>('/api/admin/me')
        this.username = me.username
        this.loggedIn = true
      } catch {
        this.logout()
      }
    },
    async login(username: string, password: string) {
      const r = await api<{ access_token: string; username: string }>('/api/auth/login', {
        body: { username, password },
      })
      localStorage.setItem(TOKEN_KEY, r.access_token)
      this.username = r.username
      this.loggedIn = true
    },
    logout() {
      localStorage.removeItem(TOKEN_KEY)
      this.loggedIn = false
      this.username = ''
    },
  },
})
