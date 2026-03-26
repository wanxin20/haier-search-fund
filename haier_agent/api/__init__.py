"""Shared API response models and helpers."""

from pydantic import BaseModel
from fastapi.responses import JSONResponse


class OkResponse(BaseModel):
    ok: bool


def error_response(
    status: int, code: str, message: str, detail: dict | None = None
) -> JSONResponse:
    """Return error in shared convention format (see shared/schemas/error_codes.json)."""
    body: dict = {"code": code, "message": message}
    if detail:
        body["detail"] = detail
    return JSONResponse(status_code=status, content=body)
