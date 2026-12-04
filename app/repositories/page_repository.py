from __future__ import annotations

from pathlib import Path
from typing import Protocol

from app.schemas.responses import PageMeta


class PageRepository(Protocol):
    def save_page(self, slug: str, html: str, meta: PageMeta) -> bool:
        """Persists page HTML and metadata. Returns True if newly created, False if updated."""
        ...

    def delete_page(self, slug: str) -> None:
        """Deletes page HTML directory and metadata file. Idempotent."""
        ...

    def get_meta(self, slug: str) -> PageMeta | None:
        """Reads metadata for a published page, or None if it does not exist."""
        ...

    def list_metas(self) -> list[PageMeta]:
        """Scans all persisted page metadata files."""
        ...

    def write_dist_file(self, relative_path: Path, content: str) -> None:
        """Atomically writes a generated site file inside OUTPUT_DIR."""
        ...

    def remove_unused_category_dirs(self, active_category_slugs: set[str]) -> None:
        """Removes category directories under dist/categoria/ that no longer have pages."""
        ...
