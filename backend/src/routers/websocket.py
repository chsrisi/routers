"""The console's live feed (positions, flags, shifts, photos, silent phones)."""

from fastapi import APIRouter, HTTPException, Query, WebSocket, WebSocketDisconnect

from src.services import auth_service
from src.services.managers import conn_mgr

router = APIRouter(prefix="/api", tags=["admin"])


@router.websocket("/admin/ws")
async def ws(websocket: WebSocket, token: str = Query()) -> None:
    try:
        auth_service.decode_admin_token(token)
    except HTTPException:
        await websocket.close(code=4401)
        return
    await conn_mgr.connect(websocket)
    try:
        while True:
            await websocket.receive_text()  # keep-alive pings from the console
    except WebSocketDisconnect:
        conn_mgr.disconnect(websocket)
