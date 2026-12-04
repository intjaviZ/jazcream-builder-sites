from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Literal

from pydantic import Field, ValidationInfo, field_validator

from app.schemas.page import StrictModel

LANDING_ASSET_FILENAME_PATTERN = (
    r"^[a-zA-Z0-9][a-zA-Z0-9._-]{0,120}\.(png|jpg|jpeg|webp|svg)$"
)
LANDING_ASSET_FILENAME_REGEX = re.compile(LANDING_ASSET_FILENAME_PATTERN)

LANDING_ASSET_RELATIVE_URL_PATTERN = (
    r"^assets/[a-zA-Z0-9][a-zA-Z0-9._-]{0,120}\.(png|jpg|jpeg|webp|svg)$"
)
LANDING_ASSET_RELATIVE_URL_REGEX = re.compile(LANDING_ASSET_RELATIVE_URL_PATTERN)

DEFAULT_HERO_NAME = "Javier Zárate"
VALID_LANDING_SECTION_TARGETS: frozenset[str] = frozenset(
    {
        "#inicio",
        "#sobre-mi",
        "#herramientas",
        "#proyectos",
        "#presentaciones",
        "#contacto",
    }
)


def is_valid_landing_asset_filename(filename: str) -> bool:
    if not filename or ".." in filename or "/" in filename or "\\" in filename:
        return False
    return bool(LANDING_ASSET_FILENAME_REGEX.fullmatch(filename))


def _ensure_not_blank(value: str, field_label: str) -> str:
    if not value.strip():
        raise ValueError(f"{field_label} no puede estar vacío")
    return value


def validate_landing_image_url(value: str) -> str:
    if not value or any(ch.isspace() for ch in value) or ".." in value:
        raise ValueError(
            "debe ser una ruta relativa segura 'assets/<archivo>' o una URL https://"
        )
    if LANDING_ASSET_RELATIVE_URL_REGEX.fullmatch(value):
        return value
    if value.startswith("https://") and len(value) > len("https://"):
        return value
    raise ValueError(
        "debe ser una ruta relativa segura 'assets/<archivo>' o una URL https://"
    )


def validate_https_url(value: str) -> str:
    if (
        value.startswith("https://")
        and len(value) > len("https://")
        and not any(ch.isspace() for ch in value)
    ):
        return value
    raise ValueError("debe empezar con https://")


def validate_external_cta_target(value: str) -> str:
    if not value or any(ch.isspace() for ch in value):
        raise ValueError("debe iniciar con https:// o mailto: y no contener espacios")
    if (
        (value.startswith("https://") and len(value) > len("https://"))
        or (value.startswith("mailto:") and len(value) > len("mailto:"))
    ):
        return value
    raise ValueError("debe iniciar con https:// o mailto: y no contener espacios")


def _normalize_utc_datetime(value: datetime, field_name: str = "updated_at") -> datetime:
    if value.tzinfo is None or value.utcoffset() is None:
        raise ValueError(f"{field_name} debe incluir zona horaria (ISO 8601 UTC)")
    return value.astimezone(timezone.utc)


class HeroSegment(StrictModel):
    text: str = Field(min_length=1, max_length=500)
    accent: bool = False


class HeroCta(StrictModel):
    label: str = Field(min_length=1, max_length=40)
    target_type: Literal["section", "external"]
    target: str = Field(min_length=1, max_length=500)

    @field_validator("label")
    @classmethod
    def validate_label(cls, value: str) -> str:
        return _ensure_not_blank(value, "label")

    @field_validator("target")
    @classmethod
    def validate_target(cls, value: str, info: ValidationInfo) -> str:
        target_type = info.data.get("target_type")
        if target_type == "section":
            if value not in VALID_LANDING_SECTION_TARGETS:
                allowed = ", ".join(sorted(VALID_LANDING_SECTION_TARGETS))
                raise ValueError(f"debe ser una sección válida ({allowed})")
            return value
        if target_type == "external":
            return validate_external_cta_target(value)
        return value


def _default_primary_cta() -> HeroCta:
    return HeroCta(label="Proyectos", target_type="section", target="#proyectos")


def _default_secondary_cta() -> HeroCta:
    return HeroCta(
        label="Github",
        target_type="external",
        target="https://github.com/intjaviZ",
    )


