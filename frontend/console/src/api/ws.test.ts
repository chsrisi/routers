import { describe, expect, it, vi } from 'vitest'
import { parseMessage, SESSION_ENDED, WsClient, wsUrl, type WsDeps } from './ws'

class FakeSocket {
  readyState = 0
  sent: string[] = []
  onopen: (() => void) | null = null
  onmessage: ((e: MessageEvent) => void) | null = null
  onclose: ((e?: { code: number }) => void) | null = null
  send(data: string) {
    this.sent.push(data)
  }
  close() {
    this.onclose?.()
  }
}

function deps(overrides: Partial<WsDeps> = {}) {
  const sockets: FakeSocket[] = []
  const scheduled: Array<() => void> = []
  const d: WsDeps = {
    token: () => 'T',
    open: () => {
      const s = new FakeSocket()
      sockets.push(s)
      return s as unknown as WebSocket
    },
    url: (t) => `ws://x/api/admin/ws?token=${t}`,
    onMessage: vi.fn(),
    onState: vi.fn(),
    schedule: (fn) => scheduled.push(fn),
    every: () => 0,
    ...overrides,
  }
  return { d, sockets, scheduled }
}

describe('live feed', () => {
  it('parses messages with a type, ignores anything else', () => {
    expect(parseMessage('{"type":"flag","flag":{"id":1}}')).toEqual({ type: 'flag', flag: { id: 1 } })
    expect(parseMessage('{"no":"type"}')).toBeNull()
    expect(parseMessage('not json')).toBeNull()
  })

  it('connects with the token, reports state and delivers messages', () => {
    const { d, sockets } = deps()
    new WsClient(d).start()
    const s = sockets[0]!
    s.onopen?.()
    expect(d.onState).toHaveBeenLastCalledWith('connected')
    s.onmessage?.({ data: '{"type":"stale","device_id":2}' } as MessageEvent)
    expect(d.onMessage).toHaveBeenCalledWith({ type: 'stale', device_id: 2 })
  })

  it('reconnects after a drop, and not after stop', () => {
    const { d, sockets, scheduled } = deps()
    const client = new WsClient(d)
    client.start()
    sockets[0]!.onclose?.()
    expect(scheduled).toHaveLength(1)
    scheduled[0]!()
    expect(sockets).toHaveLength(2)
    client.stop()
    expect(scheduled).toHaveLength(1)
  })

  it('does not connect without a token', () => {
    const { d, sockets } = deps({ token: () => null })
    new WsClient(d).start()
    expect(sockets).toHaveLength(0)
  })

  it('builds the URL on the same origin', () => {
    expect(wsUrl({ protocol: 'https:', host: 'ops.example' } as Location, 'a b')).toBe('wss://ops.example/api/admin/ws?token=a%20b')
  })

  it('refreshes and reconnects when the server ends the session, without backoff', async () => {
    let token = 'old'
    const refresh = vi.fn(async () => {
      token = 'new'
      return true
    })
    const opened: string[] = []
    const { d, sockets, scheduled } = deps({ token: () => token, refresh, url: (t) => (opened.push(t), t) })
    new WsClient(d).start()
    sockets[0]!.onclose?.({ code: SESSION_ENDED })
    await Promise.resolve()
    await Promise.resolve()
    expect(refresh).toHaveBeenCalledOnce()
    expect(scheduled).toHaveLength(0)
    expect(opened).toEqual(['old', 'new'])
  })

  it('stops when the ended session cannot be refreshed', async () => {
    const { d, sockets, scheduled } = deps({ refresh: async () => false })
    new WsClient(d).start()
    sockets[0]!.onclose?.({ code: SESSION_ENDED })
    await Promise.resolve()
    await Promise.resolve()
    expect(sockets).toHaveLength(1)
    expect(scheduled).toHaveLength(0)
    expect(d.onState).toHaveBeenLastCalledWith('offline')
  })
})
