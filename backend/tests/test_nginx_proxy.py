"""The console image's nginx proxies the API (and the console's WebSocket) on the same origin,
and no console page path starts with a proxied prefix (as order-checker's test_nginx_proxy.py).

A path missing from the proxy falls through to ``index.html`` (HTTP 200, HTML), which the
console cannot tell from a failure; a page under ``/api`` would go to the backend instead.
"""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TEMPLATE = ROOT / "frontend" / "web" / "nginx.conf.template"
CONSOLE_SRC = ROOT / "frontend" / "console" / "src"
VITE_CONFIG = ROOT / "frontend" / "console" / "vite.config.ts"


def test_api_is_proxied_with_websocket_upgrade():
    text = TEMPLATE.read_text(encoding="utf-8")
    block = re.search(r"location /api/ \{(.*?)\n    \}", text, re.S)
    assert block, "location /api/ missing from nginx.conf.template"
    body = block.group(1)
    assert "proxy_pass http://${BACKEND_HOST}:${BACKEND_PORT};" in body
    assert "proxy_set_header Upgrade $http_upgrade;" in body
    assert "client_max_body_size" in body  # phone photos are a few MB


def test_every_console_api_call_goes_through_api():
    # api().get('/api/...'), api().post<T>(`/api/...`), ... (frontend/console/src/api/index.ts)
    calls = re.compile(
        r"""\bapi\(\)\.(?:get|post|put|patch|delete)(?:<[^>]*>)?\(\s*['"`](/[^'"`]*)"""
    )
    found = 0
    for path in CONSOLE_SRC.rglob("*"):
        if path.suffix not in {".ts", ".vue"} or ".test." in path.name:
            continue
        for match in calls.finditer(path.read_text(encoding="utf-8")):
            assert match.group(1).startswith("/api/"), f"{path.name}: {match.group(1)}"
            found += 1
    assert found > 10, "no console API calls found: has the call form changed?"


def test_no_console_page_starts_with_api():
    """Pages come from nav.ts (page('name', '/path', ...)) and router/index.ts (path: '...')."""
    nav = re.findall(r"page\('\w+', '([^']*)'", (CONSOLE_SRC / "nav.ts").read_text("utf-8"))
    router = re.findall(
        r"path:\s*'([^']*)'", (CONSOLE_SRC / "router" / "index.ts").read_text("utf-8")
    )
    assert nav and router
    for page in nav + router:
        assert not page.startswith("/api"), page


def test_vite_dev_proxy_matches_nginx():
    """`npm run dev` proxies the same prefix to a local backend (same origin as production)."""
    assert "'/api'" in VITE_CONFIG.read_text(encoding="utf-8")


def test_app_updates_are_refused_from_the_tunnel():
    """Plan T4.1, P-9: app updates are LAN-only. nginx refuses them from cloudflared's fixed
    address, the tunnel's only way in, whatever the Access applications say."""
    import yaml

    text = TEMPLATE.read_text(encoding="utf-8")
    block = re.search(r"location \^~ /api/device/app/ \{(.*?)\n    \}", text, re.S)
    assert block, "location ^~ /api/device/app/ missing"
    assert "deny ${TUNNEL_PEER};" in block.group(1)
    assert "proxy_pass http://${BACKEND_HOST}:${BACKEND_PORT};" in block.group(1)
    dockerfile = (ROOT / "frontend" / "web" / "Dockerfile").read_text(encoding="utf-8")
    default = re.search(r"TUNNEL_PEER=(\S+)", dockerfile)
    assert default
    tunnel = yaml.safe_load((ROOT / "backend" / "compose.tunnel.yaml").read_text(encoding="utf-8"))
    cloudflared = tunnel["services"]["cloudflared"]["networks"]["tunnel"]["ipv4_address"]
    assert f"TUNNEL_PEER={cloudflared}" in tunnel["services"]["console"]["environment"]
    assert cloudflared.endswith(f":-{default.group(1)}}}")
