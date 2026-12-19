import { createApp, watch } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import './style.css'
import { router } from './router'
import { useSession } from './stores/session'
import { useLive } from './stores/live'
import { api } from './api'
import { setTimeZone } from './lib/format'

const app = createApp(App)
app.use(createPinia())
const session = useSession()
const live = useLive()
await session.restore()
try {
  setTimeZone((await api<{ tz: string }>('/api/meta')).tz)
} catch {
  /* browser time zone */
}
window.addEventListener('rt-logout', () => session.logout())
watch(
  () => session.loggedIn,
  (inn) => {
    if (inn) live.start()
    else {
      live.stop()
      void router.push({ name: 'login' })
    }
  },
  { immediate: true },
)
router.beforeEach((to) => (to.name !== 'login' && !session.loggedIn ? { name: 'login' } : true))
app.use(router)
app.mount('#app')
