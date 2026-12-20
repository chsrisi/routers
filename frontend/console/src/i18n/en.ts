/**
 * English: the console's source language. Holds every key; `id.ts` is typed against it, so a
 * missing or extra key fails vue-tsc. Views still carry English text inline; they move here
 * page by page (TODO.md backlog "Console: every text through i18n").
 */
export const en = {
  // nav
  'nav.live': 'Live',
  'nav.shifts': 'Shifts',
  'nav.flags': 'Flags',
  'nav.places': 'Places',
  'nav.routes': 'Routes',
  'nav.devices': 'Devices',

  // shell
  'shell.brand': 'Routers',
  'shell.live': 'live',
  'shell.offline': 'offline',
  'shell.logout': 'Log out',
  'shell.menu': 'Menu',
  'shell.theme': 'Theme',
  'shell.size': 'Size',
  'shell.language': 'Language',

  // theme and size (lib/theme.ts, lib/size.ts)
  'theme.system': 'System',
  'theme.light': 'Light',
  'theme.dark': 'Dark',
  'size.small': 'Small',
  'size.medium': 'Medium',
  'size.large': 'Large',

  // common
  'common.close': 'Close',
  'common.save': 'Save',
  'common.cancel': 'Cancel',
  'common.delete': 'Delete',

  // http (api/http.ts)
  'http.failed': 'Request failed',
} as const satisfies Record<string, Entry>

export type Entry = string | { one: string; other: string }
export type Dict = { [K in keyof typeof en]: Entry }
