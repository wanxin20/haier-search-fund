"""消息内容处理工具 — 从 SDK 的多种 content 形态提取纯文本。"""

from __future__ import annotations

from typing import Any


def blocks_to_text(raw_content: Any) -> str:
    """将 SDK 的 message.content 展平为纯文本。

    content 可能是：
    - str：直接返回
    - list[dict]：取 type=='text' 的 block
    - list[object]：取 .text 属性
    - 其他：str() 兜底
    """
    if isinstance(raw_content, str):
        return raw_content.strip()
    if isinstance(raw_content, list):
        parts: list[str] = []
        for block in raw_content:
            if isinstance(block, dict):
                if block.get("type") == "text":
                    parts.append(block.get("text", ""))
            elif hasattr(block, "text"):
                parts.append(block.text)
        return "".join(parts).strip()
    return str(raw_content).strip()
