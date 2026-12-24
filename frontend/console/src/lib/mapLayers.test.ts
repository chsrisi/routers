import { describe, expect, it } from 'vitest'
import { COLORS, iconSize, pinIcon, vanIcon } from './mapLayers'

describe('map icons', () => {
  it('grow with the zoom between 18 and 42 px, so they stay visible zoomed out', () => {
    expect(iconSize(3)).toBe(18)
    expect(iconSize(11)).toBe(18)
    expect(iconSize(14)).toBeGreaterThan(iconSize(12))
    expect(iconSize(19)).toBe(42)
  })

  it('pins a place or stop in its colour, faded once reviewed', () => {
    expect(String(pinIcon(COLORS.watched).options.html)).toContain(COLORS.watched)
    expect(pinIcon(COLORS.unexplained, true).options.className).toBe('rt-pin faded')
    expect(pinIcon(COLORS.place).options.className).toBe('rt-pin')
  })

  it('keeps the van, greyed when the phone is silent', () => {
    expect(String(vanIcon(false).options.html)).toContain('🚐')
    expect(vanIcon(true).options.className).toBe('rt-van stale')
  })
})
