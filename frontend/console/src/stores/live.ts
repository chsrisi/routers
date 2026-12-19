import { defineStore } from 'pinia'
import { api, token } from '../api'
import type { Device, Flag, LastHeartbeat, LastPoint, Shift } from '../types'

// Live state: the overview (devices, their open shift, open flags) kept current by the
// WebSocket. Also keeps a short in-memory trail per device for the live map.
export interface Alert {
  at: string
  text: string
  severity: 'info' | 'warn' | 'high'
  flag?: Flag
}

export const useLive = defineStore('live', {
  state: () => ({
    devices: [] as Device[],
    flags: [] as Flag[],
    alerts: [] as Alert[],
    connected: false,
    tick: Date.now(),
    trails: {} as Record<number, [number, number][]>,
    version: 0, // bumps on every live change, for watchers
  }),
  actions: {
    async load() {
      const ov = await api<{ devices: Device[]; open_flags: Flag[] }>('/api/admin/overview')
      this.devices = ov.devices
      this.flags = ov.open_flags
      this.version++
    },
    start() {
      void this.load()
      this.connect()
      clock ??= window.setInterval(() => {
        this.tick = Date.now()
      }, 15_000)
      reload ??= window.setInterval(() => void this.load(), 60_000)
    },
    stop() {
      socket?.close()
      socket = null
      if (clock) window.clearInterval(clock)
      if (reload) window.clearInterval(reload)
      clock = reload = null
    },
    connect() {
      const proto = location.protocol === 'https:' ? 'wss' : 'ws'
      const ws = new WebSocket(`${proto}://${location.host}/api/admin/ws?token=${encodeURIComponent(token() ?? '')}`)
      socket = ws
      ws.onopen = () => {
        this.connected = true
      }
      ws.onclose = () => {
        this.connected = false
        if (socket === ws) window.setTimeout(() => this.connect(), 3000)
      }
      ws.onmessage = (e) => this.onMessage(JSON.parse(e.data))
      ping ??= window.setInterval(() => socket?.readyState === 1 && socket.send('ping'), 30_000)
    },
    onMessage(m: Record<string, unknown>) {
      const type = m.type as string
      if (type === 'position') {
        const d = this.devices.find((x) => x.id === m.device_id)
        const point = m.point as LastPoint
        if (d) {
          if (point?.lat) d.last_point = point
          if ((m.heartbeat as LastHeartbeat)?.t) d.last_heartbeat = m.heartbeat as LastHeartbeat
          d.last_seen_at = new Date().toISOString()
          d.stale = false
        }
        if (point?.lat) {
          const trail = (this.trails[m.device_id as number] ??= [])
          trail.push([point.lat, point.lng])
          if (trail.length > 2000) trail.shift()
        }
      } else if (type === 'flag') {
        const f = m.flag as Flag
        const i = this.flags.findIndex((x) => x.id === f.id)
        if (f.status !== 'open') {
          if (i >= 0) this.flags.splice(i, 1)
        } else if (i >= 0) this.flags[i] = f
        else {
          this.flags.unshift(f)
          this.alerts.unshift({ at: new Date().toISOString(), text: f.title, severity: f.severity, flag: f })
          if (f.severity === 'high' && 'Notification' in window && Notification.permission === 'granted') {
            new Notification('Routers', { body: f.title })
          }
        }
      } else if (type === 'stale') {
        const d = this.devices.find((x) => x.id === m.device_id)
        if (d && !d.stale) {
          d.stale = true
          this.alerts.unshift({ at: new Date().toISOString(), text: `${d.name}: no contact since ${new Date(m.last_seen_at as string).toLocaleTimeString()}`, severity: 'warn' })
        }
      } else if (type === 'shift') {
        const s = m.shift as Shift
        const d = this.devices.find((x) => x.id === s.device_id)
        if (d) d.open_shift = s.ended_at ? null : s
        this.alerts.unshift({ at: new Date().toISOString(), text: s.ended_at ? `Shift #${s.id} ended (${s.ended_by})` : `Shift #${s.id} started (${s.started_by})`, severity: 'info' })
      }
      if (this.alerts.length > 100) this.alerts.length = 100
      this.version++
    },
  },
})

let socket: WebSocket | null = null
let clock: number | null = null
let reload: number | null = null
let ping: number | null = null
