<script setup lang="ts">
import { NRadioButton, NRadioGroup } from 'naive-ui'
import { onMounted, ref, watch } from 'vue'
import { api } from '../api'
import FlagList from '../components/FlagList.vue'
import { useLive } from '../stores/live'
import type { Flag } from '../types'

const status = ref<'open' | 'explained' | 'confirmed' | 'dismissed' | ''>('open')
const flags = ref<Flag[]>([])
const live = useLive()
async function load() {
  flags.value = await api().get<Flag[]>(`/api/admin/flags?status=${status.value}`)
}
onMounted(load)
watch(status, load)
watch(() => live.flags.length, () => status.value === 'open' && load())
function reviewed(f: Flag) {
  live.onMessage({ type: 'flag', flag: f })
  void load()
}
</script>

<template>
  <NRadioGroup v-model:value="status" size="small" style="margin-bottom: calc(10px * var(--rt-scale, 1))">
    <NRadioButton value="open">Open</NRadioButton>
    <NRadioButton value="confirmed">Confirmed</NRadioButton>
    <NRadioButton value="explained">Explained</NRadioButton>
    <NRadioButton value="dismissed">Dismissed</NRadioButton>
    <NRadioButton value="">All</NRadioButton>
  </NRadioGroup>
  <div style="max-width: calc(800px * var(--rt-scale, 1))"><FlagList :flags="flags" show-shift @reviewed="reviewed" /></div>
</template>
