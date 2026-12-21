<script setup lang="ts">
// Routes: an ordered list of stops, the fallback editor until order-checker builds routes
// (ROUTERS_DELTA round 1, Q1; IMPLEMENTATION_PLAN T1.2). Click the map to add a stop, drag a pin
// to move it; each leg shows its distance and time from the server's routing interface. "Use
// today" gives the route to every open shift (P-3). Routes from order-checker are read-only.
import L from 'leaflet'
import { NButton, NCard, NEmpty, NInput, NInputNumber, NSelect, NSpace, NTag, useDialog, useMessage } from 'naive-ui'
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useSession } from '../stores/session'
import { api } from '../api'
import MapView from '../components/MapView.vue'
import { t } from '../i18n'
import { errorText } from '../lib/errors'
import { checkpointLayer, editableStopLayer, placeLayer } from '../lib/mapLayers'
import { distance, duration, moveStop, stopAt, stopBody } from '../lib/routeEdit'
import { useIsMobile } from '../lib/useIsMobile'
import type { Device, Place, Route, RoutePlan, RouteStop } from '../types'

const session = useSession()
const msg = useMessage()
const dialog = useDialog()
const mobile = useIsMobile()
const routes = ref<Route[]>([])
const places = ref<Place[]>([])
const devices = ref<Device[]>([])
const editing = ref<{ id?: number; name: string; stops: RouteStop[] } | null>(null)
const selected = ref<number | null>(null)
const preview = ref<RoutePlan | null>(null)
let map: L.Map | null = null
const layers = L.layerGroup()

const openShifts = computed(() => devices.value.flatMap((d) => (d.open_shift ? [d.open_shift] : [])))
const inUse = computed(() => new Set(openShifts.value.map((s) => s.route_id)))

async function load() {
  try {
    const [r, p, o] = await Promise.all([
      api().get<Route[]>('/api/admin/routes'),
      api().get<Place[]>('/api/admin/places'),
      api().get<{ devices: Device[] }>('/api/admin/overview'),
    ])
    routes.value = r
    places.value = p
    devices.value = o.devices
  } catch (e) {
    msg.error(errorText(e))
  }
  draw()
}

function draw() {
  if (!map) return
  layers.clearLayers()
  placeLayer(places.value).addTo(layers)
  const e = editing.value
  if (e) editableStopLayer(e.stops, onDrag, selected.value).addTo(layers)
}

function onDrag(i: number, lat: number, lng: number) {
  const s = editing.value?.stops[i]
  if (!s) return
  const moved = stopAt(lat, lng, s.name, s.radius_m)
  editing.value!.stops[i] = { ...s, lat: moved.lat, lng: moved.lng, place_id: null }
  selected.value = i
  draw()
}

function onReady(m: L.Map) {
  map = m
  layers.addTo(m)
  m.on('click', (e: L.LeafletMouseEvent) => {
    const r = editing.value
    if (!r) return
    r.stops.push(stopAt(e.latlng.lat, e.latlng.lng, t('routes.stop', { n: r.stops.length + 1 })))
    selected.value = r.stops.length - 1
    draw()
  })
  draw()
}

function addPlace(id: number) {
  const p = places.value.find((x) => x.id === id)
  const r = editing.value
  if (!p || !r) return
  r.stops.push({ place_id: p.id, name: p.name, lat: p.lat, lng: p.lng, radius_m: p.radius_m })
  selected.value = r.stops.length - 1
  draw()
}

function move(i: number, d: number) {
  editing.value!.stops = moveStop(editing.value!.stops, i, d)
  selected.value = Math.max(0, Math.min(editing.value!.stops.length - 1, i + d))
  draw()
}

function removeStop(i: number) {
  editing.value!.stops.splice(i, 1)
  selected.value = null
  draw()
}

function focus(i: number) {
  selected.value = i
  const s = editing.value?.stops[i]
  if (s) map?.panTo([s.lat, s.lng])
  draw()
}

