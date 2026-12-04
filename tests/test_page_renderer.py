from __future__ import annotations

from dataclasses import replace
import json
import re
from typing import Any

import pytest
from pydantic import ValidationError

from app.core.config import Settings
from app.renderers.metrics import build_metrics_script_tag, resolve_metrics_beacon
from app.renderers.page_renderer import JinjaPageRenderer
from app.schemas.page import PageSnapshot


def _sample_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "slug": "mi-primera-entrada",
        "title": "Mi primera entrada",
        "meta_description": "Primer post del blog",
        "category": {"name": "Tecnología", "slug": "tecnologia"},
        "author": "Admin Demo",
        "published_at": "2026-10-13T10:00:00Z",
        "template": {
            "regions": ["site_header", "article_header", "content", "site_footer"],
            "theme": {"font": "sans", "accent": "#4f35d2", "max_width": "medium"},
        },
        "blocks": [
            {"type": "header", "level": 2, "text": "Bienvenidos al blog"},
            {"type": "paragraph", "text": "Este es un proyecto universitario."},
            {
                "type": "image",
                "url": "https://misitio.com/img/logo.png",
                "alt": "Logo del blog",
            },
            {"type": "quote", "text": "Escribir es pensar."},
            {"type": "code", "language": "python", "code": "print('hola')"},
        ],
    }
    payload.update(overrides)
    return payload


def test_seo_metadata_open_graph_and_json_ld(settings: Settings) -> None:
    renderer = JinjaPageRenderer(settings)
    snapshot = PageSnapshot.model_validate(_sample_payload())

    html = renderer.render_page(snapshot)

    assert "<!doctype html>" in html
    assert '<html lang="es">' in html
    assert "<title>Mi primera entrada · JAZCREAM</title>" in html
    assert '<meta name="description" content="Primer post del blog">' in html
    assert '<link rel="canonical" href="https://misitio.com/mi-primera-entrada/">' in html
    assert '<meta name="robots" content="index,follow">' in html
    assert '<meta property="og:type" content="article">' in html
    assert '<meta property="og:title" content="Mi primera entrada">' in html
    assert '<meta property="og:description" content="Primer post del blog">' in html
    assert '<meta property="og:url" content="https://misitio.com/mi-primera-entrada/">' in html
    assert '<meta property="og:site_name" content="JAZCREAM">' in html
    assert '<meta property="article:published_time" content="2026-10-13T10:00:00Z">' in html
    assert '<meta property="article:section" content="Tecnología">' in html
    assert '<meta name="twitter:card" content="summary">' in html
    assert '<time datetime="2026-10-13T10:00:00Z">13 oct 2026</time>' in html

    match = re.search(
        r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL
    )
    assert match is not None
    ld = json.loads(match.group(1))
    assert ld["@type"] == "BlogPosting"
    assert ld["headline"] == "Mi primera entrada"
    assert ld["description"] == "Primer post del blog"
    assert ld["datePublished"] == "2026-10-13T10:00:00Z"
    assert ld["mainEntityOfPage"] == "https://misitio.com/mi-primera-entrada/"
    assert ld["articleSection"] == "Tecnología"
    assert ld["author"] == {"@type": "Person", "name": "Admin Demo"}


def test_single_h1_and_header_levels(settings: Settings) -> None:
    renderer = JinjaPageRenderer(settings)
    snapshot = PageSnapshot.model_validate(_sample_payload())
    html = renderer.render_page(snapshot)

    h1_matches = re.findall(r"<h1>(.*?)</h1>", html)
    assert h1_matches == ["Mi primera entrada"]
    assert "<h2>Bienvenidos al blog</h2>" in html

    with pytest.raises(ValidationError):
        PageSnapshot.model_validate(
            _sample_payload(blocks=[{"type": "header", "level": 1, "text": "No permitido"}])
        )

    with pytest.raises(ValidationError):
        PageSnapshot.model_validate(
            _sample_payload(blocks=[{"type": "header", "level": 5, "text": "No permitido"}])
        )


