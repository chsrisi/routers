import L from 'leaflet'
import type { Place, RouteStop } from '../types'

export const COLORS = {
  track: '#335C92',
  watched: '#d03050',
  place: '#2080f0',
  checkpoint: '#18a058',
  unexplained: '#f0a020',
  stale: '#8a8f98',
}

export function dot(lat: number, lng: number, color: string, radius = 7): L.CircleMarker {
  return L.circleMarker([lat, lng], { radius, color: '#fff', weight: 2, fillColor: color, fillOpacity: 1 })
}

/** Saved places: a pin at the centre (red when watched) in the place's radius circle. */
export function placeLayer(places: Place[]): L.LayerGroup {
  const g = L.layerGroup()
  for (const p of places) {
    const color = p.watched ? COLORS.watched : COLORS.place
    const label = `${p.name}${p.watched ? ' (watched)' : ''}`
    L.circle([p.lat, p.lng], { radius: p.radius_m, color, weight: 1, fillOpacity: 0.12 }).bindTooltip(label).addTo(g)
    L.marker([p.lat, p.lng], { icon: pinIcon(color) }).bindTooltip(label, PIN_TOOLTIP).addTo(g)
  }
  return g
}

export function checkpointLayer(stops: RouteStop[]): L.LayerGroup {
  const g = L.layerGroup()
  const line: [number, number][] = []
  stops.forEach((s, i) => {
    line.push([s.lat, s.lng])
    L.circle([s.lat, s.lng], { radius: s.radius_m, color: COLORS.checkpoint, weight: 1, fillOpacity: 0.12 }).addTo(g)
    L.marker([s.lat, s.lng], {
      icon: L.divIcon({ className: 'rt-num', html: `<span>${i + 1}</span>`, iconSize: [22, 22] }),
    })
      .bindTooltip(`${i + 1}. ${s.name}`)
      .addTo(g)
  })
  if (line.length > 1) L.polyline(line, { color: COLORS.checkpoint, dashArray: '6 6', weight: 2 }).addTo(g)
  return g
}

/** The size of the map's icons (pins, the van) at a zoom level, in px: larger close in, never so
 *  small they disappear. MapView puts it in the CSS variable --rt-icon, which the icons size
 *  from, so they follow the zoom on every page without a redraw. */
export function iconSize(zoom: number): number {
  return Math.round(Math.min(42, Math.max(18, 18 + (zoom - 11) * 3.5)))
}

export const PIN_TOOLTIP: L.TooltipOptions = { direction: 'top', offset: [0, -30] }

/** A map pin whose tip is the point (saved places, unexplained stops); a reviewed stop is faded. */
export function pinIcon(color: string, faded = false): L.DivIcon {
  return L.divIcon({
    className: `rt-pin${faded ? ' faded' : ''}`,
    iconSize: [0, 0],
    iconAnchor: [0, 0],
    html:
      '<svg viewBox="0 0 24 32" aria-hidden="true">' +
      `<path d="M12 31C12 31 2 19.8 2 12a10 10 0 0 1 20 0c0 7.8-10 19-10 19z" fill="${color}" stroke="#fff" stroke-width="2"/>` +
      '<circle cx="12" cy="12" r="4" fill="#fff"/></svg>',
  })
}

/** The van, centred on its position and sized for the zoom; greyed when the phone is silent. */
export function vanIcon(stale: boolean): L.DivIcon {
  return L.divIcon({ className: `rt-van${stale ? ' stale' : ''}`, html: '<span>🚐</span>', iconSize: [0, 0], iconAnchor: [0, 0] })
}

/** The circle of a fix's accuracy (metres, so it scales with the map), under the pin. */
export function accuracyCircle(lat: number, lng: number, accuracy: number | null | undefined, stale = false): L.Circle {
  const color = stale ? COLORS.stale : COLORS.track
  return L.circle([lat, lng], { radius: accuracy ?? 0, color, weight: 1, opacity: 0.5, fillOpacity: 0.1, interactive: false })
}

/** A stop on the map, by its class (the replay's stops, Live's unexplained-stop flags): an
 *  unexplained one is a pin (faded once reviewed), the others dots. */
export function stopMarker(lat: number, lng: number, classification: string, tooltip: string, faded = false): L.Layer {
  if (classification === 'unexplained') return L.marker([lat, lng], { icon: pinIcon(COLORS.unexplained, faded) }).bindTooltip(tooltip, PIN_TOOLTIP)
  return dot(lat, lng, classification === 'checkpoint' ? COLORS.checkpoint : COLORS.place, 6).bindTooltip(tooltip)
}

/**
 * The stops of a route being edited: numbered pins that can be dragged ([onMove] gets the stop's
 * index and its new position), their arrival circles, and the dashed line between them. The
 * pin of [selected] is drawn larger.
 */
export function editableStopLayer(
  stops: RouteStop[],
  onMove: (i: number, lat: number, lng: number) => void,
  selected: number | null = null,
): L.LayerGroup {
  const g = L.layerGroup()
  if (stops.length > 1) L.polyline(stops.map((s) => [s.lat, s.lng]), { color: COLORS.checkpoint, dashArray: '6 6', weight: 2 }).addTo(g)
  stops.forEach((s, i) => {
    const circle = L.circle([s.lat, s.lng], { radius: s.radius_m, color: COLORS.checkpoint, weight: 1, fillOpacity: 0.12 }).addTo(g)
    const size = i === selected ? 28 : 22
    L.marker([s.lat, s.lng], {
      draggable: true,
      autoPan: true,
      icon: L.divIcon({ className: `rt-num${i === selected ? ' selected' : ''}`, html: `<span>${i + 1}</span>`, iconSize: [size, size] }),
    })
      .bindTooltip(`${i + 1}. ${s.name}`)
      .on('drag', (e) => circle.setLatLng((e.target as L.Marker).getLatLng()))
      .on('dragend', (e) => {
        const p = (e.target as L.Marker).getLatLng()
        onMove(i, p.lat, p.lng)
      })
      .addTo(g)
  })
  return g
}
