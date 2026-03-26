"""Shared API response models."""

from pydantic import BaseModel


class OkResponse(BaseModel):
    ok: bool
