<script setup lang="ts">
// One shift: replay on the map (a slider moves the van, in its accuracy circle, along its
// track; the time filter limits the drawn track, stops and photos), stops by class, checkpoints,
// watched-place visits, flags to review, odometer/fuel photos and phone events.
import L from 'leaflet'
import {
  NButton,
  NCard,
  NDescriptions,
  NDescriptionsItem,
  NImage,
  NSelect,
  NSlider,
  NTabPane,
  NTabs,
  NTag,
  useDialog,
  useMessage,
} from 'naive-ui'
import { computed, onMounted, ref, watch } from 'vue'
import { api, photoUrl } from '../api'
import FlagList from '../components/FlagList.vue'
import MapView from '../components/MapView.vue'
import TimeRange from '../components/TimeRange.vue'
import { dateTime, hhmm, km } from '../lib/format'
import { COLORS, accuracyCircle, checkpointLayer, dot, placeLayer, stopMarker, vanIcon } from '../lib/mapLayers'
import { goodFix, inWindow, stopText, type TimeWindow } from '../lib/track'
import { useLive } from '../stores/live'
import { useSession } from '../stores/session'
import type { Flag, Place, Route, ShiftDetail, TrackPoint } from '../types'

const props = defineProps<{ id: string }>()
const msg = useMessage()
const dialog = useDialog()
const live = useLive()
const session = useSession()
const detail = ref<ShiftDetail | null>(null)
const track = ref<TrackPoint[]>([])
const routes = ref<Route[]>([])
const places = ref<Place[]>([])
const pos = ref(0)
let map: L.Map | null = null
const layers = L.layerGroup()
const van = L.marker([0, 0], { icon: vanIcon(false), zIndexOffset: 1000 })
const vanAccuracy = accuracyCircle(0, 0, 0)
const window_ = ref<TimeWindow>(null)
let fitted = false
/** The filter's span: the shift's start to its end (or its last point while open). */
const span = computed(() => {
  if (!detail.value) return null
  const start = Date.parse(detail.value.shift.started_at)
  const last = track.value.length ? Date.parse(track.value[track.value.length - 1]!.t) : start
  const end = detail.value.shift.ended_at ? Date.parse(detail.value.shift.ended_at) : Math.max(last, start)
  return { start, end }
})

async function load() {
  const [d, t, r, p] = await Promise.all([
    api().get<ShiftDetail>(`/api/admin/shifts/${props.id}`),
    api().get<{ points: TrackPoint[] }>(`/api/admin/shifts/${props.id}/track`),
    api().get<Route[]>('/api/admin/routes'),
    api().get<Place[]>('/api/admin/places'),
  ])
  detail.value = d
  track.value = t.points.filter(goodFix)
  routes.value = r
  places.value = p
  pos.value = Math.max(0, track.value.length - 1)
  draw()
}

function draw() {
  if (!map || !detail.value) return
  layers.clearLayers()
  placeLayer(places.value).addTo(layers)
  if (detail.value.route) checkpointLayer(detail.value.route.stops).addTo(layers)
  const w = window_.value
  const line = track.value.filter((p) => inWindow(w, p.t)).map((p) => [p.lat, p.lng] as [number, number])
  if (line.length > 1) {
    const pl = L.polyline(line, { color: COLORS.track, weight: 3 }).addTo(layers)
    if (!fitted) map.fitBounds(pl.getBounds().pad(0.1))
    fitted = true
  }
  for (const s of detail.value.stops) {
    if (!inWindow(w, s.start, s.ongoing ? null : s.end)) continue
    const text = stopText({ start: s.start, end: s.ongoing ? null : s.end, minutes: s.minutes, place: s.classification === 'unexplained' ? null : s.area_name, reason: s.reason })
    stopMarker(s.lat, s.lng, s.classification, text).addTo(layers)
  }
  for (const p of detail.value.photos) {
    if (p.lat != null && p.lng != null && inWindow(w, p.t)) dot(p.lat, p.lng, '#8a2be2', 5).bindTooltip(`📷 ${p.kind} ${p.value ?? ''}`).addTo(layers)
  }
  vanAccuracy.addTo(layers)
  van.addTo(layers)
  moveVan()
}

