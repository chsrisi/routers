import { createPinia, setActivePinia } from 'pinia'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import type { WsDeps, WsState } from '../api/ws'
import type { useLive as UseLive } from './live'

let useLive: typeof UseLive

// The server: one phone with shift 7 open, and its saved track (grows as the van drives).
const server = vi.hoisted(() => ({
  track: [] as { t: string; lat: number; lng: number; accuracy: number | null }[],
  trackFetches: 0,
  flags: [] as Record<string, unknown>[],
}))
const ws = vi.hoisted(() => ({ deps: null as WsDeps | null }))

vi.mock('../api', () => ({
  api: () => ({
    get: async (path: string) => {
      if (path === '/api/admin/overview') {
        return { devices: [{ id: 1, name: 'Van', active: true, last_point: null, open_shift: { id: 7, device_id: 1 } }], open_flags: [] }
      }
      if (path === '/api/admin/shifts/7/track') {
        server.trackFetches++
        return { points: [...server.track], heartbeats: [] }
      }
      if (path.startsWith('/api/admin/flags?status=&shift_id=7')) return [...server.flags]
      throw new Error(`unexpected ${path}`)
    },
  }),
}))
vi.mock('../api/ws', () => ({
  wsUrl: () => 'ws://test',
  WsClient: class {
    constructor(deps: WsDeps) {
      ws.deps = deps
    }
    start() {}
    stop() {}
  },
}))

const fix = (min: number, accuracy: number | null = 5) => ({ t: `2026-12-23T01:${String(min).padStart(2, '0')}:00Z`, lat: -6.2 + min / 1000, lng: 106.8, accuracy })
const minutes = (live: ReturnType<typeof UseLive>) => (live.trails[1] ?? []).map((p) => new Date(p.t).getUTCMinutes())
const settle = () => new Promise((r) => setTimeout(r, 0))
const setState = (s: WsState) => ws.deps!.onState(s)

describe('live store', () => {
  beforeEach(async () => {
    vi.resetModules() // the store keeps its socket at module level: a fresh one per test
    useLive = (await import('./live')).useLive
    setActivePinia(createPinia())
    server.track = [fix(0), fix(1)]
    server.trackFetches = 0
    server.flags = []
  })
  afterEach(() => useLive().stop())

  it('remembers the phone that used its enrollment code (the dialog closes on it)', () => {
    const live = useLive()
    const before = Date.now()
    live.onMessage({ type: 'device_enrolled', device: { id: 3, name: 'Ops phone', driver_name: 'D' } })
    expect(live.enrolled?.id).toBe(3)
    expect(live.enrolled?.name).toBe('Ops phone')
    expect(live.enrolled!.at).toBeGreaterThanOrEqual(before)
  })

  it("starts the trail from the open shift's saved track", async () => {
    const live = useLive()
    live.start()
    await settle()
    expect(minutes(live)).toEqual([0, 1])
  })

  it('fills in what was missed while the socket was down, instead of a straight jump', async () => {
    const live = useLive()
    live.start()
    setState('connected')
    await settle()
    setState('connecting') // dropped: the phone keeps sending, the console hears nothing
    server.track.push(fix(2), fix(3), fix(4))
    setState('connected')
    live.onMessage({ type: 'position', device_id: 1, point: { ...fix(5), shift_id: 7 }, points: [{ ...fix(5), shift_id: 7 }] })
    await settle()
    expect(minutes(live)).toEqual([0, 1, 2, 3, 4, 5])
  })

  it('fetches again when the page comes back into view (a phone browser in the background)', async () => {
    const live = useLive()
    live.start()
    await settle()
    const fetches = server.trackFetches
    server.track.push(fix(2))
    const visibility = vi.spyOn(document, 'visibilityState', 'get').mockReturnValue('visible')
    document.dispatchEvent(new Event('visibilitychange'))
    await settle()
    visibility.mockRestore()
    expect(server.trackFetches).toBe(fetches + 1)
    expect(minutes(live)).toEqual([0, 1, 2])
  })

  it("adds every good point of a pushed batch, in time order, once, and only the open shift's", async () => {
    const live = useLive()
    live.start()
    await settle()
    const batch = [fix(4), fix(2), fix(3, 400), fix(1)].map((p) => ({ ...p, shift_id: 7 }))
    live.onMessage({ type: 'position', device_id: 1, point: batch[0], points: [...batch, { ...fix(5), shift_id: 6 }] })
    expect(minutes(live)).toEqual([0, 1, 2, 4]) // 1 already drawn, 3 too inaccurate, 5 another shift
  })

  it("keeps the open shift's unexplained stops on the map, reviewed ones too", async () => {
    const stop = (id: number, min: number, status = 'open') => ({ id, shift_id: 7, kind: 'unexplained_stop', t_start: fix(min).t, t_end: null, status, lat: -6.2, lng: 106.8, detail: {} })
    server.flags = [stop(2, 30, 'explained'), stop(1, 10), { ...stop(3, 20), kind: 'missing_photo' }]
    const live = useLive()
    live.start()
    await settle()
    expect(live.stops[1]!.map((f) => f.id)).toEqual([1, 2]) // stops only, in time order
    live.onMessage({ type: 'flag', flag: stop(1, 10, 'confirmed') }) // reviewed: stays, updated
    live.onMessage({ type: 'flag', flag: stop(4, 40) }) // a new stop
    expect(live.stops[1]!.map((f) => [f.id, f.status])).toEqual([[1, 'confirmed'], [2, 'explained'], [4, 'open']])
  })
})
