import { describe, expect, it } from 'vitest'
import { formatLeft, qrSvg, secondsLeft } from './qr'

describe('qr', () => {
  it('draws an SVG of paths only, without the text in it', () => {
    const svg = qrSvg('rt-enroll:1:http://10.0.0.2:8090:ABCD1234')
    expect(svg.startsWith('<svg')).toBe(true)
    expect(svg).toContain('<path')
    expect(svg).not.toContain('ABCD1234')
    expect(svg).not.toMatch(/<script|<text|on\w+=/i)
  })

  it('counts down and formats the time left', () => {
    const now = Date.parse('2026-12-21T10:00:00Z')
    expect(secondsLeft('2026-12-21T10:02:05Z', now)).toBe(125)
    expect(secondsLeft('2026-12-21T09:59:00Z', now)).toBe(0)
    expect(formatLeft(125)).toBe('2:05')
    expect(formatLeft(9)).toBe('0:09')
  })
})
