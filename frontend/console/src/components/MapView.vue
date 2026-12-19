<script setup lang="ts">
// A Leaflet map with OSM tiles. The parent draws its own layers on the map it gets from `ready`.
import L from 'leaflet'
import 'leaflet/dist/leaflet.css'
import { onBeforeUnmount, onMounted, ref } from 'vue'

const props = withDefaults(defineProps<{ height?: string; center?: [number, number]; zoom?: number }>(), {
  height: '420px',
  center: () => [-6.2, 106.82],
  zoom: 12,
})
const emit = defineEmits<{ ready: [map: L.Map] }>()
const el = ref<HTMLDivElement>()
let map: L.Map | null = null
let observer: ResizeObserver | null = null

onMounted(() => {
  map = L.map(el.value!, { zoomControl: true }).setView(props.center, props.zoom)
  L.tileLayer('https://tile.openstreetmap.org/{z}/{x}/{y}.png', {
    maxZoom: 19,
    attribution: '&copy; OpenStreetMap contributors',
  }).addTo(map)
  observer = new ResizeObserver(() => map?.invalidateSize())
  observer.observe(el.value!)
  emit('ready', map)
})
onBeforeUnmount(() => {
  observer?.disconnect()
  map?.remove()
})
</script>

<template>
  <div ref="el" class="rt-map" :style="{ height }" />
</template>

<style scoped>
.rt-map {
  width: 100%;
  border-radius: 8px;
  z-index: 0;
}
</style>
