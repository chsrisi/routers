import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import { createApp, h, nextTick, type App } from 'vue'
import MapView from './MapView.vue'

/**
 * On a phone a finger on the map pans it, so a map as tall as the screen leaves no room to scroll
 * the page: every map is capped below 768 px (docs/UX.md §1.3).
 */
let host: HTMLElement
let app: App

function width(mobile: boolean) {
  window.matchMedia = ((query: string) => ({ matches: mobile, media: query, addEventListener() {}, removeEventListener() {} })) as unknown as typeof window.matchMedia
}

async function mapHeight(height: string): Promise<string> {
  host = document.createElement('div')
  document.body.append(host)
  app = createApp({ render: () => h(MapView, { height }) })
  app.mount(host)
  await nextTick()
  return host.querySelector<HTMLElement>('.rt-map')!.style.height
}

describe('MapView', () => {
  beforeEach(() => vi.stubGlobal('ResizeObserver', class { observe() {} disconnect() {} }))
  afterEach(() => {
    app.unmount()
    host.remove()
    vi.unstubAllGlobals()
  })

  it('keeps the page height on a desktop', async () => {
    width(false)
    expect(await mapHeight('70vh')).toBe('70vh')
  })

  it('leaves room to scroll on a phone', async () => {
    width(true)
    expect(await mapHeight('calc(100vh - 180px)')).toBe('45vh')
  })

  it('sizes its icons for the zoom', async () => {
    width(false)
    await mapHeight('420px')
    expect(host.querySelector<HTMLElement>('.rt-map')!.style.getPropertyValue('--rt-icon')).toBe('22px') // zoom 12
  })
})
