"""Console login (one admin account from the environment; Q8 open)."""

from fastapi import APIRouter

from src.dependencies import AdminUser
from src.models import LoginIn
from src.services import auth_service

router = APIRouter(prefix="/api", tags=["admin"])


@router.post("/auth/login")
def login(body: LoginIn) -> dict:
    return auth_service.login(body.username, body.password)


@router.get("/admin/me")
def me(user: AdminUser) -> dict:
    return {"username": user}
