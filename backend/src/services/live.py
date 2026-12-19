"""WebSocket fan-out to open consoles (process-local; one backend process)."""

import asyncio
import json
import logging
from typing import Any

from fastapi import WebSocket

log = logging.getLogger(__name__)


class LiveHub:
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
        results = await asyncio.gather(
            *(ws.send_text(data) for ws in list(self.sockets)), return_exceptions=True
        )
        for ws, res in zip(list(self.sockets), results, strict=False):
            if isinstance(res, Exception):
                self.disconnect(ws)


hub = LiveHub()
