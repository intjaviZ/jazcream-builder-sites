from __future__ import annotations

from fastapi.testclient import TestClient
import pytest

from app.core.config import load_settings


def test_health_returns_ok(client: TestClient) -> None:
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_load_settings_requires_site_base_url(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("SITE_BASE_URL", raising=False)
    with pytest.raises(RuntimeError, match="SITE_BASE_URL"):
        load_settings()


def test_load_settings_reads_optional_metrics_env_vars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SITE_BASE_URL", "https://misitio.com/")
    monkeypatch.delenv("METRICS_BEACON_URL", raising=False)
    monkeypatch.delenv("METRICS_SITE_KEY", raising=False)

    without_metrics = load_settings()
    assert without_metrics.metrics_beacon_url == ""
    assert without_metrics.metrics_site_key == ""

    monkeypatch.setenv("METRICS_BEACON_URL", "  http://127.0.0.1:8002/v1/beacon.js  ")
    monkeypatch.setenv("METRICS_SITE_KEY", "  pk_blog_dev_123456  ")

    with_metrics = load_settings()
    assert with_metrics.metrics_beacon_url == "http://127.0.0.1:8002/v1/beacon.js"
    assert with_metrics.metrics_site_key == "pk_blog_dev_123456"


def test_load_settings_reads_optional_landing_env_vars(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SITE_BASE_URL", "https://misitio.com")
    monkeypatch.delenv("LANDING_DIR_NAME", raising=False)
    monkeypatch.delenv("LANDING_MAX_ASSET_BYTES", raising=False)
    monkeypatch.delenv("METRICS_LANDING_SITE_KEY", raising=False)

    defaults = load_settings()
    assert defaults.landing_dir_name == "landing"
    assert defaults.landing_max_asset_bytes == 5_242_880
    assert defaults.metrics_landing_site_key == ""

    monkeypatch.setenv("LANDING_DIR_NAME", "portafolio")
    monkeypatch.setenv("LANDING_MAX_ASSET_BYTES", "1048576")
    monkeypatch.setenv("METRICS_LANDING_SITE_KEY", "  pk_landing_test_123  ")

    custom = load_settings()
    assert custom.landing_dir_name == "portafolio"
    assert custom.landing_max_asset_bytes == 1_048_576
    assert custom.metrics_landing_site_key == "pk_landing_test_123"

    monkeypatch.setenv("LANDING_DIR_NAME", "../escape")
    with pytest.raises(RuntimeError, match="LANDING_DIR_NAME"):
        load_settings()

    monkeypatch.setenv("LANDING_DIR_NAME", "landing")
    monkeypatch.setenv("LANDING_MAX_ASSET_BYTES", "0")
    with pytest.raises(RuntimeError, match="LANDING_MAX_ASSET_BYTES"):
        load_settings()
