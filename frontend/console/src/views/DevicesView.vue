<script setup lang="ts">
// Phones. A new device opens the QR enrollment dialog (QR_ENROLLMENT_SPEC §4.3); a new key is
// shown once, to type into the app's setup instead. Disabled phones are hidden behind
// "Show disabled (n)", as order-checker's revoked devices (they keep their shifts).
import { NAlert, NButton, NCard, NInput, NSpace, NTag, useMessage } from 'naive-ui'
import { computed, onMounted, ref } from 'vue'
import { api } from '../api'
import EnrollDialog from '../components/EnrollDialog.vue'
import { t } from '../i18n'
import { useSession } from '../stores/session'
import { shownDevices } from '../lib/devices'
import { ago } from '../lib/format'
import type { Device } from '../types'

const msg = useMessage()
const session = useSession()
const devices = ref<Device[]>([])
const name = ref('Operations phone')
const driver = ref('')
const shownKey = ref<{ name: string; key: string } | null>(null)
const enrolling = ref<{ id: number; name: string } | null>(null)
const showDisabled = ref(false)
const shown = computed(() => shownDevices(devices.value, showDisabled.value))
async function load() {
  devices.value = await api().get<Device[]>('/api/admin/devices')
}
async function create() {
  const d = await api().post<Device>('/api/admin/devices', { name: name.value, driver_name: driver.value })
  await load()
  enrolling.value = { id: d.id, name: d.name }
}
async function rotate(id: number) {
  const r = await api().post<Device>(`/api/admin/devices/${id}/rotate-key`, {})
  shownKey.value = { name: r.name, key: r.key! }
}
async function typeKey(id: number) {
  enrolling.value = null
  await rotate(id)
}
async function patch(d: Device, body: Partial<Device>) {
  await api().patch(`/api/admin/devices/${d.id}`, body)
  msg.success(body.active === false && !showDisabled.value ? t('devices.disabledHidden', { name: d.name }) : 'Saved')
  await load()
}
onMounted(load)
</script>

<template>
  <div style="max-width: calc(720px * var(--rt-scale, 1)); display: grid; gap: calc(10px * var(--rt-scale, 1))">
    <NAlert v-if="shownKey" type="warning" :title="`Key for ${shownKey.name}: shown once`" closable @close="shownKey = null">
      <code class="rt-mono" style="user-select: all; word-break: break-all; font-size: var(--rt-font)">{{ shownKey.key }}</code>
      <div class="muted">Enter this key and this console's address in the Routers app's setup screen.</div>
    </NAlert>
    <NCard v-if="session.canEdit" size="small" title="Add a phone">
      <NSpace>
        <NInput v-model:value="name" placeholder="Phone name" />
        <NInput v-model:value="driver" placeholder="Driver name" />
        <NButton type="primary" @click="create">Add</NButton>
      </NSpace>
    </NCard>
    <NCard v-for="d in shown.rows" :key="d.id" size="small">
      <NSpace align="center">
        <strong>#{{ d.id }}</strong>
        <NInput :value="d.name" :disabled="!session.canEdit" size="small" style="width: calc(180px * var(--rt-scale, 1))" @change="(v: string) => patch(d, { name: v })" />
        <NInput :value="d.driver_name" :disabled="!session.canEdit" size="small" placeholder="Driver" style="width: calc(160px * var(--rt-scale, 1))" @change="(v: string) => patch(d, { driver_name: v })" />
        <NTag size="small" :type="d.active ? 'success' : 'default'">{{ d.active ? 'active' : 'disabled' }}</NTag>
      </NSpace>
      <div class="muted" style="margin: calc(4px * var(--rt-scale, 1)) 0">Last seen {{ ago(d.last_seen_at) }} · app {{ d.last_heartbeat?.app_version ?? '?' }}</div>
      <NSpace v-if="session.canEdit" size="small">
        <NButton size="tiny" type="primary" :disabled="!d.active" @click="enrolling = { id: d.id, name: d.name }">{{ t('enroll.connect') }}</NButton>
        <NButton size="tiny" @click="rotate(d.id)">New key</NButton>
        <NButton size="tiny" @click="patch(d, { active: !d.active })">{{ d.active ? 'Disable' : 'Enable' }}</NButton>
      </NSpace>
    </NCard>
    <div v-if="shown.disabled">
      <NButton text @click="showDisabled = !showDisabled">
        {{ showDisabled ? t('devices.hideDisabled') : t('devices.showDisabled', { n: shown.disabled }) }}
      </NButton>
    </div>
    <EnrollDialog :device="enrolling" @close="enrolling = null; load()" @type-key="typeKey" />
  </div>
</template>
