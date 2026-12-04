from __future__ import annotations

from dataclasses import replace
import xml.etree.ElementTree as ET
from typing import Any

from app.core.config import Settings
from app.renderers.index_renderer import IndexRenderer
from app.renderers.page_renderer import JinjaPageRenderer
from app.renderers.sitemap_renderer import SitemapRenderer
from app.repositories.filesystem_page_repository import FileSystemPageRepository
from app.schemas.page import PageSnapshot
from app.services.page_service import PageService
from app.services.site_index_service import SiteIndexService

SITEMAP_NS = {"sm": "http://www.sitemaps.org/schemas/sitemap/0.9"}


def _build_full_service(settings: Settings) -> PageService:
    repo = FileSystemPageRepository(settings.output_dir, settings.data_dir)
    page_renderer = JinjaPageRenderer(settings)
    index_renderer = IndexRenderer(settings)
    sitemap_renderer = SitemapRenderer(settings)
    index_service = SiteIndexService(
        repository=repo,
        index_renderer=index_renderer,
        sitemap_renderer=sitemap_renderer,
    )
    return PageService(
        settings=settings,
        repository=repo,
        renderer=page_renderer,
        index_rebuilder=index_service,
    )


def _snapshot(
    slug: str,
    title: str,
    published_at: str,
    cat_name: str,
    cat_slug: str,
) -> PageSnapshot:
    payload: dict[str, Any] = {
        "slug": slug,
        "title": title,
        "meta_description": f"Descripción de {title}",
        "category": {"name": cat_name, "slug": cat_slug},
        "published_at": published_at,
        "blocks": [{"type": "paragraph", "text": f"Contenido de {title}"}],
    }
    return PageSnapshot.model_validate(payload)


def _sitemap_locs(xml_text: str) -> list[str]:
    root = ET.fromstring(xml_text)
    return [el.text or "" for el in root.findall("sm:url/sm:loc", SITEMAP_NS)]


def test_index_order_categories_sitemap_and_robots_for_three_pages(
    settings: Settings,
) -> None:
    service = _build_full_service(settings)

    service.publish_page(
        "post-antiguo",
        _snapshot("post-antiguo", "Post Antiguo", "2026-01-10T10:00:00Z", "Tech", "tech"),
    )
    service.publish_page(
        "post-reciente",
        _snapshot("post-reciente", "Post Reciente", "2026-10-20T10:00:00Z", "Diseño", "diseno"),
    )
    service.publish_page(
        "post-medio",
        _snapshot("post-medio", "Post Medio", "2026-05-15T10:00:00Z", "Tech", "tech"),
    )

    index_html = (settings.output_dir / "index.html").read_text(encoding="utf-8")
    assert "<h1>JAZCREAM</h1>" in index_html
    assert '<meta name="description" content="Blog de prueba">' in index_html

    pos_reciente = index_html.index("Post Reciente")
    pos_medio = index_html.index("Post Medio")
    pos_antiguo = index_html.index("Post Antiguo")
    assert pos_reciente < pos_medio < pos_antiguo

    # Category pages exist with proper H1 and canonical
    tech_html = (settings.output_dir / "categoria" / "tech" / "index.html").read_text(encoding="utf-8")
    assert "<h1 class=\"category-heading\">Tech</h1>" in tech_html
    assert '<link rel="canonical" href="https://misitio.com/categoria/tech/">' in tech_html
    assert "Post Medio" in tech_html
    assert "Post Antiguo" in tech_html
    assert "Post Reciente" not in tech_html

    diseno_html = (settings.output_dir / "categoria" / "diseno" / "index.html").read_text(encoding="utf-8")
    assert "Post Reciente" in diseno_html

    # Sitemap contains home, both categories, and all 3 posts
    sitemap_xml = (settings.output_dir / "sitemap.xml").read_text(encoding="utf-8")
    locs = _sitemap_locs(sitemap_xml)
    assert set(locs) == {
        "https://misitio.com/",
        "https://misitio.com/categoria/diseno/",
        "https://misitio.com/categoria/tech/",
        "https://misitio.com/post-reciente/",
        "https://misitio.com/post-medio/",
        "https://misitio.com/post-antiguo/",
    }
    assert "<lastmod>2026-10-20</lastmod>" in sitemap_xml

    robots_txt = (settings.output_dir / "robots.txt").read_text(encoding="utf-8")
    assert "User-agent: *" in robots_txt
    assert "Allow: /" in robots_txt
    assert "Sitemap: https://misitio.com/sitemap.xml" in robots_txt


