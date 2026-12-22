export interface LastPoint {
  t: string
  lat: number
  lng: number
  accuracy: number | null
  speed: number | null
  shift_id: number
}
export interface LastHeartbeat {
  t: string
  battery: number | null
  charging: boolean | null
  gps_enabled: boolean | null
  location_permission: string | null
  network: string | null
  pending: number | null
  app_version: string | null
}
export interface Shift {
  id: number
  device_id: number
  driver_name: string
  day: string
  started_at: string
  ended_at: string | null
  started_by: string
  ended_by: string | null
  route_id: number | null
  start_odo_km: number | null
  end_odo_km: number | null
  start_fuel: string | null
  end_fuel: string | null
  gps_km: number
  summary: Record<string, unknown> | null
  open_flags?: number
  device_name?: string
}
export interface Device {
  id: number
  name: string
  driver_name: string
  active: boolean
  last_seen_at: string | null
  last_heartbeat: LastHeartbeat | null
  last_point: LastPoint | null
  stale?: boolean
  open_shift?: Shift | null
  key?: string
}
export interface Flag {
  id: number
  shift_id: number
  key: string
  kind: string
  severity: 'info' | 'warn' | 'high'
  t_start: string
  t_end: string | null
  title: string
  detail: Record<string, unknown>
  lat: number | null
  lng: number | null
  status: 'open' | 'explained' | 'confirmed' | 'dismissed'
  review_note: string
}
export interface Place {
  id: number
  name: string
  kind: string
  lat: number
  lng: number
  radius_m: number
  watched: boolean
  max_dwell_min: number | null
  notes: string
}
export interface RouteStop {
  id?: number
  seq?: number
  place_id: number | null
  name: string
  lat: number
  lng: number
  radius_m: number
  external_id?: string | null
}
export interface Leg {
  distance_m: number
  duration_s: number
}
/** The length and drive time of a route (`provider: 'straight'` is an estimate). */
export interface RoutePlan {
  provider: string
  legs: Leg[]
  distance_m: number
  duration_s: number
}
export interface Route {
  id: number
  name: string
  /** `local`: made here; `oc`: from order-checker, read-only here. */
  source: 'local' | 'oc'
  external_id: string | null
  stops: RouteStop[]
  plan: RoutePlan
}
export interface Stop {
  start: string
  end: string
  lat: number
  lng: number
  ongoing: boolean
  classification: 'checkpoint' | 'place' | 'unexplained'
  area_name: string | null
  reason: string | null
  reason_note: string | null
  minutes: number
}
export interface Visit {
  area: string
  area_id: number
  checkpoint: boolean
  watched: boolean
  enter: string
  exit: string
  inside_now: boolean
  minutes: number
}
export interface Checkpoint {
  route_stop_id: number
  seq: number
  name: string
  arrived_at: string | null
  left_at: string | null
  dwell_min: number | null
  confirmed_at: string | null
  confirm_inside: boolean | null
  status: 'visited' | 'confirmed' | 'pending'
}
export interface Photo {
  id: number
  kind: string
  value: string | null
  t: string
  lat: number | null
  lng: number | null
}
export interface ShiftDetail {
  shift: Shift
  device: Device | null
  route: Route | null
  stops: Stop[]
  visits: Visit[]
  checkpoints: Checkpoint[]
  summary: Record<string, unknown>
  flags: Flag[]
  photos: Photo[]
  events: { id: number; t: string; kind: string; detail: Record<string, unknown> }[]
}
export interface TrackPoint {
  t: string
  lat: number
  lng: number
  accuracy: number | null
  speed: number | null
  is_mock: boolean
}