def test_image_quote_code_and_paragraph_blocks(settings: Settings) -> None:
    renderer = JinjaPageRenderer(settings)
    snapshot = PageSnapshot.model_validate(
        _sample_payload(
            blocks=[
                {"type": "paragraph", "text": "Linea uno\nLinea dos\n\nSegundo parrafo"},
                {
                    "type": "image",
                    "url": "https://misitio.com/img/logo.png",
                    "alt": "Logo del blog",
                },
                {"type": "quote", "text": "Escribir es pensar."},
                {"type": "code", "language": "python", "code": "print('hola')"},
                {"type": "code", "code": "sin lenguaje"},
            ]
        )
    )
    html = renderer.render_page(snapshot)

    assert "<p>Linea uno<br>Linea dos</p>" in html
    assert "<p>Segundo parrafo</p>" in html
    assert '<figure><img src="https://misitio.com/img/logo.png" alt="Logo del blog" loading="lazy"></figure>' in html
    assert "<blockquote><p>Escribir es pensar.</p></blockquote>" in html
    assert '<figure class="code-block">' in html
    assert '<figcaption class="code-lang">Python</figcaption>' in html
    assert '<pre><code class="language-python">print(&#39;hola&#39;)</code></pre>' in html
    assert "<pre><code>sin lenguaje</code></pre>" in html
    # Only the code block with language should emit figcaption
    assert html.count('<figcaption class="code-lang">') == 1


def test_html_and_json_ld_escaping(settings: Settings) -> None:
    renderer = JinjaPageRenderer(settings)
    snapshot = PageSnapshot.model_validate(
        _sample_payload(
            title="Título </script><script>alert(1)</script>",
            author="<script>alert('a')</script>",
            category={"name": "<script>alert('c')</script>", "slug": "seguridad"},
            blocks=[
                {"type": "paragraph", "text": "<script>alert('p')</script>"},
                {
                    "type": "image",
                    "url": "https://misitio.com/img/a.png",
                    "alt": '"><script>alert(2)</script>',
                },
                {
                    "type": "code",
                    "language": "html",
                    "code": "</pre><script>alert(1)</script>",
                },
            ],
        )
    )
    html = renderer.render_page(snapshot)

    assert "<script>alert(" not in html
    assert "</pre><script>" not in html
    assert "&lt;/pre&gt;&lt;script&gt;alert(1)&lt;/script&gt;" in html
    assert "&lt;script&gt;alert(&#39;p&#39;)&lt;/script&gt;" in html

    # JSON-LD must not contain raw </script>
    ld_scripts = re.findall(
        r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL
    )
    assert len(ld_scripts) == 1
    assert "</script>" not in ld_scripts[0]
    ld = json.loads(ld_scripts[0])
    assert ld["headline"] == "Título </script><script>alert(1)</script>"


@pytest.mark.parametrize(
    "mime",
    ["png", "jpeg", "jpg", "webp", "gif"],
)
def test_image_accepts_valid_data_uri_and_renders_img(
    settings: Settings, mime: str
) -> None:
    data_url = f"data:image/{mime};base64,iVBORw0KGgo="
    renderer = JinjaPageRenderer(settings)
    snapshot = PageSnapshot.model_validate(
        _sample_payload(
            blocks=[{"type": "image", "url": data_url, "alt": f"Imagen {mime}"}]
        )
    )
    html = renderer.render_page(snapshot)
    assert f'<img src="{data_url}" alt="Imagen {mime}" loading="lazy">' in html


@pytest.mark.parametrize(
    "bad_url",
    [
        "http://misitio.com/img/logo.png",
        "javascript:alert(1)",
        "",
        "https://",
        "data:text/html;base64,PHNjcmlwdD5hbGVydCgxKTwvc2NyaXB0Pg==",
        "data:image/svg+xml;base64,PHN2Zz48c2NyaXB0PmFsZXJ0KDEpPC9zY3JpcHQ+PC9zdmc+",
        "data:image/png;base64," + ("A" * 2_800_000),
    ],
)
def test_image_rejects_invalid_urls(bad_url: str) -> None:
    with pytest.raises(ValidationError):
        PageSnapshot.model_validate(
            _sample_payload(
                blocks=[{"type": "image", "url": bad_url, "alt": "invalida"}]
            )
        )


