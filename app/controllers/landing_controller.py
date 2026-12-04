from __future__ import annotations

from fastapi import Response, UploadFile
from fastapi.responses import HTMLResponse

from app.schemas.landing import LandingSnapshot, RenderLandingRequest
from app.schemas.responses import LandingAssetResult, LandingMeta, LandingResult
from app.services.landing_service import LandingService


class LandingController:
    def __init__(self, landing_service: LandingService) -> None:
        self._landing_service = landing_service

    def put_landing(
        self,
        snapshot: LandingSnapshot,
        response: Response,
    ) -> LandingResult:
        result = self._landing_service.publish_landing(snapshot)
        response.status_code = 201 if result.created else 200
        return result

    def get_landing(self) -> LandingMeta:
        return self._landing_service.get_landing_meta()

    def render_landing(
        self,
        payload: RenderLandingRequest,
        *,
        asset_base_url: str | None = None,
    ) -> HTMLResponse:
        html = self._landing_service.render_preview(
            payload,
            asset_base_url=asset_base_url,
        )
        return HTMLResponse(content=html, status_code=200)

    async def upload_asset(self, file: UploadFile) -> LandingAssetResult:
        max_bytes = self._landing_service.max_asset_bytes
        try:
            content = await file.read(max_bytes + 1)
        finally:
            await file.close()

        return self._landing_service.upload_asset(
            original_filename=file.filename,
            content_type=file.content_type,
            content=content,
        )

    def get_asset(self, filename: str) -> Response:
        content, content_type = self._landing_service.get_asset(filename)
        return Response(
            content=content,
            media_type=content_type,
            status_code=200,
            headers={"X-Content-Type-Options": "nosniff"},
        )

    def delete_asset(self, filename: str) -> Response:
        self._landing_service.delete_asset(filename)
        return Response(status_code=204)