function moveVan() {
  const p = track.value[pos.value]
  if (!p) return
  van.setLatLng([p.lat, p.lng])
  vanAccuracy.setLatLng([p.lat, p.lng]).setRadius(p.accuracy ?? 0)
}
watch(pos, moveVan)
watch(window_, draw)

function onReady(m: L.Map) {
  map = m
  layers.addTo(m)
  draw()
}

const current = computed(() => track.value[pos.value])
const routeId = computed({
  get: () => detail.value?.shift.route_id ?? null,
  set: (v: number | null) => void setRoute(v),
})
async function setRoute(v: number | null) {
  await api().patch(`/api/admin/shifts/${props.id}`, v == null ? { clear_route: true } : { route_id: v })
  msg.success('Route set')
  await load()
}
function endShift() {
  dialog.warning({
    title: 'End this shift?',
    content: 'Tracking data after now will be dropped for this shift.',
    positiveText: 'End shift',
    negativeText: 'Cancel',
    onPositiveClick: async () => {
      await api().post(`/api/admin/shifts/${props.id}/end`, {})
      await load()
    },
  })
}
function focus(f: Flag) {
  if (map && f.lat != null && f.lng != null) map.setView([f.lat, f.lng], 17)
  const i = track.value.findIndex((p) => p.t >= f.t_start)
  if (i >= 0) pos.value = i
}
function reviewed(f: Flag) {
  live.onMessage({ type: 'flag', flag: f })
  void load()
}
const photoLabel: Record<string, string> = { start_odo: 'Start odometer', start_fuel: 'Start fuel', end_odo: 'End odometer', end_fuel: 'End fuel', proof: 'Proof' }

onMounted(load)
watch(
  () => props.id,
  () => {
    fitted = false
    window_.value = null
    void load()
  },
)
</script>

