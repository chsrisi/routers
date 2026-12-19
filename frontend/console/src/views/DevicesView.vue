<script setup lang="ts">
// Phones. A new device (or a rotated key) shows its key once: type it into the app's setup.
import { NAlert, NButton, NCard, NInput, NSpace, NTag, useMessage } from 'naive-ui'
import { onMounted, ref } from 'vue'
import { api } from '../api'
import { ago } from '../lib/format'
import type { Device } from '../types'

const msg = useMessage()
const devices = ref<Device[]>([])
const name = ref('Operations phone')
const driver = ref('')
const shownKey = ref<{ name: string; key: string } | null>(null)
async function load() {
  devices.value = await api<Device[]>('/api/admin/devices')
}
async function create() {
  const d = await api<Device>('/api/admin/devices', { body: { name: name.value, driver_name: driver.value } })
  shownKey.value = { name: d.name, key: d.key! }
  await load()
}
async function rotate(d: Device) {
  const r = await api<Device>(`/api/admin/devices/${d.id}/rotate-key`, { body: {} })
  shownKey.value = { name: r.name, key: r.key! }
}
async function patch(d: Device, body: Partial<Device>) {
  await api(`/api/admin/devices/${d.id}`, { method: 'PATCH', body })
  msg.success('Saved')
  await load()
}
onMounted(load)
</script>

<template>
  <div style="max-width: 720px; display: grid; gap: 10px">
    <NAlert v-if="shownKey" type="warning" :title="`Key for ${shownKey.name}: shown once`" closable @close="shownKey = null">
      <code style="user-select: all; word-break: break-all; font-size: 15px">{{ shownKey.key }}</code>
      <div class="muted">Enter this key and this console's address in the Routers app's setup screen.</div>
    </NAlert>
    <NCard size="small" title="Add a phone">
      <NSpace>
        <NInput v-model:value="name" placeholder="Phone name" />
        <NInput v-model:value="driver" placeholder="Driver name" />
        <NButton type="primary" @click="create">Add</NButton>
      </NSpace>
    </NCard>
    <NCard v-for="d in devices" :key="d.id" size="small">
      <NSpace align="center">
        <strong>#{{ d.id }}</strong>
        <NInput :value="d.name" size="small" style="width: 180px" @change="(v: string) => patch(d, { name: v })" />
        <NInput :value="d.driver_name" size="small" placeholder="Driver" style="width: 160px" @change="(v: string) => patch(d, { driver_name: v })" />
        <NTag size="small" :type="d.active ? 'success' : 'default'">{{ d.active ? 'active' : 'disabled' }}</NTag>
      </NSpace>
      <div class="muted" style="margin: 4px 0">Last seen {{ ago(d.last_seen_at) }} · app {{ d.last_heartbeat?.app_version ?? '?' }}</div>
      <NSpace size="small">
        <NButton size="tiny" @click="rotate(d)">New key</NButton>
        <NButton size="tiny" @click="patch(d, { active: !d.active })">{{ d.active ? 'Disable' : 'Enable' }}</NButton>
      </NSpace>
    </NCard>
  </div>
</template>
