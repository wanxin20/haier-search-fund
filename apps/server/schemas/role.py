from __future__ import annotations

from pydantic import BaseModel


class RolePermissionsResponse(BaseModel):
    """Map of role -> list of permissions"""
    class Config:
        extra = "allow"


class MyPermissionsResponse(BaseModel):
    role: str
    permissions: list[str]
