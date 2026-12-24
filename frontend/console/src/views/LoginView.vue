<script setup lang="ts">
import { NAlert, NButton, NCard, NForm, NFormItem, NInput, useMessage } from 'naive-ui'
import { ref } from 'vue'
import { useRouter } from 'vue-router'
import { useSession } from '../stores/session'
import { errorText } from '../lib/errors'

const session = useSession()
const router = useRouter()
const msg = useMessage()
const username = ref('admin')
const password = ref('')
const busy = ref(false)

async function submit() {
  busy.value = true
  try {
    await session.login(username.value, password.value)
    session.ssoError = ''
    await router.push('/')
  } catch (e) {
    msg.error(errorText(e))
  } finally {
    busy.value = false
  }
}
</script>

<template>
  <div style="display: grid; place-items: center; min-height: 80vh">
    <NCard title="Routers" style="max-width: calc(360px * var(--rt-scale, 1))">
      <NAlert v-if="session.ssoError" type="warning" :show-icon="false" style="margin-bottom: calc(12px * var(--rt-scale, 1))">{{ session.ssoError }}</NAlert>
      <NForm @submit.prevent="submit">
        <NFormItem label="Username"><NInput v-model:value="username" /></NFormItem>
        <NFormItem label="Password"><NInput v-model:value="password" type="password" show-password-on="click" @keyup.enter="submit" /></NFormItem>
        <NButton type="primary" block :loading="busy" @click="submit">Log in</NButton>
      </NForm>
    </NCard>
  </div>
</template>
