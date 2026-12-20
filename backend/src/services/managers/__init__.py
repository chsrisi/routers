"""Long-lived per-process state (docs/CODE_RULES.md §1): sockets today; keys, tickets and
caches when routers needs them (order-checker keeps those here too)."""

from src.services.managers.connection_manager import ConnectionManager, conn_mgr

__all__ = ["ConnectionManager", "conn_mgr"]
