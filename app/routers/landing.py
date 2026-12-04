from __future__ import annotations

from fastapi import APIRouter, Depends, File, Query, Response, UploadFile
from fastapi.responses import HTMLResponse

from app.controllers.landing_controller import LandingController
from app.dependencies import get_landing_controller
from app.schemas.landing import LandingSnapshot, RenderLandingRequest
from app.schemas.responses import (
    ErrorResponse,
    LandingAssetResult,
    LandingMeta,
    LandingResult,
)

router = APIRouter(prefix="/api/v1/landing", tags=["landing"])


@router.put(
    "",
    response_model=LandingResult,
    responses={
        200: {"model": LandingResult, "description": "Landing actualizada"},
        201: {"model": LandingResult, "description": "Landing creada"},
        400: {"model": ErrorResponse, "description": "Error de validación"},
        500: {"model": ErrorResponse, "description": "Error interno"},
    },
)
def put_landing(
    snapshot: LandingSnapshot,
    response: Response,
    controller: LandingController = Depends(get_landing_controller),
) -> LandingResult:
    return controller.put_landing(snapshot, response)


@router.get(
    "",
    response_model=LandingMeta,
    responses={
        200: {"model": LandingMeta, "description": "Metadatos de la landing"},
        404: {"model": ErrorResponse, "description": "Landing no publicada"},
    },
)
def get_landing(
    controller: LandingController = Depends(get_landing_controller),
) -> LandingMeta:
    return controller.get_landing()


@router.post(
    "/render",
    response_class=HTMLResponse,
    responses={
        200: {
            "content": {"text/html": {}},
            "description": "HTML de la landing renderizado en memoria",
        },
        400: {"model": ErrorResponse, "description": "Error de validación"},
    },
)
def render_landing(
    payload: RenderLandingRequest,
    asset_base_url: str | None = Query(default=None),
    controller: LandingController = Depends(get_landing_controller),
) -> HTMLResponse:
    return controller.render_landing(payload, asset_base_url=asset_base_url)


@router.post(
    "/assets",
    status_code=201,
    response_model=LandingAssetResult,
    responses={
        201: {"model": LandingAssetResult, "description": "Asset guardado"},
        400: {"model": ErrorResponse, "description": "Archivo inválido"},
        413: {"model": ErrorResponse, "description": "Archivo demasiado grande"},
    },
)
async def upload_landing_asset(
    file: UploadFile = File(...),
    controller: LandingController = Depends(get_landing_controller),
) -> LandingAssetResult:
    return await controller.upload_asset(file)


@router.get(
    "/assets/{filename:path}",
    responses={
        200: {"description": "Archivo binario del asset"},
        400: {"model": ErrorResponse, "description": "Nombre de archivo inválido"},
        404: {"model": ErrorResponse, "description": "Asset no encontrado"},
    },
)
def get_landing_asset(
    filename: str,
    controller: LandingController = Depends(get_landing_controller),
) -> Response:
    return controller.get_asset(filename)


@router.delete(
    "/assets/{filename:path}",
    status_code=204,
    responses={
        204: {"description": "Asset eliminado (idempotente)"},
        400: {"model": ErrorResponse, "description": "Nombre de archivo inválido"},
    },
)
def delete_landing_asset(
    filename: str,
    controller: LandingController = Depends(get_landing_controller),
) -> Response:
    return controller.delete_asset(filename)
