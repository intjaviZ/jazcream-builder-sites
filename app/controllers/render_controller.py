from __future__ import annotations

from fastapi.responses import HTMLResponse

from app.schemas.page import RenderPageRequest
from app.services.page_service import PageService


class RenderController:
    def __init__(self, page_service: PageService) -> None:
        self._page_service = page_service

    def render_page(self, payload: RenderPageRequest) -> HTMLResponse:
        html = self._page_service.render_preview(payload.to_snapshot())
        return HTMLResponse(content=html, status_code=200)
