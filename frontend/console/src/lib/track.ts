// The van's drawn track, shared by Live (stores/live.ts) and the shift replay.

/** Fixes worse than this are left off the drawn line (network fixes, weak GPS). */
export const MAX_ACCURACY_M = 60

/** Live keeps at most this many points per van (a 13-hour day at one fix per 10 s is ~4,700). */
export const MAX_TRAIL_POINTS = 10_000

export interface TrailPoint {
  t: string
  lat: number
  lng: number
}

export function goodFix(p: { accuracy?: number | null }): boolean {
  return !p.accuracy || p.accuracy <= MAX_ACCURACY_M
}

/** `base` followed by the points of `extra` that are newer than its last point, in time order
 *  (a resent batch or a point the track already holds is not drawn twice), capped at
 *  MAX_TRAIL_POINTS from the end. */
export function mergeTrail(base: TrailPoint[], extra: TrailPoint[]): TrailPoint[] {
  let lastT = base.length ? Date.parse(base[base.length - 1]!.t) : -Infinity
  const out = [...base]
  for (const p of [...extra].sort((a, b) => Date.parse(a.t) - Date.parse(b.t))) {
    const t = Date.parse(p.t)
    if (t > lastT) {
      out.push({ t: p.t, lat: p.lat, lng: p.lng })
      lastT = t
    }
  }
  return out.length > MAX_TRAIL_POINTS ? out.slice(out.length - MAX_TRAIL_POINTS) : out
}

/** A time window in epoch ms; `null` is everything, an end of Infinity follows now. */
export type TimeWindow = [number, number] | null

/** Whether the span [start, end] (end null: still going) overlaps the window. */
export function inWindow(w: TimeWindow, start: string, end: string | null = start): boolean {
  if (!w) return true
  const a = Date.parse(start)
  const b = end == null ? Infinity : Date.parse(end)
  return b >= w[0] && a <= w[1]
}

const STEP_MS = 60_000

/** The slider's handles for a window over [min, max] (at least a minute wide). */
export function sliderValue(w: TimeWindow, min: number, max: number): [number, number] {
  const end = Math.max(max, min + STEP_MS)
  const [a, b] = w ?? [min, Infinity]
  const clamp = (t: number) => Math.min(Math.max(t, min), end)
  return [clamp(a), clamp(b)]
}

/** The window the slider's handles mean: `null` for the whole span; a handle at the start is
 *  open (-Infinity), and with `live` a handle at the end follows now (Infinity). */
export function windowFromSlider(v: [number, number], min: number, max: number, live = false): TimeWindow {
  const end = Math.max(max, min + STEP_MS)
  const [a, b] = [Math.min(...v), Math.max(...v)]
  const atStart = a <= min
  const atEnd = b >= end - STEP_MS
  if (atStart && atEnd) return null
  return [atStart ? -Infinity : a, atEnd && live ? Infinity : b]
}
