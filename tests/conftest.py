from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

os.environ.setdefault("SITE_BASE_URL", "https://misitio.com")

from app.core.config import Settings
from app.main import create_app


@pytest.fixture
def settings(tmp_path: Path) -> Settings:
    return Settings(
        site_base_url="https://misitio.com",
        site_name="JAZCREAM",
        site_description="Blog de prueba",
        site_lang="es",
        output_dir=tmp_path / "dist",
        data_dir=tmp_path / "data",
        port=8001,
    )


@pytest.fixture
def client(settings: Settings) -> TestClient:
    app = create_app(settings=settings)
    return TestClient(app)
