from __future__ import annotations

import json
import re
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.renderers.landing_renderer import resolve_asset_url


def _sample_landing_payload(**overrides: Any) -> dict[str, Any]:
    payload: dict[str, Any] = {
        "hero_name": "Javier Zárate",
        "h1": "Desarrollador multiplataforma",
        "avatar_image_url": "assets/yo-a1b2c3d4.jpg",
        "meta_description": "Portafolio, experiencia, herramientas y presentaciones de Javier.",
        "hero_segments": [
            {"text": "Soy Ingeniero en ", "accent": False},
            {"text": "Tecnologías de la información", "accent": True},
            {"text": ".", "accent": False},
        ],
        "hero_primary_cta": {
            "label": "Proyectos",
            "target_type": "section",
            "target": "#proyectos",
        },
        "hero_secondary_cta": {
            "label": "Github",
            "target_type": "external",
            "target": "https://github.com/intjaviZ",
        },
        "about_paragraphs": [
            "Soy desarrollador enfocado en backend, APIs y sistemas distribuidos.",
            "Me apasiona construir herramientas limpias y compartir conocimiento.",
        ],
        "tools": [
            {"name": "Python", "image_url": "assets/python-a1b2c3d4.webp"},
            {"name": "Docker", "image_url": "https://cdn.ejemplo.com/docker.svg"},
        ],
        "experiences": [
            {
                "title": "CMS Headless Distribuido",
                "project_url": "https://github.com/intjaviZ/core-api",
                "year": "2026",
                "description": "Sistema CMS compuesto por Core API, generador estático y motor de métricas.",
                "technologies": ["FastAPI", "PostgreSQL", "GraphQL", "MongoDB"],
            }
        ],
        "presentations": [
            {
                "name": "Arquitectura Hexagonal en FastAPI",
                "event_type": "Conferencia",
                "description": "Cómo desacoplar puertos y adaptadores en servicios Python reales.",
                "image_url": "assets/fastapi-talk-e5f6g7h8.jpg",
            }
        ],
        "updated_at": "2026-12-03T12:00:00Z",
    }
    payload.update(overrides)
    return payload


def test_resolve_asset_url_helper_behavior() -> None:
    assert resolve_asset_url(None, "http://127.0.0.1:8000/api/v1/public/landing") is None
    assert resolve_asset_url("", "http://127.0.0.1:8000/api/v1/public/landing") is None
    assert (
        resolve_asset_url(
            "assets/yo-a1b2c3d4.jpg",
            "http://127.0.0.1:8000/api/v1/public/landing",
        )
        == "http://127.0.0.1:8000/api/v1/public/landing/assets/yo-a1b2c3d4.jpg"
    )
    assert (
        resolve_asset_url(
            "assets/yo-a1b2c3d4.jpg",
            "http://127.0.0.1:8000/api/v1/public/landing/",
        )
        == "http://127.0.0.1:8000/api/v1/public/landing/assets/yo-a1b2c3d4.jpg"
    )
    assert resolve_asset_url("assets/yo-a1b2c3d4.jpg", None) == "assets/yo-a1b2c3d4.jpg"
    assert (
        resolve_asset_url(
            "https://cdn.ejemplo.com/docker.svg",
            "http://127.0.0.1:8000/api/v1/public/landing",
        )
        == "https://cdn.ejemplo.com/docker.svg"
    )


