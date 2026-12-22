import { backoffDelay } from './backoff'

/**
 * The console's live feed over `/api/admin/ws` (as order-checker's api/ws.ts): one JSON message
 * per event, `{"type": "position" | "flag" | "shift" | "photo" | "stale", ...}`
 * (docs/API.md "WebSocket"). Reconnects with backoff until [stop]; pings keep proxies awake.
 */
export interface LiveMessage {
  type: string
  [key: string]: unknown
}

export type WsState = 'offline' | 'connecting' | 'connected'

export function parseMessage(raw: string): LiveMessage | null {
  try {
    const value = JSON.parse(raw) as { type?: unknown }
    return typeof value?.type === 'string' ? (value as LiveMessage) : null
  } catch {
    return null
  }
}

export interface WsDeps {
  /** The admin token, or null when logged out (then nothing connects). */
  token(): string | null
  open(url: string): WebSocket
  url(token: string): string
  /** On a close for an ended session (4401): a new token, or false when the session is over. */
  refresh?(): Promise<boolean>
  onMessage(message: LiveMessage): void
  onState(state: WsState): void
  schedule?(fn: () => void, ms: number): unknown
  every?(fn: () => void, ms: number): unknown
}

export const PING_MS = 30_000
/** The server's close code for an expired or ended session (backend connection_manager.py). */
export const SESSION_ENDED = 4401

export class WsClient {
  private socket: WebSocket | null = null
  private attempt = 0
  private running = false
  private pinging = false

  constructor(private readonly deps: WsDeps) {}

  start() {
    if (this.running) return
    this.running = true
    if (!this.pinging) {
      this.pinging = true
      const every = this.deps.every ?? ((fn: () => void, ms: number) => setInterval(fn, ms))
      every(() => {
        if (this.socket?.readyState === 1) this.socket.send('ping')
      }, PING_MS)
    }
    this.connect()
  }

  stop() {
    this.running = false
    this.socket?.close(1000)
    this.socket = null
    this.deps.onState('offline')
  }

  private connect() {
    if (!this.running) return
    const token = this.deps.token()
    if (!token) {
      this.stop()
      return
    }
    this.deps.onState('connecting')
    const socket = this.deps.open(this.deps.url(token))
    this.socket = socket
    socket.onopen = () => {
      this.attempt = 0
      this.deps.onState('connected')
    }
    socket.onmessage = (event: MessageEvent) => {
      const message = typeof event.data === 'string' ? parseMessage(event.data) : null
      if (message) this.deps.onMessage(message)
    }
    socket.onclose = (event: CloseEvent) => {
      if (this.socket !== socket) return
      this.socket = null
      if (event?.code === SESSION_ENDED && this.deps.refresh) {
        void this.deps.refresh().then((ok) => (ok ? this.connect() : this.stop()))
        return
      }
      this.retry()
    }
  }

  private retry() {
    if (!this.running) return
    this.deps.onState('offline')
    const schedule = this.deps.schedule ?? ((fn: () => void, ms: number) => setTimeout(fn, ms))
    schedule(() => this.connect(), backoffDelay(this.attempt++))
  }
}

export function wsUrl(location: Location, token: string): string {
  const scheme = location.protocol === 'https:' ? 'wss' : 'ws'
  return `${scheme}://${location.host}/api/admin/ws?token=${encodeURIComponent(token)}`
}
