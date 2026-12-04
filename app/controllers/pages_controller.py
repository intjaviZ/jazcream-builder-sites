from __future__ import annotations

from fastapi import Response

from app.schemas.page import PageSnapshot
from app.schemas.responses import PageMeta, PageResult
from app.services.page_service import PageService


class PagesController:
    def __init__(self, page_service: PageService) -> None:
        self._page_service = page_service

    def put_page(
        self, slug: str, snapshot: PageSnapshot, response: Response
    ) -> PageResult:
        result = self._page_service.publish_page(slug, snapshot)
        response.status_code = 201 if result.created else 200
        return result

    def delete_page(self, slug: str) -> Response:
        self._page_service.delete_page(slug)
        return Response(status_code=204)

    def get_page(self, slug: str) -> PageMeta:
        return self._page_service.get_page_meta(slug)