def test_landing_visual_fidelity_navbar_hero_carousel_and_footer(
    client: TestClient,
) -> None:
    payload = _sample_landing_payload(
        hero_primary_cta={
            "label": "Ver proyectos",
            "target_type": "section",
            "target": "#proyectos",
        },
        hero_secondary_cta={
            "label": "Mi GitHub",
            "target_type": "external",
            "target": "https://github.com/intjaviZ",
        },
    )
    resp = client.post("/api/v1/landing/render", json=payload)
    assert resp.status_code == 200
    html = resp.text

    # Head title and Google Font Instrument Sans
    assert "<title>Javier Zárate | Desarrollador multiplataforma</title>" in html
    assert "Instrument+Sans:wght@400;500;600;700" in html

    # Exact NavBar with JAZ logo linking back to blog home, theme toggle, and original menu
    assert '<a class="nav__brand" href="/"' in html
    assert '<div class="nav__logo"><p>JAZ</p></div>' in html
    assert 'id="theme-toggle"' in html
    assert '[data-theme="dark"]' in html
    assert "localStorage.getItem('blog-theme')" in html
    assert '<ul class="nav__menu" id="menu">' in html
    assert '<li><a href="#inicio">Inicio</a></li>' in html
    assert '<li><a href="#sobre-mi">Sobre mí</a></li>' in html
    assert '<li><a href="#proyectos">Experiencia</a></li>' in html
    assert '<li><a href="#presentaciones">Presentaciones</a></li>' in html

    # Hero photo, hero_name <h2>, h1, and both configurable CTAs
    assert '<div class="hero__photo">' in html
    assert '<img width="300" src="assets/yo-a1b2c3d4.jpg" alt="Javier Zárate">' in html
    assert "<h2>Javier Zárate</h2>" in html
    assert "<h1>Desarrollador multiplataforma</h1>" in html
    assert re.search(
        r'<a class="btn btn--ghost"[^>]*href="https://github\.com/intjaviZ"[^>]*>\s*<span>Mi GitHub</span>\s*</a>',
        html,
    )
    assert re.search(
        r'<a class="btn btn--solid"[^>]*href="#proyectos"[^>]*>\s*<span>Ver proyectos</span>\s*</a>',
        html,
    )

    # Tools carousel structure and defensive main.js guard
    assert '<div class="tools" id="herramientas">' in html
    assert '<div class="carousel">' in html
    assert "carousel__btn--prev" in html
    assert "carousel__viewport" in html
    assert "carousel__track" in html
    assert "carousel__btn--next" in html
    assert "if (carousel && track && items.length > 0)" in html

    # Exact footer with id="contacto" and Universidad politécnica de Chiapas
    assert '<footer class="footer" id="contacto">' in html
    assert '<p class="footer__name">Universidad politécnica de Chiapas</p>' in html
    assert 'href="https://github.com/intjaviZ"' in html
    assert 'href="mailto:elbuenjavizarate@gmail.com"' in html
    assert '<span class="footer__copy"></span>' in html


def test_landing_render_asset_base_url_prefixes_all_three_asset_locations(
    client: TestClient,
) -> None:
    payload = _sample_landing_payload()
    resp = client.post(
        "/api/v1/landing/render",
        params={"asset_base_url": "http://127.0.0.1:8000/api/v1/public/landing"},
        json=payload,
    )
    assert resp.status_code == 200
    html = resp.text

    # 1. avatar_image_url prefixed
    assert (
        'src="http://127.0.0.1:8000/api/v1/public/landing/assets/yo-a1b2c3d4.jpg"'
        in html
    )
    # 2. tools[].image_url prefixed
    assert (
        'src="http://127.0.0.1:8000/api/v1/public/landing/assets/python-a1b2c3d4.webp"'
        in html
    )
    # 3. presentations[].image_url prefixed
    assert (
        'src="http://127.0.0.1:8000/api/v1/public/landing/assets/fastapi-talk-e5f6g7h8.jpg"'
        in html
    )
    # External https:// URL is NOT altered
    assert 'src="https://cdn.ejemplo.com/docker.svg"' in html

    # Trailing slash on asset_base_url does not produce double slashes
    resp_slash = client.post(
        "/api/v1/landing/render",
        params={"asset_base_url": "http://127.0.0.1:8000/api/v1/public/landing/"},
        json=payload,
    )
    assert resp_slash.status_code == 200
    assert (
        'src="http://127.0.0.1:8000/api/v1/public/landing/assets/yo-a1b2c3d4.jpg"'
        in resp_slash.text
    )
    assert "//assets/" not in resp_slash.text

    # Invalid asset_base_url rejected with 400 VALIDATION_ERROR
    for bad_url in ("javascript:alert(1)", "/relative/path", "ftp://host/assets"):
        bad_base = client.post(
            "/api/v1/landing/render",
            params={"asset_base_url": bad_url},
            json=payload,
        )
        assert bad_base.status_code == 400
        assert bad_base.json()["error"]["code"] == "VALIDATION_ERROR"


def test_landing_put_writes_relative_asset_paths_to_dist(
    client: TestClient,
    settings: Settings,
) -> None:
    resp = client.put("/api/v1/landing", json=_sample_landing_payload())
    assert resp.status_code == 201

    html = (settings.output_dir / "landing" / "index.html").read_text(encoding="utf-8")
    assert 'src="assets/yo-a1b2c3d4.jpg"' in html
    assert 'src="assets/python-a1b2c3d4.webp"' in html
    assert 'src="assets/fastapi-talk-e5f6g7h8.jpg"' in html
    assert 'src="https://cdn.ejemplo.com/docker.svg"' in html
    assert "/api/v1/public/landing/assets/" not in html


