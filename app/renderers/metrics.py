from __future__ import annotations

from dataclasses import dataclass
from html import escape


def _is_safe_beacon_url(url: str) -> bool:
    lowered = url.lower()
    return (
        (lowered.startswith("https://") and len(url) > len("https://"))
        or (lowered.startswith("http://") and len(url) > len("http://"))
        or (url.startswith("/") and not url.startswith("//"))
    )


@dataclass(frozen=True)
class MetricsBeacon:
    url: str
    site_key: str
    slug: str | None = None


def resolve_metrics_beacon(
    beacon_url: str | None,
    site_key: str | None,
    slug: str | None = None,
) -> MetricsBeacon | None:
    url = (beacon_url or "").strip()
    key = (site_key or "").strip()
    if not url or not key:
        return None
    if not _is_safe_beacon_url(url):
        return None

    clean_slug = (slug or "").strip() or None
    return MetricsBeacon(url=url, site_key=key, slug=clean_slug)


def build_metrics_script_tag(
    beacon_url: str | None,
    site_key: str | None,
    slug: str | None = None,
) -> str:
    beacon = resolve_metrics_beacon(beacon_url, site_key, slug=slug)
    if beacon is None:
        return ""

    slug_attr = (
        f' data-slug="{escape(beacon.slug, quote=True)}"'
        if beacon.slug
        else ""
    )
    return (
        f'<script defer src="{escape(beacon.url, quote=True)}" '
        f'data-key="{escape(beacon.site_key, quote=True)}"{slug_attr}></script>'
    )
