<script setup lang="ts">
import { computed, watchEffect } from 'vue'
import { darkTheme, lightTheme, dateEnUS, dateIdID, enUS, idID, NConfigProvider, NGlobalStyle, NMessageProvider, NDialogProvider } from 'naive-ui'
import { RouterView } from 'vue-router'
import AppShell from './components/AppShell.vue'
import { useSession } from './stores/session'
import { useTheme } from './lib/theme'
import { useSize } from './lib/size'
import { BRAND, cssTokens, themeOverrides } from './lib/tokens'
import { useLanguage } from './i18n'

// Theme, size and language as in order-checker's App.vue (docs/CODE_RULES.md §2.4).
const { resolved } = useTheme()
const theme = computed(() => (resolved.value === 'dark' ? darkTheme : null))
watchEffect(() => {
  document.documentElement.dataset.theme = resolved.value
  document.documentElement.style.colorScheme = resolved.value
  // Naive's status colours as CSS variables, for our own borders and marks.
  const common = resolved.value === 'dark' ? darkTheme.common : lightTheme.common
  for (const [name, value] of Object.entries({ '--rt-primary': BRAND[resolved.value].primaryColor, '--rt-info': common.infoColor, '--rt-warning': common.warningColor, '--rt-error': common.errorColor, '--rt-success': common.successColor, '--rt-page-bg': common.bodyColor }))
    document.documentElement.style.setProperty(name, value)
})
const { factor } = useSize()
const overrides = computed(() => themeOverrides(factor.value, resolved.value))
watchEffect(() => {
  for (const [name, value] of Object.entries(cssTokens(factor.value))) document.documentElement.style.setProperty(name, value)
})
const session = useSession()
const { lang } = useLanguage()
const locale = computed(() => (lang.value === 'id' ? idID : enUS))
const dateLocale = computed(() => (lang.value === 'id' ? dateIdID : dateEnUS))
watchEffect(() => {
  document.documentElement.lang = lang.value
})
</script>

<template>
  <NConfigProvider :theme="theme" :theme-overrides="overrides" :locale="locale" :date-locale="dateLocale" abstract>
    <NGlobalStyle />
    <NMessageProvider>
      <NDialogProvider>
        <AppShell v-if="session.loggedIn"><RouterView /></AppShell>
        <RouterView v-else />
      </NDialogProvider>
    </NMessageProvider>
  </NConfigProvider>
</template>

<style>
/* The console's style tokens and shared classes (docs/CODE_RULES.md §2.4). Sizes come from
   lib/tokens.ts (set on <html> at the chosen size); these lines and fills are the same in both
   themes, the status colours (--rt-primary, --rt-info, --rt-warning, --rt-error, --rt-success) follow it. */
:root {
  --rt-line: rgba(128, 128, 128, 0.25);
  --rt-line-soft: rgba(128, 128, 128, 0.15);
  --rt-line-strong: rgba(128, 128, 128, 0.4);
  --rt-fill: rgba(128, 128, 128, 0.08);
}
.rt-h3 {
  font-size: var(--rt-title);
  font-weight: 500;
  margin: 0 0 calc(8px * var(--rt-scale, 1));
}
.rt-h4 {
  font-size: var(--rt-font-note);
  font-weight: 600;
  margin: 0 0 calc(6px * var(--rt-scale, 1));
}
.rt-loading {
  display: block;
  margin: calc(32px * var(--rt-scale, 1)) auto;
}
.rt-empty {
  margin: calc(24px * var(--rt-scale, 1)) 0;
}
html,
body,
#app {
  margin: 0;
  height: 100%;
}
.rt-mono {
  font-family: ui-monospace, monospace;
  overflow-wrap: anywhere;
}
</style>
