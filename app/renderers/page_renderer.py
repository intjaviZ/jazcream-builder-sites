from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Protocol

from jinja2 import Environment, FileSystemLoader

from app.core.config import Settings
from app.renderers.metrics import resolve_metrics_beacon
from app.renderers.theme import resolve_theme_vars
from app.schemas.page import CodeBlock, PageSnapshot, ParagraphBlock

TEMPLATES_DIR = Path(__file__).resolve().parent / "templates"

CODE_LANGUAGE_LABELS: dict[str, str] = {
    "python": "Python",
    "javascript": "JavaScript",
    "js": "JavaScript",
    "typescript": "TypeScript",
    "ts": "TypeScript",
    "sql": "SQL",
    "html": "HTML",
    "css": "CSS",
    "bash": "Bash",
    "sh": "Shell",
    "json": "JSON",
    "yaml": "YAML",
    "yml": "YAML",
    "xml": "XML",
    "c": "C",
    "cpp": "C++",
    "c++": "C++",
    "csharp": "C#",
    "c#": "C#",
    "java": "Java",
    "go": "Go",
    "rust": "Rust",
    "php": "PHP",
    "ruby": "Ruby",
    "kotlin": "Kotlin",
    "swift": "Swift",
    "markdown": "Markdown",
    "md": "Markdown",
}

SPANISH_MONTHS: dict[int, str] = {
    1: "ene",
    2: "feb",
    3: "mar",
    4: "abr",
    5: "may",
    6: "jun",
    7: "jul",
    8: "ago",
    9: "sep",
    10: "oct",
    11: "nov",
    12: "dic",
}


def format_spanish_date(dt: datetime) -> str:
    utc_dt = dt.astimezone(timezone.utc)
    month = SPANISH_MONTHS[utc_dt.month]
    return f"{utc_dt.day} {month} {utc_dt.year}"


def format_iso_utc(dt: datetime) -> str:
    utc_dt = dt.astimezone(timezone.utc)
    return utc_dt.strftime("%Y-%m-%dT%H:%M:%SZ")


def split_paragraph_text(text: str) -> list[list[str]]:
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    raw_paragraphs = normalized.split("\n\n")
    result: list[list[str]] = []
    for paragraph in raw_paragraphs:
        lines = paragraph.split("\n")
        result.append(lines)
    return result


def build_json_ld(snapshot: PageSnapshot, canonical_url: str) -> str:
    payload: dict[str, Any] = {
        "@context": "https://schema.org",
        "@type": "BlogPosting",
        "headline": snapshot.title,
        "description": snapshot.meta_description,
        "datePublished": format_iso_utc(snapshot.published_at),
        "mainEntityOfPage": canonical_url,
        "articleSection": snapshot.category.name,
    }
    if snapshot.author:
        payload["author"] = {
            "@type": "Person",
            "name": snapshot.author,
        }

    serialized = json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
    return serialized.replace("<", "\\u003c")


def create_jinja_environment() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(TEMPLATES_DIR)),
        autoescape=True,
        trim_blocks=True,
        lstrip_blocks=True,
    )


class PageRenderer(Protocol):
    def render_page(
        self,
        snapshot: PageSnapshot,
        *,
        include_metrics: bool = False,
    ) -> str: ...


class JinjaPageRenderer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._env = create_jinja_environment()
        self._template = self._env.get_template("page.html.j2")

    def render_page(
        self,
        snapshot: PageSnapshot,
        *,
        include_metrics: bool = False,
    ) -> str:
        canonical_url = f"{self._settings.site_base_url}/{snapshot.slug}/"
        published_iso = format_iso_utc(snapshot.published_at)
        published_human = format_spanish_date(snapshot.published_at)
        theme_vars = resolve_theme_vars(snapshot.template.theme)
        json_ld = build_json_ld(snapshot, canonical_url)
        metrics_beacon = (
            resolve_metrics_beacon(
                self._settings.metrics_beacon_url,
                self._settings.metrics_site_key,
                slug=snapshot.slug,
            )
            if include_metrics
            else None
        )

        prepared_blocks: list[dict[str, Any]] = []
        for block in snapshot.blocks:
            if isinstance(block, ParagraphBlock):
                prepared_blocks.append(
                    {
                        "type": "paragraph",
                        "paragraphs": split_paragraph_text(block.text),
                    }
                )
            elif isinstance(block, CodeBlock):
                data = block.model_dump()
                lang = block.language
                data["language_label"] = (
                    CODE_LANGUAGE_LABELS.get(lang, lang) if lang else None
                )
                prepared_blocks.append(data)
            else:
                prepared_blocks.append(block.model_dump())

        return self._template.render(
            site_name=self._settings.site_name,
            site_lang=self._settings.site_lang,
            canonical_url=canonical_url,
            landing_url=f"/{self._settings.landing_dir_name}/",
            snapshot=snapshot,
            published_iso=published_iso,
            published_human=published_human,
            theme_vars=theme_vars,
            json_ld=json_ld,
            blocks=prepared_blocks,
            regions=snapshot.template.regions,
            metrics_beacon=metrics_beacon,
        )
