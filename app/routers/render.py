from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import HTMLResponse

from app.controllers.render_controller import RenderController
from app.dependencies import get_render_controller
from app.schemas.page import RenderPageRequest
from app.schemas.responses import ErrorResponse

router = APIRouter(prefix="/api/v1", tags=["render"])


@router.post(
    "/render",
    response_class=HTMLResponse,
    responses={
        200: {"content": {"text/html": {}}, "description": "HTML renderizado en memoria"},
        400: {"model": ErrorResponse, "description": "Error de validación"},
    },
)
def render_page(
    payload: RenderPageRequest,
    controller: RenderController = Depends(get_render_controller),
) -> HTMLResponse:
    return controller.render_page(payload)
