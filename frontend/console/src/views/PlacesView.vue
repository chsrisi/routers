<script setup lang="ts">
// Known places. Click the map to drop a new one. Watched places (the suspected warehouses)
// get every visit logged and alerted; max dwell turns a long visit into a warning.
import L from 'leaflet'
import { NButton, NCard, NCheckbox, NForm, NFormItem, NInput, NInputNumber, NSelect, NSpace, NTag, useMessage } from 'naive-ui'
import { onMounted, ref } from 'vue'
import { useSession } from '../stores/session'
import { api } from '../api'
import MapView from '../components/MapView.vue'
import { placeLayer } from '../lib/mapLayers'
import type { Place } from '../types'

const session = useSession()
const msg = useMessage()
const places = ref<Place[]>([])
const editing = ref<Partial<Place> | null>(null)
let map: L.Map | null = null
const layers = L.layerGroup()
const kinds = ['depot', 'operations', 'warehouse', 'fuel', 'rest', 'customer', 'other'].map((k) => ({ label: k, value: k }))

async function load() {
  places.value = await api().get<Place[]>('/api/admin/places')
  draw()
}
function draw() {
  if (!map) return
  layers.clearLayers()
  placeLayer(places.value).addTo(layers)
  if (editing.value?.lat != null) L.circle([editing.value.lat, editing.value.lng!], { radius: editing.value.radius_m ?? 80, color: '#000', dashArray: '4 4' }).addTo(layers)
  if (places.value.length && !editing.value) map.fitBounds(L.latLngBounds(places.value.map((p) => [p.lat, p.lng])).pad(0.3), { maxZoom: 15 })
}
function onReady(m: L.Map) {
  map = m
  layers.addTo(m)
  m.on('click', (e: L.LeafletMouseEvent) => {
    if (!session.canEdit) return // viewers only read (plan T2.2)
    editing.value = { ...(editing.value ?? { name: '', kind: 'warehouse', radius_m: 80, watched: false, max_dwell_min: null, notes: '' }), lat: +e.latlng.lat.toFixed(6), lng: +e.latlng.lng.toFixed(6) }
    draw()
  })
  draw()
}
async function save() {
  const p = editing.value
  if (!p?.name || p.lat == null) return msg.warning('Name and a map position are needed')
  const body = { name: p.name, kind: p.kind, lat: p.lat, lng: p.lng, radius_m: p.radius_m, watched: p.watched, max_dwell_min: p.max_dwell_min, notes: p.notes ?? '' }
  if (p.id) await api().put(`/api/admin/places/${p.id}`, body)
  else await api().post('/api/admin/places', body)
  editing.value = null
  await load()
}
async function remove(p: Place) {
  await api().delete(`/api/admin/places/${p.id}`)
  await load()
}
function edit(p: Place) {
  editing.value = { ...p }
  map?.setView([p.lat, p.lng], 16)
  draw()
}
onMounted(load)
</script>

<template>
  <div class="rt-grid">
    <div>
      <MapView height="70vh" @ready="onReady" />
      <div v-if="session.canEdit" class="muted">Click the map to place a new place (or to move the one being edited).</div>
    </div>
    <div style="display: grid; gap: calc(8px * var(--rt-scale, 1)); align-content: start">
      <NCard v-if="editing" size="small" :title="editing.id ? 'Edit place' : 'New place'">
        <NForm size="small">
          <NFormItem label="Name"><NInput v-model:value="editing.name" /></NFormItem>
          <NFormItem label="Kind"><NSelect v-model:value="editing.kind" :options="kinds" /></NFormItem>
          <NFormItem label="Position"><span>{{ editing.lat ?? '–' }}, {{ editing.lng ?? '–' }}</span></NFormItem>
          <NFormItem label="Radius (m)"><NInputNumber v-model:value="editing.radius_m" :min="20" :max="2000" @update:value="draw" /></NFormItem>
          <NFormItem><NCheckbox v-model:checked="editing.watched">Watched (log and alert every visit)</NCheckbox></NFormItem>
          <NFormItem label="Max dwell (min), warn when longer"><NInputNumber v-model:value="editing.max_dwell_min" clearable :min="1" /></NFormItem>
          <NFormItem label="Notes"><NInput v-model:value="editing.notes" type="textarea" :rows="2" /></NFormItem>
          <NSpace><NButton type="primary" @click="save">Save</NButton><NButton @click="editing = null; draw()">Cancel</NButton></NSpace>
        </NForm>
      </NCard>
      <NButton v-else-if="session.canEdit" @click="editing = { name: '', kind: 'warehouse', radius_m: 80, watched: false, max_dwell_min: null, notes: '' }">New place (then click the map)</NButton>
      <NCard v-for="p in places" :key="p.id" size="small">
        <strong>{{ p.name }}</strong> <NTag size="tiny">{{ p.kind }}</NTag>
        <NTag v-if="p.watched" size="tiny" type="error">watched{{ p.max_dwell_min ? ` · max ${p.max_dwell_min} min` : '' }}</NTag>
        <div class="muted">{{ p.radius_m }} m · {{ p.notes }}</div>
        <NSpace v-if="session.canEdit" size="small" style="margin-top: calc(4px * var(--rt-scale, 1))"><NButton size="tiny" @click="edit(p)">Edit</NButton><NButton size="tiny" @click="remove(p)">Delete</NButton></NSpace>
      </NCard>
    </div>
  </div>
</template>
