<script setup lang="ts">
// The map's time filter (Live and the shift replay): a range between `min` and `max` (epoch ms)
// that limits the drawn track and stops. `null` is the whole span. With `live`, an end at `max`
// is stored as Infinity, so the window keeps following now as `max` grows.
import { NButton, NSlider } from 'naive-ui'
import { computed } from 'vue'
import { t } from '../i18n'
import { hhmm } from '../lib/format'
import { sliderValue, windowFromSlider, type TimeWindow } from '../lib/track'

const props = defineProps<{ min: number; max: number; live?: boolean }>()
const model = defineModel<TimeWindow>({ default: null })
const STEP = 60_000

const value = computed(() => sliderValue(model.value, props.min, props.max))
const top = computed(() => Math.max(props.max, props.min + STEP))
function set(v: number | number[]) {
  if (Array.isArray(v) && v.length === 2) model.value = windowFromSlider([v[0]!, v[1]!], props.min, props.max, props.live)
}
const label = (t: number) => hhmm(new Date(t).toISOString())
const endLabel = computed(() => (model.value && model.value[1] !== Infinity) || !props.live ? label(value.value[1]) : t('map.now'))
</script>

<template>
  <div class="rt-time-range">
    <span class="muted rt-time-range-label">{{ label(value[0]) }}–{{ endLabel }}</span>
    <NSlider
      class="rt-time-range-slider"
      range
      :value="value"
      :min="min"
      :max="top"
      :step="STEP"
      :format-tooltip="label"
      :aria-label="t('map.window')"
      @update:value="set"
    />
    <NButton size="tiny" :disabled="!model" @click="model = null">{{ t('map.windowAll') }}</NButton>
  </div>
</template>

<style scoped>
.rt-time-range {
  display: flex;
  align-items: center;
  gap: calc(10px * var(--rt-scale, 1));
  padding: calc(4px * var(--rt-scale, 1)) calc(4px * var(--rt-scale, 1)) calc(8px * var(--rt-scale, 1));
}
.rt-time-range-label {
  min-width: calc(92px * var(--rt-scale, 1));
  font-variant-numeric: tabular-nums;
}
.rt-time-range-slider {
  flex: 1;
}
</style>
