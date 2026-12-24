<script setup lang="ts">
import { NButton, NDataTable, NDatePicker, NSpace, NTag } from 'naive-ui'
import { h, onMounted, ref } from 'vue'
import { RouterLink } from 'vue-router'
import { api } from '../api'
import { hhmm, km } from '../lib/format'
import type { Shift } from '../types'

const shifts = ref<Shift[]>([])
const range = ref<[number, number] | null>(null)
const day = (ms: number) => new Date(ms).toLocaleDateString('sv-SE')

async function load() {
  const q = range.value ? `?day_from=${day(range.value[0])}&day_to=${day(range.value[1])}` : ''
  shifts.value = await api().get<Shift[]>(`/api/admin/shifts${q}`)
}
onMounted(load)

const columns = [
  { title: '#', key: 'id', render: (s: Shift) => h(RouterLink, { to: `/shifts/${s.id}` }, () => `#${s.id}`) },
  { title: 'Day', key: 'day' },
  { title: 'Driver', key: 'driver_name', render: (s: Shift) => s.driver_name || s.device_name },
  { title: 'Time', key: 't', render: (s: Shift) => `${hhmm(s.started_at)}–${s.ended_at ? hhmm(s.ended_at) : 'now'} (${s.started_by})` },
  { title: 'GPS', key: 'gps_km', render: (s: Shift) => km(s.gps_km) },
  { title: 'Odo', key: 'odo', render: (s: Shift) => (s.start_odo_km != null && s.end_odo_km != null ? km(s.end_odo_km - s.start_odo_km) : '–') },
  { title: 'Open flags', key: 'open_flags', render: (s: Shift) => h(NTag, { size: 'small', type: s.open_flags ? 'warning' : 'success' }, () => String(s.open_flags ?? 0)) },
]
</script>

<template>
  <NSpace align="center" style="margin-bottom: calc(10px * var(--rt-scale, 1))">
    <NDatePicker v-model:value="range" type="daterange" clearable />
    <NButton @click="load">Show</NButton>
  </NSpace>
  <NDataTable class="desktop" :columns="columns" :data="shifts" :bordered="false" size="small" max-height="calc(100vh - 200px)" />
  <div class="mobile">
    <RouterLink v-for="s in shifts" :key="s.id" :to="`/shifts/${s.id}`" class="card">
      <strong>#{{ s.id }} · {{ s.day }}</strong> {{ s.driver_name || s.device_name }}
      <div class="muted">{{ hhmm(s.started_at) }}–{{ s.ended_at ? hhmm(s.ended_at) : 'now' }} · {{ km(s.gps_km) }} · {{ s.open_flags ?? 0 }} open flags</div>
    </RouterLink>
  </div>
</template>

<style scoped>
.mobile { display: none; }
.card { display: block; background: var(--rt-fill); border-radius: 8px; padding: calc(10px * var(--rt-scale, 1)); margin-bottom: calc(6px * var(--rt-scale, 1)); color: inherit; text-decoration: none; }
@media (max-width: 767px) { .desktop { display: none; } .mobile { display: block; } }
</style>
