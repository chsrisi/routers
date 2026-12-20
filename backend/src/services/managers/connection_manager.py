"""WebSocket fan-out to open consoles (as order-checker's connection_manager; process-local, so
one backend process)."""

import asyncio
import json
import logging
from typing import Any

from fastapi import WebSocket

log = logging.getLogger(__name__)


class ConnectionManager:
    def __init__(self) -> None:
        self.sockets: set[WebSocket] = set()

    async def connect(self, ws: WebSocket) -> None:
        await ws.accept()
        self.sockets.add(ws)

    def disconnect(self, ws: WebSocket) -> None:
        self.sockets.discard(ws)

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
