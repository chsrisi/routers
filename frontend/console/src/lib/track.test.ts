import { describe, expect, it } from 'vitest'
import { setTimeZone } from './format'
import { goodFix, inWindow, MAX_TRAIL_POINTS, mergeTrail, sliderValue, stopText, windowFromSlider } from './track'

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

  it('keeps what overlaps the time window; an ongoing stop reaches now', () => {
    const at = (h: number, m = 0) => Date.UTC(2026, 11, 23, h, m)
    const iso = (h: number, m = 0) => new Date(at(h, m)).toISOString()
    const w: [number, number] = [at(9), at(10)]
    expect(inWindow(null, iso(3))).toBe(true)
    expect([inWindow(w, iso(8, 59)), inWindow(w, iso(9)), inWindow(w, iso(10)), inWindow(w, iso(10, 1))]).toEqual([false, true, true, false])
    expect(inWindow(w, iso(8, 30), iso(9, 15))).toBe(true) // a stop that runs into the window
    expect(inWindow(w, iso(8), iso(8, 30))).toBe(false)
    expect(inWindow(w, iso(8), null)).toBe(true) // still going
    expect(inWindow([at(9), Infinity], iso(23))).toBe(true) // follows now
  })

  it('turns slider handles into a window: whole span, open start, following now', () => {
    const min = 0
    const max = 600_000 // ten minutes
    expect(windowFromSlider([0, 600_000], min, max, true)).toBeNull()
    expect(windowFromSlider([0, 300_000], min, max, true)).toEqual([-Infinity, 300_000])
    expect(windowFromSlider([120_000, 600_000], min, max, true)).toEqual([120_000, Infinity])
    expect(windowFromSlider([120_000, 600_000], min, max, false)).toEqual([120_000, 600_000])
    expect(windowFromSlider([300_000, 120_000], min, max)).toEqual([120_000, 300_000])
    // ...and back: the handles stay inside the span as `max` grows.
    expect(sliderValue(null, min, max)).toEqual([0, 600_000])
    expect(sliderValue([120_000, Infinity], min, 900_000)).toEqual([120_000, 900_000])
    expect(sliderValue([-Infinity, 300_000], min, max)).toEqual([0, 300_000])
  })

  it('describes a stop in one line, the same on Live and the replay', () => {
    setTimeZone('UTC')
    const start = '2026-12-23T03:18:00Z'
    const end = '2026-12-23T03:31:00Z'
    expect(stopText({ start, end, minutes: 13 })).toBe('Unexplained stop · 03:18–03:31 · 13 min · no reason given')
    expect(stopText({ start, end: null, minutes: 4, reason: 'meal', reviewed: true })).toBe('Unexplained stop · 03:18–now · 4 min · meal · reviewed')
    expect(stopText({ start, end, minutes: 13, place: 'Depot' })).toBe('Depot · 03:18–03:31 · 13 min')
    setTimeZone(undefined)
  })
})
