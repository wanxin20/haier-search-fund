from __future__ import annotations

from pydantic import BaseModel
from typing import Generic, TypeVar

T = TypeVar("T")


class MessageResponse(BaseModel):
    detail: str


class IdResponse(BaseModel):
    id: str
    detail: str


class PaginatedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int


class ErrorBody(BaseModel):
    code: str
    message: str
    detail: ErrorDetail | None = None


class ErrorDetail(BaseModel):
    allowed: list[str] | None = None
    current: str | None = None
    target: str | None = None
    violations: list[ScanIssueSchema] | None = None


class ScanIssueSchema(BaseModel):
    line: int
    col: int
    severity: str
    message: str
