import { describe, expect, it } from 'vitest'
import { BRAND, naiveOverrides, themeOverrides } from './tokens'

describe('brand colour', () => {
  it('is red in both themes and keeps the size overrides', () => {
    for (const theme of ['light', 'dark'] as const) {
      const o = themeOverrides(0.8, theme)
      expect(o.common?.primaryColor).toBe(BRAND[theme].primaryColor)
      expect(o.common?.fontSize).toBe(naiveOverrides(0.8)?.common?.fontSize)
      expect(o.Button).toBeDefined()
    }
  })

  it('applies at 100 % too, where Naive keeps its own sizes', () => {
    expect(themeOverrides(1, 'light')).toEqual({ common: BRAND.light })
  })

  it('stays red: the red channel leads', () => {
    for (const theme of ['light', 'dark'] as const) {
      const hex = BRAND[theme].primaryColor
      const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16))
      expect(r).toBeGreaterThan(g! + 80)
      expect(r).toBeGreaterThan(b! + 80)
    }
  })
})