def test_code_block_language_fallback_and_without_language(settings: Settings) -> None:
    renderer = JinjaPageRenderer(settings)
    snapshot = PageSnapshot.model_validate(
        _sample_payload(
            blocks=[
                {"type": "code", "language": "elixir", "code": "IO.puts(:ok)"},
                {"type": "code", "code": "plain text"},
            ]
        )
    )
    html = renderer.render_page(snapshot)

    assert '<figcaption class="code-lang">elixir</figcaption>' in html
    assert '<pre><code class="language-elixir">IO.puts(:ok)</code></pre>' in html
    assert "<pre><code>plain text</code></pre>" in html
    assert html.count("<figcaption") == 1


def test_block_order_and_deterministic_render(settings: Settings) -> None:
    renderer = JinjaPageRenderer(settings)
    snapshot = PageSnapshot.model_validate(
        _sample_payload(
            blocks=[
                {"type": "paragraph", "text": "PRIMERO"},
                {"type": "quote", "text": "SEGUNDO"},
                {"type": "header", "level": 3, "text": "TERCERO"},
            ]
        )
    )

    html1 = renderer.render_page(snapshot)
    html2 = renderer.render_page(snapshot)
    assert html1 == html2

    pos1 = html1.index("PRIMERO")
    pos2 = html1.index("SEGUNDO")
    pos3 = html1.index("TERCERO")
    assert pos1 < pos2 < pos3


def test_theme_validation_and_defaults(settings: Settings) -> None:
    with pytest.raises(ValidationError):
        PageSnapshot.model_validate(
            _sample_payload(
                template={
                    "theme": {"accent": "red; background:url(javascript:alert(1))"}
                }
            )
        )

    payload = _sample_payload()
    del payload["template"]
    snapshot = PageSnapshot.model_validate(payload)
    renderer = JinjaPageRenderer(settings)
    html = renderer.render_page(snapshot)

    assert "--accent: #4f35d2;" in html
    assert "--secondary: #4f35d2;" in html
    assert "--max-width: 760px;" in html
    assert "--text-align: left;" in html
    assert "system-ui" in html
    assert '<article class="article-content">' in html
    assert ".article-content img { border-radius: 0.6rem; }" in html
    assert ".article-content blockquote { padding-left: 1rem; border-left: 3px solid var(--secondary); }" in html
    assert ".article-content pre { background: #f6f7fb; border: 1px solid #dfe3ec; color: #1d2433; }" in html


def test_extended_theme_tokens_render_and_validate(settings: Settings) -> None:
    renderer = JinjaPageRenderer(settings)
    snapshot = PageSnapshot.model_validate(
        _sample_payload(
            template={
                "regions": ["site_header", "article_header", "content", "site_footer"],
                "theme": {
                    "font": "classic",
                    "accent": "#112233",
                    "secondary_color": "#aa5500",
                    "max_width": "wide",
                    "text_align": "justify",
                    "image_shape": "framed",
                    "quote_style": "editorial",
                    "code_style": "dark",
                },
            }
        )
    )
    html = renderer.render_page(snapshot)

    assert '"Palatino Linotype", "Book Antiqua", Palatino, "Times New Roman", serif' in html
    assert "--accent: #112233;" in html
    assert "--secondary: #aa5500;" in html
    assert "--max-width: 960px;" in html
    assert "--text-align: justify;" in html
    assert "box-shadow: 0 2px 10px rgba(29, 36, 51, 0.06);" in html
    assert "border-top: 2px solid var(--secondary);" in html
    assert ".article-content pre { background: #181d29; border: 0; color: #eef1f8; }" in html
    assert html == renderer.render_page(snapshot)

    with pytest.raises(ValidationError):
        PageSnapshot.model_validate(
            _sample_payload(template={"theme": {"secondary_color": "orange"}})
        )

    with pytest.raises(ValidationError):
        PageSnapshot.model_validate(
            _sample_payload(template={"theme": {"image_shape": "hexagon"}})
        )


