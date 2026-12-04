from __future__ import annotations

from dataclasses import dataclass
from datetime import timezone

from app.core.config import Settings
from app.renderers.page_renderer import create_jinja_environment
from app.schemas.page import CategoryRef
from app.schemas.responses import PageMeta


@dataclass(frozen=True)
class SitemapEntry:
    loc: str
    lastmod: str | None = None


def _format_lastmod(page: PageMeta) -> str:
    return page.published_at.astimezone(timezone.utc).strftime("%Y-%m-%d")


class SitemapRenderer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._env = create_jinja_environment()
        self._template = self._env.get_template("sitemap.xml.j2")

    def render_sitemap(
        self,
        pages: list[PageMeta],
        categories: list[tuple[CategoryRef, list[PageMeta]]],
    ) -> str:
        base = self._settings.site_base_url
        entries: list[SitemapEntry] = [
            SitemapEntry(
                loc=f"{base}/",
                lastmod=_format_lastmod(pages[0]) if pages else None,
            )
        ]

        for category, cat_pages in categories:
            entries.append(
                SitemapEntry(
                    loc=f"{base}/categoria/{category.slug}/",
                    lastmod=_format_lastmod(cat_pages[0]) if cat_pages else None,
                )
            )

        for page in pages:
            entries.append(
                SitemapEntry(
                    loc=f"{base}/{page.slug}/",
                    lastmod=_format_lastmod(page),
                )
            )

        return self._template.render(entries=entries)

    def render_robots(self) -> str:
        return (
            "User-agent: *\n"
            "Allow: /\n"
            f"Sitemap: {self._settings.site_base_url}/sitemap.xml\n"
        )
