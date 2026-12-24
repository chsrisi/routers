import type { Dict } from './en'

/** Bahasa Indonesia. Typed against `en.ts`: a missing or extra key fails vue-tsc. */
export const id: Dict = {
  // nav
  'nav.live': 'Langsung',
  'nav.shifts': 'Shift',
  'nav.flags': 'Tanda',
  'nav.places': 'Tempat',
  'nav.routes': 'Rute',
  'nav.devices': 'Perangkat',

  // shell
  'shell.brand': 'Routers',
  'shell.live': 'langsung',
  'shell.offline': 'luring',
  'shell.logout': 'Keluar',
  'shell.readOnly': 'Hanya baca',
  'shell.logoutAll': 'Keluar dari semua perangkat',
  'shell.menu': 'Menu',
  'shell.theme': 'Tema',
  'shell.size': 'Ukuran',
  'shell.language': 'Bahasa',

  // theme and size
  'theme.system': 'Sistem',
  'theme.light': 'Terang',
  'theme.dark': 'Gelap',
  'size.small': 'Kecil',
  'size.medium': 'Sedang',
  'size.large': 'Besar',

  // common
  'common.close': 'Close',
  'common.save': 'Simpan',
  'common.cancel': 'Batal',
  'common.delete': 'Hapus',

  // http
  'http.failed': 'Permintaan gagal',

  // routes (views/RoutesView.vue)
  'routes.new': "Rute baru",
  'routes.edit': "Ubah rute",
  'routes.name': "Nama rute",
  'routes.addPlace': "Tambah tempat yang dikenal…",
  'routes.mapHint': "Klik peta untuk menambah titik; geser titik untuk memindahkannya.",
  'routes.mapHintIdle': "Buka rute untuk mengubahnya, atau buat yang baru.",
  'routes.stop': "Titik {n}",
  'routes.needs': "Nama dan minimal satu titik",
  'routes.saved': "Rute disimpan",
  'routes.deleted': "Rute dihapus",
  'routes.confirmDelete': "Hapus “{name}”?",
  'routes.fromOc': "order-checker",
  'routes.readOnly': "Diubah di order-checker",
  'routes.none': "Belum ada rute",
  'routes.total': "{distance} · {duration}",
  'routes.estimate': "perkiraan (garis lurus)",
  'routes.leg': "{distance} · {duration} ke sini",
  'routes.useToday': "Pakai hari ini",
  'routes.usedToday': { one: "Diberikan ke {count} shift terbuka", other: "Diberikan ke {count} shift terbuka" },
  'routes.noOpenShift': "Tidak ada ponsel dengan shift terbuka",
  'routes.inUse': "Dipakai hari ini",
  'routes.radius': "Radius",
  'routes.up': "Naik",
  'routes.down': "Turun",
  'routes.remove': "Hapus",
  'routes.stopsCount': { one: "{count} titik", other: "{count} titik" },
  'enroll.title': "Hubungkan ponsel: {name}",
  'enroll.intro': "Di aplikasi Routers, ketuk Pindai QR dan arahkan kamera ke kode ini.",
  'enroll.left': "Berlaku {left} · server {address}",
  'enroll.expired': "Kode ini sudah kedaluwarsa.",
  'enroll.newCode': "Kode baru",
  'enroll.warning': "Siapa pun yang memindai ini terhubung sebagai {name}, dan ponsel yang memakainya sekarang terputus.",
  'enroll.done': "Terhubung: {name}",
  'enroll.typeKey': "Ketik kunci saja",
  'enroll.connect': "Hubungkan ponsel",
  'sso.invalid': "Tautan masuk dari order-checker tidak valid atau sudah kedaluwarsa. Buka Routers dari order-checker lagi.",
  'sso.unavailable': "Order-checker belum bisa memastikan login sekarang. Coba lagi sebentar, atau masuk di sini.",
  'sso.notConfigured': "Masuk lewat order-checker belum diatur di server ini. Masuk di sini.",
  'sso.failed': "Masuk dari order-checker gagal. Coba lagi, atau masuk di sini.",
  'enroll.notConfigured': "Alamat server untuk ponsel belum diatur (PUBLIC_ADDRESS). Ketik kunci saja, atau tanyakan administrator.",

  // devices
  'devices.showDisabled': 'Tampilkan yang nonaktif ({n})',
  'devices.hideDisabled': 'Sembunyikan yang nonaktif',
  'devices.disabledHidden': '{name} dinonaktifkan: ada di Tampilkan yang nonaktif',

  // map
  'map.window': 'Rentang waktu',
  'map.windowAll': 'Semua',
  'map.now': 'sekarang',
  'map.unexplainedStop': 'Berhenti tanpa alasan',
  'map.minutes': '{n} mnt',
  'map.noReason': 'sopir tidak memberi alasan',
  'map.reviewed': 'sudah ditinjau',
}
