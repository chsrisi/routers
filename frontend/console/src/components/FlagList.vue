<script setup lang="ts">
// Flags with their review actions. Reviewing sends the decision to the server; the list
// follows the live store (or the parent reloads).
import { NButton, NEmpty, NInput, NPopover, NTag, useMessage } from 'naive-ui'
import { ref } from 'vue'
import { useSession } from '../stores/session'
import { RouterLink } from 'vue-router'
import { api } from '../api'
import { errorText } from '../lib/errors'
import { hhmm, severityType } from '../lib/format'
import type { Flag } from '../types'

const session = useSession()
const props = defineProps<{ flags: Flag[]; showShift?: boolean }>()
const emit = defineEmits<{ reviewed: [flag: Flag]; focus: [flag: Flag] }>()
const msg = useMessage()
const note = ref('')

async function review(f: Flag, status: Flag['status']) {
  try {
    const updated = await api().patch<Flag>(`/api/admin/flags/${f.id}`, { status, review_note: note.value })
    note.value = ''
    emit('reviewed', updated)
  } catch (e) {
    msg.error(errorText(e))
  }
}
</script>

<template>
  <NEmpty v-if="!props.flags.length" description="No flags" />
  <div v-for="f in props.flags" :key="f.id" class="flag" :class="f.severity">
    <div class="top">
      <NTag size="small" :type="severityType[f.severity]">{{ f.severity }}</NTag>
      <span class="title" @click="emit('focus', f)">{{ f.title }}</span>
    </div>
    <div class="meta">
      {{ hhmm(f.t_start) }}<template v-if="f.t_end">–{{ hhmm(f.t_end) }}</template>
      · {{ f.kind }}
      <RouterLink v-if="props.showShift" :to="`/shifts/${f.shift_id}`">shift #{{ f.shift_id }}</RouterLink>
      <NTag v-if="f.status !== 'open'" size="tiny" round>{{ f.status }}<template v-if="f.review_note">: {{ f.review_note }}</template></NTag>
    </div>
    <div class="actions">
      <NPopover v-if="session.canEdit" trigger="click" placement="bottom-start">
        <template #trigger><NButton size="tiny">Review…</NButton></template>
        <div style="display: grid; gap: 6px; width: 240px">
          <NInput v-model:value="note" type="textarea" placeholder="Note (optional)" :rows="2" />
          <NButton size="small" type="success" @click="review(f, 'explained')">Explained</NButton>
          <NButton size="small" type="error" @click="review(f, 'confirmed')">Confirmed problem</NButton>
          <NButton size="small" @click="review(f, 'dismissed')">Dismiss (false alarm)</NButton>
          <NButton v-if="f.status !== 'open'" size="small" quaternary @click="review(f, 'open')">Reopen</NButton>
        </div>
      </NPopover>
    </div>
  </div>
</template>

<style scoped>
.flag { padding: 8px 10px; border-left: 4px solid #2080f0; background: #fff; border-radius: 6px; margin-bottom: 6px; }
.flag.warn { border-color: #f0a020; }
.flag.high { border-color: #d03050; }
.top { display: flex; gap: 8px; align-items: flex-start; }
.title { cursor: pointer; font-weight: 500; }
.meta { color: #777; font-size: 12px; margin: 4px 0; display: flex; gap: 6px; flex-wrap: wrap; align-items: center; }
</style>
