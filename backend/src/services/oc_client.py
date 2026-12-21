"""Order-checker's internal login endpoints (UNIFIED_LOGIN_SPEC §10, plan T2.4): redeem a handoff
code and introspect a session, at `OC_INTERNAL_URL` (`http://oc-internal:8001` on the
`sister-internal` network) with routers' service key `ocs_<id>.<secret>` as a bearer token.

Every answer other than a clear one is `OcUnavailable`: order-checker down, a timeout, 429, its
key check down (503 `service_auth_unavailable`), or a refused key (401). Routers then keeps live
sessions until their access token runs out and offers its own login (L3). A refused key is
logged as an error: ten of them in a minute lock routers out of order-checker for 5 minutes."""

import functools
import logging
from dataclasses import dataclass

import httpx

from src.config import settings

log = logging.getLogger(__name__)

TIMEOUT = httpx.Timeout(5.0, connect=2.0)
ROLES = ("admin", "view")


class OcUnavailable(Exception):
    """Order-checker gave no usable answer now; try again later."""


class OcCodeInvalid(Exception):
    """The handoff code was refused (unknown, used, expired, or its session or permission is
    gone); order-checker gives one answer for all of them."""


@dataclass(frozen=True)
class Redeemed:
    sub: str
    sid: str
    lang: str
    routers_role: str


def _text(body: dict, key: str, max_len: int) -> str:
    value = body.get(key)
    if not isinstance(value, str) or not value or len(value) > max_len:
        raise OcUnavailable(f"unexpected answer: {key}")
    return value


class OcClient:
    def __init__(self, base_url: str, key: str, transport: httpx.BaseTransport | None = None):
        self._http = httpx.Client(
            base_url=base_url,
            headers={"Authorization": f"Bearer {key}"},
            timeout=TIMEOUT,
            follow_redirects=False,
            transport=transport,
        )

    def _post(self, path: str, body: dict) -> httpx.Response:
        try:
            answer = self._http.post(path, json=body)
        except httpx.HTTPError as exc:
            raise OcUnavailable(f"{path}: {type(exc).__name__}") from exc
        if answer.status_code == 401:
            log.error(
                "order-checker refused routers' service key (OC_SERVICE_KEY) at %s; "
                "ten refusals a minute lock routers out for 5 minutes",
                path,
            )
            raise OcUnavailable(f"{path}: service key refused")
        if answer.status_code == 429:
            raise OcUnavailable(
                f"{path}: rate limited (retry after {answer.headers.get('retry-after')})"
            )
        return answer

    def _json(self, answer: httpx.Response, path: str) -> dict:
        if answer.status_code != 200:
            raise OcUnavailable(f"{path}: {answer.status_code}")
        try:
            body = answer.json()
        except ValueError as exc:
            raise OcUnavailable(f"{path}: not JSON") from exc
        if not isinstance(body, dict):
            raise OcUnavailable(f"{path}: not an object")
        return body

    def redeem(self, code: str) -> Redeemed:
        path = "/internal/auth/handoff/redeem"
        answer = self._post(path, {"code": code})
        if answer.status_code == 400:
            raise OcCodeInvalid()
        body = self._json(answer, path)
        role = body.get("routers_role")
        if role not in ROLES:
            raise OcUnavailable(f"{path}: unexpected routers_role")
        lang = body.get("lang")
        return Redeemed(
            sub=_text(body, "sub", 150),
            sid=_text(body, "sid", 100),
            lang=lang if lang in ("id", "en") else "en",
            routers_role=str(role),
        )

    def introspect(self, sid: str, sub: str) -> str | None:
        """The session's routers role (`admin` or `view`) while it is live at order-checker;
        None once it was revoked, expired, its user removed or its permission taken away."""
        path = "/internal/auth/introspect"
        body = self._json(self._post(path, {"sid": sid, "sub": sub}), path)
        active = body.get("active")
        if active is False:
            return None
        role = body.get("routers_role")
        if active is not True or role not in ROLES:
            raise OcUnavailable(f"{path}: unexpected answer")
        return str(role)

    def healthy(self) -> bool:
        try:
            return self._http.get("/healthz").status_code == 200
        except httpx.HTTPError:
            return False


@functools.cache
def client() -> OcClient | None:
    """The client, or None when the order-checker login is not set up (`OC_INTERNAL_URL` and
    `OC_SERVICE_KEY` both needed)."""
    if not (settings.oc_internal_url and settings.oc_service_key):
        return None
    return OcClient(settings.oc_internal_url, settings.oc_service_key)
