<script setup lang="ts">
import { NConfigProvider, NMessageProvider, NDialogProvider, NBadge, NButton, NTag } from 'naive-ui'
import { computed } from 'vue'
import { RouterLink, RouterView, useRoute } from 'vue-router'
import { useSession } from './stores/session'
import { useLive } from './stores/live'

const session = useSession()
const live = useLive()
const route = useRoute()
const version = __CONSOLE_VERSION__
const nav = [
  { to: '/', label: 'Live' },
  { to: '/shifts', label: 'Shifts' },
  { to: '/flags', label: 'Flags' },
  { to: '/places', label: 'Places' },
  { to: '/routes', label: 'Routes' },
  { to: '/devices', label: 'Devices' },
]
const openFlags = computed(() => live.flags.length)
</script>

<template>
  <NConfigProvider :theme-overrides="{ common: { primaryColor: '#335C92', primaryColorHover: '#4672ab' } }">
    <NMessageProvider>
      <NDialogProvider>
        <header v-if="session.loggedIn && route.name !== 'login'" class="bar">
          <strong class="brand">Routers</strong>
          <nav>
            <RouterLink v-for="n in nav" :key="n.to" :to="n.to" class="nav" :class="{ on: route.path === n.to || (n.to !== '/' && route.path.startsWith(n.to)) }">
              <NBadge v-if="n.to === '/flags'" :value="openFlags" :max="99" :offset="[8, -2]">{{ n.label }}</NBadge>
              <template v-else>{{ n.label }}</template>
            </RouterLink>
          </nav>
          <span class="right">
            <NTag size="small" :type="live.connected ? 'success' : 'error'" round>{{ live.connected ? 'live' : 'offline' }}</NTag>
            <span class="muted">v{{ version }}</span>
            <NButton size="tiny" quaternary @click="session.logout()">Log out</NButton>
          </span>
        </header>
        <main class="page"><RouterView /></main>
      </NDialogProvider>
    </NMessageProvider>
  </NConfigProvider>
</template>

<style scoped>
.bar { position: sticky; top: 0; z-index: 1000; display: flex; flex-wrap: wrap; align-items: center; gap: 8px 16px;
  padding: 8px 16px; background: #fff; border-bottom: 1px solid #e4e6ea; }
.brand { color: #335C92; font-size: 18px; }
nav { display: flex; flex-wrap: wrap; gap: 4px; }
.nav { padding: 6px 10px; border-radius: 6px; color: #333; text-decoration: none; }
.nav.on { background: #335C9218; color: #335C92; font-weight: 600; }
.right { margin-left: auto; display: flex; align-items: center; gap: 8px; }
.page { padding: 12px 16px; max-width: 1400px; margin: 0 auto; }
@media (max-width: 767px) { .page { padding: 8px; } .right { margin-left: 0; } }
</style>
