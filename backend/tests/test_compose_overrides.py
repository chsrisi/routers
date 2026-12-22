"""Compose files: file secrets (docs/OPERATIONS.md "Secrets"), as order-checker's
test_compose_overrides.py.

``config.get_config_value`` reads ``/run/secrets/<key lowercased>`` before the environment, so a
secret only reaches the setting if its compose name is the setting's name in lower case.
"""

import ipaddress
from pathlib import Path

import yaml

from src.config import Settings

BACKEND = Path(__file__).resolve().parents[1]
SENSITIVE = {"database_url", "admin_password", "secret_key"}


class _ComposeLoader(yaml.SafeLoader):
    """SafeLoader that reads Compose's merge tags (!reset, !override) as their plain value."""


def _plain(loader: yaml.SafeLoader, node: yaml.Node):
    if isinstance(node, yaml.SequenceNode):
        return loader.construct_sequence(node)
    if isinstance(node, yaml.MappingNode):
        return loader.construct_mapping(node)
    return loader.construct_scalar(node)  # ty: ignore[invalid-argument-type]


for _tag in ("!reset", "!override"):
    _ComposeLoader.add_constructor(_tag, _plain)


def _load(name: str) -> dict:
    return yaml.load((BACKEND / name).read_text(encoding="utf-8"), Loader=_ComposeLoader)  # noqa: S506


def _server_secret_sources(compose: dict) -> set[str]:
    entries = compose["services"]["server"].get("secrets", [])
    return {e if isinstance(e, str) else e["source"] for e in entries}


def test_server_secrets_are_settings():
    """Every secret handed to the server is the lower-case name of a setting."""
    fields = set(Settings.__dataclass_fields__)
    assert _server_secret_sources(_load("compose.yaml")) <= fields


def test_production_reads_sensitive_values_from_files():
    prod = _load("compose.prod.yaml")
    for name in SENSITIVE:
        assert prod["secrets"][name] == {"file": f"./.secrets/{name}"}, name
    env = prod["services"]["server"]["environment"]
    assert "APP_ENV=production" in env


def test_ports_are_published_on_every_address():
    """Console, server and PostgreSQL face the LAN on 0.0.0.0, clear of order-checker's 8000 and
    5432 on the same server (Q12)."""
    services = _load("compose.yaml")["services"]
    assert services["console"]["ports"] == ["0.0.0.0:${WEB_PORT:-8090}:80"]
    assert services["server"]["ports"] == ["0.0.0.0:${SERVER_PORT:-8091}:8000"]
    assert services["db"]["ports"] == ["0.0.0.0:${DB_PORT:-5433}:5432"]


def test_production_keeps_the_published_ports():
    for service in _load("compose.prod.yaml")["services"].values():
        assert "ports" not in service


def test_postgis_init_script_is_mounted_alone():
    """Mounting the whole folder would hide the image's own 10_postgis.sh."""
    volumes = _load("compose.yaml")["services"]["db"]["volumes"]
    assert any(v.startswith("./init-scripts/20_routers.sql:") for v in volumes)
    assert not any(v.rstrip("/").endswith(":/docker-entrypoint-initdb.d") for v in volumes)


def test_tunnel_token_is_a_file():
    assert _load("compose.tunnel.yaml")["secrets"]["cloudflared_token"] == {
        "file": "./.secrets/cloudflared_token"
    }


def test_phone_access_secret_is_a_file_on_the_server():
    """E7: the Access service token's secret reaches the server as a file, never from .env."""
    tunnel = _load("compose.tunnel.yaml")
    assert tunnel["secrets"]["device_access_client_secret"] == {
        "file": "./.secrets/device_access_client_secret"
    }
    assert "device_access_client_secret" in _server_secret_sources(tunnel)
    assert _server_secret_sources(tunnel) <= set(Settings.__dataclass_fields__)


