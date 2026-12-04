from __future__ import annotations

import hashlib
import re
import threading
import uuid
from pathlib import Path

from app.core.config import Settings
from app.core.errors import ErrorDetail, NotFoundAppError, ValidationAppError
from app.renderers.landing_renderer import LandingRenderer
from app.repositories.landing_repository import LandingRepository
from app.schemas.landing import (
    LandingSnapshot,
    RenderLandingRequest,
    is_valid_landing_asset_filename,
)
from app.schemas.responses import LandingAssetResult, LandingMeta, LandingResult

_ALLOWED_ASSET_TYPES: dict[str, tuple[str, frozenset[str]]] = {
    "image/png": (".png", frozenset({".png"})),
    "image/jpeg": (".jpg", frozenset({".jpg", ".jpeg"})),
    "image/webp": (".webp", frozenset({".webp"})),
    "image/svg+xml": (".svg", frozenset({".svg"})),
}

_EXTENSION_TO_CONTENT_TYPE: dict[str, str] = {
    ".png": "image/png",
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".webp": "image/webp",
    ".svg": "image/svg+xml",
}

_PNG_MAGIC = b"\x89PNG\r\n\x1a\n"
_JPEG_MAGIC = b"\xff\xd8\xff"

_SVG_FORBIDDEN_RE = re.compile(
    r"(<script\b|\bonload\s*=|\bonerror\s*=|javascript\s*:)",
    re.IGNORECASE,
)

_SANITIZE_STEM_RE = re.compile(r"[^a-z0-9]+")


def _validate_asset_base_url(asset_base_url: str | None) -> str | None:
    if asset_base_url is None:
        return None
    cleaned = asset_base_url.strip()
    if not cleaned:
        return None
    if any(ch.isspace() for ch in cleaned) or any(ch in cleaned for ch in ('"', "'", "<", ">")):
        raise ValidationAppError(
            "El parámetro asset_base_url no es válido.",
            details=[
                ErrorDetail(
                    field="asset_base_url",
                    issue="contiene caracteres no permitidos",
                )
            ],
        )
    lowered = cleaned.lower()
    is_valid = (
        (lowered.startswith("https://") and len(cleaned) > len("https://"))
        or (lowered.startswith("http://") and len(cleaned) > len("http://"))
    )
    if not is_valid:
        raise ValidationAppError(
            "El parámetro asset_base_url no es válido.",
            details=[
                ErrorDetail(
                    field="asset_base_url",
                    issue="debe iniciar con http:// o https://",
                )
            ],
        )
    return cleaned.rstrip("/")


def _sanitize_asset_stem(original_filename: str | None) -> str:
    if not original_filename:
        return "asset"
    # Extract only the filename part to ignore any directory segments (POSIX or Windows)
    base_name = original_filename.replace("\\", "/").rsplit("/", maxsplit=1)[-1]
    stem = Path(base_name).stem.lower()
    sanitized = _SANITIZE_STEM_RE.sub("-", stem).strip("-")
    if not sanitized:
        return "asset"
    return sanitized[:60].rstrip("-") or "asset"


def _validate_asset_bytes(content_type: str, content: bytes) -> None:
    if content_type == "image/png":
        if not content.startswith(_PNG_MAGIC):
            raise ValidationAppError(
                "El archivo no corresponde a una imagen PNG válida.",
                details=[ErrorDetail(field="file", issue="firma binaria PNG inválida")],
            )
        return

    if content_type == "image/jpeg":
        if not content.startswith(_JPEG_MAGIC):
            raise ValidationAppError(
                "El archivo no corresponde a una imagen JPEG válida.",
                details=[ErrorDetail(field="file", issue="firma binaria JPEG inválida")],
            )
        return

    if content_type == "image/webp":
        if len(content) < 12 or content[:4] != b"RIFF" or content[8:12] != b"WEBP":
            raise ValidationAppError(
                "El archivo no corresponde a una imagen WebP válida.",
                details=[ErrorDetail(field="file", issue="firma binaria WebP inválida")],
            )
        return

    if content_type == "image/svg+xml":
        try:
            svg_text = content.decode("utf-8")
        except UnicodeDecodeError as exc:
            raise ValidationAppError(
                "El archivo SVG debe estar codificado en UTF-8 válido.",
                details=[ErrorDetail(field="file", issue="codificación UTF-8 inválida")],
            ) from exc
        if "<svg" not in svg_text.lower():
            raise ValidationAppError(
                "El archivo no corresponde a un SVG válido.",
                details=[ErrorDetail(field="file", issue="falta la etiqueta raíz <svg>")],
            )
        if _SVG_FORBIDDEN_RE.search(svg_text):
            raise ValidationAppError(
                "El archivo SVG contiene código activo no permitido.",
                details=[
                    ErrorDetail(
                        field="file",
                        issue="no se permiten etiquetas <script>, eventos onload/onerror ni javascript:",
                    )
                ],
            )