@pytest.mark.parametrize(
    ("cta_field", "bad_cta"),
    [
        (
            "hero_primary_cta",
            {"label": "Ir", "target_type": "section", "target": "#no-existe"},
        ),
        (
            "hero_secondary_cta",
            {"label": "XSS", "target_type": "external", "target": "javascript:alert(1)"},
        ),
        (
            "hero_secondary_cta",
            {"label": "Inseguro", "target_type": "external", "target": "http://example.com"},
        ),
        (
            "hero_secondary_cta",
            {"label": "Espacio", "target_type": "external", "target": "https://example.com/a b"},
        ),
        (
            "hero_primary_cta",
            {"label": "   ", "target_type": "section", "target": "#proyectos"},
        ),
        (
            "hero_primary_cta",
            {"label": "x" * 41, "target_type": "section", "target": "#proyectos"},
        ),
        (
            "hero_primary_cta",
            {"label": "Bad", "target_type": "other", "target": "#proyectos"},
        ),
    ],
)
def test_landing_rejects_invalid_hero_ctas(
    client: TestClient,
    cta_field: str,
    bad_cta: dict[str, Any],
) -> None:
    resp = client.put(
        "/api/v1/landing",
        json=_sample_landing_payload(**{cta_field: bad_cta}),
    )
    assert resp.status_code == 400
    assert resp.json()["error"]["code"] == "VALIDATION_ERROR"


def test_landing_cta_target_blank_attributes_by_target_type(
    client: TestClient,
) -> None:
    # Default: secondary is external (target="_blank"), primary is section (no target="_blank")
    resp = client.post("/api/v1/landing/render", json=_sample_landing_payload())
    assert resp.status_code == 200
    html = resp.text

    ghost_match = re.search(r'<a class="btn btn--ghost"[^>]*>', html)
    solid_match = re.search(r'<a class="btn btn--solid"[^>]*>', html)
    assert ghost_match is not None
    assert solid_match is not None

    assert 'href="https://github.com/intjaviZ"' in ghost_match.group(0)
    assert 'target="_blank"' in ghost_match.group(0)
    assert 'rel="noopener noreferrer"' in ghost_match.group(0)

    assert 'href="#proyectos"' in solid_match.group(0)
    assert 'target="_blank"' not in solid_match.group(0)

    # Swapped: primary is mailto external, secondary is section #contacto
    swapped_payload = _sample_landing_payload(
        hero_primary_cta={
            "label": "Correo",
            "target_type": "external",
            "target": "mailto:elbuenjavizarate@gmail.com",
        },
        hero_secondary_cta={
            "label": "Contacto",
            "target_type": "section",
            "target": "#contacto",
        },
    )
    swapped_resp = client.post("/api/v1/landing/render", json=swapped_payload)
    assert swapped_resp.status_code == 200
    swapped_html = swapped_resp.text

    ghost_swapped = re.search(r'<a class="btn btn--ghost"[^>]*>', swapped_html)
    solid_swapped = re.search(r'<a class="btn btn--solid"[^>]*>', swapped_html)
    assert ghost_swapped is not None
    assert solid_swapped is not None

    assert 'href="#contacto"' in ghost_swapped.group(0)
    assert 'target="_blank"' not in ghost_swapped.group(0)

    assert 'href="mailto:elbuenjavizarate@gmail.com"' in solid_swapped.group(0)
    assert 'target="_blank"' in solid_swapped.group(0)
    assert 'rel="noopener noreferrer"' in solid_swapped.group(0)


def test_landing_hero_segments_newlines_avatar_optional_and_defaults(
    client: TestClient,
) -> None:
    # Omit hero_name, avatar_image_url, and CTAs -> defaults apply, no .hero__photo
    minimal = _sample_landing_payload(
        hero_segments=[
            {"text": "Primera línea\nSegunda línea ", "accent": False},
            {"text": "<b>con acento\ny salto</b>", "accent": True},
        ],
        tools=[],
    )
    del minimal["hero_name"]
    del minimal["avatar_image_url"]
    del minimal["hero_primary_cta"]
    del minimal["hero_secondary_cta"]

    resp = client.post("/api/v1/landing/render", json=minimal)
    assert resp.status_code == 200
    html = resp.text

    assert "<h2>Javier Zárate</h2>" in html
    assert '<div class="hero__photo">' not in html
    assert (
        "Primera línea<br>Segunda línea <span>&lt;b&gt;con acento<br>y salto&lt;/b&gt;</span>"
        in html
    )
    assert "<span>Proyectos</span>" in html
    assert "<span>Github</span>" in html

    # Empty string avatar_image_url is accepted and treated as absent
    empty_avatar = client.post(
        "/api/v1/landing/render",
        json=_sample_landing_payload(avatar_image_url=""),
    )
    assert empty_avatar.status_code == 200
    assert '<div class="hero__photo">' not in empty_avatar.text


