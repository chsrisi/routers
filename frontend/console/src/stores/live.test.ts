import { createPinia, setActivePinia } from 'pinia'
import { beforeEach, describe, expect, it } from 'vitest'
import { useLive } from './live'

describe('live store', () => {
  beforeEach(() => setActivePinia(createPinia()))

  it('remembers the phone that used its enrollment code (the dialog closes on it)', () => {
    const live = useLive()
    const before = Date.now()
    live.onMessage({ type: 'device_enrolled', device: { id: 3, name: 'Ops phone', driver_name: 'D' } })
    expect(live.enrolled?.id).toBe(3)
    expect(live.enrolled?.name).toBe('Ops phone')
    expect(live.enrolled!.at).toBeGreaterThanOrEqual(before)
  })
})
