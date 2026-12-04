from __future__ import annotations

import hashlib
from dataclasses import dataclass
from datetime import datetime, timezone

from app.core.config import Settings
from app.renderers.metrics import resolve_metrics_beacon
from app.renderers.page_renderer import (
    create_jinja_environment,
    format_iso_utc,
    format_spanish_date,
)
from app.schemas.page import CategoryRef
from app.schemas.responses import PageMeta

SPANISH_FULL_MONTHS: dict[int, str] = {
    1: "Enero",
    2: "Febrero",
    3: "Marzo",
    4: "Abril",
    5: "Mayo",
    6: "Junio",
    7: "Julio",
    8: "Agosto",
    9: "Septiembre",
    10: "Octubre",
    11: "Noviembre",
    12: "Diciembre",
}

COVER_VARIANT_COUNT = 6


@dataclass(frozen=True)
class PostListItem:
    slug: str
    title: str
    meta_description: str
    category_name: str
    category_slug: str
    author: str | None
    published_iso: str
    published_date: str
    published_ym: str
    published_human: str
    monogram: str
    cover_variant: int


@dataclass(frozen=True)
class CategorySummary:
    name: str
    slug: str
    count: int
    cover_variant: int


@dataclass(frozen=True)
class MonthOption:
    value: str
    label: str
    count: int


def _cover_variant(seed: str) -> int:
    digest = hashlib.sha256(seed.encode("utf-8")).digest()
    return digest[0] % COVER_VARIANT_COUNT


_STOPWORDS: frozenset[str] = frozenset(
    {"de", "del", "la", "el", "los", "las", "para", "por", "en", "con", "y", "e", "o", "u", "un", "una", "al", "a"}
)


def _extract_monogram(title: str, fallback: str) -> str:
    words = [
        "".join(ch for ch in token if ch.isalnum())
        for token in title.strip().split()
    ]
    clean_words = [w for w in words if w]
    if clean_words:
        meaningful = [w for w in clean_words if w.lower() not in _STOPWORDS]
        pool = meaningful if len(meaningful) >= 2 else clean_words
        if len(pool) >= 2:
            return (pool[0][0] + pool[1][0]).upper()
        return pool[0][0].upper()

    for ch in fallback.strip():
        if ch.isalnum():
            return ch.upper()
    return "B"


def _format_utc_date(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%d")


def _format_utc_ym(dt: datetime) -> tuple[str, str]:
    utc_dt = dt.astimezone(timezone.utc)
    ym = utc_dt.strftime("%Y-%m")
    label = f"{SPANISH_FULL_MONTHS[utc_dt.month]} {utc_dt.year}"
    return ym, label


def _to_list_items(pages: list[PageMeta]) -> list[PostListItem]:
    items: list[PostListItem] = []
    for page in pages:
        ym, _ = _format_utc_ym(page.published_at)
        items.append(
            PostListItem(
                slug=page.slug,
                title=page.title,
                meta_description=page.meta_description,
                category_name=page.category.name,
                category_slug=page.category.slug,
                author=page.author,
                published_iso=format_iso_utc(page.published_at),
                published_date=_format_utc_date(page.published_at),
                published_ym=ym,
                published_human=format_spanish_date(page.published_at),
                monogram=_extract_monogram(page.title, page.category.name),
                cover_variant=_cover_variant(page.category.slug),
            )
        )
    return items


def _build_category_summaries(pages: list[PageMeta]) -> list[CategorySummary]:
    counts: dict[str, tuple[CategoryRef, int]] = {}
    for page in pages:
        slug = page.category.slug
        if slug not in counts:
            counts[slug] = (page.category, 0)
        cat_ref, current = counts[slug]
        counts[slug] = (cat_ref, current + 1)

    return [
        CategorySummary(
            name=cat_ref.name,
            slug=cat_ref.slug,
            count=count,
            cover_variant=_cover_variant(cat_ref.slug),
        )
        for cat_ref, count in sorted(counts.values(), key=lambda pair: pair[0].slug)
    ]


def _build_month_options(pages: list[PageMeta]) -> list[MonthOption]:
    counts: dict[str, tuple[str, int]] = {}
    for page in pages:
        ym, label = _format_utc_ym(page.published_at)
        if ym not in counts:
            counts[ym] = (label, 0)
        _, current = counts[ym]
        counts[ym] = (label, current + 1)

    return [
        MonthOption(value=ym, label=label, count=count)
        for ym, (label, count) in sorted(counts.items(), key=lambda item: item[0], reverse=True)
    ]


class IndexRenderer:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._env = create_jinja_environment()
        self._index_template = self._env.get_template("index.html.j2")
        self._category_template = self._env.get_template("category.html.j2")

    def render_index(self, pages: list[PageMeta]) -> str:
        canonical_url = f"{self._settings.site_base_url}/"
        landing_url = f"/{self._settings.landing_dir_name}/"
        metrics_beacon = resolve_metrics_beacon(
            self._settings.metrics_beacon_url,
            self._settings.metrics_site_key,
        )
        posts = _to_list_items(pages)
        categories = _build_category_summaries(pages)
        months = _build_month_options(pages)
        return self._index_template.render(
            site_name=self._settings.site_name,
            site_description=self._settings.site_description,
            site_lang=self._settings.site_lang,
            canonical_url=canonical_url,
            landing_url=landing_url,
            posts=posts,
            categories=categories,
            months=months,
            total_posts=len(posts),
            total_categories=len(categories),
            metrics_beacon=metrics_beacon,
        )

    def render_category(
        self,
        category: CategoryRef,
        pages: list[PageMeta],
        *,
        all_categories: list[tuple[CategoryRef, int]] | None = None,
    ) -> str:
        canonical_url = f"{self._settings.site_base_url}/categoria/{category.slug}/"
        landing_url = f"/{self._settings.landing_dir_name}/"
        metrics_beacon = resolve_metrics_beacon(
            self._settings.metrics_beacon_url,
            self._settings.metrics_site_key,
        )
        posts = _to_list_items(pages)
        months = _build_month_options(pages)
        if all_categories is not None:
            categories = [
                CategorySummary(
                    name=cat_ref.name,
                    slug=cat_ref.slug,
                    count=count,
                    cover_variant=_cover_variant(cat_ref.slug),
                )
                for cat_ref, count in sorted(
                    all_categories, key=lambda pair: pair[0].slug
                )
            ]
        else:
            categories = [
                CategorySummary(
                    name=category.name,
                    slug=category.slug,
                    count=len(posts),
                    cover_variant=_cover_variant(category.slug),
                )
            ]

        return self._category_template.render(
            site_name=self._settings.site_name,
            site_description=self._settings.site_description,
            site_lang=self._settings.site_lang,
            canonical_url=canonical_url,
            landing_url=landing_url,
            category=category,
            category_cover_variant=_cover_variant(category.slug),
            category_monogram=_extract_monogram(category.name, category.slug),
            posts=posts,
            categories=categories,
            months=months,
            total_posts=len(posts),
            metrics_beacon=metrics_beacon,
        )
