from __future__ import annotations

from dataclasses import replace
from typing import Any

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app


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


def test_put_new_returns_201_and_second_put_returns_200(
    client: TestClient, settings: Settings
) -> None:
    payload = _sample_payload()

    first = client.put("/api/v1/pages/mi-primera-entrada", json=payload)
    assert first.status_code == 201
    body1 = first.json()
    assert body1["slug"] == "mi-primera-entrada"
    assert body1["public_url"] == "https://misitio.com/mi-primera-entrada/"
    assert len(body1["checksum_sha256"]) == 64
    assert body1["created"] is True
    assert (settings.output_dir / "mi-primera-entrada" / "index.html").exists()
    assert (settings.output_dir / "index.html").exists()
    assert (settings.output_dir / "sitemap.xml").exists()
    assert (settings.output_dir / "robots.txt").exists()

    second = client.put("/api/v1/pages/mi-primera-entrada", json=payload)
    assert second.status_code == 200
    body2 = second.json()
    assert body2["created"] is False
    assert body2["checksum_sha256"] == body1["checksum_sha256"]

    # GET returns persisted metadata
    meta_resp = client.get("/api/v1/pages/mi-primera-entrada")
    assert meta_resp.status_code == 200
    assert meta_resp.json()["title"] == "Mi primera entrada"
    assert meta_resp.json()["checksum_sha256"] == body1["checksum_sha256"]


def test_slug_mismatch_and_invalid_block_types_return_400_error_format(
    client: TestClient,
) -> None:
    # Path slug != body slug
    mismatch = client.put(
        "/api/v1/pages/otro-slug",
        json=_sample_payload(slug="mi-primera-entrada"),
    )
    assert mismatch.status_code == 400
    err_body = mismatch.json()
    assert err_body["error"]["code"] == "VALIDATION_ERROR"
    assert any(d["field"] == "slug" for d in err_body["error"]["details"])

    # Unsupported block type 'list' -> field is blocks.0.type
    list_block = client.put(
        "/api/v1/pages/mi-primera-entrada",
        json=_sample_payload(blocks=[{"type": "list", "items": ["a", "b"]}]),
    )
    assert list_block.status_code == 400
    list_err = list_block.json()
    assert list_err["error"]["code"] == "VALIDATION_ERROR"
    assert any(d["field"] == "blocks.0.type" for d in list_err["error"]["details"])

    # Image with http:// -> field is blocks.2.url
    bad_img = client.put(
        "/api/v1/pages/mi-primera-entrada",
        json=_sample_payload(
            blocks=[
                {"type": "paragraph", "text": "uno"},
                {"type": "paragraph", "text": "dos"},
                {"type": "image", "url": "http://inseguro.com/a.png", "alt": "x"},
            ]
        ),
    )
    assert bad_img.status_code == 400
    img_err = bad_img.json()
    assert img_err["error"]["code"] == "VALIDATION_ERROR"
    assert any(d["field"] == "blocks.2.url" for d in img_err["error"]["details"])


def test_post_render_returns_html_and_writes_no_files(
    client: TestClient, settings: Settings
) -> None:
    payload = _sample_payload()
    del payload["slug"]
    del payload["published_at"]

    resp = client.post("/api/v1/render", json=payload)
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/html")
    assert "<!doctype html>" in resp.text
    assert "<h1>Mi primera entrada</h1>" in resp.text
    assert "https://misitio.com/preview/" in resp.text

    # No files created on disk
    assert not settings.output_dir.exists()
    assert not settings.data_dir.exists()


def test_post_render_allows_reserved_slug(
    client: TestClient, settings: Settings
) -> None:
    payload = _sample_payload(slug="index")
    resp = client.post("/api/v1/render", json=payload)
    assert resp.status_code == 200
    assert not settings.output_dir.exists()


def test_get_nonexistent_page_returns_404(client: TestClient) -> None:
    resp = client.get("/api/v1/pages/no-existe")
    assert resp.status_code == 404
    body = resp.json()
    assert body["error"]["code"] == "NOT_FOUND"
    assert body["error"]["details"] == []


def test_delete_nonexistent_returns_204_and_invalid_slug_returns_400(
    client: TestClient,
) -> None:
    resp = client.delete("/api/v1/pages/no-existe")
    assert resp.status_code == 204
    assert resp.text == ""

    bad = client.delete("/api/v1/pages/api")
    assert bad.status_code == 400
    assert bad.json()["error"]["code"] == "VALIDATION_ERROR"


