"""Frontmatter 解析 — SKILL.md / Agent prompt 共享的 YAML frontmatter 解析器。"""

from __future__ import annotations

import re

_FRONTMATTER_RE = re.compile(r"^---\s*\n(.*?)\n---\s*\n", re.DOTALL)


def parse_frontmatter(raw: str) -> tuple[dict[str, str], str]:
    """解析带 YAML frontmatter 的 Markdown 文件，返回 (metadata, body)。

    使用简单 key: value 解析，无需 PyYAML 依赖。
    支持带引号的值和包含冒号的值（只按第一个冒号分割）。
    """
    m = _FRONTMATTER_RE.match(raw)
    if not m:
        return {}, raw.strip()

    fm: dict[str, str] = {}
    for line in m.group(1).splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        colon = line.find(":")
        if colon > 0:
            key = line[:colon].strip()
            val = line[colon + 1:].strip()
            # 去除引号
            if len(val) >= 2 and val[0] == val[-1] and val[0] in ('"', "'"):
                val = val[1:-1]
            # 跳过 YAML 列表项和嵌套映射
            if key and not key.startswith("-"):
                fm[key] = val

    body = raw[m.end():]
    return fm, body.strip()
