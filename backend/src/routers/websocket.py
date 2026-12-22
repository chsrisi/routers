"""The console's live feed (positions, flags, shifts, photos, silent phones)."""

import asyncio

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect

from src.services import auth_service
from src.services.managers import conn_mgr
from src.services.managers.connection_manager import SESSION_ENDED

router = APIRouter(prefix="/api", tags=["admin"])


@router.websocket("/admin/ws")
async def ws(websocket: WebSocket, token: str = Query()) -> None:
    try:
        principal = await asyncio.to_thread(auth_service.decode_console_token, token)
    except HTTPException:
        await websocket.close(code=SESSION_ENDED)
        return
    await conn_mgr.connect(websocket, principal.sid)
    try:
        while True:
            await websocket.receive_text()  # keep-alive pings from the console
    except WebSocketDisconnect:
        conn_mgr.disconnect(websocket)
