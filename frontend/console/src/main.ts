import { createApp, watch } from 'vue'
import { createPinia } from 'pinia'
import App from './App.vue'
import './style.css'
import { router } from './router'
import { useSession } from './stores/session'
import { useLive } from './stores/live'
import { api } from './api'
import { setTimeZone } from './lib/format'
import { ssoCode, ssoErrorText } from './lib/sso'

const app = createApp(App)
app.use(createPinia())
const session = useSession()
const live = useLive()
// Opened from order-checker (`/sso#code=...`, plan T2.4): take the code out of the address bar
// before anything else, then sign in with it. Otherwise pick up the session kept here.
const handedOver = ssoCode(location.pathname, location.hash)
if (handedOver !== null) {
  history.replaceState(null, '', import.meta.env.BASE_URL)
  try {
    await session.sso(handedOver)
  } catch (e) {
    session.ssoError = ssoErrorText(e)
  }
} else {
  await session.restore()
}
try {
  setTimeZone((await api().get<{ tz: string }>('/api/meta')).tz)
} catch {
  /* browser time zone */
}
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
app.use(router)
app.mount('#app')
