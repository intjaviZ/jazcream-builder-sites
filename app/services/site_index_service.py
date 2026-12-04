from __future__ import annotations

from datetime import timezone
from pathlib import Path

from app.renderers.index_renderer import IndexRenderer
from app.renderers.sitemap_renderer import SitemapRenderer
from app.repositories.page_repository import PageRepository
from app.schemas.page import CategoryRef
from app.schemas.responses import PageMeta


class SiteIndexService:
    def __init__(
        self,
        repository: PageRepository,
        index_renderer: IndexRenderer,
        sitemap_renderer: SitemapRenderer,
    ) -> None:
        self._repository = repository
        self._index_renderer = index_renderer
        self._sitemap_renderer = sitemap_renderer

    def rebuild(self) -> None:
        metas = self._repository.list_metas()
        ordered_pages = sorted(
            metas,
            key=lambda p: (p.published_at.astimezone(timezone.utc), p.slug),
            reverse=True,
        )

        # Group pages by category slug, preserving published_at descending order inside each category
        grouped: dict[str, tuple[CategoryRef, list[PageMeta]]] = {}
        for page in ordered_pages:
            cat_slug = page.category.slug
            if cat_slug not in grouped:
                grouped[cat_slug] = (page.category, [])
            grouped[cat_slug][1].append(page)

        categories = sorted(grouped.values(), key=lambda item: item[0].slug)

        # 1. Home index
        index_html = self._index_renderer.render_index(ordered_pages)
        self._repository.write_dist_file(Path("index.html"), index_html)

        # 2. Category pages & cleanup of empty categories
        active_category_slugs: set[str] = set()
        category_counts = [(cat, len(cat_pages)) for cat, cat_pages in categories]
        for category, cat_pages in categories:
            active_category_slugs.add(category.slug)
            cat_html = self._index_renderer.render_category(
                category,
                cat_pages,
                all_categories=category_counts,
            )
            self._repository.write_dist_file(
                Path("categoria") / category.slug / "index.html",
                cat_html,
            )
        self._repository.remove_unused_category_dirs(active_category_slugs)

        # 3. Sitemap and robots.txt
        sitemap_xml = self._sitemap_renderer.render_sitemap(ordered_pages, categories)
        self._repository.write_dist_file(Path("sitemap.xml"), sitemap_xml)

        robots_txt = self._sitemap_renderer.render_robots()
        self._repository.write_dist_file(Path("robots.txt"), robots_txt)
