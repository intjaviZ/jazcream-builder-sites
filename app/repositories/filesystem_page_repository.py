from __future__ import annotations

import os
import shutil
import tempfile
from pathlib import Path

from app.core.errors import ErrorDetail, ValidationAppError
from app.schemas.page import SLUG_REGEX
from app.schemas.responses import PageMeta


class FileSystemPageRepository:
    def __init__(self, output_dir: Path, data_dir: Path) -> None:
        self._output_dir = output_dir
        self._data_dir = data_dir
        self._meta_dir = data_dir / "meta"

    def _validate_safe_slug(self, slug: str) -> None:
        if not slug or len(slug) > 80 or not SLUG_REGEX.fullmatch(slug):
            raise ValidationAppError(
                "El slug no es válido.",
                details=[ErrorDetail(field="slug", issue="formato de slug inválido")],
            )

    def _resolve_within(self, base_dir: Path, target_path: Path) -> Path:
        resolved_base = base_dir.resolve()
        resolved_target = target_path.resolve()
        if not resolved_target.is_relative_to(resolved_base):
            raise ValidationAppError(
                "La ruta solicitada no es válida.",
                details=[ErrorDetail(field="slug", issue="ruta fuera del directorio permitido")],
            )
        return resolved_target

    def _atomic_write_text(self, target_path: Path, content: str) -> None:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="w",
                encoding="utf-8",
                newline="\n",
                dir=target_path.parent,
                prefix=".tmp-",
                suffix=".tmp",
                delete=False,
            ) as tmp_file:
                tmp_path = Path(tmp_file.name)
                tmp_file.write(content)
                tmp_file.flush()
                os.fsync(tmp_file.fileno())
            os.replace(tmp_path, target_path)
            tmp_path = None
        finally:
            if tmp_path is not None and tmp_path.exists():
                tmp_path.unlink(missing_ok=True)

    def _page_dir(self, slug: str) -> Path:
        self._validate_safe_slug(slug)
        return self._resolve_within(self._output_dir, self._output_dir / slug)

    def _meta_file(self, slug: str) -> Path:
        self._validate_safe_slug(slug)
        return self._resolve_within(self._meta_dir, self._meta_dir / f"{slug}.json")

    def save_page(self, slug: str, html: str, meta: PageMeta) -> bool:
        page_dir = self._page_dir(slug)
        html_path = self._resolve_within(self._output_dir, page_dir / "index.html")
        meta_path = self._meta_file(slug)

        created = not meta_path.exists() and not html_path.exists()
        self._atomic_write_text(html_path, html)
        self._atomic_write_text(meta_path, meta.model_dump_json(indent=2))
        return created

    def delete_page(self, slug: str) -> None:
        page_dir = self._page_dir(slug)
        meta_path = self._meta_file(slug)

        if page_dir.exists():
            shutil.rmtree(page_dir, ignore_errors=False)
        meta_path.unlink(missing_ok=True)

    def get_meta(self, slug: str) -> PageMeta | None:
        meta_path = self._meta_file(slug)
        if not meta_path.exists():
            return None
        raw = meta_path.read_text(encoding="utf-8")
        return PageMeta.model_validate_json(raw)

    def list_metas(self) -> list[PageMeta]:
        if not self._meta_dir.exists():
            return []
        metas: list[PageMeta] = []
        for meta_file in sorted(self._meta_dir.glob("*.json")):
            if meta_file.is_file():
                raw = meta_file.read_text(encoding="utf-8")
                metas.append(PageMeta.model_validate_json(raw))
        return metas

    def write_dist_file(self, relative_path: Path, content: str) -> None:
        if relative_path.is_absolute():
            raise ValidationAppError(
                "La ruta de salida debe ser relativa.",
                details=[ErrorDetail(field="path", issue="ruta absoluta no permitida")],
            )
        target_path = self._resolve_within(self._output_dir, self._output_dir / relative_path)
        self._atomic_write_text(target_path, content)

    def remove_unused_category_dirs(self, active_category_slugs: set[str]) -> None:
        category_root = self._resolve_within(self._output_dir, self._output_dir / "categoria")
        if not category_root.exists():
            return
        for child in category_root.iterdir():
            if child.is_dir() and child.name not in active_category_slugs:
                safe_child = self._resolve_within(category_root, child)
                shutil.rmtree(safe_child, ignore_errors=False)
