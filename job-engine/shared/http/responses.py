from datetime import datetime, timezone
from typing import Any, Literal

from pydantic import BaseModel, Field

from shared.exceptions import JobEngineError


class ResponseMeta(BaseModel):
    timestamp: datetime
    service: str
    request_id: str
    duration_ms: int


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: dict = {}


class SuccessResponse(BaseModel):
    status: Literal["success"] = "success"
    data: Any
    meta: ResponseMeta


class ErrorResponse(BaseModel):
    status: Literal["error"] = "error"
    error: ErrorDetail
    meta: ResponseMeta


def make_success(
    data: Any,
    service: str,
    request_id: str,
    duration_ms: int,
) -> SuccessResponse:
    return SuccessResponse(
        data=data,
        meta=ResponseMeta(
            timestamp=datetime.now(timezone.utc),
            service=service,
            request_id=request_id,
            duration_ms=duration_ms,
        ),
    )


def make_error(
    exc: JobEngineError,
    service: str,
    request_id: str,
    duration_ms: int,
) -> ErrorResponse:
    return ErrorResponse(
        error=ErrorDetail(
            code=exc.error_code,
            message=exc.message,
            details=exc.details,
        ),
        meta=ResponseMeta(
            timestamp=datetime.now(timezone.utc),
            service=service,
            request_id=request_id,
            duration_ms=duration_ms,
        ),
    )
