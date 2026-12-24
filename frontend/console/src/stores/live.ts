import { defineStore } from 'pinia'
import { api } from '../api'
import { WsClient, wsUrl, type LiveMessage, type WsState } from '../api/ws'
import { useSession } from './session'
import { goodFix, mergeTrail, type TrailPoint } from '../lib/track'
import type { Device, Flag, LastHeartbeat, LastPoint, Shift, TrackPoint } from '../types'

// Live state: the overview (devices, their open shift, open flags) kept current by the
// WebSocket, and each van's trail for its open shift. The trail is the shift's saved track plus
// the points pushed since; it is fetched again whenever pushes may have been missed (the socket
// reconnected, the page came back into view, a shift opened), so a gap is never drawn as a
// straight line.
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
    wsState: 'offline' as WsState,
    tick: Date.now(),
    trails: {} as Record<number, TrailPoint[]>,
    /** The last phone that used its enrollment code (the enrollment dialog closes on it). */
    enrolled: null as { id: number; name: string; at: number } | null,
    version: 0, // bumps on every live change, for watchers
  }),
  actions: {
    async load() {
      const ov = await api().get<{ devices: Device[]; open_flags: Flag[] }>('/api/admin/overview')
      const shifts = shiftKey(this.devices)
      this.devices = ov.devices
      this.flags = ov.open_flags
      this.version++
      if (shiftKey(this.devices) !== shifts) await this.loadTrails()
    },
    /** Each open shift's saved track, with the points pushed meanwhile kept on the end. */
    async loadTrails() {
      const open = this.devices.filter((d) => d.open_shift)
      const tracks = await Promise.all(
        open.map((d) => api().get<{ points: TrackPoint[] }>(`/api/admin/shifts/${d.open_shift!.id}/track`)),
      )
      const trails: Record<number, TrailPoint[]> = {}
      open.forEach((d, i) => {
        const saved = tracks[i]!.points.filter(goodFix).map(({ t, lat, lng }) => ({ t, lat, lng }))
        trails[d.id] = mergeTrail(saved, this.trails[d.id] ?? [])
      })
      this.trails = trails
      this.version++
    },
    /** The overview and the trails again, after pushes may have been missed. */
    async refill() {
      refilling ??= this.load()
        .then(() => this.loadTrails())
        .catch(() => {}) // the next reconnect, return to the page or minute's reload retries
        .finally(() => {
          refilling = null
        })
      return refilling
    },
    start() {
      void this.load()
      const session = useSession()
      socket ??= new WsClient({
        token: () => session.token,
        open: (url) => new WebSocket(url),
        url: (t) => wsUrl(location, t),
        refresh: () => session.refresh(),
        onMessage: (m) => this.onMessage(m),
        onState: (state) => {
          this.wsState = state
          this.connected = state === 'connected'
          // A reconnect: the pushes sent while it was down are lost, so fetch them (the first
          // connect needs nothing: start() loads).
          if (state === 'connected' && connectedBefore) void this.refill()
          if (state === 'connected') connectedBefore = true
        },
      })
      socket.start()
      clock ??= window.setInterval(() => {
        this.tick = Date.now()
      }, 15_000)
      reload ??= window.setInterval(() => void this.load(), 60_000)
      if (!onVisible) {
        // A phone browser in the background or a frozen tab gets no pushes, sometimes without
        // the socket noticing; back in view, fetch what was missed.
        onVisible = () => {
          if (document.visibilityState === 'visible') void this.refill()
        }
        document.addEventListener('visibilitychange', onVisible)
      }
    },
    stop() {
      socket?.stop()
      if (clock) window.clearInterval(clock)
      if (reload) window.clearInterval(reload)
      clock = reload = null
      if (onVisible) document.removeEventListener('visibilitychange', onVisible)
      onVisible = null
      connectedBefore = false
      this.trails = {}
    },
    onMessage(m: LiveMessage) {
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
        // Every point of the batch (servers before 0.2.2 send only the last one).
        const shiftId = d?.open_shift?.id
        const pushed = ((m.points as (TrailPoint & { accuracy?: number | null; shift_id?: number })[] | undefined) ??
          (point?.lat ? [point] : [])).filter((p) => goodFix(p) && (shiftId == null || p.shift_id == null || p.shift_id === shiftId))
        if (pushed.length) {
          const id = m.device_id as number
          this.trails[id] = mergeTrail(this.trails[id] ?? [], pushed)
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
      } else if (type === 'device_enrolled') {
        const d = m.device as { id: number; name: string }
        this.enrolled = { id: d.id, name: d.name, at: Date.now() }
      } else if (type === 'shift') {
        const s = m.shift as Shift
        const d = this.devices.find((x) => x.id === s.device_id)
        if (d) {
          if (d.open_shift?.id !== s.id || s.ended_at) delete this.trails[d.id] // a new shift starts its own line
          d.open_shift = s.ended_at ? null : s
        }
        this.alerts.unshift({ at: new Date().toISOString(), text: s.ended_at ? `Shift #${s.id} ended (${s.ended_by})` : `Shift #${s.id} started (${s.started_by})`, severity: 'info' })
      }
      if (this.alerts.length > 100) this.alerts.length = 100
      this.version++
    },
  },
})

let socket: WsClient | null = null
let clock: number | null = null
let reload: number | null = null
let refilling: Promise<void> | null = null
let onVisible: (() => void) | null = null
let connectedBefore = false

/** Which shift each device has open: the trails are fetched again when this changes. */
function shiftKey(devices: Device[]): string {
  return devices.map((d) => `${d.id}:${d.open_shift?.id ?? ''}`).join(',')
}
