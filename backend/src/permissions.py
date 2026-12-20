"""Who may do what (as order-checker's permissions.py). Routers has two callers today: the
console's admin (one account from the environment, spec Q8 open) and a phone (device key).
Every route's guard is recorded in tests/contracts/route_roles.json (tests/test_route_roles.py).
"""

from enum import StrEnum


class Role(StrEnum):
    ADMIN = "admin"  # console: /api/admin/*, WS /api/admin/ws
    DEVICE = "device"  # phone: /api/device/*


# Token claim that marks an admin token (services/auth_service.py).
ADMIN_TOKEN_ROLE = Role.ADMIN.value