def test_metrics_beacon_helper_and_safety() -> None:
    assert (
        build_metrics_script_tag(
            "http://127.0.0.1:8002/v1/beacon.js",
            "pk_blog_dev_123456",
            slug="mi-primera-entrada",
        )
        == '<script defer src="http://127.0.0.1:8002/v1/beacon.js" '
        'data-key="pk_blog_dev_123456" data-slug="mi-primera-entrada"></script>'
    )
    assert (
        build_metrics_script_tag(
            "https://metrics.misitio.com/v1/beacon.js",
            "pk_blog_prod_999",
        )
        == '<script defer src="https://metrics.misitio.com/v1/beacon.js" '
        'data-key="pk_blog_prod_999"></script>'
    )
    assert (
        build_metrics_script_tag(
            "https://metrics.misitio.com/v1/beacon.js",
            "pk_blog_prod_999",
            slug="   ",
        )
        == '<script defer src="https://metrics.misitio.com/v1/beacon.js" '
        'data-key="pk_blog_prod_999"></script>'
    )

    # Optionality: missing or whitespace-only values omit tag cleanly
    assert build_metrics_script_tag("", "pk_blog_dev_123456") == ""
    assert build_metrics_script_tag("http://127.0.0.1:8002/v1/beacon.js", "") == ""
    assert build_metrics_script_tag("   ", "   ") == ""
    assert build_metrics_script_tag(None, None) == ""

    # Unsafe schemes rejected
    assert resolve_metrics_beacon("javascript:alert(1)", "pk_key") is None
    assert resolve_metrics_beacon("data:text/javascript,alert(1)", "pk_key") is None
    assert resolve_metrics_beacon("//evil.example/beacon.js", "pk_key") is None

    # Special characters escaped
    escaped = build_metrics_script_tag(
        'https://metrics.misitio.com/v1/beacon.js?a=1&b="x"',
        'pk_"<script>',
        slug='slug-"1',
    )
    assert "&quot;" in escaped
    assert "&lt;script&gt;" in escaped
    assert "<script>" not in escaped


def test_page_renderer_metrics_beacon_static_vs_preview_and_article_wrapper(
    settings: Settings,
) -> None:
    metrics_settings = replace(
        settings,
        metrics_beacon_url="http://127.0.0.1:8002/v1/beacon.js",
        metrics_site_key="pk_blog_dev_123456",
    )
    renderer = JinjaPageRenderer(metrics_settings)
    snapshot = PageSnapshot.model_validate(_sample_payload())

    static_html = renderer.render_page(snapshot, include_metrics=True)
    expected_tag = (
        '<script defer src="http://127.0.0.1:8002/v1/beacon.js" '
        'data-key="pk_blog_dev_123456" data-slug="mi-primera-entrada"></script>'
    )
    assert expected_tag in static_html
    assert static_html.index(expected_tag) < static_html.index("</head>")

    # Scroll measurement target: article body wrapped in <article class="article-content">, footer outside
    assert '<article class="article-content">' in static_html
    assert static_html.index("</article>") < static_html.index('<footer class="site-footer">')

    # Preview (default and explicit False) must never include the beacon
    preview_default = renderer.render_page(snapshot)
    preview_explicit = renderer.render_page(snapshot, include_metrics=False)
    assert preview_default == preview_explicit
    assert "beacon.js" not in preview_explicit
    assert "data-key=" not in preview_explicit
    assert "data-slug=" not in preview_explicit

    # Partial env configuration omits beacon cleanly
    only_url = JinjaPageRenderer(replace(metrics_settings, metrics_site_key=""))
    only_key = JinjaPageRenderer(replace(metrics_settings, metrics_beacon_url=""))
    assert "beacon.js" not in only_url.render_page(snapshot, include_metrics=True)
    assert "data-key=" not in only_key.render_page(snapshot, include_metrics=True)


def test_page_renderer_unifies_topbar_dark_light_theme_back_link_and_landing_footer(
    settings: Settings,
) -> None:
    renderer = JinjaPageRenderer(settings)
    snapshot = PageSnapshot.model_validate(_sample_payload())
    html = renderer.render_page(snapshot)

    assert '<header class="topbar">' in html
    assert 'id="theme-toggle"' in html
    assert '[data-theme="dark"]' in html
    assert '[data-theme="light"]' in html
    assert "localStorage.getItem('blog-theme')" in html
    assert 'href="/"' in html
    assert "Volver a publicaciones" in html
    assert 'href="/landing/"' in html
    assert "Universidad politécnica de Chiapas" in html
    assert 'href="https://github.com/intjaviZ"' in html
    assert 'href="mailto:elbuenjavizarate@gmail.com"' in html
