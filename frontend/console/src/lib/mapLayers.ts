import L from 'leaflet'
import type { Place, RouteStop } from '../types'

export const COLORS = {
  track: '#335C92',
  watched: '#d03050',
  place: '#2080f0',
  checkpoint: '#18a058',
  unexplained: '#f0a020',
}

export function dot(lat: number, lng: number, color: string, radius = 7): L.CircleMarker {
  return L.circleMarker([lat, lng], { radius, color: '#fff', weight: 2, fillColor: color, fillOpacity: 1 })
}

export function placeLayer(places: Place[]): L.LayerGroup {
  const g = L.layerGroup()
  for (const p of places) {
    const color = p.watched ? COLORS.watched : COLORS.place
    L.circle([p.lat, p.lng], { radius: p.radius_m, color, weight: 1, fillOpacity: 0.12 })
      .bindTooltip(`${p.name}${p.watched ? ' (watched)' : ''}`)
      .addTo(g)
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

export function vanIcon(stale: boolean): L.DivIcon {
  return L.divIcon({ className: `rt-van${stale ? ' stale' : ''}`, html: '🚐', iconSize: [30, 30] })
}
