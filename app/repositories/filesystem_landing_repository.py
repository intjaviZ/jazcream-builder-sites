from __future__ import annotations

import os
import tempfile
from pathlib import Path

from app.core.errors import ErrorDetail, ValidationAppError
from app.schemas.landing import is_valid_landing_asset_filename
from app.schemas.responses import LandingMeta


class FileSystemLandingRepository:
    def __init__(
        self,
        output_dir: Path,
        data_dir: Path,
        landing_dir_name: str = "landing",
    ) -> None:
        self._output_dir = output_dir
        self._data_dir = data_dir
        self._landing_dir = self._resolve_within(
            output_dir,
            output_dir / landing_dir_name,
            field="landing_dir_name",
        )
        self._assets_dir = self._resolve_within(
            self._landing_dir,
            self._landing_dir / "assets",
            field="landing_dir_name",
        )
        self._meta_dir = self._resolve_within(
            data_dir,
            data_dir / "landing",
            field="data_dir",
        )
        self._meta_path = self._resolve_within(
            self._meta_dir,
            self._meta_dir / "meta.json",
            field="data_dir",
        )

    def _resolve_within(
        self,
        base_dir: Path,
        target_path: Path,
        *,
        field: str = "filename",
    ) -> Path:
        resolved_base = base_dir.resolve()
        resolved_target = target_path.resolve()
        if not resolved_target.is_relative_to(resolved_base):
            raise ValidationAppError(
                "La ruta solicitada no es válida.",
                details=[
                    ErrorDetail(
                        field=field,
                        issue="ruta fuera del directorio permitido",
                    )
                ],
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

    def _atomic_write_bytes(self, target_path: Path, content: bytes) -> None:
        target_path.parent.mkdir(parents=True, exist_ok=True)
        tmp_path: Path | None = None
        try:
            with tempfile.NamedTemporaryFile(
                mode="wb",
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

    def _asset_path(self, filename: str) -> Path:
        if not is_valid_landing_asset_filename(filename):
            raise ValidationAppError(
                "El nombre del archivo de asset no es válido.",
                details=[
                    ErrorDetail(
                        field="filename",
                        issue="formato de nombre de archivo inválido",
                    )
                ],
            )
        return self._resolve_within(
            self._assets_dir,
            self._assets_dir / filename,
            field="filename",
        )

    def save_landing(self, html: str, meta: LandingMeta) -> bool:
        html_path = self._resolve_within(
            self._output_dir,
            self._landing_dir / "index.html",
            field="landing",
        )
        meta_path = self._resolve_within(
            self._data_dir,
            self._meta_path,
            field="landing",
        )

        created = not meta_path.exists() and not html_path.exists()
        self._atomic_write_text(html_path, html)
        self._atomic_write_text(meta_path, meta.model_dump_json(indent=2))
        return created

    def get_meta(self) -> LandingMeta | None:
        meta_path = self._resolve_within(
            self._data_dir,
            self._meta_path,
            field="landing",
        )
        if not meta_path.exists():
            return None
        raw = meta_path.read_text(encoding="utf-8")
        return LandingMeta.model_validate_json(raw)

    def save_asset(self, filename: str, content: bytes) -> None:
        asset_path = self._asset_path(filename)
        self._atomic_write_bytes(asset_path, content)

    def read_asset(self, filename: str) -> bytes | None:
        asset_path = self._asset_path(filename)
        if not asset_path.exists() or not asset_path.is_file():
            return None
        return asset_path.read_bytes()

    def delete_asset(self, filename: str) -> None:
        asset_path = self._asset_path(filename)
        asset_path.unlink(missing_ok=True)
