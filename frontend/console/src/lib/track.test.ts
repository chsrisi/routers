import { describe, expect, it } from 'vitest'
import { goodFix, MAX_TRAIL_POINTS, mergeTrail } from './track'

const p = (s: number) => ({ t: new Date(Date.UTC(2026, 11, 23, 1, 0, s)).toISOString(), lat: s, lng: 0 })

describe('track', () => {
  it('keeps fixes within 60 m and those without an accuracy', () => {
    expect([goodFix({ accuracy: 5 }), goodFix({ accuracy: 60 }), goodFix({ accuracy: 61 }), goodFix({ accuracy: null }), goodFix({})]).toEqual([true, true, false, true, true])
  })

  it('appends only newer points, sorted, without duplicates', () => {
    expect(mergeTrail([p(0), p(10)], [p(30), p(10), p(5), p(20), p(20)]).map((x) => x.lat)).toEqual([0, 10, 20, 30])
  })

  it('keeps the newest points when over the cap', () => {
    const many = Array.from({ length: MAX_TRAIL_POINTS + 5 }, (_, i) => p(i))
    const out = mergeTrail([], many)
    expect(out).toHaveLength(MAX_TRAIL_POINTS)
    expect(out[out.length - 1]!.lat).toBe(MAX_TRAIL_POINTS + 4)
  })
})
