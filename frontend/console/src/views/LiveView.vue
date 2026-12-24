<script setup lang="ts">
// Live: where the van is now (in its accuracy circle), today's trail and unexplained stops (pins)
// (both limited by the time filter), the watched places, the route, phone health and the alert
// feed. Updated by the WebSocket (stores/live.ts).
import L from 'leaflet'
import { NButton, NCard, NEmpty, NTag, NTabs, NTabPane } from 'naive-ui'
import { computed, onMounted, ref, watch } from 'vue'
import { RouterLink } from 'vue-router'
import { api } from '../api'
import FlagList from '../components/FlagList.vue'
import MapView from '../components/MapView.vue'
import TimeRange from '../components/TimeRange.vue'
import { ago, hhmm, km, severityType } from '../lib/format'
import { COLORS, accuracyCircle, checkpointLayer, placeLayer, stopMarker, vanIcon } from '../lib/mapLayers'
import { inWindow, type TimeWindow } from '../lib/track'
import { useLive } from '../stores/live'
import type { Device, Flag, Place, Route } from '../types'

const live = useLive()
let map: L.Map | null = null
const layers = L.layerGroup()
const places = ref<Place[]>([])
const routes = ref<Route[]>([])
let fitted = false
const window_ = ref<TimeWindow>(null)
/** The filter's span: from the earliest open shift's start to now. */
const shiftStart = computed(() => {
  const starts = live.devices.flatMap((d) => (d.open_shift ? [Date.parse(d.open_shift.started_at)] : []))
  return starts.length ? Math.min(...starts) : null
})

const notifyState = ref(typeof Notification !== 'undefined' ? Notification.permission : 'denied')
async function enableNotifications() {
  notifyState.value = await Notification.requestPermission()
}

async function loadStatic() {
  places.value = await api().get<Place[]>('/api/admin/places')
  routes.value = await api().get<Route[]>('/api/admin/routes')
  draw()
}

function draw() {
  if (!map) return
  layers.clearLayers()
  placeLayer(places.value).addTo(layers)
  const bounds: [number, number][] = []
  for (const d of live.devices) {
    const route = routes.value.find((r) => r.id === d.open_shift?.route_id)
    if (route) checkpointLayer(route.stops).addTo(layers)
    const trail = (live.trails[d.id] ?? []).filter((p) => inWindow(window_.value, p.t)).map((p) => [p.lat, p.lng] as [number, number])
    if (trail.length > 1) L.polyline(trail, { color: COLORS.track, weight: 3, opacity: 0.8 }).addTo(layers)
    for (const f of live.stops[d.id] ?? []) {
      if (inWindow(window_.value, f.t_start, f.t_end)) stopMarker(f.lat!, f.lng!, 'unexplained', stopLabel(f), f.status !== 'open').addTo(layers)
    }
    const p = d.last_point
    if (p) {
      accuracyCircle(p.lat, p.lng, p.accuracy, !!d.stale).addTo(layers)
      L.marker([p.lat, p.lng], { icon: vanIcon(!!d.stale), zIndexOffset: 1000 })
        .bindTooltip(`${d.name} · ${ago(p.t, live.tick)}${p.accuracy != null ? ` · ±${Math.round(p.accuracy)} m` : ''}`)
        .addTo(layers)
      bounds.push([p.lat, p.lng])
    }
  }
  for (const pl of places.value) bounds.push([pl.lat, pl.lng])
  if (!fitted && bounds.length) {
    map.fitBounds(L.latLngBounds(bounds).pad(0.2), { maxZoom: 15 })
    fitted = true
  }
}

function stopLabel(f: Flag): string {
  const minutes = f.detail.minutes as number | undefined
  const reason = (f.detail.reason as string | null) ?? 'no reason given'
  const review = f.status === 'open' ? '' : ` · ${f.status}`
  return `Unexplained stop ${hhmm(f.t_start)}–${f.t_end ? hhmm(f.t_end) : 'now'}${minutes != null ? ` · ${minutes} min` : ''} · ${reason}${review}`
}

function onReady(m: L.Map) {
  map = m
  layers.addTo(m)
  draw()
}

function focus(f: Flag) {
  if (map && f.lat != null && f.lng != null) map.setView([f.lat, f.lng], 16)
}

