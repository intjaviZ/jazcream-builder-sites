from __future__ import annotations

from fastapi import APIRouter, Depends, Response

from app.controllers.pages_controller import PagesController
from app.dependencies import get_pages_controller
from app.schemas.page import PageSnapshot
from app.schemas.responses import ErrorResponse, PageMeta, PageResult

router = APIRouter(prefix="/api/v1/pages", tags=["pages"])


@router.put(
    "/{slug}",
    response_model=PageResult,
    responses={
        200: {"model": PageResult, "description": "Página actualizada"},
        201: {"model": PageResult, "description": "Página creada"},
        400: {"model": ErrorResponse, "description": "Error de validación"},
        500: {"model": ErrorResponse, "description": "Error interno"},
    },
)
def put_page(
    slug: str,
    snapshot: PageSnapshot,
    response: Response,
    controller: PagesController = Depends(get_pages_controller),
) -> PageResult:
    return controller.put_page(slug, snapshot, response)


@router.delete(
    "/{slug}",
    status_code=204,
    responses={
        204: {"description": "Página eliminada (idempotente)"},
        400: {"model": ErrorResponse, "description": "Slug inválido"},
        500: {"model": ErrorResponse, "description": "Error interno"},
    },
)
def delete_page(
    slug: str,
    controller: PagesController = Depends(get_pages_controller),
) -> Response:
    return controller.delete_page(slug)


@router.get(
    "/{slug}",
    response_model=PageMeta,
    responses={
        200: {"model": PageMeta, "description": "Metadatos de la página"},
        400: {"model": ErrorResponse, "description": "Slug inválido"},
        404: {"model": ErrorResponse, "description": "Página no encontrada"},
    },
)
def get_page(
    slug: str,
    controller: PagesController = Depends(get_pages_controller),
) -> PageMeta:
    return controller.get_page(slug)
