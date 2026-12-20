import { createRouter, createWebHistory, type RouteRecordRaw } from 'vue-router'
import { navPages } from '../nav'
import { useSession } from '../stores/session'

const views: Record<string, () => Promise<unknown>> = {
  live: () => import('../views/LiveView.vue'),
  shifts: () => import('../views/ShiftsView.vue'),
  flags: () => import('../views/FlagsView.vue'),
  places: () => import('../views/PlacesView.vue'),
  routes: () => import('../views/RoutesView.vue'),
  devices: () => import('../views/DevicesView.vue'),
}

// One route per navigation page (nav.ts), so the bar and the router never disagree.
const pageRoutes: RouteRecordRaw[] = navPages.map((page) => ({
  path: page.path,
  name: page.name,
  component: views[page.name]!,
  meta: { titleKey: page.labelKey },
}))

export const router = createRouter({
  history: createWebHistory(import.meta.env.BASE_URL),
  routes: [
    { path: '/login', name: 'login', component: () => import('../views/LoginView.vue'), meta: { public: true } },
    ...pageRoutes,
    { path: '/shifts/:id', name: 'shift', component: () => import('../views/ShiftDetailView.vue'), props: true },
    { path: '/:rest(.*)*', redirect: '/' },
  ],
})

router.beforeEach((to) => {
  const session = useSession()
  if (!to.meta.public && !session.loggedIn) return { name: 'login' }
  if (to.name === 'login' && session.loggedIn) return { name: 'live' }
  return true
})
