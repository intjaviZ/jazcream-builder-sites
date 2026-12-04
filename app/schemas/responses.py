from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, ConfigDict

from app.schemas.page import CategoryRef


class PageResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: str
    public_url: str
    checksum_sha256: str
    created: bool


class PageMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    slug: str
    title: str
    meta_description: str
    category: CategoryRef
    author: str | None = None
    published_at: datetime
    public_url: str
    checksum_sha256: str


class LandingResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_url: str
    checksum_sha256: str
    created: bool


class LandingMeta(BaseModel):
    model_config = ConfigDict(extra="forbid")

    public_url: str
    checksum_sha256: str
    updated_at: datetime


class LandingAssetResult(BaseModel):
    model_config = ConfigDict(extra="forbid")

    filename: str
    relative_url: str
    public_url: str
    content_type: str
    size_bytes: int


class ErrorDetailSchema(BaseModel):
    field: str
    issue: str


class ErrorBodySchema(BaseModel):
    code: str
    message: str
    details: list[ErrorDetailSchema] = []


class ErrorResponse(BaseModel):
    error: ErrorBodySchema
