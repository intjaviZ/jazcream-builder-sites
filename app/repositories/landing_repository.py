from __future__ import annotations

from typing import Protocol

from app.schemas.responses import LandingMeta


class LandingRepository(Protocol):
    def save_landing(self, html: str, meta: LandingMeta) -> bool:
        """Persists landing HTML and metadata. Returns True if newly created, False if updated."""
        ...

    def get_meta(self) -> LandingMeta | None:
        """Reads metadata for the published landing page, or None if not published."""
        ...

    def save_asset(self, filename: str, content: bytes) -> None:
        """Atomically writes a static asset inside dist/<landing_dir>/assets/."""
        ...

    def read_asset(self, filename: str) -> bytes | None:
        """Reads a static asset from dist/<landing_dir>/assets/, or None if missing."""
        ...

    def delete_asset(self, filename: str) -> None:
        """Deletes a static asset from dist/<landing_dir>/assets/. Idempotent."""
        ...