class LandingTool(StrictModel):
    name: str = Field(min_length=1, max_length=80)
    image_url: str

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _ensure_not_blank(value, "name")

    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, value: str) -> str:
        return validate_landing_image_url(value)


class LandingExperience(StrictModel):
    title: str = Field(min_length=1, max_length=140)
    project_url: str
    year: str = Field(min_length=1, max_length=20)
    description: str = Field(min_length=1, max_length=1000)
    technologies: list[str] = Field(default_factory=list)

    @field_validator("title")
    @classmethod
    def validate_title(cls, value: str) -> str:
        return _ensure_not_blank(value, "title")

    @field_validator("project_url")
    @classmethod
    def validate_project_url(cls, value: str) -> str:
        return validate_https_url(value)

    @field_validator("year")
    @classmethod
    def validate_year(cls, value: str) -> str:
        return _ensure_not_blank(value, "year")

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        return _ensure_not_blank(value, "description")

    @field_validator("technologies")
    @classmethod
    def validate_technologies(cls, value: list[str]) -> list[str]:
        cleaned: list[str] = []
        seen: set[str] = set()
        for item in value:
            trimmed = item.strip()
            if not trimmed or len(trimmed) > 40:
                raise ValueError(
                    "cada tecnología debe ser un texto no vacío de 1 a 40 caracteres"
                )
            if trimmed in seen:
                raise ValueError(f"la tecnología '{trimmed}' está duplicada")
            seen.add(trimmed)
            cleaned.append(trimmed)
        return cleaned


class LandingPresentation(StrictModel):
    name: str = Field(min_length=1, max_length=140)
    event_type: str = Field(min_length=1, max_length=60)
    description: str = Field(min_length=1, max_length=1000)
    image_url: str

    @field_validator("name")
    @classmethod
    def validate_name(cls, value: str) -> str:
        return _ensure_not_blank(value, "name")

    @field_validator("event_type")
    @classmethod
    def validate_event_type(cls, value: str) -> str:
        return _ensure_not_blank(value, "event_type")

    @field_validator("description")
    @classmethod
    def validate_description(cls, value: str) -> str:
        return _ensure_not_blank(value, "description")

    @field_validator("image_url")
    @classmethod
    def validate_image_url(cls, value: str) -> str:
        return validate_landing_image_url(value)


class _LandingBase(StrictModel):
    hero_name: str = Field(default=DEFAULT_HERO_NAME, min_length=1, max_length=100)
    h1: str = Field(min_length=1, max_length=140)
    avatar_image_url: str | None = None
    meta_description: str = Field(default="", max_length=320)
    hero_segments: list[HeroSegment] = Field(min_length=1)
    hero_primary_cta: HeroCta = Field(default_factory=_default_primary_cta)
    hero_secondary_cta: HeroCta = Field(default_factory=_default_secondary_cta)
    about_paragraphs: list[str] = Field(min_length=1)
    tools: list[LandingTool] = Field(default_factory=list)
    experiences: list[LandingExperience] = Field(default_factory=list)
    presentations: list[LandingPresentation] = Field(default_factory=list)

    @field_validator("hero_name")
    @classmethod
    def validate_hero_name(cls, value: str) -> str:
        return _ensure_not_blank(value, "hero_name")

    @field_validator("h1")
    @classmethod
    def validate_h1(cls, value: str) -> str:
        return _ensure_not_blank(value, "h1")

    @field_validator("avatar_image_url")
    @classmethod
    def validate_avatar_image_url(cls, value: str | None) -> str | None:
        if value is None or value == "":
            return None
        return validate_landing_image_url(value)

    @field_validator("about_paragraphs")
    @classmethod
    def validate_about_paragraphs(cls, value: list[str]) -> list[str]:
        for paragraph in value:
            if not paragraph.strip():
                raise ValueError("los párrafos de sobre mí no pueden estar vacíos")
        return value


class LandingSnapshot(_LandingBase):
    updated_at: datetime

    @field_validator("updated_at")
    @classmethod
    def validate_updated_at(cls, value: datetime) -> datetime:
        return _normalize_utc_datetime(value, "updated_at")


class RenderLandingRequest(_LandingBase):
    updated_at: datetime | None = None

    @field_validator("updated_at")
    @classmethod
    def validate_updated_at(cls, value: datetime | None) -> datetime | None:
        if value is None:
            return None
        return _normalize_utc_datetime(value, "updated_at")
