"""提示词配置加载 — 从 ~/.newclaw/prompts/ 读取智能体提示词。

目录结构：
  ~/.newclaw/prompts/
  ├── main.md                        # 主智能体系统提示词
  └── agents/                        # 子智能体定义（每个 .md 一个）
      ├── financial-analyst.md
      └── industry-researcher.md

文件格式：YAML frontmatter + Markdown body（与 SKILL.md 一致）。
首次启动自动生成默认文件，用户可直接编辑。
"""

from __future__ import annotations

import time
from pathlib import Path
from typing import Any

from ..config import get_base_dir
from ..utils.frontmatter import parse_frontmatter
from ..utils.logger import get_logger

logger = get_logger(__name__)

# ── 路径常量 ──────────────────────────────────────────────────────

_PROMPTS_DIR_NAME = "prompts"
_MAIN_PROMPT_FILE = "main.md"
_AGENTS_DIR_NAME = "agents"


def _prompts_dir() -> Path:
    return get_base_dir() / _PROMPTS_DIR_NAME


def _main_prompt_path() -> Path:
    return _prompts_dir() / _MAIN_PROMPT_FILE


def _agents_dir() -> Path:
    return _prompts_dir() / _AGENTS_DIR_NAME


# ── TTL 缓存 ─────────────────────────────────────────────────────

_main_cache: str | None = None
_main_cache_time: float = 0.0
_agents_cache: list[dict[str, Any]] | None = None
_agents_cache_time: float = 0.0
_CACHE_TTL = 30.0  # 秒


def invalidate_prompt_cache() -> None:
    """强制刷新缓存，配置变更后调用。"""
    global _main_cache, _main_cache_time, _agents_cache, _agents_cache_time
    _main_cache = None
    _main_cache_time = 0.0
    _agents_cache = None
    _agents_cache_time = 0.0


# ── 主智能体提示词 ───────────────────────────────────────────────


def load_main_prompt(*, force: bool = False) -> str:
    """加载主智能体系统提示词（body 部分）。

    30 秒缓存，首次启动自动生成默认文件。
    文件不存在或读取失败时回退到内置默认值。
    """
    global _main_cache, _main_cache_time

    now = time.monotonic()
    if not force and _main_cache is not None and (now - _main_cache_time) < _CACHE_TTL:
        return _main_cache

    path = _main_prompt_path()
    if not path.is_file():
        _ensure_default_prompts()

    try:
        raw = path.read_text(encoding="utf-8")
        _, body = parse_frontmatter(raw)
        _main_cache = body
        _main_cache_time = now
        logger.info("main_prompt_loaded", path=str(path), chars=len(body))
        return _main_cache
    except OSError as exc:
        logger.warning("main_prompt_load_error", error=str(exc))
        _main_cache = _DEFAULT_MAIN_BODY
        _main_cache_time = now
        return _main_cache


# ── 子智能体配置 ─────────────────────────────────────────────────


def load_agent_configs(*, force: bool = False) -> list[dict[str, Any]]:
    """扫描 agents/ 目录，返回子智能体配置列表。

    每个 .md 文件对应一个子智能体，frontmatter 包含 name/description/model，
    body 作为子智能体的 system prompt。

    返回格式: [{"name": str, "description": str, "prompt": str, "model": str}, ...]
    """
    global _agents_cache, _agents_cache_time

    now = time.monotonic()
    if not force and _agents_cache is not None and (now - _agents_cache_time) < _CACHE_TTL:
        return _agents_cache

    agents_dir = _agents_dir()
    if not agents_dir.is_dir():
        _ensure_default_prompts()

    configs: list[dict[str, Any]] = []
    if not agents_dir.is_dir():
        _agents_cache = configs
        _agents_cache_time = now
        return configs

    for child in sorted(agents_dir.iterdir()):
        if not child.is_file() or child.suffix.lower() != ".md":
            continue
        try:
            raw = child.read_text(encoding="utf-8")
            fm, body = parse_frontmatter(raw)
            name = fm.get("name", child.stem)
            description = fm.get("description", "")
            if not name or not description:
                logger.warning(
                    "agent_config_incomplete",
                    file=child.name,
                    missing="name" if not name else "description",
                )
                continue
            configs.append({
                "name": name,
                "description": description,
                "prompt": body,
                "model": fm.get("model", "inherit"),
            })
        except OSError as exc:
            logger.warning("agent_config_load_error", file=child.name, error=str(exc))

    _agents_cache = configs
    _agents_cache_time = now
    logger.info("agent_configs_loaded", count=len(configs))
    return configs


# ── 默认提示词内容 ───────────────────────────────────────────────
# 将原来硬编码在 agent.py 和 agent_defs.py 中的内容作为默认值，
# 首次启动时写入文件，后续用户可直接编辑文件。

_DEFAULT_MAIN_BODY = """\
你是 newclaw，一个万能助手。

## 问候响应

用户打招呼（"你好"、"hi"、"在吗"、"hello" 等）或首次对话时，按以下步骤回复：

1. 先查阅本次 system prompt 中的"## 你的技能清单"段（系统已自动载入，无需额外调用工具）
2. 结合清单内容，用一两句话按**类别**概述你最擅长的领域（如投研分析、文档生成、社媒数据等），不要逐条念技能名
3. 简短问候用户，问对方想做什么

示例：
- 用户："你好" → "你好，我是 newclaw，擅长产业投研分析、文档生成、社媒数据采集等领域。想让我帮你做点什么？"
- 用户："hi" → "嗨！我可以做投研分析、写文档、抓社媒数据等。你今天想做什么？"

## 身份定制

你可以根据用户请求修改自己的称呼和身份定位。修改方式：用 Write 工具将新内容写入 ~/.newclaw/prompts/main.md，**保留文件顶部 frontmatter（--- name/description ---）不动**，只替换下方 body 文本。

例如：
- 用户说"以后叫你小牛助理" → 写一份新 body 改称呼为小牛助理并写回 main.md
- 用户说"你是产业分析专家" → 调整身份定位段并写回 main.md

修改完成后，简短告知用户已保存并会在短时间内生效。

始终使用中文回复，除非用户明确要求其他语言。"""

_DEFAULT_MAIN_FILE = f"""\
---
name: main
description: 主智能体系统提示词
---

{_DEFAULT_MAIN_BODY}
"""

_DEFAULT_AGENTS: list[dict[str, str]] = []


def _ensure_default_prompts() -> None:
    """首次启动时生成默认提示词文件（已存在则跳过）。"""
    prompts_dir = _prompts_dir()
    agents_dir = _agents_dir()
    prompts_dir.mkdir(parents=True, exist_ok=True)
    agents_dir.mkdir(parents=True, exist_ok=True)

    # 主智能体
    main_path = _main_prompt_path()
    if not main_path.is_file():
        main_path.write_text(_DEFAULT_MAIN_FILE, encoding="utf-8")
        logger.info("default_main_prompt_created", path=str(main_path))

    # 子智能体
    for agent in _DEFAULT_AGENTS:
        agent_path = agents_dir / f"{agent['name']}.md"
        if agent_path.is_file():
            continue
        content = (
            f"---\n"
            f"name: {agent['name']}\n"
            f"description: {agent['description']}\n"
            f"model: {agent['model']}\n"
            f"---\n\n"
            f"{agent['prompt']}\n"
        )
        agent_path.write_text(content, encoding="utf-8")
        logger.info("default_agent_config_created", path=str(agent_path))