def test_project_name_is_pinned():
    """Order-checker's stack also runs from a folder named backend/ on the same server (Q12):
    without a name both would be the project "backend" and share its volumes."""
    assert _load("compose.yaml")["name"] == "routers"


# ---- client IPs behind the tunnel (docs/OPERATIONS.md "Domain access"), as order-checker ----

ORDER_CHECKER_TUNNEL = ipaddress.ip_network("10.254.254.0/29")
MEMBERS = ("console", "cloudflared")


def _default(value: str) -> str:
    """`${VAR:-default}` → default; a plain value is returned as is."""
    if value.startswith("${") and ":-" in value:
        return value.split(":-", 1)[1].rstrip("}")
    return value


def _address(compose: dict, service: str) -> ipaddress.IPv4Address | ipaddress.IPv6Address:
    return ipaddress.ip_address(
        _default(compose["services"][service]["networks"]["tunnel"]["ipv4_address"])
    )


def test_server_stays_off_the_tunnel_network():
    """The tunnel's only public hostname is the console: cloudflared must not reach the server
    directly (it would skip nginx's refusal of the LAN-only app-update routes), and with no
    direct peer the server trusts no forwarded headers."""
    server = _load("compose.tunnel.yaml")["services"]["server"]
    assert "networks" not in server
    assert not any(e.startswith("FORWARDED_ALLOW_IPS=") for e in server.get("environment", []))


def test_every_tunnel_member_has_its_own_fixed_address():
    compose = _load("compose.tunnel.yaml")
    config = compose["networks"]["tunnel"]["ipam"]["config"][0]
    subnet = ipaddress.ip_network(_default(config["subnet"]))
    hosts = list(subnet.hosts())
    addresses = {s: _address(compose, s) for s in MEMBERS}
    assert "ip_range" not in config
    assert addresses == {"console": hosts[2], "cloudflared": hosts[-1]}
    assert set(compose["services"]["cloudflared"]["networks"]) == {"tunnel"}
    for name, service in compose["services"].items():
        if "tunnel" in (service.get("networks") or {}):
            assert name in MEMBERS, name


def test_tunnel_subnet_does_not_overlap_order_checkers():
    """Both stacks run on one server (Q12): Docker refuses overlapping networks."""
    config = _load("compose.tunnel.yaml")["networks"]["tunnel"]["ipam"]["config"][0]
    assert not ipaddress.ip_network(_default(config["subnet"])).overlaps(ORDER_CHECKER_TUNNEL)


def test_sister_network_is_external_and_joined_by_the_server_only():
    """T2.3: the shared network is made by hand (internal, no route out); only the server joins,
    it keeps its own default network, and nothing is published."""
    sister = _load("compose.sister.yaml")
    assert sister["networks"] == {"sister-internal": {"external": True}}
    assert set(sister["services"]) == {"server"}
    server = sister["services"]["server"]
    assert set(server["networks"]) == {"default", "sister-internal"}
    assert "ports" not in server


def test_order_checker_key_is_a_file_on_the_server():
    """T2.4: routers' service key reaches the server as a file secret, never from .env."""
    sister = _load("compose.sister.yaml")
    assert sister["secrets"] == {"oc_service_key": {"file": "./.secrets/oc_service_key"}}
    assert _server_secret_sources(sister) == {"oc_service_key"}
    assert _server_secret_sources(sister) <= set(Settings.__dataclass_fields__)
    env = dict(e.split("=", 1) for e in sister["services"]["server"]["environment"])
    assert env == {"OC_INTERNAL_URL": "${OC_INTERNAL_URL:-http://oc-internal:8001}"}


def test_app_releases_survive_a_redeploy():
    """Plan T4.1, P-10: published APKs live in their own volume, where the server reads them."""
    compose = _load("compose.yaml")
    server = compose["services"]["server"]
    assert "releases:/app/data/releases/app" in server["volumes"]
    assert "APP_RELEASES_DIR=/app/data/releases/app" in server["environment"]
    assert "releases" in compose["volumes"]
