// The route editor's logic without Vue (views/RoutesView.vue): the stop list operations and the
// formatting of a route plan's distances and times.
import type { RouteStop } from '../types'

/** Moves the stop at [i] by [delta] places, clamped to the list. Returns a new list. */
export function moveStop(stops: RouteStop[], i: number, delta: number): RouteStop[] {
  const next = [...stops]
  const [s] = next.splice(i, 1)
  if (!s) return stops
  next.splice(Math.max(0, Math.min(next.length, i + delta)), 0, s)
  return next
}

/** A stop at a clicked position, 6 decimals (about 10 cm). */
export function stopAt(lat: number, lng: number, name: string, radius_m = 80): RouteStop {
  return { place_id: null, name, lat: +lat.toFixed(6), lng: +lng.toFixed(6), radius_m }
}

/** The body the API takes for a stop (the server's ids and seq are dropped). */
export function stopBody({ place_id, name, lat, lng, radius_m }: RouteStop) {
  return { place_id, name, lat, lng, radius_m }
}

/** "850 m", "12.4 km". */
export function distance(m: number): string {
  return m < 1000 ? `${Math.round(m / 10) * 10} m` : `${(m / 1000).toFixed(1)} km`
}

/** "45 s", "12 min", "1 h 05 min". */
export function duration(s: number): string {
  if (s < 60) return `${Math.round(s)} s`
  const min = Math.round(s / 60)
  if (min < 60) return `${min} min`
  return `${Math.floor(min / 60)} h ${String(min % 60).padStart(2, '0')} min`
}