class LandingService:
    def __init__(
        self,
        settings: Settings,
        repository: LandingRepository,
        renderer: LandingRenderer,
        lock: threading.Lock | None = None,
    ) -> None:
        self._settings = settings
        self._repository = repository
        self._renderer = renderer
        self._lock = lock or threading.Lock()

    @property
    def max_asset_bytes(self) -> int:
        return self._settings.landing_max_asset_bytes

    def validate_asset_filename(self, filename: str) -> None:
        if not is_valid_landing_asset_filename(filename):
            raise ValidationAppError(
                "El nombre del archivo de asset no es válido.",
                details=[
                    ErrorDetail(
                        field="filename",
                        issue="debe ser un nombre de archivo seguro con extensión png, jpg, jpeg, webp o svg",
                    )
                ],
            )

    def publish_landing(self, snapshot: LandingSnapshot) -> LandingResult:
        html = self._renderer.render_landing(
            snapshot,
            include_metrics=True,
            asset_base_url=None,
        )
        checksum = hashlib.sha256(html.encode("utf-8")).hexdigest()
        public_url = (
            f"{self._settings.site_base_url}/{self._settings.landing_dir_name}/"
        )
        meta = LandingMeta(
            public_url=public_url,
            checksum_sha256=checksum,
            updated_at=snapshot.updated_at,
        )

        with self._lock:
            created = self._repository.save_landing(html, meta)

        return LandingResult(
            public_url=public_url,
            checksum_sha256=checksum,
            created=created,
        )

    def get_landing_meta(self) -> LandingMeta:
        meta = self._repository.get_meta()
        if meta is None:
            raise NotFoundAppError("La landing page aún no ha sido publicada.")
        return meta

    def render_preview(
        self,
        payload: RenderLandingRequest,
        *,
        asset_base_url: str | None = None,
    ) -> str:
        clean_base_url = _validate_asset_base_url(asset_base_url)
        return self._renderer.render_landing(
            payload,
            include_metrics=False,
            asset_base_url=clean_base_url,
        )

    def upload_asset(
        self,
        *,
        original_filename: str | None,
        content_type: str | None,
        content: bytes,
    ) -> LandingAssetResult:
        normalized_mime = (content_type or "").split(";", maxsplit=1)[0].strip().lower()
        if normalized_mime not in _ALLOWED_ASSET_TYPES:
            raise ValidationAppError(
                "Tipo de archivo no permitido para assets de la landing.",
                details=[
                    ErrorDetail(
                        field="file",
                        issue="solo se permiten image/png, image/jpeg, image/webp e image/svg+xml",
                    )
                ],
            )

        normalized_ext, allowed_exts = _ALLOWED_ASSET_TYPES[normalized_mime]

        if original_filename:
            raw_base = original_filename.replace("\\", "/").rsplit("/", maxsplit=1)[-1]
            ext = Path(raw_base).suffix.lower()
            if ext and ext not in allowed_exts:
                raise ValidationAppError(
                    "La extensión del archivo no coincide con el tipo de imagen.",
                    details=[
                        ErrorDetail(
                            field="file",
                            issue=f"extensión '{ext}' no permitida para {normalized_mime}",
                        )
                    ],
                )

        if not content:
            raise ValidationAppError(
                "El archivo está vacío.",
                details=[ErrorDetail(field="file", issue="el archivo no puede estar vacío")],
            )

        if len(content) > self._settings.landing_max_asset_bytes:
            raise ValidationAppError(
                "El archivo excede el tamaño máximo permitido.",
                details=[
                    ErrorDetail(
                        field="file",
                        issue=(
                            f"el archivo supera el máximo permitido de "
                            f"{self._settings.landing_max_asset_bytes} bytes"
                        ),
                    )
                ],
            )

        _validate_asset_bytes(normalized_mime, content)

        stem = _sanitize_asset_stem(original_filename)
        short_id = uuid.uuid4().hex[:8]
        filename = f"{stem}-{short_id}{normalized_ext}"

        with self._lock:
            self._repository.save_asset(filename, content)

        relative_url = f"assets/{filename}"
        public_url = (
            f"{self._settings.site_base_url}/"
            f"{self._settings.landing_dir_name}/{relative_url}"
        )
        return LandingAssetResult(
            filename=filename,
            relative_url=relative_url,
            public_url=public_url,
            content_type=normalized_mime,
            size_bytes=len(content),
        )

    def get_asset(self, filename: str) -> tuple[bytes, str]:
        self.validate_asset_filename(filename)
        content = self._repository.read_asset(filename)
        if content is None:
            raise NotFoundAppError(f"No se encontró el asset '{filename}'.")
        ext = Path(filename).suffix.lower()
        content_type = _EXTENSION_TO_CONTENT_TYPE[ext]
        return content, content_type

    def delete_asset(self, filename: str) -> None:
        self.validate_asset_filename(filename)
        with self._lock:
            self._repository.delete_asset(filename)