def test_delete_updates_index_sitemap_and_removes_empty_category(
    settings: Settings,
) -> None:
    service = _build_full_service(settings)

    service.publish_page(
        "post-tech",
        _snapshot("post-tech", "Post Tech", "2026-10-01T10:00:00Z", "Tech", "tech"),
    )
    service.publish_page(
        "post-unico",
        _snapshot("post-unico", "Post Único", "2026-10-05T10:00:00Z", "Recetas", "recetas"),
    )

    assert (settings.output_dir / "categoria" / "recetas" / "index.html").exists()

    # Delete the only post in category 'recetas'
    service.delete_page("post-unico")

    assert not (settings.output_dir / "post-unico").exists()
    assert not (settings.output_dir / "categoria" / "recetas").exists()
    assert (settings.output_dir / "categoria" / "tech" / "index.html").exists()

    index_html = (settings.output_dir / "index.html").read_text(encoding="utf-8")
    assert "Post Único" not in index_html
    assert "Post Tech" in index_html

    sitemap_xml = (settings.output_dir / "sitemap.xml").read_text(encoding="utf-8")
    locs = _sitemap_locs(sitemap_xml)
    assert "https://misitio.com/post-unico/" not in locs
    assert "https://misitio.com/categoria/recetas/" not in locs
    assert "https://misitio.com/post-tech/" in locs

    # Delete the last remaining post -> empty state index and home-only sitemap
    service.delete_page("post-tech")
    assert not (settings.output_dir / "categoria" / "tech").exists()

    empty_index = (settings.output_dir / "index.html").read_text(encoding="utf-8")
    assert "Aún no hay publicaciones" in empty_index

    empty_sitemap = (settings.output_dir / "sitemap.xml").read_text(encoding="utf-8")
    assert _sitemap_locs(empty_sitemap) == ["https://misitio.com/"]


def test_site_index_and_category_inject_metrics_beacon_without_slug(
    settings: Settings,
) -> None:
    metrics_settings = replace(
        settings,
        metrics_beacon_url="http://127.0.0.1:8002/v1/beacon.js",
        metrics_site_key="pk_blog_dev_123456",
    )
    service = _build_full_service(metrics_settings)
    service.publish_page(
        "mi-primera-entrada",
        _snapshot(
            "mi-primera-entrada",
            "Mi primera entrada",
            "2026-10-13T10:00:00Z",
            "Tecnología",
            "tecnologia",
        ),
    )

    page_html = (
        metrics_settings.output_dir / "mi-primera-entrada" / "index.html"
    ).read_text(encoding="utf-8")
    assert (
        '<script defer src="http://127.0.0.1:8002/v1/beacon.js" '
        'data-key="pk_blog_dev_123456" data-slug="mi-primera-entrada"></script>'
    ) in page_html

    expected_non_article_tag = (
        '<script defer src="http://127.0.0.1:8002/v1/beacon.js" '
        'data-key="pk_blog_dev_123456"></script>'
    )
    index_html = (metrics_settings.output_dir / "index.html").read_text(encoding="utf-8")
    assert expected_non_article_tag in index_html
    assert "data-slug=" not in index_html

    category_html = (
        metrics_settings.output_dir / "categoria" / "tecnologia" / "index.html"
    ).read_text(encoding="utf-8")
    assert expected_non_article_tag in category_html
    assert "data-slug=" not in category_html


def test_site_index_omits_metrics_beacon_when_unconfigured(
    settings: Settings,
) -> None:
    service = _build_full_service(settings)
    service.publish_page(
        "sin-metricas",
        _snapshot(
            "sin-metricas",
            "Sin métricas",
            "2026-10-13T10:00:00Z",
            "Tech",
            "tech",
        ),
    )

    for rel_path in (
        "sin-metricas/index.html",
        "index.html",
        "categoria/tech/index.html",
    ):
        html = (settings.output_dir / rel_path).read_text(encoding="utf-8")
        assert "beacon.js" not in html
        assert "data-key=" not in html


