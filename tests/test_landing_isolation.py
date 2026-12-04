from __future__ import annotations

from typing import Any

from fastapi.testclient import TestClient

from app.core.config import Settings


def _blog_payload(slug: str, title: str, cat_slug: str, cat_name: str) -> dict[str, Any]:
    return {
        "slug": slug,
        "title": title,
        "meta_description": f"Resumen de {title}",
        "category": {"name": cat_name, "slug": cat_slug},
        "author": "Autor Blog",
        "published_at": "2026-10-13T10:00:00Z",
        "blocks": [
            {"type": "paragraph", "text": f"Contenido del artículo {title}."}
        ],
    }


def _landing_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "h1": "Javier Zúñiga — Portafolio Exclusivo",
        "meta_description": "Portafolio profesional aislado del blog.",
        "hero_segments": [
            {"text": "Desarrollo ", "accent": False},
            {"text": "arquitecturas web modernas", "accent": True},
            {"text": " enfocadas en rendimiento.", "accent": False},
        ],
        "about_paragraphs": [
            "Soy desarrollador enfocado en backend, APIs y sistemas distribuidos.",
        ],
        "tools": [
            {"name": "Python", "image_url": "assets/python-a1b2c3d4.webp"},
        ],
        "experiences": [
            {
                "title": "CMS Headless Distribuido",
                "project_url": "https://github.com/intjaviZ/core-api",
                "year": "2026",
                "description": "Sistema CMS modular.",
                "technologies": ["FastAPI", "PostgreSQL"],
            }
        ],
        "presentations": [
            {
                "name": "Arquitectura Hexagonal en FastAPI",
                "event_type": "Conferencia",
                "description": "Puertos y adaptadores en Python.",
                "image_url": "assets/fastapi-talk-e5f6g7h8.jpg",
            }
        ],
        "updated_at": "2026-12-03T12:00:00Z",
    }
    payload.update(overrides)
    return payload


def test_landing_is_completely_isolated_from_blog_index_categories_and_meta(
    client: TestClient,
    settings: Settings,
) -> None:
    # Before publishing landing, GET /api/v1/landing returns 404
    missing = client.get("/api/v1/landing")
    assert missing.status_code == 404
    assert missing.json()["error"]["code"] == "NOT_FOUND"

    # Publish 2 blog articles in 2 categories
    post1 = client.put(
        "/api/v1/pages/articulo-uno",
        json=_blog_payload("articulo-uno", "Artículo Uno", "backend", "Backend"),
    )
    assert post1.status_code == 201

    post2 = client.put(
        "/api/v1/pages/articulo-dos",
        json=_blog_payload("articulo-dos", "Artículo Dos", "devops", "DevOps"),
    )
    assert post2.status_code == 201

    # Publish landing page
    landing_resp = client.put("/api/v1/landing", json=_landing_payload())
    assert landing_resp.status_code == 201
    landing_body = landing_resp.json()
    assert landing_body["public_url"] == "https://misitio.com/landing/"
    assert landing_body["created"] is True
    assert len(landing_body["checksum_sha256"]) == 64

    # Verify disk layout isolation
    assert (settings.output_dir / "landing" / "index.html").is_file()
    assert (settings.data_dir / "landing" / "meta.json").is_file()

    blog_meta_files = sorted(p.name for p in (settings.data_dir / "meta").glob("*.json"))
    assert blog_meta_files == ["articulo-dos.json", "articulo-uno.json"]

    # Blog index and categories must NOT mix landing dynamic content as a blog post,
    # while intentionally exposing the static promotional CTA to /landing/
    index_html = (settings.output_dir / "index.html").read_text(encoding="utf-8")
    assert "Portafolio Exclusivo" not in index_html
    assert 'class="landing-promo"' in index_html
    assert 'href="/landing/"' in index_html
    assert "Artículo Uno" in index_html
    assert "Artículo Dos" in index_html

    post_list_start = index_html.index('<ul class="post-list"')
    post_list_end = index_html.index("</ul>", post_list_start)
    post_list_html = index_html[post_list_start:post_list_end]
    assert "/landing/" not in post_list_html

    for cat_slug in ("backend", "devops"):
        cat_html = (
            settings.output_dir / "categoria" / cat_slug / "index.html"
        ).read_text(encoding="utf-8")
        assert "Portafolio Exclusivo" not in cat_html
        assert 'class="landing-promo"' in cat_html
        cat_list_start = cat_html.index('<ul class="post-list"')
        cat_list_end = cat_html.index("</ul>", cat_list_start)
        assert "/landing/" not in cat_html[cat_list_start:cat_list_end]

    # Publishing/deleting another blog post does not overwrite or remove landing files
    delete_resp = client.delete("/api/v1/pages/articulo-dos")
    assert delete_resp.status_code == 204
    assert (settings.output_dir / "landing" / "index.html").is_file()
    assert (settings.data_dir / "landing" / "meta.json").is_file()

    # GET /api/v1/landing returns persisted metadata
    meta_resp = client.get("/api/v1/landing")
    assert meta_resp.status_code == 200
    meta_json = meta_resp.json()
    assert meta_json["public_url"] == "https://misitio.com/landing/"
    assert meta_json["checksum_sha256"] == landing_body["checksum_sha256"]
    assert meta_json["updated_at"].startswith("2026-12-03T12:00:00")


def test_blog_rejects_reserved_landing_slug_without_touching_landing_files(
    client: TestClient,
    settings: Settings,
) -> None:
    # First publish landing so dist/landing/ exists
    landing_put = client.put("/api/v1/landing", json=_landing_payload())
    assert landing_put.status_code == 201
    original_html = (settings.output_dir / "landing" / "index.html").read_text(
        encoding="utf-8"
    )

    # PUT /api/v1/pages/landing must fail with 400 VALIDATION_ERROR
    put_blog_landing = client.put(
        "/api/v1/pages/landing",
        json=_blog_payload("landing", "Intento colisión", "general", "General"),
    )
    assert put_blog_landing.status_code == 400
    body = put_blog_landing.json()
    assert body["error"]["code"] == "VALIDATION_ERROR"
    assert any(d["field"] == "slug" for d in body["error"]["details"])

    # DELETE and GET on /api/v1/pages/landing must also fail with 400 VALIDATION_ERROR
    del_blog_landing = client.delete("/api/v1/pages/landing")
    assert del_blog_landing.status_code == 400
    assert del_blog_landing.json()["error"]["code"] == "VALIDATION_ERROR"

    get_blog_landing = client.get("/api/v1/pages/landing")
    assert get_blog_landing.status_code == 400
    assert get_blog_landing.json()["error"]["code"] == "VALIDATION_ERROR"

    # Landing HTML remains untouched
    assert (
        settings.output_dir / "landing" / "index.html"
    ).read_text(encoding="utf-8") == original_html
    assert not (settings.data_dir / "meta" / "landing.json").exists()
