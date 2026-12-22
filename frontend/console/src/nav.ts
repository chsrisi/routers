import { t, type Key } from './i18n'

/**
 * The console's navigation (as order-checker's nav.ts): one definition for the desktop bar and
 * the phone's menu, and the router's pages (router/index.ts).
 */
export interface NavPage {
  name: string
  path: string
  labelKey: Key
  /** [labelKey] in the current language. */
  readonly label: string
}

const page = (name: string, path: string, labelKey: Key): NavPage => ({
  name,
  path,
  labelKey,
  get label() {
    return t(labelKey)
  },
})

export const navPages: NavPage[] = [
  page('live', '/', 'nav.live'),
  page('shifts', '/shifts', 'nav.shifts'),
  page('flags', '/flags', 'nav.flags'),
  page('places', '/places', 'nav.places'),
  page('routes', '/routes', 'nav.routes'),
  page('devices', '/devices', 'nav.devices'),
]

/** Is [path] inside [page]? The live page only matches itself. */
export function isActive(page: NavPage, path: string): boolean {
  return page.path === '/' ? path === '/' : path === page.path || path.startsWith(`${page.path}/`)
}
