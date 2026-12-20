import { describe, expect, it } from 'vitest'
import { isActive, navPages } from './nav'

describe('navigation', () => {
  it('has unique names and paths, none under /api (nginx sends those to the backend)', () => {
    expect(new Set(navPages.map((p) => p.name)).size).toBe(navPages.length)
    expect(new Set(navPages.map((p) => p.path)).size).toBe(navPages.length)
    for (const p of navPages) expect(p.path.startsWith('/api')).toBe(false)
  })

  it('marks a page and its sub-pages active; Live only itself', () => {
    const live = navPages.find((p) => p.name === 'live')!
    const shifts = navPages.find((p) => p.name === 'shifts')!
    expect(isActive(live, '/')).toBe(true)
    expect(isActive(live, '/shifts')).toBe(false)
    expect(isActive(shifts, '/shifts/12')).toBe(true)
    expect(isActive(shifts, '/shiftsx')).toBe(false)
  })
})