def test_index_and_category_include_filters_theme_toggle_covers_promo_and_landing_footer(
    settings: Settings,
) -> None:
    service = _build_full_service(settings)
    service.publish_page(
        "post-enero",
        _snapshot("post-enero", "Arquitectura REST", "2026-01-10T10:00:00Z", "Backend", "backend"),
    )
    service.publish_page(
        "post-octubre",
        _snapshot("post-octubre", "Diseño moderno", "2026-10-20T10:00:00Z", "Frontend", "frontend"),
    )

    index_html = (settings.output_dir / "index.html").read_text(encoding="utf-8")

    # Dark/light theme toggle & responsive styles
    assert '[data-theme="dark"]' in index_html
    assert '[data-theme="light"]' in index_html
    assert 'id="theme-toggle"' in index_html

    # Category & date filters
    assert 'data-filter-category="all"' in index_html
    assert 'data-filter-category="backend"' in index_html
    assert 'data-filter-category="frontend"' in index_html
    assert 'id="filter-month"' in index_html
    assert '<option value="2026-10">Octubre 2026 (1)</option>' in index_html
    assert '<option value="2026-01">Enero 2026 (1)</option>' in index_html
    assert 'id="filter-date-from"' in index_html
    assert 'id="filter-date-to"' in index_html
    assert 'id="filter-sort"' in index_html
    assert 'data-date="2026-10-20"' in index_html
    assert 'data-month="2026-10"' in index_html

    # Generative monogram covers with reading/book icons (no music bars)
    assert 'class="post-cover cover--' in index_html
    assert 'class="post-cover__icon"' in index_html
    assert "post-cover__bars" not in index_html
    assert '<span class="post-cover__letter">AR</span>' in index_html
    assert '<span class="post-cover__letter">DM</span>' in index_html

    # Landing page promo banner
    assert 'class="landing-promo"' in index_html
    assert 'href="/landing/"' in index_html
    assert "Conocer mi Landing Page" in index_html

    # Reused landing page footer
    assert '<footer class="footer" id="contacto">' in index_html
    assert "Universidad politécnica de Chiapas" in index_html
    assert 'href="https://github.com/intjaviZ"' in index_html
    assert 'href="https://www.linkedin.com/in/javier-antonio-zárate-gómez-a20145315"' in index_html
    assert 'href="mailto:elbuenjavizarate@gmail.com"' in index_html
    assert 'class="footer__copy"' in index_html

    # Category page shares category navigation, date filters, promo, and landing footer
    backend_html = (
        settings.output_dir / "categoria" / "backend" / "index.html"
    ).read_text(encoding="utf-8")
    assert 'href="/categoria/frontend/"' in backend_html
    assert 'id="filter-month"' in backend_html
    assert 'id="theme-toggle"' in backend_html
    assert 'class="landing-promo"' in backend_html
    assert "Universidad politécnica de Chiapas" in backend_html

    # Deterministic rendering
    renderer = IndexRenderer(settings)
    repo = FileSystemPageRepository(settings.output_dir, settings.data_dir)
    metas = repo.list_metas()
    assert renderer.render_index(metas) == renderer.render_index(metas)


def test_index_escapes_untrusted_post_fields(settings: Settings) -> None:
    service = _build_full_service(settings)
    payload: dict[str, Any] = {
        "slug": "xss-index-test",
        "title": '<script>alert("title")</script>',
        "meta_description": '"><script>alert("desc")</script>',
        "category": {"name": '<b>Cat</b><script>alert(1)</script>', "slug": "seguridad"},
        "author": '<script>alert("author")</script>',
        "published_at": "2026-10-20T10:00:00Z",
        "blocks": [{"type": "paragraph", "text": "Contenido seguro"}],
    }
    service.publish_page("xss-index-test", PageSnapshot.model_validate(payload))

    index_html = (settings.output_dir / "index.html").read_text(encoding="utf-8")
    assert '<script>alert("title")</script>' not in index_html
    assert '<script>alert("desc")</script>' not in index_html
    assert '<script>alert("author")</script>' not in index_html
    assert "<script>alert(1)</script>" not in index_html
    assert "&lt;script&gt;alert(&#34;title&#34;)&lt;/script&gt;" in index_html
