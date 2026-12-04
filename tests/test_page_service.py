from __future__ import annotations

from typing import Any

import pytest

from app.core.config import Settings
from app.core.errors import NotFoundAppError, ValidationAppError
from app.renderers.page_renderer import JinjaPageRenderer
from app.repositories.filesystem_page_repository import FileSystemPageRepository
from app.schemas.page import PageSnapshot
from app.services.page_service import PageService


def _build_service(settings: Settings) -> PageService:
    repo = FileSystemPageRepository(settings.output_dir, settings.data_dir)
    renderer = JinjaPageRenderer(settings)
    return PageService(settings=settings, repository=repo, renderer=renderer)


def _snapshot(slug: str = "mi-primera-entrada", **overrides: Any) -> PageSnapshot:
    payload: dict[str, Any] = {
        "slug": slug,
        "title": "Mi primera entrada",
        "meta_description": "Primer post del blog",
        "category": {"name": "Tecnología", "slug": "tecnologia"},
        "author": "Admin Demo",
        "published_at": "2026-10-13T10:00:00Z",
        "blocks": [{"type": "paragraph", "text": "Hola mundo."}],
    }
    payload.update(overrides)
    return PageSnapshot.model_validate(payload)


def test_publish_and_republish_checksum_and_created_flag(settings: Settings) -> None:
    service = _build_service(settings)
    snap = _snapshot("mi-primera-entrada")

    first = service.publish_page("mi-primera-entrada", snap)
    assert first.created is True
    assert first.public_url == "https://misitio.com/mi-primera-entrada/"
    assert len(first.checksum_sha256) == 64

    second = service.publish_page("mi-primera-entrada", snap)
    assert second.created is False
    assert second.checksum_sha256 == first.checksum_sha256


@pytest.mark.parametrize(
    "bad_slug",
    [
        "../otro",
        "con/barra",
        "con\\invertida",
        "Mayuscula",
        "",
        "categoria",
        "api",
        "assets",
        "static",
        "sitemap",
        "robots",
        "index",
    ],
)
def test_service_rejects_invalid_or_reserved_slugs_without_touching_disk(
    settings: Settings, bad_slug: str
) -> None:
    service = _build_service(settings)

    with pytest.raises(ValidationAppError):
        service.delete_page(bad_slug)

    assert not settings.output_dir.exists()
    assert not settings.data_dir.exists()


def test_service_rejects_reserved_slug_on_publish(settings: Settings) -> None:
    service = _build_service(settings)
    snap = _snapshot("categoria")

    with pytest.raises(ValidationAppError):
        service.publish_page("categoria", snap)

    assert not settings.output_dir.exists()
    assert not settings.data_dir.exists()


def test_service_delete_and_get_meta(settings: Settings) -> None:
    service = _build_service(settings)
    snap = _snapshot("entrada-temporal")

    service.publish_page("entrada-temporal", snap)
    meta = service.get_page_meta("entrada-temporal")
    assert meta.title == "Mi primera entrada"

    service.delete_page("entrada-temporal")
    service.delete_page("entrada-temporal")  # Idempotent

    with pytest.raises(NotFoundAppError):
        service.get_page_meta("entrada-temporal")
