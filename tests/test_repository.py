from __future__ import annotations

from datetime import datetime, timezone

import pytest

from app.core.config import Settings
from app.core.errors import ValidationAppError
from app.repositories.filesystem_page_repository import FileSystemPageRepository
from app.schemas.page import CategoryRef
from app.schemas.responses import PageMeta


def _make_meta(slug: str = "mi-post") -> PageMeta:
    return PageMeta(
        slug=slug,
        title="Mi post",
        meta_description="Descripción",
        category=CategoryRef(name="Tecnología", slug="tecnologia"),
        author="Admin",
        published_at=datetime(2026, 10, 13, 10, 0, tzinfo=timezone.utc),
        public_url=f"https://misitio.com/{slug}/",
        checksum_sha256="a" * 64,
    )


def test_save_creates_html_and_meta_without_temp_files(settings: Settings) -> None:
    repo = FileSystemPageRepository(settings.output_dir, settings.data_dir)
    meta = _make_meta("mi-post")

    created = repo.save_page("mi-post", "<html>ok</html>", meta)
    assert created is True

    html_file = settings.output_dir / "mi-post" / "index.html"
    meta_file = settings.data_dir / "meta" / "mi-post.json"
    assert html_file.read_text(encoding="utf-8") == "<html>ok</html>"
    assert meta_file.exists()

    # No temporary files left behind
    assert list((settings.output_dir / "mi-post").glob("*.tmp")) == []
    assert list((settings.data_dir / "meta").glob("*.tmp")) == []

    loaded = repo.get_meta("mi-post")
    assert loaded == meta


def test_save_existing_returns_created_false(settings: Settings) -> None:
    repo = FileSystemPageRepository(settings.output_dir, settings.data_dir)
    meta = _make_meta("mi-post")

    assert repo.save_page("mi-post", "<html>v1</html>", meta) is True
    assert repo.save_page("mi-post", "<html>v2</html>", meta) is False
    assert (settings.output_dir / "mi-post" / "index.html").read_text(encoding="utf-8") == "<html>v2</html>"


@pytest.mark.parametrize(
    "bad_slug",
    ["../escape", "a/b", "a\\b", "Mayusculas", "", "con espacio"],
)
def test_repository_rejects_unsafe_slugs_without_touching_disk(
    settings: Settings, bad_slug: str
) -> None:
    repo = FileSystemPageRepository(settings.output_dir, settings.data_dir)
    meta = _make_meta("valido")

    with pytest.raises(ValidationAppError):
        repo.save_page(bad_slug, "<html>bad</html>", meta)

    assert not settings.output_dir.exists()
    assert not settings.data_dir.exists()


def test_delete_removes_files_and_is_idempotent(settings: Settings) -> None:
    repo = FileSystemPageRepository(settings.output_dir, settings.data_dir)
    meta = _make_meta("para-borrar")

    repo.save_page("para-borrar", "<html>ok</html>", meta)
    assert (settings.output_dir / "para-borrar" / "index.html").exists()
    assert (settings.data_dir / "meta" / "para-borrar.json").exists()

    repo.delete_page("para-borrar")
    assert not (settings.output_dir / "para-borrar").exists()
    assert not (settings.data_dir / "meta" / "para-borrar.json").exists()

    # Repeating delete does not fail
    repo.delete_page("para-borrar")
