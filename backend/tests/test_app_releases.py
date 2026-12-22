"""Publishing a phone-app release and reading it back (plan T4.1, OTA_UPDATES_SPEC; as
order-checker's tests of scripts/publish_client_release.py)."""

import os
import pathlib

import pytest

from scripts.publish_client_release import main, publish
from src.services import app_releases


@pytest.fixture
def releases(tmp_path, monkeypatch):
    folder = tmp_path / "releases"
    monkeypatch.setattr(app_releases, "releases_dir", lambda: folder)
    monkeypatch.setattr(app_releases, "_cache", {"key": None, "value": None})
    return folder


@pytest.fixture
def apk(tmp_path):
    path = tmp_path / "app-release.apk"
    path.write_bytes(b"PK\x03\x04 not really an apk")
    return path


def test_a_dry_run_writes_nothing(apk, releases):
    meta = publish(apk, 3, "0.2.1", releases)
    assert meta["apk_file"] == "routers-3.apk" and len(meta["sha256"]) == 64
    assert not releases.exists()
    assert (
        main([str(apk), "--version-code", "3", "--version-name", "0.2.1", "--dir", str(releases)])
        == 2
    )


def test_publishing_writes_the_apk_then_latest(apk, releases):
    publish(apk, 3, "0.2.1", releases, notes="Fixes", confirm=True)
    assert (releases / "routers-3.apk").read_bytes() == apk.read_bytes()
    answer = app_releases.latest_answer()
    assert answer is not None
    assert answer["apk_url"] == "/api/device/app/apk/3"
    assert (answer["version_name"], answer["notes"], answer["size_bytes"]) == (
        "0.2.1",
        "Fixes",
        apk.stat().st_size,
    )
    assert app_releases.apk_path(3) == releases / "routers-3.apk"
    assert app_releases.apk_path(4) is None
    assert not list(releases.glob("*.tmp"))


def test_the_version_code_must_rise(apk, releases):
    publish(apk, 3, "0.2.1", releases, confirm=True)
    for code in (2, 3):
        with pytest.raises(SystemExit, match="not higher"):
            publish(apk, code, "x", releases, confirm=True)


def test_the_minimum_carries_over_and_stays_in_range(apk, releases):
    publish(apk, 3, "0.2.1", releases, min_supported=2, confirm=True)
    assert publish(apk, 4, "0.2.2", releases)["min_supported_version_code"] == 2
    with pytest.raises(SystemExit, match="min-supported"):
        publish(apk, 4, "0.2.2", releases, min_supported=5)


def test_nothing_published_and_a_broken_file_both_read_as_none(releases):
    assert app_releases.latest() is None
    releases.mkdir()
    (releases / "latest.json").write_text("{not json")
    assert app_releases.latest() is None


def test_latest_is_reread_only_when_the_file_changes(apk, releases, monkeypatch):
    publish(apk, 3, "0.2.1", releases, confirm=True)
    assert app_releases.latest()["version_code"] == 3
    path = releases / "latest.json"
    stat = path.stat()
    real_read = pathlib.Path.read_text
    reads = []

    def counting(self, *args, **kwargs):
        reads.append(self)
        return real_read(self, *args, **kwargs)

    monkeypatch.setattr(pathlib.Path, "read_text", counting)
    app_releases.latest()
    assert reads == []  # unchanged file: from the cache
    path.write_text(real_read(path).replace('"version_code": 3', '"version_code": 30'))
    os.utime(path, ns=(stat.st_atime_ns, stat.st_mtime_ns + 1_000_000))
    assert app_releases.latest()["version_code"] == 30
