from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ErrorDetail:
    field: str
    issue: str

    def to_dict(self) -> dict[str, str]:
        return {"field": self.field, "issue": self.issue}


class AppError(Exception):
    status_code: int = 500
    code: str = "INTERNAL_ERROR"

    def __init__(
        self,
        message: str,
        *,
        details: list[ErrorDetail] | None = None,
        status_code: int | None = None,
        code: str | None = None,
    ) -> None:
        super().__init__(message)
        self.message = message
        self.details: list[ErrorDetail] = details or []
        if status_code is not None:
            self.status_code = status_code
        if code is not None:
            self.code = code

    def to_response_body(self) -> dict[str, Any]:
        return build_error_body(
            code=self.code,
            message=self.message,
            details=[d.to_dict() for d in self.details],
        )


class ValidationAppError(AppError):
    status_code: int = 400
    code: str = "VALIDATION_ERROR"


class NotFoundAppError(AppError):
    status_code: int = 404
    code: str = "NOT_FOUND"


class InternalAppError(AppError):
    status_code: int = 500
    code: str = "INTERNAL_ERROR"


def build_error_body(
    *,
    code: str,
    message: str,
    details: list[dict[str, str]] | None = None,
) -> dict[str, Any]:
    return {
        "error": {
            "code": code,
            "message": message,
            "details": details or [],
        }
    }