def test_landing_render_hero_segments_cards_presentations_and_xss_escaping(
    client: TestClient,
    settings: Settings,
) -> None:
    payload = _sample_landing_payload(
        hero_name='Javier <script>alert("name")</script>',
        h1='Javier </script><script>alert("h1")</script>',
        hero_segments=[
            {"text": "Hola ", "accent": False},
            {"text": "<script>alert(1)</script> backend", "accent": True},
        ],
        about_paragraphs=['Texto con <img src=x onerror="alert(2)"> seguro.'],
        experiences=[
            {
                "title": "Proyecto <b>CMS</b>",
                "project_url": "https://github.com/intjaviZ/core-api",
                "year": "2026",
                "description": "Descripción <script>x()</script>",
                "technologies": ["FastAPI", "<SQL>"],
            }
        ],
    )
    del payload["updated_at"]

    resp = client.post("/api/v1/landing/render", json=payload)
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/html")
    html = resp.text

    # Single <h1>
    assert len(re.findall(r"<h1\b", html)) == 1

    # Hero accent span rendered and escaped
    assert "<span>&lt;script&gt;alert(1)&lt;/script&gt; backend</span>" in html
    assert "<script>alert(1)</script>" not in html
    assert '<script>alert("name")</script>' not in html
    assert '<script>alert("h1")</script>' not in html
    assert "<script>x()</script>" not in html
    assert '<img src=x onerror="alert(2)">' not in html

    # JSON-LD does not contain raw </script> and parses cleanly
    ld_match = re.search(
        r'<script type="application/ld\+json">(.*?)</script>', html, re.DOTALL
    )
    assert ld_match is not None
    assert "</script>" not in ld_match.group(1)
    parsed_ld = json.loads(ld_match.group(1))
    assert parsed_ld["name"] == payload["h1"]
    assert parsed_ld["url"] == "https://misitio.com/landing/"

    # Experience card link, year, description, and technologies
    assert (
        '<a href="https://github.com/intjaviZ/core-api" '
        'target="_blank" rel="noopener noreferrer">Proyecto &lt;b&gt;CMS&lt;/b&gt;</a>'
    ) in html
    assert "<span>2026</span>" in html
    assert "<li>FastAPI</li>" in html
    assert "<li>&lt;SQL&gt;</li>" in html

    # Tools and presentations images use loading="lazy" and descriptive alt
    assert '<img src="assets/python-a1b2c3d4.webp" alt="Python" loading="lazy">' in html
    assert '<img src="https://cdn.ejemplo.com/docker.svg" alt="Docker" loading="lazy">' in html
    assert (
        '<img width="300" src="assets/fastapi-talk-e5f6g7h8.jpg" '
        'alt="Arquitectura Hexagonal en FastAPI" loading="lazy">'
    ) in html
    assert "<span>Conferencia</span>" in html

    # Render writes NO files on disk
    assert not settings.output_dir.exists()
    assert not settings.data_dir.exists()


@pytest.mark.parametrize(
    "bad_url",
    [
        "data:image/jpeg;base64,/9j/4AAQSkZJRg==",
        "data:image/png;base64,iVBORw0KGgo=",
        "http://inseguro.example/logo.png",
        "javascript:alert(1)",
        "assets/../secret.png",
        "assets/sub/dir.png",
        "/etc/passwd",
        "",
    ],
)
def test_landing_rejects_invalid_image_urls_in_tools_presentations_and_avatar(
    client: TestClient,
    bad_url: str,
) -> None:
    tool_resp = client.put(
        "/api/v1/landing",
        json=_sample_landing_payload(tools=[{"name": "Malo", "image_url": bad_url}]),
    )
    assert tool_resp.status_code == 400
    assert tool_resp.json()["error"]["code"] == "VALIDATION_ERROR"
    assert any(
        d["field"] == "tools.0.image_url"
        for d in tool_resp.json()["error"]["details"]
    )

    pres_resp = client.post(
        "/api/v1/landing/render",
        json=_sample_landing_payload(
            presentations=[
                {
                    "name": "Charla",
                    "event_type": "Taller",
                    "description": "Desc",
                    "image_url": bad_url,
                }
            ]
        ),
    )
    assert pres_resp.status_code == 400
    assert pres_resp.json()["error"]["code"] == "VALIDATION_ERROR"
    assert any(
        d["field"] == "presentations.0.image_url"
        for d in pres_resp.json()["error"]["details"]
    )

    if bad_url != "":
        avatar_resp = client.put(
            "/api/v1/landing",
            json=_sample_landing_payload(avatar_image_url=bad_url),
        )
        assert avatar_resp.status_code == 400
        assert avatar_resp.json()["error"]["code"] == "VALIDATION_ERROR"
        assert any(
            d["field"] == "avatar_image_url"
            for d in avatar_resp.json()["error"]["details"]
        )


