<script setup lang="ts">
// Connect a phone by QR (QR_ENROLLMENT_SPEC §4.3, as order-checker's EnrollDeviceDialog): a
// one-time code as a QR and as text, a countdown, and "Connected" when the phone used it (the
// live `device_enrolled` message). "Type the key instead" falls back to the key shown once.
import { NAlert, NButton, NModal, NSpace, NSpin, NText } from 'naive-ui'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { api } from '../api'
import { ApiError } from '../api/http'
import { t } from '../i18n'
import { errorText } from '../lib/errors'
import { formatLeft, qrSvg, secondsLeft } from '../lib/qr'
import { useLive } from '../stores/live'

interface Code {
  code: string
  qr_text: string
  address: string
  expires_at: string
}

const props = defineProps<{ device: { id: number; name: string } | null }>()
const emit = defineEmits<{ close: []; typeKey: [id: number] }>()
const live = useLive()

const code = ref<Code | null>(null)
const error = ref<string | null>(null)
const loading = ref(false)
const now = ref(Date.now())
const openedAt = ref(0)
let timer: ReturnType<typeof setInterval> | undefined

const svg = computed(() => (code.value ? qrSvg(code.value.qr_text) : ''))
const left = computed(() => (code.value ? secondsLeft(code.value.expires_at, now.value) : 0))
const connected = computed(() => {
  const e = live.enrolled
  return props.device && e && e.id === props.device.id && e.at >= openedAt.value ? e.name : null
})

async function fresh() {
  if (!props.device) return
  loading.value = true
  error.value = null
  try {
    code.value = await api().post<Code>(`/api/admin/devices/${props.device.id}/enrollment-code`)
    now.value = Date.now()
  } catch (e) {
    code.value = null
    error.value = e instanceof ApiError && e.code === 'enrollment_not_configured' ? t('enroll.notConfigured') : errorText(e)
  } finally {
    loading.value = false
  }
}

watch(
  () => props.device?.id,
  (id) => {
    clearInterval(timer)
    code.value = null
    if (id === undefined) return
    openedAt.value = Date.now()
    void fresh()
    timer = setInterval(() => (now.value = Date.now()), 1000)
  },
  { immediate: true },
)
onBeforeUnmount(() => clearInterval(timer))
</script>

<template>
  <NModal
    :show="device !== null"
    preset="card"
    :title="t('enroll.title', { name: device?.name ?? '' })"
    style="width: min(440px, calc(100vw - 24px))"
    @update:show="(open: boolean) => !open && emit('close')"
  >
    <NAlert v-if="connected" type="success" data-test="enrolled">{{ t('enroll.done', { name: connected }) }}</NAlert>
    <NAlert v-else-if="error" type="error">{{ error }}</NAlert>
    <NSpin v-else-if="loading" />
    <div v-else-if="code" class="enroll">
      <NText depth="3">{{ t('enroll.intro') }}</NText>
      <!-- bwip-js output: paths only, no text from outside (lib/qr.ts) -->
      <div v-if="left > 0" class="qr" data-test="qr" v-html="svg" /><!-- eslint-disable-line vue/no-v-html -- bwip-js SVG, see above -->
      <NText strong class="code" data-test="code">{{ code.code }}</NText>
      <NText v-if="left > 0" depth="3">{{ t('enroll.left', { left: formatLeft(left), address: code.address }) }}</NText>
      <NText v-else type="warning">{{ t('enroll.expired') }}</NText>
      <NText depth="3" class="warn">{{ t('enroll.warning', { name: device?.name ?? '' }) }}</NText>
    </div>
    <template #footer>
      <NSpace justify="space-between" :wrap="true">
        <NButton v-if="!connected && device" quaternary size="small" @click="emit('typeKey', device.id)">{{ t('enroll.typeKey') }}</NButton>
        <NSpace>
          <NButton v-if="!connected && (error || (code && left <= 0))" @click="fresh">{{ t('enroll.newCode') }}</NButton>
          <NButton type="primary" @click="emit('close')">{{ t('common.close') }}</NButton>
        </NSpace>
      </NSpace>
    </template>
  </NModal>
</template>

<style scoped>
.enroll {
  display: grid;
  justify-items: center;
  gap: calc(8px * var(--rt-scale, 1));
  text-align: center;
}
.qr :deep(svg) {
  width: min(calc(240px * var(--rt-scale, 1)), 70vw);
  height: min(calc(240px * var(--rt-scale, 1)), 70vw);
  min-width: calc(200px * var(--rt-scale, 1));
  min-height: calc(200px * var(--rt-scale, 1));
  background: #fff; /* rt-allow-colour: a QR code needs a white quiet zone in either theme */
}
.code {
  font-family: ui-monospace, monospace;
  font-size: var(--rt-display);
  letter-spacing: 2px;
}
.warn {
  font-size: var(--rt-font-note);
}
</style>
