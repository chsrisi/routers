import { describe, expect, it } from 'vitest'
import { ago, hhmm, km, setTimeZone } from './format'

describe('format', () => {
  it('ago', () => {
    const now = Date.parse('2026-12-20T10:00:00Z')
    expect(ago('2026-12-20T09:59:30Z', now)).toBe('30s ago')
    expect(ago('2026-12-20T09:45:00Z', now)).toBe('15 min ago')
    expect(ago('2026-12-20T08:30:00Z', now)).toBe('1 h 30 min ago')
    expect(ago(null, now)).toBe('never')
  })
  it('hhmm in the operations time zone', () => {
    setTimeZone('Asia/Jakarta')
    expect(hhmm('2026-12-20T01:05:00Z')).toBe('08:05')
    setTimeZone(undefined)
  })
  it('km', () => {
    expect(km(12.345)).toBe('12.3 km')
    expect(km(null)).toBe('–')
  })
})