<template>
  <div v-if="detail">
    <div style="display: flex; flex-wrap: wrap; gap: calc(8px * var(--rt-scale, 1)); align-items: center; margin-bottom: calc(8px * var(--rt-scale, 1))">
      <h2 style="margin: 0">Shift #{{ detail.shift.id }} · {{ detail.shift.day }}</h2>
      <NTag :type="detail.shift.ended_at ? 'default' : 'success'">{{ detail.shift.ended_at ? `ended (${detail.shift.ended_by})` : 'open' }}</NTag>
      <span class="muted">{{ detail.device?.name }} · {{ detail.shift.driver_name }}</span>
      <NSelect
        v-model:value="routeId"
        :options="routes.map((r) => ({ label: r.name, value: r.id }))"
        placeholder="No route"
        :disabled="!session.canEdit"
        clearable
        size="small"
        style="width: calc(200px * var(--rt-scale, 1))"
      />
      <NButton v-if="!detail.shift.ended_at && session.canEdit" size="small" @click="endShift">End shift</NButton>
    </div>
    <div class="rt-grid">
      <div>
        <TimeRange v-if="span" v-model="window_" :min="span.start" :max="span.end" :live="!detail.shift.ended_at" />
        <MapView height="60vh" @ready="onReady" />
        <div v-if="track.length" style="padding: calc(8px * var(--rt-scale, 1)) calc(4px * var(--rt-scale, 1))">
          <NSlider v-model:value="pos" :min="0" :max="track.length - 1" :tooltip="false" />
          <div class="muted">
            {{ current ? dateTime(current.t) : '' }}
            <template v-if="current?.speed != null"> · {{ (current.speed * 3.6).toFixed(0) }} km/h</template>
            · {{ track.length }} points
          </div>
        </div>
      </div>
      <div style="max-height: calc(100vh - 140px); overflow: auto">
        <NDescriptions :column="2" size="small" label-placement="top" bordered>
          <NDescriptionsItem label="Time">{{ hhmm(detail.shift.started_at) }}–{{ hhmm(detail.shift.ended_at) }} ({{ detail.shift.started_by }})</NDescriptionsItem>
          <NDescriptionsItem label="GPS distance">{{ km(detail.shift.gps_km) }}</NDescriptionsItem>
          <NDescriptionsItem label="Odometer">{{ detail.shift.start_odo_km ?? '?' }} → {{ detail.shift.end_odo_km ?? '?' }}</NDescriptionsItem>
          <NDescriptionsItem label="Fuel">{{ detail.shift.start_fuel ?? '?' }} → {{ detail.shift.end_fuel ?? '?' }}</NDescriptionsItem>
          <NDescriptionsItem label="Stop minutes">
            ✔ {{ (detail.summary.stop_minutes as Record<string, number>)?.checkpoint ?? 0 }} · 📍
            {{ (detail.summary.stop_minutes as Record<string, number>)?.place ?? 0 }} · ❓
            {{ (detail.summary.stop_minutes as Record<string, number>)?.unexplained ?? 0 }}
          </NDescriptionsItem>
          <NDescriptionsItem label="Checkpoints">{{ detail.summary.checkpoints_done }}/{{ detail.summary.checkpoints_total }}</NDescriptionsItem>
        </NDescriptions>
        <NTabs type="line" size="small" style="margin-top: calc(8px * var(--rt-scale, 1))">
          <NTabPane name="flags" :tab="`Flags (${detail.flags.filter((f) => f.status === 'open').length})`">
            <FlagList :flags="detail.flags" @focus="focus" @reviewed="reviewed" />
          </NTabPane>
          <NTabPane name="stops" :tab="`Stops (${detail.stops.length})`">
            <div v-for="s in detail.stops" :key="s.start" class="row" @click="map?.setView([s.lat, s.lng], 17)">
              <NTag size="small" :type="s.classification === 'unexplained' ? 'warning' : s.classification === 'checkpoint' ? 'success' : 'info'">{{ s.minutes }} min</NTag>
              {{ hhmm(s.start) }}–{{ s.ongoing ? 'now' : hhmm(s.end) }} · {{ s.area_name ?? 'unexplained' }}
              <span v-if="s.reason" class="muted"> · driver: {{ s.reason }} {{ s.reason_note ?? '' }}</span>
            </div>
          </NTabPane>
          <NTabPane name="route" tab="Route">
            <div v-if="!detail.checkpoints.length" class="muted">No route for this shift.</div>
            <div v-for="c in detail.checkpoints" :key="c.route_stop_id" class="row">
              <NTag size="small" :type="c.status === 'visited' ? 'success' : c.status === 'confirmed' ? 'warning' : 'default'">{{ c.seq }}</NTag>
              {{ c.name }} · {{ c.status }}
              <span class="muted">
                <template v-if="c.arrived_at"> arrived {{ hhmm(c.arrived_at) }}, left {{ hhmm(c.left_at) }}, {{ c.dwell_min }} min</template>
                <template v-if="c.confirmed_at"> · confirmed {{ hhmm(c.confirmed_at) }}{{ c.confirm_inside === false ? ' (away from it!)' : '' }}</template>
              </span>
            </div>
          </NTabPane>
          <NTabPane name="visits" tab="Places">
            <div v-for="v in detail.visits.filter((x) => !x.checkpoint)" :key="v.area + v.enter" class="row">
              <NTag size="small" :type="v.watched ? 'error' : 'info'">{{ v.minutes }} min</NTag>
              {{ v.area }} · {{ hhmm(v.enter) }}–{{ v.inside_now ? 'now' : hhmm(v.exit) }}
            </div>
          </NTabPane>
          <NTabPane name="photos" :tab="`Photos (${detail.photos.length})`">
            <div style="display: grid; grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); gap: calc(8px * var(--rt-scale, 1))">
              <NCard v-for="p in detail.photos" :key="p.id" size="small" :title="photoLabel[p.kind] ?? p.kind">
                <NImage :src="photoUrl(p.id)" width="120" />
                <div>{{ p.value }}</div>
                <div class="muted">{{ hhmm(p.t) }}</div>
              </NCard>
            </div>
          </NTabPane>
          <NTabPane name="events" tab="Phone events">
            <div v-for="e in detail.events" :key="e.id" class="row">
              {{ hhmm(e.t) }} · <strong>{{ e.kind }}</strong>
              <span class="muted">{{ Object.keys(e.detail).length ? JSON.stringify(e.detail) : '' }}</span>
            </div>
          </NTabPane>
        </NTabs>
      </div>
    </div>
  </div>
</template>

<style scoped>
.row { padding: calc(6px * var(--rt-scale, 1)) calc(4px * var(--rt-scale, 1)); border-bottom: 1px solid var(--rt-line-soft); cursor: pointer; display: flex; gap: calc(6px * var(--rt-scale, 1)); flex-wrap: wrap; align-items: center; }
</style>
