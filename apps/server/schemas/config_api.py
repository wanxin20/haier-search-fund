from __future__ import annotations

from pydantic import BaseModel


class ConfigKeyValue(BaseModel):
    key: str
    value: ConfigValueData | None


class ConfigValueData(BaseModel):
    class Config:
        extra = "allow"