function follow(d: Device) {
  if (map && d.last_point) map.setView([d.last_point.lat, d.last_point.lng], 16)
}

watch(() => live.version, draw)
watch(window_, draw)
watch(
  () => live.devices.map((d) => d.open_shift?.id).join(','),
  () => void loadStatic(),
)
onMounted(() => void loadStatic())

const reviewed = (f: Flag) => live.onMessage({ type: 'flag', flag: f })
const health = (d: Device) => {
  const h = d.last_heartbeat
  return [
    { label: d.stale ? `no contact ${ago(d.last_seen_at, live.tick)}` : `seen ${ago(d.last_seen_at, live.tick)}`, type: d.stale ? 'error' : 'success' },
    { label: h?.gps_enabled === false ? 'GPS OFF' : 'GPS on', type: h?.gps_enabled === false ? 'error' : 'default' },
    { label: `🔋 ${h?.battery ?? '?'}%${h?.charging ? ' ⚡' : ''}`, type: (h?.battery ?? 100) < 15 && !h?.charging ? 'warning' : 'default' },
    { label: `perm: ${h?.location_permission ?? '?'}`, type: h?.location_permission && h.location_permission !== 'always' ? 'error' : 'default' },
    { label: `net: ${h?.network ?? '?'}`, type: 'default' },
    { label: `queue: ${h?.pending ?? 0}`, type: (h?.pending ?? 0) > 100 ? 'warning' : 'default' },
  ] as const
}
const flagsSorted = computed(() =>
  [...live.flags].sort((a, b) => ['high', 'warn', 'info'].indexOf(a.severity) - ['high', 'warn', 'info'].indexOf(b.severity) || b.t_start.localeCompare(a.t_start)),
)
</script>

<template>
  <div class="rt-grid">
    <div>
      <TimeRange v-if="shiftStart != null" v-model="window_" :min="shiftStart" :max="live.tick" live />
      <MapView :height="shiftStart != null ? 'calc(100vh - 180px)' : 'calc(100vh - 140px)'" @ready="onReady" />
    </div>
    <div style="display: grid; gap: 10px; align-content: start; max-height: calc(100vh - 120px); overflow: auto">
      <NEmpty v-if="!live.devices.length" description="No devices yet: add the operations phone under Devices." />
      <NCard v-for="d in live.devices" :key="d.id" size="small" :title="d.name">
        <template #header-extra>
          <NButton size="tiny" @click="follow(d)">Locate</NButton>
        </template>
        <div v-if="d.open_shift">
          <RouterLink :to="`/shifts/${d.open_shift.id}`">Shift #{{ d.open_shift.id }}</RouterLink>
          since {{ hhmm(d.open_shift.started_at) }} ({{ d.open_shift.started_by }}) · {{ km(d.open_shift.gps_km) }}
          <div class="muted">
            {{ d.open_shift.driver_name || d.driver_name }} · route:
            {{ routes.find((r) => r.id === d.open_shift?.route_id)?.name ?? 'none' }}
          </div>
        </div>
        <div v-else class="muted">No open shift</div>
        <div style="display: flex; flex-wrap: wrap; gap: 4px; margin-top: 6px">
          <NTag v-for="t in health(d)" :key="t.label" size="small" :type="t.type">{{ t.label }}</NTag>
        </div>
      </NCard>
      <NButton v-if="notifyState === 'default'" size="small" @click="enableNotifications">Enable desktop alerts for high flags</NButton>
      <NTabs type="line" size="small">
        <NTabPane name="flags" :tab="`Open flags (${live.flags.length})`">
          <FlagList :flags="flagsSorted" show-shift @focus="focus" @reviewed="reviewed" />
        </NTabPane>
        <NTabPane name="feed" tab="Feed">
          <NEmpty v-if="!live.alerts.length" description="Nothing yet this session" />
          <div v-for="(a, i) in live.alerts" :key="i" style="margin-bottom: 4px">
            <NTag size="tiny" :type="severityType[a.severity]">{{ hhmm(a.at) }}</NTag>
            {{ a.text }}
          </div>
        </NTabPane>
      </NTabs>
    </div>
  </div>
</template>
