"""Console login, refresh and logout (UNIFIED_LOGIN_SPEC §8; the order-checker handoff is T2.4)."""

from fastapi import APIRouter, Request

from src.dependencies import ConsoleUser
from src.models import LoginIn, RefreshIn
from src.services import auth_service

router = APIRouter(prefix="/api", tags=["admin"])


@router.post("/auth/login")
def login(body: LoginIn, request: Request) -> dict:
    return auth_service.login(
        body.username,
        body.password,
        ip_address=request.client.host if request.client else None,
        agent=request.headers.get("user-agent"),
    )


@router.post("/auth/refresh")
def refresh(body: RefreshIn) -> dict:
    return auth_service.refresh(body.refresh_token)


@router.post("/auth/logout")
async def logout(user: ConsoleUser) -> dict:
    await auth_service.logout(user)
    return {"ok": True}


@router.post("/auth/logout-all")
async def logout_all(user: ConsoleUser) -> dict:
    return {"ended": await auth_service.logout_everywhere(user)}


@router.get("/admin/me")
def me(user: ConsoleUser) -> dict:
    return {"username": user.username, "role": user.role}
