<script setup lang="ts">
import { NBadge, NButton, NDrawer, NDrawerContent, NDropdown, NTag } from 'naive-ui'
import { computed, ref } from 'vue'
import { RouterLink, useRoute } from 'vue-router'
import { languages, t, useLanguage } from '../i18n'
import { isActive, navPages } from '../nav'
import { sizeMenuOptions, useSize, type SizeMode } from '../lib/size'
import { themeModes, useTheme, type ThemeMode } from '../lib/theme'
import { useIsMobile } from '../lib/useIsMobile'
import { useLive } from '../stores/live'
import { useSession } from '../stores/session'

/**
 * The console's frame (as order-checker's AppShell): the top bar with the navigation on a
 * desktop, a menu button and drawer on a phone (below 768 px); the account menu holds theme,
 * size and language. The page goes in the default slot.
 */
const session = useSession()
const live = useLive()
const route = useRoute()
const mobile = useIsMobile()
const drawer = ref(false)
const version = __CONSOLE_VERSION__
const openFlags = computed(() => live.flags.length)

const { mode, setMode } = useTheme()
const { size, setSize } = useSize()
const { lang, setLanguage } = useLanguage()
const menu = computed(() => [
  { type: 'group', label: t('shell.theme'), key: 'theme', children: themeModes.map((m) => ({ key: `theme:${m.key}`, label: `${mode.value === m.key ? '✓ ' : ''}${t(m.labelKey)}` })) },
  { type: 'group', label: t('shell.size'), key: 'size', children: sizeMenuOptions(size.value) },
  { type: 'group', label: t('shell.language'), key: 'lang', children: languages.map((l) => ({ key: `lang:${l.key}`, label: `${lang.value === l.key ? '✓ ' : ''}${l.label}` })) },
  { type: 'divider', key: 'd' },
  { key: 'logout', label: t('shell.logout') },
  { key: 'logout-all', label: t('shell.logoutAll') },
])
function onMenu(key: string) {
  const [kind, value] = key.split(':')
  if (kind === 'theme') setMode(value as ThemeMode)
  else if (kind === 'size') setSize(Number(value) as SizeMode)
  else if (kind === 'lang') setLanguage(value === 'id' ? 'id' : 'en')
  else if (kind === 'logout') void session.logout()
  else if (kind === 'logout-all') void session.logoutEverywhere()
}
</script>

<template>
  <div class="rt-shell">
    <header class="rt-bar">
      <NButton v-if="mobile" quaternary size="small" :aria-label="t('shell.menu')" @click="drawer = true">☰</NButton>
      <strong class="rt-brand">{{ t('shell.brand') }}</strong>
      <NTag v-if="!session.canEdit" size="small" type="warning" data-test="read-only">{{ t('shell.readOnly') }}</NTag>
      <nav v-if="!mobile" class="rt-nav">
        <RouterLink v-for="p in navPages" :key="p.name" :to="p.path" class="rt-link" :class="{ on: isActive(p, route.path) }">
          <NBadge v-if="p.name === 'flags'" :value="openFlags" :max="99" :offset="[8, -2]">{{ p.label }}</NBadge>
          <template v-else>{{ p.label }}</template>
        </RouterLink>
      </nav>
      <span class="rt-right">
        <NTag size="small" :type="live.connected ? 'success' : 'error'" round>{{ live.connected ? t('shell.live') : t('shell.offline') }}</NTag>
        <span v-if="!mobile" class="muted">v{{ version }}</span>
        <NDropdown trigger="click" :options="menu" @select="onMenu">
          <NButton size="small" quaternary>{{ session.username || 'admin' }} ▾</NButton>
        </NDropdown>
      </span>
    </header>
    <NDrawer v-if="mobile" v-model:show="drawer" placement="left" :width="240">
      <NDrawerContent :title="t('shell.brand')" closable>
        <RouterLink v-for="p in navPages" :key="p.name" :to="p.path" class="rt-link block" :class="{ on: isActive(p, route.path) }" @click="drawer = false">
          {{ p.label }}<span v-if="p.name === 'flags' && openFlags" class="muted"> ({{ openFlags }})</span>
        </RouterLink>
        <p class="muted">v{{ version }}</p>
      </NDrawerContent>
    </NDrawer>
    <main class="rt-content"><slot /></main>
  </div>
</template>

<style scoped>
.rt-shell {
  min-height: 100%;
}
.rt-bar {
  position: sticky;
  top: 0;
  z-index: 1000;
  display: flex;
  align-items: center;
  gap: calc(8px * var(--rt-scale, 1)) calc(16px * var(--rt-scale, 1));
  min-height: var(--rt-bar-h);
  padding: 0 calc(16px * var(--rt-scale, 1));
  background: var(--rt-page-bg, inherit);
  border-bottom: 1px solid var(--rt-line);
  backdrop-filter: blur(6px);
}
.rt-brand {
  color: var(--rt-primary);
  font-size: var(--rt-title);
}
.rt-nav {
  display: flex;
  flex-wrap: wrap;
  gap: calc(4px * var(--rt-scale, 1));
}
.rt-link {
  padding: calc(6px * var(--rt-scale, 1)) calc(10px * var(--rt-scale, 1));
  border-radius: 6px;
  color: inherit;
  text-decoration: none;
  font-size: var(--rt-font);
}
.rt-link.block {
  display: block;
  margin-bottom: calc(2px * var(--rt-scale, 1));
}
.rt-link.on {
  background: var(--rt-fill);
  color: var(--rt-primary);
  font-weight: 600;
}
.rt-right {
  margin-left: auto;
  display: flex;
  align-items: center;
  gap: calc(8px * var(--rt-scale, 1));
}
.rt-content {
  padding: var(--rt-pad);
  max-width: calc(1400px * var(--rt-scale, 1));
  margin: 0 auto;
}
@media (max-width: 767px) {
  .rt-content {
    padding: var(--rt-pad-phone);
  }
}
</style>
