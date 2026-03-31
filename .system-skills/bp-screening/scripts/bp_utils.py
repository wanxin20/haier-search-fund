"""BP 识别与初筛 — 共享工具函数。"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


class BPFileNotFoundError(Exception):
    """文件不存在异常。"""


def load_json(path: str) -> dict[str, Any]:
    """加载 JSON 文件，文件不存在时抛出 BPFileNotFoundError。"""
    p = Path(path)
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f)
    except FileNotFoundError:
        raise BPFileNotFoundError(f"文件不存在: {path}")


def save_json(path: str, data: dict[str, Any]) -> None:
    """保存 JSON 文件（自动创建父目录）。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def save_text(path: str, content: str) -> None:
    """保存文本文件（自动创建父目录）。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8") as f:
        f.write(content)


def nested_get(data: dict[str, Any], path: str) -> Any:
    """按点分路径获取嵌套字段值。"""
    keys = path.split(".")
    current = data
    for key in keys:
        if isinstance(current, dict):
            current = current.get(key)
        else:
            return None
        if current is None:
            return None
    return current


def utc_now_iso() -> str:
    """返回当前 UTC 时间的 ISO 格式字符串。"""
    return datetime.now(timezone.utc).isoformat()
