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
  'shell.logoutAll': 'Log out everywhere',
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

  // routes (views/RoutesView.vue)
  'routes.new': "New route",
  'routes.edit': "Edit route",
  'routes.name': "Route name",
  'routes.addPlace': "Add a known place…",
  'routes.mapHint': "Click the map to add a stop; drag a stop to move it.",
  'routes.mapHintIdle': "Open a route to edit it, or make a new one.",
  'routes.stop': "Stop {n}",
  'routes.needs': "A name and at least one stop",
  'routes.saved': "Route saved",
  'routes.deleted': "Route deleted",
  'routes.confirmDelete': "Delete “{name}”?",
  'routes.fromOc': "order-checker",
  'routes.readOnly': "Edited in order-checker",
  'routes.none': "No routes yet",
  'routes.total': "{distance} · {duration}",
  'routes.estimate': "estimate (straight line)",
  'routes.leg': "{distance} · {duration} to here",
  'routes.useToday': "Use today",
  'routes.usedToday': { one: "Given to {count} open shift", other: "Given to {count} open shifts" },
  'routes.noOpenShift': "No phone has an open shift now",
  'routes.inUse': "In use today",
  'routes.radius': "Radius",
  'routes.up': "Move up",
  'routes.down': "Move down",
  'routes.remove': "Remove",
  'routes.stopsCount': { one: "{count} stop", other: "{count} stops" },
} as const satisfies Record<string, Entry>

export type Entry = string | { one: string; other: string }
export type Dict = { [K in keyof typeof en]: Entry }
