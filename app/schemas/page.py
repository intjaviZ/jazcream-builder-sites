from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Annotated, Literal, Union

from pydantic import BaseModel, ConfigDict, Field, field_validator

SLUG_PATTERN = r"^[a-z0-9]+(-[a-z0-9]+)*$"
SLUG_REGEX = re.compile(SLUG_PATTERN)
HEX_COLOR_PATTERN = r"^#[0-9a-fA-F]{6}$"
CODE_LANG_PATTERN = r"^[a-z0-9+#-]{1,20}$"
DATA_IMAGE_RE = re.compile(
    r"^data:image/(png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=]+$"
)
MAX_DATA_IMAGE_CHARS = 2_800_000  # ~2 MB binarios decodificados

RegionName = Literal["site_header", "article_header", "content", "site_footer"]
FontFamily = Literal["sans", "serif", "mono", "humanist", "classic"]
MaxWidthToken = Literal["narrow", "medium", "wide"]
TextAlignToken = Literal["left", "justify", "center"]
ImageShapeToken = Literal["rounded", "square", "framed", "pill"]
QuoteStyleToken = Literal["line", "card", "editorial"]
CodeStyleToken = Literal["light", "dark", "bordered"]

DEFAULT_REGIONS: tuple[RegionName, ...] = (
    "site_header",
    "article_header",
    "content",
    "site_footer",
)


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class CategoryRef(StrictModel):
    name: str = Field(min_length=1, max_length=100)
    slug: str = Field(min_length=1, max_length=80, pattern=SLUG_PATTERN)


class ThemeConfig(StrictModel):
    font: FontFamily = "sans"
    accent: str = Field(default="#4f35d2", pattern=HEX_COLOR_PATTERN)
    secondary_color: str | None = Field(default=None, pattern=HEX_COLOR_PATTERN)
    max_width: MaxWidthToken = "medium"
    text_align: TextAlignToken = "left"
    image_shape: ImageShapeToken = "rounded"
    quote_style: QuoteStyleToken = "line"
    code_style: CodeStyleToken = "light"


class TemplateConfig(StrictModel):
    regions: list[RegionName] = Field(default_factory=lambda: list(DEFAULT_REGIONS))
    theme: ThemeConfig = Field(default_factory=ThemeConfig)

    @field_validator("regions")
    @classmethod
    def validate_regions(cls, value: list[RegionName]) -> list[RegionName]:
        if value.count("content") != 1:
            raise ValueError("la región 'content' debe aparecer exactamente una vez")
        if len(set(value)) != len(value):
            raise ValueError("las regiones no pueden repetirse")
        return value


class HeaderBlock(StrictModel):
    type: Literal["header"]
    text: str = Field(min_length=1)
    level: int = Field(default=2, ge=2, le=4)

    @field_validator("level", mode="before")
    @classmethod
    def reject_bool_level(cls, value: object) -> object:
        if isinstance(value, bool):
            raise ValueError("level debe ser un entero entre 2 y 4")
        return value


class ParagraphBlock(StrictModel):
    type: Literal["paragraph"]
    text: str = Field(min_length=1)


class QuoteBlock(StrictModel):
    type: Literal["quote"]
    text: str = Field(min_length=1)


class ImageBlock(StrictModel):
    type: Literal["image"]
    url: str
    alt: str

    @field_validator("url")
    @classmethod
    def validate_url(cls, value: str) -> str:
        if value.startswith("https://") and len(value) > len("https://"):
            return value
        if DATA_IMAGE_RE.match(value) and len(value) <= MAX_DATA_IMAGE_CHARS:
            return value
        raise ValueError(
            "debe empezar con https:// o ser una imagen base64 válida (png, jpeg, webp, gif)"
        )


class CodeBlock(StrictModel):
    type: Literal["code"]
    code: str = Field(min_length=1)
    language: str | None = Field(default=None, pattern=CODE_LANG_PATTERN)


Block = Annotated[
    Union[HeaderBlock, ParagraphBlock, QuoteBlock, ImageBlock, CodeBlock],
    Field(discriminator="type"),
]


class PageSnapshot(StrictModel):
    slug: str = Field(min_length=1, max_length=80, pattern=SLUG_PATTERN)
    title: str = Field(min_length=1, max_length=200)
    meta_description: str = Field(default="", max_length=320)
    category: CategoryRef
    author: str | None = Field(default=None, max_length=120)
    published_at: datetime
    template: TemplateConfig = Field(default_factory=TemplateConfig)
    blocks: list[Block] = Field(min_length=1)

    @field_validator("published_at")
    @classmethod
    def validate_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("published_at debe incluir zona horaria (ISO 8601 UTC)")
        return value.astimezone(timezone.utc)


class RenderPageRequest(StrictModel):
    slug: str = Field(default="preview", min_length=1, max_length=80, pattern=SLUG_PATTERN)
    title: str = Field(min_length=1, max_length=200)
    meta_description: str = Field(default="", max_length=320)
    category: CategoryRef
    author: str | None = Field(default=None, max_length=120)
    published_at: datetime = Field(default_factory=lambda: datetime.now(timezone.utc))
    template: TemplateConfig = Field(default_factory=TemplateConfig)
    blocks: list[Block] = Field(min_length=1)

    @field_validator("published_at")
    @classmethod
    def validate_timezone_aware(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError("published_at debe incluir zona horaria (ISO 8601 UTC)")
        return value.astimezone(timezone.utc)

    def to_snapshot(self) -> PageSnapshot:
        return PageSnapshot(
            slug=self.slug,
            title=self.title,
            meta_description=self.meta_description,
            category=self.category,
            author=self.author,
            published_at=self.published_at,
            template=self.template,
            blocks=self.blocks,
        )
