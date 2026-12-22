"""The phone's update routes (plan T4.1): no device key, 404 until something is published, the
APK as a download; `/today` tells the phone its LAN update address (P-9)."""

import dataclasses

import pytest

from scripts.publish_client_release import publish
from src.services import app_releases, tracking_service
from tests.integration.factories import admin_headers as admin


@pytest.fixture
def releases(tmp_path, monkeypatch):
    folder = tmp_path / "releases"
    monkeypatch.setattr(app_releases, "releases_dir", lambda: folder)
    monkeypatch.setattr(app_releases, "_cache", {"key": None, "value": None})
    return folder


def test_nothing_published_answers_404(client, releases):
    r = client.get("/api/device/app/latest")
    assert r.status_code == 404 and r.json()["code"] == "release_not_found"
    r = client.get("/api/device/app/apk/1")
    assert r.status_code == 404 and r.json()["code"] == "apk_not_found"


def test_a_published_release_is_found_and_downloaded_without_a_key(client, releases, tmp_path):
    apk = tmp_path / "app.apk"
    apk.write_bytes(b"PK fake apk bytes")
    publish(apk, 3, "0.2.1", releases, min_supported=2, confirm=True)
    latest = client.get("/api/device/app/latest").json()
    assert latest["version_code"] == 3 and latest["min_supported_version_code"] == 2
    r = client.get(latest["apk_url"])
    assert r.status_code == 200 and r.content == apk.read_bytes()
    assert r.headers["content-type"] == "application/vnd.android.package-archive"
    assert client.get("/api/device/app/apk/0").status_code == 422


def test_today_gives_the_lan_update_address(client, monkeypatch):
    h = admin(client)
    dev = client.post("/api/admin/devices", json={"name": "P", "driver_name": "D"}, headers=h)
    d = {"Authorization": f"Bearer {dev.json()['key']}"}
    assert client.get("/api/device/today", headers=d).json()["updates_address"] is None
    monkeypatch.setattr(
        tracking_service,
        "settings",
        dataclasses.replace(tracking_service.settings, app_update_address="http://10.0.0.2:8090"),
    )
    assert client.get("/api/device/today", headers=d).json()["updates_address"] == (
        "http://10.0.0.2:8090"
    )
