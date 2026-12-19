// Times are shown in the operations' time zone (the server's OPS_TZ, from /api/meta), so the
// console and the flag titles agree wherever the browser is.
let timeZone: string | undefined

export function setTimeZone(tz: string | undefined): void {
  timeZone = tz
}

export function hhmm(t: string | null | undefined): string {
  if (!t) return '–'
  return new Date(t).toLocaleTimeString('en-GB', { hour: '2-digit', minute: '2-digit', hour12: false, timeZone })
}

export function dateTime(t: string | null | undefined): string {
  if (!t) return '–'
  return new Date(t).toLocaleString('en-GB', { dateStyle: 'medium', timeStyle: 'short', hour12: false, timeZone })
}

export function ago(t: string | null | undefined, now = Date.now()): string {
  if (!t) return 'never'
  const s = Math.max(0, Math.round((now - new Date(t).getTime()) / 1000))
  if (s < 60) return `${s}s ago`
  if (s < 3600) return `${Math.floor(s / 60)} min ago`
  if (s < 86400) return `${Math.floor(s / 3600)} h ${Math.floor((s % 3600) / 60)} min ago`
  return `${Math.floor(s / 86400)} d ago`
}

export function km(v: number | null | undefined): string {
  return v == null ? '–' : `${v.toFixed(1)} km`
}

export const severityType = { info: 'info', warn: 'warning', high: 'error' } as const

export const FUEL_LEVELS = ['E', '1/4', '1/2', '3/4', 'F']
