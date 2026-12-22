"""Value sets and limits shared by the tables (orm.py) and the schemas (api.py), as in
order-checker's models/common.py. Import order: common ← orm, api; a table never imports a
schema, and the other way round."""

# Flag review states (spec §4: open → explained | confirmed | dismissed).
FLAG_STATUSES = ("open", "explained", "confirmed", "dismissed")
FLAG_STATUS_PATTERN = "^(" + "|".join(FLAG_STATUSES) + ")$"

# Flag severities, lowest first.
SEVERITIES = ("info", "warn", "high")

# Photo kinds the phone uploads (odometer and fuel at start and end, proof of delivery: Q9).
PHOTO_KINDS = ("start_odo", "start_fuel", "end_odo", "end_fuel", "proof")
PHOTO_KIND_PATTERN = "^(" + "|".join(PHOTO_KINDS) + ")$"

# Upload limit for one photo (nginx allows 20 MB per request).
MAX_PHOTO_BYTES = 15 * 1024 * 1024

# Who opened or closed a shift.
SHIFT_STARTED_BY = ("auto", "manual")
SHIFT_ENDED_BY = ("auto", "manual", "server")
