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
    calls = re.compile(r"""\b(?:api|http)\.(?:get|post|put|patch|delete)\w*\(\s*['"`](/[^'"`]*)""")
    for path in CONSOLE_SRC.rglob("*"):
        if path.suffix not in {".ts", ".vue"} or ".test." in path.name:
            continue
        for match in calls.finditer(path.read_text(encoding="utf-8")):
            assert match.group(1).startswith("/api/"), f"{path.name}: {match.group(1)}"


def test_no_console_page_starts_with_api():
    router = next(CONSOLE_SRC.rglob("router*"))
    files = [router] if router.is_file() else list(router.rglob("*.ts"))
    for f in files:
        for page in re.findall(r"path:\s*'([^']*)'", f.read_text(encoding="utf-8")):
            assert not page.startswith("/api"), page


def test_vite_dev_proxy_matches_nginx():
    """`npm run dev` proxies the same prefix to a local backend (same origin as production)."""
    assert "'/api'" in VITE_CONFIG.read_text(encoding="utf-8")