// The plan of the stops being edited, from the server (one routing implementation), debounced.
let timer: ReturnType<typeof setTimeout> | undefined
watch(
  () => editing.value?.stops.map((s) => `${s.lat},${s.lng}`).join(';'),
  (key) => {
    clearTimeout(timer)
    if (!key || !editing.value || editing.value.stops.length < 2) {
      preview.value = null
      return
    }
    const stops = editing.value.stops.map(({ lat, lng }) => ({ lat, lng }))
    timer = setTimeout(async () => {
      try {
        preview.value = await api().post<RoutePlan>('/api/admin/routes/plan', { stops })
      } catch {
        preview.value = null
      }
    }, 300)
  },
)
onBeforeUnmount(() => clearTimeout(timer))

async function save() {
  const r = editing.value!
  if (!r.name.trim() || !r.stops.length) return msg.warning(t('routes.needs'))
  const body = { name: r.name.trim(), stops: r.stops.map(stopBody) }
  try {
    if (r.id) await api().put(`/api/admin/routes/${r.id}`, body)
    else await api().post('/api/admin/routes', body)
    msg.success(t('routes.saved'))
    close()
    await load()
  } catch (e) {
    msg.error(errorText(e))
  }
}

function remove(r: Route) {
  dialog.warning({
    title: t('routes.confirmDelete', { name: r.name }),
    positiveText: t('common.delete'),
    negativeText: t('common.cancel'),
    onPositiveClick: async () => {
      try {
        await api().delete(`/api/admin/routes/${r.id}`)
        msg.success(t('routes.deleted'))
        if (editing.value?.id === r.id) close()
        await load()
      } catch (e) {
        msg.error(errorText(e))
      }
    },
  })
}

async function useToday(r: Route) {
  if (!openShifts.value.length) return msg.warning(t('routes.noOpenShift'))
  try {
    await Promise.all(openShifts.value.map((s) => api().patch(`/api/admin/shifts/${s.id}`, { route_id: r.id })))
    msg.success(t('routes.usedToday', { count: openShifts.value.length }))
    await load()
  } catch (e) {
    msg.error(errorText(e))
  }
}

function fit(stops: RouteStop[]) {
  if (stops.length) map?.fitBounds(L.latLngBounds(stops.map((s) => [s.lat, s.lng])).pad(0.3))
}

function edit(r: Route) {
  editing.value = { id: r.id, name: r.name, stops: r.stops.map((s) => ({ ...s })) }
  selected.value = null
  fit(r.stops)
  draw()
}

function show(r: Route) {
  if (!map) return
  layers.clearLayers()
  placeLayer(places.value).addTo(layers)
  checkpointLayer(r.stops).addTo(layers)
  fit(r.stops)
}

function startNew() {
  editing.value = { name: '', stops: [] }
  selected.value = null
  draw()
}

function close() {
  editing.value = null
  selected.value = null
  preview.value = null
  draw()
}

onMounted(load)
</script>

