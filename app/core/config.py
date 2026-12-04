from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv(override=False)

_LANDING_DIR_NAME_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
DEFAULT_LANDING_DIR_NAME = "landing"
DEFAULT_LANDING_MAX_ASSET_BYTES = 5_242_880


@dataclass(frozen=True)
class Settings:
    site_base_url: str
    site_name: str = "JAZCREAM"
    site_description: str = ""
    site_lang: str = "es"
    output_dir: Path = Path("./dist")
    data_dir: Path = Path("./data")
    port: int = 8001
    metrics_beacon_url: str = ""
    metrics_site_key: str = ""
    landing_dir_name: str = DEFAULT_LANDING_DIR_NAME
    landing_max_asset_bytes: int = DEFAULT_LANDING_MAX_ASSET_BYTES
    metrics_landing_site_key: str = ""


def load_settings() -> Settings:
    raw_base_url = os.environ.get("SITE_BASE_URL", "").strip()
    if not raw_base_url:
        raise RuntimeError(
            "Falta la variable de entorno obligatoria SITE_BASE_URL "
            "(ejemplo: https://misitio.com)."
        )

    site_base_url = raw_base_url.rstrip("/")
    site_name = os.environ.get("SITE_NAME", "JAZCREAM").strip() or "JAZCREAM"
    site_description = os.environ.get("SITE_DESCRIPTION", "").strip()
    site_lang = os.environ.get("SITE_LANG", "es").strip() or "es"
    output_dir = Path(os.environ.get("OUTPUT_DIR", "./dist").strip() or "./dist")
    data_dir = Path(os.environ.get("DATA_DIR", "./data").strip() or "./data")
    metrics_beacon_url = os.environ.get("METRICS_BEACON_URL", "").strip()
    metrics_site_key = os.environ.get("METRICS_SITE_KEY", "").strip()
    metrics_landing_site_key = os.environ.get("METRICS_LANDING_SITE_KEY", "").strip()

    landing_dir_name = (
        os.environ.get("LANDING_DIR_NAME", DEFAULT_LANDING_DIR_NAME).strip()
        or DEFAULT_LANDING_DIR_NAME
    )
    if len(landing_dir_name) > 80 or not _LANDING_DIR_NAME_RE.fullmatch(landing_dir_name):
        raise RuntimeError(
            "La variable de entorno LANDING_DIR_NAME debe usar solo minúsculas, "
            f"números y guiones, se recibió: {landing_dir_name!r}."
        )

    raw_max_asset_bytes = (
        os.environ.get(
            "LANDING_MAX_ASSET_BYTES", str(DEFAULT_LANDING_MAX_ASSET_BYTES)
        ).strip()
        or str(DEFAULT_LANDING_MAX_ASSET_BYTES)
    )
    try:
        landing_max_asset_bytes = int(raw_max_asset_bytes)
    except ValueError as exc:
        raise RuntimeError(
            "La variable de entorno LANDING_MAX_ASSET_BYTES debe ser un número entero "
            f"positivo, se recibió: {raw_max_asset_bytes!r}."
        ) from exc
    if landing_max_asset_bytes <= 0:
        raise RuntimeError(
            "La variable de entorno LANDING_MAX_ASSET_BYTES debe ser mayor que cero."
        )

    raw_port = os.environ.get("PORT", "8001").strip() or "8001"
    try:
        port = int(raw_port)
    except ValueError as exc:
        raise RuntimeError(
            f"La variable de entorno PORT debe ser un número entero, se recibió: {raw_port!r}."
        ) from exc

    return Settings(
        site_base_url=site_base_url,
        site_name=site_name,
        site_description=site_description,
        site_lang=site_lang,
        output_dir=output_dir,
        data_dir=data_dir,
        port=port,
        metrics_beacon_url=metrics_beacon_url,
        metrics_site_key=metrics_site_key,
        landing_dir_name=landing_dir_name,
        landing_max_asset_bytes=landing_max_asset_bytes,
        metrics_landing_site_key=metrics_landing_site_key,
    )
