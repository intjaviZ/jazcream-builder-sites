from __future__ import annotations

import threading

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.core.config import Settings, load_settings
from app.core.errors import AppError, build_error_body
from app.dependencies import build_landing_service, build_page_service
from app.routers import health, landing, pages, render

_BLOCK_DISCRIMINATOR_TAGS: frozenset[str] = frozenset(
    {"header", "paragraph", "quote", "image", "code"}
)


def _format_validation_field(loc: tuple[object, ...], error_type: str) -> str:
    raw_parts = [part for part in loc if part not in ("body", "query", "path")]
    cleaned: list[str] = []
    for idx, part in enumerate(raw_parts):
        # Strip Pydantic v2 discriminated union tag inserted after block index (e.g. blocks.2.image.url -> blocks.2.url)
        if (
            idx >= 2
            and raw_parts[idx - 2] == "blocks"
            and isinstance(raw_parts[idx - 1], int)
            and part in _BLOCK_DISCRIMINATOR_TAGS
        ):
            continue
        cleaned.append(str(part))

    if error_type in ("union_tag_invalid", "union_tag_not_found") and (
        not cleaned or cleaned[-1] != "type"
    ):
        cleaned.append("type")

    return ".".join(cleaned) if cleaned else "body"


def create_app(settings: Settings | None = None) -> FastAPI:
    resolved_settings = settings or load_settings()

    application = FastAPI(
        title="builder-sites",
        version="1.0.0",
        description="Servicio generador de HTML estático semántico y optimizado para SEO.",
    )
    io_lock = threading.Lock()
    application.state.settings = resolved_settings
    application.state.io_lock = io_lock
    application.state.page_service = build_page_service(
        resolved_settings,
        lock=io_lock,
    )
    application.state.landing_service = build_landing_service(
        resolved_settings,
        lock=io_lock,
    )

    @application.exception_handler(AppError)
    async def handle_app_error(_request: Request, exc: AppError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content=exc.to_response_body(),
        )

    @application.exception_handler(RequestValidationError)
    async def handle_validation_error(
        _request: Request, exc: RequestValidationError
    ) -> JSONResponse:
        details = [
            {
                "field": _format_validation_field(
                    tuple(err.get("loc", ())),
                    str(err.get("type", "")),
                ),
                "issue": str(err.get("msg", "valor no válido")),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            status_code=400,
            content=build_error_body(
                code="VALIDATION_ERROR",
                message="El cuerpo no es válido",
                details=details,
            ),
        )

    @application.exception_handler(Exception)
    async def handle_unexpected_error(
        _request: Request, _exc: Exception
    ) -> JSONResponse:
        return JSONResponse(
            status_code=500,
            content=build_error_body(
                code="INTERNAL_ERROR",
                message="Ocurrió un error interno al procesar la solicitud.",
                details=[],
            ),
        )

    application.include_router(health.router)
    application.include_router(pages.router)
    application.include_router(render.router)
    application.include_router(landing.router)
    return application


app = create_app()
