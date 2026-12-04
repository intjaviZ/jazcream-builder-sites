from __future__ import annotations

import json
from typing import Any, Protocol

from app.core.config import Settings
from app.renderers.metrics import resolve_metrics_beacon
from app.renderers.page_renderer import (
    create_jinja_environment,
    format_iso_utc,
)
from app.schemas.landing import LandingSnapshot, RenderLandingRequest


def resolve_asset_url(url: str | None, asset_base_url: str | None) -> str | None:
    if not url:
        return None
    if url.startswith("assets/") and asset_base_url:
        return f"{asset_base_url.rstrip('/')}/{url}"
    return url


def _split_lines(text: str) -> list[str]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    return normalized.split("\n")


def build_landing_json_ld(
    snapshot: LandingSnapshot | RenderLandingRequest,
    canonical_url: str,
) -> str:
    payload: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "ProfilePage",
        "name": snapshot.h1,
        "description": snapshot.meta_description,
        "url": canonical_url,
    }
    if snapshot.updated_at is not None:
        payload["dateModified"] = format_iso_utc(snapshot.updated_at)

    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return serialized.replace("<", "\\u003c")


class LandingRenderer(Protocol):
    def render_landing(
        self,
        snapshot: LandingSnapshot | RenderLandingRequest,
        *,
        include_metrics: bool = False,
        asset_base_url: str | None = None,
    ) -> str: ...


class JinjaLandingRenderer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._env = create_jinja_environment()
        self._template = self._env.get_template("landing.html.j2")

    def render_landing(
        self,
        snapshot: LandingSnapshot | RenderLandingRequest,
        *,
        include_metrics: bool = False,
        asset_base_url: str | None = None,
    ) -> str:
        canonical_url = (
            f"{self._settings.site_base_url}/{self._settings.landing_dir_name}/"
        )
        json_ld = build_landing_json_ld(snapshot, canonical_url)
        metrics_beacon = (
            resolve_metrics_beacon(
                self._settings.metrics_beacon_url,
                self._settings.metrics_landing_site_key,
            )
            if include_metrics
            else None
        )

        resolved_avatar_url = resolve_asset_url(
            snapshot.avatar_image_url,
            asset_base_url,
        )
        prepared_hero_segments = [
            {
                "lines": _split_lines(seg.text),
                "accent": seg.accent,
            }
            for seg in snapshot.hero_segments
        ]
        prepared_paragraphs = [_split_lines(p) for p in snapshot.about_paragraphs]
        prepared_tools = [
            {
                "name": tool.name,
                "image_url": resolve_asset_url(tool.image_url, asset_base_url),
            }
            for tool in snapshot.tools
        ]
        prepared_presentations = [
            {
                "name": pres.name,
                "event_type": pres.event_type,
                "description_lines": _split_lines(pres.description),
                "image_url": resolve_asset_url(pres.image_url, asset_base_url),
            }
            for pres in snapshot.presentations
        ]
        prepared_experiences = [
            {
                "title": exp.title,
                "project_url": exp.project_url,
                "year": exp.year,
                "description_lines": _split_lines(exp.description),
                "technologies": list(exp.technologies),
            }
            for exp in snapshot.experiences
        ]

        return self._template.render(
            site_name=self._settings.site_name,
            site_lang=self._settings.site_lang,
            canonical_url=canonical_url,
            hero_name=snapshot.hero_name,
            h1=snapshot.h1,
            meta_description=snapshot.meta_description,
            avatar_image_url=resolved_avatar_url,
            hero_segments=prepared_hero_segments,
            hero_primary_cta=snapshot.hero_primary_cta,
            hero_secondary_cta=snapshot.hero_secondary_cta,
            about_paragraphs=prepared_paragraphs,
            tools=prepared_tools,
            experiences=prepared_experiences,
            presentations=prepared_presentations,
            json_ld=json_ld,
            metrics_beacon=metrics_beacon,
        )
