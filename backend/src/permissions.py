"""Who may do what (as order-checker's permissions.py). Routers has two callers today: the
console (an admin or a read-only viewer; sessions in services/auth_service.py) and a phone
(device key).
Every route's guard is recorded in tests/contracts/route_roles.json (tests/test_route_roles.py).
"""

from enum import StrEnum


class Role(StrEnum):
    ADMIN = "admin"  # console: everything under /api/admin/*, WS /api/admin/ws
    VIEWER = "viewer"  # console, read only: GETs, the live feed, photos (plan T2.2, L2)
    DEVICE = "device"  # phone: /api/device/*


# Token claim that marks an admin token (services/auth_service.py).
ADMIN_TOKEN_ROLE = Role.ADMIN.value
# Roles a console session may carry; order-checker's `routers_role` maps onto them (T2.4).
CONSOLE_ROLES = frozenset({Role.ADMIN.value, Role.VIEWER.value})
OC_ROLE_TO_ROUTERS = {"admin": Role.ADMIN.value, "view": Role.VIEWER.value}
