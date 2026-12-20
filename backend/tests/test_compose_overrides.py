"""Compose files: file secrets (docs/OPERATIONS.md "Secrets"), as order-checker's
test_compose_overrides.py.

``config.get_config_value`` reads ``/run/secrets/<key lowercased>`` before the environment, so a
secret only reaches the setting if its compose name is the setting's name in lower case.
"""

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


def test_production_publishes_no_database_port():
    assert _load("compose.prod.yaml")["services"]["db"]["ports"] == []


def test_postgis_init_script_is_mounted_alone():
    """Mounting the whole folder would hide the image's own 10_postgis.sh."""
    volumes = _load("compose.yaml")["services"]["db"]["volumes"]
    assert any(v.startswith("./init-scripts/20_routers.sql:") for v in volumes)
    assert not any(v.rstrip("/").endswith(":/docker-entrypoint-initdb.d") for v in volumes)


def test_tunnel_token_is_a_file():
    assert _load("compose.tunnel.yaml")["secrets"]["cloudflared_token"] == {
        "file": "./.secrets/cloudflared_token"
    }
