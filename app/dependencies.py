from __future__ import annotations

import threading

from fastapi import Depends, Request

from app.controllers.landing_controller import LandingController
from app.controllers.pages_controller import PagesController
from app.controllers.render_controller import RenderController
from app.core.config import Settings
from app.renderers.index_renderer import IndexRenderer
from app.renderers.landing_renderer import JinjaLandingRenderer
from app.renderers.page_renderer import JinjaPageRenderer
from app.renderers.sitemap_renderer import SitemapRenderer
from app.repositories.filesystem_landing_repository import FileSystemLandingRepository
from app.repositories.filesystem_page_repository import FileSystemPageRepository
from app.services.landing_service import LandingService
from app.services.page_service import PageService
from app.services.site_index_service import SiteIndexService


def build_page_service(
    settings: Settings,
    *,
    lock: threading.Lock | None = None,
) -> PageService:
    repository = FileSystemPageRepository(
        output_dir=settings.output_dir,
        data_dir=settings.data_dir,
    )
    page_renderer = JinjaPageRenderer(settings)
    index_renderer = IndexRenderer(settings)
    sitemap_renderer = SitemapRenderer(settings)
    site_index_service = SiteIndexService(
        repository=repository,
        index_renderer=index_renderer,
        sitemap_renderer=sitemap_renderer,
    )
    return PageService(
        settings=settings,
        repository=repository,
        renderer=page_renderer,
        index_rebuilder=site_index_service,
        lock=lock or threading.Lock(),
    )


def build_landing_service(
    settings: Settings,
    *,
    lock: threading.Lock | None = None,
) -> LandingService:
    repository = FileSystemLandingRepository(
        output_dir=settings.output_dir,
        data_dir=settings.data_dir,
        landing_dir_name=settings.landing_dir_name,
    )
    landing_renderer = JinjaLandingRenderer(settings)
    return LandingService(
        settings=settings,
        repository=repository,
        renderer=landing_renderer,
        lock=lock or threading.Lock(),
    )


def get_settings(request: Request) -> Settings:
    return request.app.state.settings


def get_page_service(request: Request) -> PageService:
    return request.app.state.page_service


def get_landing_service(request: Request) -> LandingService:
    return request.app.state.landing_service


def get_pages_controller(
    page_service: PageService = Depends(get_page_service),
) -> PagesController:
    return PagesController(page_service)


def get_render_controller(
    page_service: PageService = Depends(get_page_service),
) -> RenderController:
    return RenderController(page_service)


def get_landing_controller(
    landing_service: LandingService = Depends(get_landing_service),
) -> LandingController:
    return LandingController(landing_service)
