from __future__ import annotations

import hashlib
import threading
from typing import Protocol

from app.core.config import Settings
from app.core.errors import ErrorDetail, NotFoundAppError, ValidationAppError
from app.renderers.page_renderer import PageRenderer
from app.repositories.page_repository import PageRepository
from app.schemas.page import SLUG_REGEX, PageSnapshot
from app.schemas.responses import PageMeta, PageResult

RESERVED_SLUGS: frozenset[str] = frozenset(
    {"categoria", "api", "assets", "static", "sitemap", "robots", "index", "landing"}
)


class SiteIndexRebuilder(Protocol):
    def rebuild(self) -> None: ...


class PageService:
    def __init__(
        self,
        settings: Settings,
        repository: PageRepository,
        renderer: PageRenderer,
        index_rebuilder: SiteIndexRebuilder | None = None,
        lock: threading.Lock | None = None,
    ) -> None:
        self._settings = settings
        self._repository = repository
        self._renderer = renderer
        self._index_rebuilder = index_rebuilder
        self._lock = lock or threading.Lock()

    def validate_publishable_slug(self, slug: str) -> None:
        if not slug or len(slug) > 80 or not SLUG_REGEX.fullmatch(slug):
            raise ValidationAppError(
                "El slug no es válido.",
                details=[
                    ErrorDetail(
                        field="slug",
                        issue="debe usar minúsculas, números y guiones (máximo 80 caracteres)",
                    )
                ],
            )
        if slug in RESERVED_SLUGS or slug == self._settings.landing_dir_name:
            raise ValidationAppError(
                "El slug está reservado por el sistema.",
                details=[
                    ErrorDetail(
                        field="slug",
                        issue=f"'{slug}' es un slug reservado",
                    )
                ],
            )

    def publish_page(self, path_slug: str, snapshot: PageSnapshot) -> PageResult:
        self.validate_publishable_slug(path_slug)
        if path_slug != snapshot.slug:
            raise ValidationAppError(
                "El slug de la ruta no coincide con el del cuerpo.",
                details=[
                    ErrorDetail(
                        field="slug",
                        issue="debe coincidir con el slug de la URL",
                    )
                ],
            )
        self.validate_publishable_slug(snapshot.slug)

        html = self._renderer.render_page(snapshot, include_metrics=True)
        checksum = hashlib.sha256(html.encode("utf-8")).hexdigest()
        public_url = f"{self._settings.site_base_url}/{snapshot.slug}/"

        meta = PageMeta(
            slug=snapshot.slug,
            title=snapshot.title,
            meta_description=snapshot.meta_description,
            category=snapshot.category,
            author=snapshot.author,
            published_at=snapshot.published_at,
            public_url=public_url,
            checksum_sha256=checksum,
        )

        with self._lock:
            created = self._repository.save_page(snapshot.slug, html, meta)
            if self._index_rebuilder is not None:
                self._index_rebuilder.rebuild()

        return PageResult(
            slug=snapshot.slug,
            public_url=public_url,
            checksum_sha256=checksum,
            created=created,
        )

    def delete_page(self, slug: str) -> None:
        self.validate_publishable_slug(slug)
        with self._lock:
            self._repository.delete_page(slug)
            if self._index_rebuilder is not None:
                self._index_rebuilder.rebuild()

    def get_page_meta(self, slug: str) -> PageMeta:
        self.validate_publishable_slug(slug)
        meta = self._repository.get_meta(slug)
        if meta is None:
            raise NotFoundAppError(f"No se encontró la página '{slug}'.")
        return meta

    def render_preview(self, snapshot: PageSnapshot) -> str:
        return self._renderer.render_page(snapshot, include_metrics=False)