<template>
  <div class="rt-grid">
    <div>
      <MapView :height="mobile ? '45vh' : '70vh'" @ready="onReady" />
      <div class="muted">{{ editing ? t('routes.mapHint') : t('routes.mapHintIdle') }}</div>
    </div>

    <div class="side">
      <NCard v-if="editing" size="small" :title="editing.id ? t('routes.edit') : t('routes.new')">
        <NInput v-model:value="editing.name" :placeholder="t('routes.name')" class="gap" />
        <NSelect :placeholder="t('routes.addPlace')" :options="places.map((p) => ({ label: p.name, value: p.id }))" :value="null" class="gap" @update:value="addPlace" />

        <div v-for="(s, i) in editing.stops" :key="i" class="stop" :class="{ selected: i === selected }" @click="focus(i)">
          <div v-if="i > 0 && preview?.legs[i - 1]" class="leg">
            ↓ {{ t('routes.leg', { distance: distance(preview.legs[i - 1]!.distance_m), duration: duration(preview.legs[i - 1]!.duration_s) }) }}
          </div>
          <div class="stop-row">
            <strong class="num">{{ i + 1 }}</strong>
            <NInput v-model:value="s.name" size="small" class="stop-name" @update:value="draw" />
            <NInputNumber v-model:value="s.radius_m" size="small" :min="20" :max="500" :show-button="false" class="radius" :aria-label="t('routes.radius')">
              <template #suffix>m</template>
            </NInputNumber>
            <NSpace size="small" :wrap="false">
              <NButton size="tiny" :aria-label="t('routes.up')" :disabled="i === 0" @click.stop="move(i, -1)">↑</NButton>
              <NButton size="tiny" :aria-label="t('routes.down')" :disabled="i === editing.stops.length - 1" @click.stop="move(i, 1)">↓</NButton>
              <NButton size="tiny" :aria-label="t('routes.remove')" @click.stop="removeStop(i)">✕</NButton>
            </NSpace>
          </div>
        </div>

        <div v-if="preview" class="total">
          <strong>{{ t('routes.total', { distance: distance(preview.distance_m), duration: duration(preview.duration_s) }) }}</strong>
          <span v-if="preview.provider === 'straight'" class="muted"> · {{ t('routes.estimate') }}</span>
        </div>

        <NSpace class="actions">
          <NButton type="primary" @click="save">{{ t('common.save') }}</NButton>
          <NButton @click="close">{{ t('common.cancel') }}</NButton>
        </NSpace>
      </NCard>
      <NButton v-else-if="session.canEdit" type="primary" @click="startNew">{{ t('routes.new') }}</NButton>

      <NEmpty v-if="!routes.length" class="rt-empty" :description="t('routes.none')" />
      <NCard v-for="r in routes" :key="r.id" size="small" class="route" @click="editing ? undefined : show(r)">
        <div class="route-head">
          <strong>{{ r.name }}</strong>
          <NTag v-if="r.source === 'oc'" size="small" :bordered="false">{{ t('routes.fromOc') }}</NTag>
          <NTag v-if="inUse.has(r.id)" size="small" type="success" :bordered="false">{{ t('routes.inUse') }}</NTag>
        </div>
        <div class="muted">
          {{ t('routes.stopsCount', { count: r.stops.length }) }}
          <template v-if="r.plan.legs.length"> · {{ distance(r.plan.distance_m) }} · {{ duration(r.plan.duration_s) }}</template>
        </div>
        <div class="muted">{{ r.stops.map((s) => s.name).join(' → ') }}</div>
        <NSpace size="small" class="actions">
          <template v-if="r.source === 'local' && session.canEdit">
            <NButton size="tiny" @click.stop="edit(r)">{{ t('routes.edit') }}</NButton>
            <NButton size="tiny" @click.stop="remove(r)">{{ t('common.delete') }}</NButton>
          </template>
          <span v-else-if="r.source !== 'local'" class="muted">{{ t('routes.readOnly') }}</span>
          <NButton v-if="session.canEdit" size="tiny" type="primary" secondary @click.stop="useToday(r)">{{ t('routes.useToday') }}</NButton>
        </NSpace>
      </NCard>
    </div>
  </div>
</template>

<style scoped>
.side {
  display: grid;
  gap: calc(8px * var(--rt-scale, 1));
  align-content: start;
}
.gap {
  margin-bottom: calc(8px * var(--rt-scale, 1));
}
.stop {
  border-radius: 6px;
  padding: calc(4px * var(--rt-scale, 1));
  cursor: pointer;
}
.stop.selected {
  background: var(--rt-fill);
}
.stop-row {
  display: flex;
  gap: calc(4px * var(--rt-scale, 1));
  align-items: center;
}
.num {
  min-width: 1.4em;
}
.stop-name {
  flex: 1;
  min-width: 0;
}
.radius {
  width: calc(80px * var(--rt-scale, 1));
}
.leg {
  font-size: var(--rt-font-small);
  color: var(--rt-success);
  margin: 0 0 calc(2px * var(--rt-scale, 1)) 1.6em;
}
.total {
  margin-top: calc(8px * var(--rt-scale, 1));
}
.actions {
  margin-top: calc(8px * var(--rt-scale, 1));
}
.route {
  cursor: pointer;
}
.route-head {
  display: flex;
  gap: calc(6px * var(--rt-scale, 1));
  align-items: center;
  flex-wrap: wrap;
}
@media (max-width: 767px) {
  .stop-row {
    flex-wrap: wrap;
  }
  .stop-name {
    flex-basis: calc(100% - 2em);
  }
}
</style>