def test_landing_rejects_non_https_project_url_blank_hero_name_and_extra_fields(
    client: TestClient,
) -> None:
    bad_exp = client.put(
        "/api/v1/landing",
        json=_sample_landing_payload(
            experiences=[
                {
                    "title": "App",
                    "project_url": "http://insecure.example/repo",
                    "year": "2026",
                    "description": "Desc",
                    "technologies": ["Python"],
                }
            ]
        ),
    )
    assert bad_exp.status_code == 400
    assert bad_exp.json()["error"]["code"] == "VALIDATION_ERROR"

    blank_name = client.put(
        "/api/v1/landing",
        json=_sample_landing_payload(hero_name="   "),
    )
    assert blank_name.status_code == 400
    assert blank_name.json()["error"]["code"] == "VALIDATION_ERROR"

    forged = client.put(
        "/api/v1/landing",
        json=_sample_landing_payload(extra_field="no-permitido"),
    )
    assert forged.status_code == 400
    assert forged.json()["error"]["code"] == "VALIDATION_ERROR"


def test_landing_metrics_beacon_only_on_put_and_never_uses_blog_key(
    settings: Settings,
) -> None:
    # 1. With ONLY blog metrics key configured (landing key empty) -> landing must NOT inject beacon
    blog_only_settings = replace(
        settings,
        metrics_beacon_url="http://127.0.0.1:8002/v1/beacon.js",
        metrics_site_key="pk_blog_secret_key",
        metrics_landing_site_key="",
    )
    blog_only_client = TestClient(create_app(settings=blog_only_settings))
    put_no_key = blog_only_client.put("/api/v1/landing", json=_sample_landing_payload())
    assert put_no_key.status_code == 201
    html_no_key = (
        blog_only_settings.output_dir / "landing" / "index.html"
    ).read_text(encoding="utf-8")
    assert "beacon.js" not in html_no_key
    assert "pk_blog_secret_key" not in html_no_key

    # 2. With landing key configured -> render has NO beacon, PUT has landing beacon and is deterministic
    landing_metrics_settings = replace(
        settings,
        output_dir=settings.output_dir / "with_metrics",
        data_dir=settings.data_dir / "with_metrics",
        metrics_beacon_url="http://127.0.0.1:8002/v1/beacon.js",
        metrics_site_key="pk_blog_secret_key",
        metrics_landing_site_key="pk_landing_live_999",
    )
    landing_client = TestClient(create_app(settings=landing_metrics_settings))
    payload = _sample_landing_payload()

    render_resp = landing_client.post("/api/v1/landing/render", json=payload)
    assert render_resp.status_code == 200
    assert "beacon.js" not in render_resp.text
    assert "pk_landing_live_999" not in render_resp.text
    assert not landing_metrics_settings.output_dir.exists()

    put1 = landing_client.put("/api/v1/landing", json=payload)
    assert put1.status_code == 201
    assert put1.json()["created"] is True

    put2 = landing_client.put("/api/v1/landing", json=payload)
    assert put2.status_code == 200
    assert put2.json()["created"] is False
    assert put2.json()["checksum_sha256"] == put1.json()["checksum_sha256"]

    saved_html = (
        landing_metrics_settings.output_dir / "landing" / "index.html"
    ).read_text(encoding="utf-8")
    assert 'src="http://127.0.0.1:8002/v1/beacon.js"' in saved_html
    assert 'data-key="pk_landing_live_999"' in saved_html
    assert 'data-page-type="landing"' in saved_html
    assert "pk_blog_secret_key" not in saved_html
    # Beacon appears before </body>
    assert saved_html.index('data-page-type="landing"') < saved_html.index("</body>")
