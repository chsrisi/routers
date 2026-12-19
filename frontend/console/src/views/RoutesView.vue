<script setup lang="ts">
// Routes: an ordered list of checkpoints. Add a checkpoint from a known place or by clicking
// the map. A route is given to a shift on the shift's page.
import L from 'leaflet'
import { NButton, NCard, NInput, NInputNumber, NSelect, NSpace, useMessage } from 'naive-ui'
import { onMounted, ref } from 'vue'
import { api } from '../api'
import MapView from '../components/MapView.vue'
import { checkpointLayer, placeLayer } from '../lib/mapLayers'
import type { Place, Route, RouteStop } from '../types'

const msg = useMessage()
const routes = ref<Route[]>([])
const places = ref<Place[]>([])
const editing = ref<{ id?: number; name: string; stops: RouteStop[] } | null>(null)
let map: L.Map | null = null
const layers = L.layerGroup()

async function load() {
  ;[routes.value, places.value] = await Promise.all([api<Route[]>('/api/admin/routes'), api<Place[]>('/api/admin/places')])
  draw()
}
function draw() {
  if (!map) return
  layers.clearLayers()
  placeLayer(places.value).addTo(layers)
  if (editing.value) checkpointLayer(editing.value.stops).addTo(layers)
}
function onReady(m: L.Map) {
  map = m
  layers.addTo(m)
  m.on('click', (e: L.LeafletMouseEvent) => {
    if (!editing.value) return
    editing.value.stops.push({ place_id: null, name: `Stop ${editing.value.stops.length + 1}`, lat: +e.latlng.lat.toFixed(6), lng: +e.latlng.lng.toFixed(6), radius_m: 80 })
    draw()
  })
  draw()
}
function addPlace(id: number) {
  const p = places.value.find((x) => x.id === id)
  if (p && editing.value) editing.value.stops.push({ place_id: p.id, name: p.name, lat: p.lat, lng: p.lng, radius_m: p.radius_m })
  draw()
}
function move(i: number, d: number) {
  const s = editing.value!.stops
  const [x] = s.splice(i, 1)
  s.splice(Math.max(0, Math.min(s.length, i + d)), 0, x!)
  draw()
}
async function save() {
  const r = editing.value!
  if (!r.name || !r.stops.length) return msg.warning('A name and at least one checkpoint')
  const body = { name: r.name, stops: r.stops.map(({ place_id, name, lat, lng, radius_m }) => ({ place_id, name, lat, lng, radius_m })) }
  if (r.id) await api(`/api/admin/routes/${r.id}`, { method: 'PUT', body })
  else await api('/api/admin/routes', { body })
  editing.value = null
  await load()
}
async function remove(r: Route) {
  await api(`/api/admin/routes/${r.id}`, { method: 'DELETE' })
  await load()
}
function edit(r: Route) {
  editing.value = { id: r.id, name: r.name, stops: r.stops.map((s) => ({ ...s })) }
  if (r.stops.length) map?.fitBounds(L.latLngBounds(r.stops.map((s) => [s.lat, s.lng])).pad(0.3))
  draw()
}
onMounted(load)
</script>

<template>
  <div class="rt-grid">
    <div><MapView height="70vh" @ready="onReady" /><div class="muted">While editing a route, click the map to add a checkpoint.</div></div>
    <div style="display: grid; gap: 8px; align-content: start">
      <NCard v-if="editing" size="small" :title="editing.id ? 'Edit route' : 'New route'">
        <NInput v-model:value="editing.name" placeholder="Route name" style="margin-bottom: 8px" />
        <NSelect placeholder="Add a known place…" :options="places.map((p) => ({ label: p.name, value: p.id }))" :value="null" @update:value="addPlace" style="margin-bottom: 8px" />
        <div v-for="(s, i) in editing.stops" :key="i" style="display: flex; gap: 4px; align-items: center; margin-bottom: 4px">
          <strong>{{ i + 1 }}.</strong>
          <NInput v-model:value="s.name" size="small" />
          <NInputNumber v-model:value="s.radius_m" size="small" :min="20" style="width: 90px" :show-button="false"><template #suffix>m</template></NInputNumber>
          <NButton size="tiny" @click="move(i, -1)">↑</NButton>
          <NButton size="tiny" @click="move(i, 1)">↓</NButton>
          <NButton size="tiny" @click="editing.stops.splice(i, 1); draw()">✕</NButton>
        </div>
        <NSpace style="margin-top: 8px"><NButton type="primary" @click="save">Save</NButton><NButton @click="editing = null; draw()">Cancel</NButton></NSpace>
      </NCard>
      <NButton v-else @click="editing = { name: '', stops: [] }">New route</NButton>
      <NCard v-for="r in routes" :key="r.id" size="small">
        <strong>{{ r.name }}</strong>
        <div class="muted">{{ r.stops.map((s) => s.name).join(' → ') }}</div>
        <NSpace size="small" style="margin-top: 4px"><NButton size="tiny" @click="edit(r)">Edit</NButton><NButton size="tiny" @click="remove(r)">Delete</NButton></NSpace>
      </NCard>
    </div>
  </div>
</template>
