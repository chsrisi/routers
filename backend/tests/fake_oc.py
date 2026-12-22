"""A stand-in for order-checker's `oc-internal` login endpoints (UNIFIED_LOGIN_SPEC §10), served
through httpx's MockTransport so routers' real client parses its answers."""

import json

import httpx

from src.services.oc_client import OcClient

KEY = "ocs_1.test-service-key"


class FakeOc:
    def __init__(self) -> None:
        self.codes: dict[str, dict] = {}  # code -> redeem answer
        self.sessions: dict[str, str | None] = {}  # sid -> routers_role, None = over
        self.calls: list[str] = []
        self.down = False
        self.status: int | None = None  # force an answer status

    def code_for(self, sub: str, sid: str, role: str = "admin", lang: str = "id") -> str:
        code = f"code-{sub}-{sid}".ljust(43, "x")
        self.codes[code] = {"sub": sub, "sid": sid, "lang": lang, "routers_role": role}
        self.sessions[sid] = role
        return code

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request.url.path)
        if self.down:
            raise httpx.ConnectError("down", request=request)
        if self.status is not None:
            return httpx.Response(self.status, json={"code": "forced"})
        if request.headers.get("authorization") != f"Bearer {KEY}":
            return httpx.Response(401, json={"code": "invalid_service_key"})
        body = json.loads(request.content or b"{}")
        if request.url.path == "/internal/auth/handoff/redeem":
            found = self.codes.pop(body.get("code"), None)
            if found is None:
                return httpx.Response(400, json={"code": "invalid_code"})
            return httpx.Response(200, json=found)
        if request.url.path == "/internal/auth/introspect":
            role = self.sessions.get(body.get("sid"))
            return httpx.Response(200, json={"active": role is not None, "routers_role": role})
        if request.url.path == "/healthz":
            return httpx.Response(200, json={"status": "ok"})
        return httpx.Response(404)

    def client(self, key: str = KEY) -> OcClient:
        return OcClient("http://oc-internal:8001", key, transport=httpx.MockTransport(self.handle))
