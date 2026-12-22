"""WebSocket fan-out to open consoles (as order-checker's connection_manager; process-local, so
one backend process)."""

import asyncio
import json
import logging
from typing import Any

from fastapi import WebSocket

log = logging.getLogger(__name__)


# Close code for a socket whose session ended (logout, revocation); the console refreshes its
# token or logs out (api/ws.ts).
SESSION_ENDED = 4401


class ConnectionManager:
    def __init__(self) -> None:
        self.sockets: set[WebSocket] = set()
        self.session_of: dict[WebSocket, str] = {}

    async def connect(self, ws: WebSocket, sid: str | None = None) -> None:
        await ws.accept()
        self.sockets.add(ws)
        if sid is not None:
            self.session_of[ws] = sid

    def disconnect(self, ws: WebSocket) -> None:
        self.sockets.discard(ws)
        self.session_of.pop(ws, None)

    async def close_sessions(self, sids: list[str]) -> None:
        """Closes the sockets of ended sessions (revocation reaches open consoles at once)."""
        ended = set(sids)
        for ws in [w for w, sid in self.session_of.items() if sid in ended]:
            self.disconnect(ws)
            try:
                await ws.close(code=SESSION_ENDED)
            except Exception:  # already gone
                pass

    async def send(self, message: dict[str, Any]) -> None:
        if not self.sockets:
            return
        data = json.dumps(message, default=str)
        targets = list(self.sockets)
        results = await asyncio.gather(
            *(ws.send_text(data) for ws in targets), return_exceptions=True
        )
        for ws, res in zip(targets, results, strict=True):
            if isinstance(res, Exception):
                self.disconnect(ws)


conn_mgr = ConnectionManager()
