import { createRouter, createWebHistory } from 'vue-router'

export const router = createRouter({
  history: createWebHistory(),
  routes: [
    { path: '/login', name: 'login', component: () => import('./views/LoginView.vue') },
    { path: '/', name: 'live', component: () => import('./views/LiveView.vue') },
    { path: '/shifts', name: 'shifts', component: () => import('./views/ShiftsView.vue') },
    { path: '/shifts/:id', name: 'shift', component: () => import('./views/ShiftDetailView.vue'), props: true },
    { path: '/flags', name: 'flags', component: () => import('./views/FlagsView.vue') },
    { path: '/places', name: 'places', component: () => import('./views/PlacesView.vue') },
    { path: '/routes', name: 'routes', component: () => import('./views/RoutesView.vue') },
    { path: '/devices', name: 'devices', component: () => import('./views/DevicesView.vue') },
  ],
})
