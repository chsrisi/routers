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
  'shell.readOnly': 'Read only',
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
  'enroll.title': "Connect a phone: {name}",
  'enroll.intro': "In the Routers app, tap Scan QR and point the camera at this code.",
  'enroll.left': "Valid for {left} · server {address}",
  'enroll.expired': "This code has expired.",
  'enroll.newCode': "New code",
  'enroll.warning': "Anyone who scans this connects as {name}, and the phone using it now is disconnected.",
  'enroll.done': "Connected: {name}",
  'enroll.typeKey': "Type the key instead",
  'enroll.connect': "Connect a phone",
  'sso.invalid': "The login link from order-checker is invalid or has expired. Open Routers from order-checker again.",
  'sso.unavailable': "Order-checker can't confirm the login right now. Try again in a minute, or log in here.",
  'sso.notConfigured': "Login through order-checker is not set up on this server. Log in here.",
  'sso.failed': "The login from order-checker didn't work. Try again, or log in here.",
  'enroll.notConfigured': "The server's address for phones isn't set (PUBLIC_ADDRESS). Type the key instead, or ask the administrator.",

  // devices
  'devices.showDisabled': 'Show disabled ({n})',
  'devices.hideDisabled': 'Hide disabled',
  'devices.disabledHidden': '{name} disabled: under Show disabled',

  // map (shared: Live and the shift page)
  'map.window': 'Time window',
  'map.windowAll': 'All',
  'map.now': 'now',
  'map.unexplainedStop': 'Unexplained stop',
  'map.minutes': '{n} min',
  'map.noReason': 'no reason given',
  'map.reviewed': 'reviewed',
} as const satisfies Record<string, Entry>

export type Entry = string | { one: string; other: string }
export type Dict = { [K in keyof typeof en]: Entry }