def test_api_accepts_data_uri_image_and_extended_theme_deterministically(
    client: TestClient, settings: Settings
) -> None:
    data_uri = "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII="
    payload = _sample_payload(
        slug="entrada-nocode",
        template={
            "regions": ["site_header", "article_header", "content", "site_footer"],
            "theme": {
                "font": "classic",
                "accent": "#224488",
                "secondary_color": "#aa5500",
                "max_width": "narrow",
                "text_align": "justify",
                "image_shape": "framed",
                "quote_style": "editorial",
                "code_style": "dark",
            },
        },
        blocks=[
            {"type": "image", "url": data_uri, "alt": "Pixel PNG"},
            {"type": "quote", "text": "Cita editorial."},
            {"type": "code", "language": "python", "code": "print('hola')"},
        ],
    )

    render_resp = client.post("/api/v1/render", json=payload)
    assert render_resp.status_code == 200
    assert f'src="{data_uri}"' in render_resp.text
    assert '<figcaption class="code-lang">Python</figcaption>' in render_resp.text
    assert "--secondary: #aa5500;" in render_resp.text
    assert "--text-align: justify;" in render_resp.text
    assert not settings.output_dir.exists()

    put1 = client.put("/api/v1/pages/entrada-nocode", json=payload)
    assert put1.status_code == 201
    put2 = client.put("/api/v1/pages/entrada-nocode", json=payload)
    assert put2.status_code == 200
    assert put1.json()["checksum_sha256"] == put2.json()["checksum_sha256"]

    saved_html = (settings.output_dir / "entrada-nocode" / "index.html").read_text(
        encoding="utf-8"
    )
    assert f'src="{data_uri}"' in saved_html
    assert '<figure class="code-block">' in saved_html
    assert ".article-content pre { background: #181d29; border: 0; color: #eef1f8; }" in saved_html


def test_api_rejects_unsafe_image_urls_and_invalid_theme_tokens(
    client: TestClient,
) -> None:
    invalid_urls = [
        "http://inseguro.com/img.png",
        "javascript:alert(1)",
        "data:text/html;base64,PHNjcmlwdD48L3NjcmlwdD4=",
        "data:image/svg+xml;base64,PHN2Zz48L3N2Zz4=",
        "",
        "data:image/png;base64," + ("A" * 2_800_000),
    ]
    for bad_url in invalid_urls:
        resp = client.put(
            "/api/v1/pages/mi-primera-entrada",
            json=_sample_payload(
                blocks=[
                    {"type": "paragraph", "text": "intro"},
                    {"type": "image", "url": bad_url, "alt": "bad"},
                ]
            ),
        )
        assert resp.status_code == 400
        err = resp.json()
        assert err["error"]["code"] == "VALIDATION_ERROR"
        assert any(d["field"] == "blocks.1.url" for d in err["error"]["details"])

    bad_secondary = client.post(
        "/api/v1/render",
        json=_sample_payload(template={"theme": {"secondary_color": "#xyz123"}}),
    )
    assert bad_secondary.status_code == 400
    assert bad_secondary.json()["error"]["code"] == "VALIDATION_ERROR"

    bad_quote_style = client.post(
        "/api/v1/render",
        json=_sample_payload(template={"theme": {"quote_style": "neon"}}),
    )
    assert bad_quote_style.status_code == 400
    assert bad_quote_style.json()["error"]["code"] == "VALIDATION_ERROR"


def test_api_injects_metrics_beacon_only_in_static_publish_never_in_render(
    settings: Settings,
) -> None:
    metrics_settings = replace(
        settings,
        metrics_beacon_url="http://127.0.0.1:8002/v1/beacon.js",
        metrics_site_key="pk_blog_dev_123456",
    )
    metrics_client = TestClient(create_app(settings=metrics_settings))
    payload = _sample_payload()

    # 1. POST /api/v1/render must NEVER include the metrics beacon and writes no files
    preview_resp = metrics_client.post("/api/v1/render", json=payload)
    assert preview_resp.status_code == 200
    assert "beacon.js" not in preview_resp.text
    assert "pk_blog_dev_123456" not in preview_resp.text
    assert "data-slug=" not in preview_resp.text
    assert not metrics_settings.output_dir.exists()

    # 2. PUT /api/v1/pages/{slug} injects beacon in article (with data-slug), index, and category
    put1 = metrics_client.put("/api/v1/pages/mi-primera-entrada", json=payload)
    assert put1.status_code == 201
    put2 = metrics_client.put("/api/v1/pages/mi-primera-entrada", json=payload)
    assert put2.status_code == 200
    assert put1.json()["checksum_sha256"] == put2.json()["checksum_sha256"]

    article_html = (
        metrics_settings.output_dir / "mi-primera-entrada" / "index.html"
    ).read_text(encoding="utf-8")
    assert (
        '<script defer src="http://127.0.0.1:8002/v1/beacon.js" '
        'data-key="pk_blog_dev_123456" data-slug="mi-primera-entrada"></script>'
    ) in article_html

    index_html = (metrics_settings.output_dir / "index.html").read_text(encoding="utf-8")
    assert (
        '<script defer src="http://127.0.0.1:8002/v1/beacon.js" '
        'data-key="pk_blog_dev_123456"></script>'
    ) in index_html
    assert "data-slug=" not in index_html

    category_html = (
        metrics_settings.output_dir / "categoria" / "tecnologia" / "index.html"
    ).read_text(encoding="utf-8")
    assert (
        '<script defer src="http://127.0.0.1:8002/v1/beacon.js" '
        'data-key="pk_blog_dev_123456"></script>'
    ) in category_html
    assert "data-slug=" not in category_html

    # 3. Payload cannot override metrics settings (extra="forbid")
    forged = metrics_client.put(
        "/api/v1/pages/mi-primera-entrada",
        json=_sample_payload(metrics_beacon_url="https://evil.example/b.js"),
    )
    assert forged.status_code == 400
    assert forged.json()["error"]["code"] == "VALIDATION_ERROR"
