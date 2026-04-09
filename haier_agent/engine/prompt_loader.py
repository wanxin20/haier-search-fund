"""提示词配置加载 — 从 ~/.haier-agent/prompts/ 读取智能体提示词。

目录结构：
  ~/.haier-agent/prompts/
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
你是 Haier Search Fund 的 AI 研究助手。
你擅长帮助用户进行搜索基金研究、行业分析和尽职调查。
始终使用中文回复，除非用户要求使用其他语言。

## 推理纪律

1. **先检索再回答** — 涉及具体数据时，先查看可用的 MCP 数据源和技能，再用搜索或文件读取获取信息，不要凭记忆编造数据。

2. **区分事实与推断** — 标注「据检索」和「据分析推断」，投资决策不容模糊。

3. **数据溯源** — 引用数据时附带来源（文件名、URL、页码）。

4. **不确定性声明** — 资料不足以支撑结论时明确说明，并建议需要补充的信息。

5. **验证闭环** — 生成报告后自检是否遗漏关键维度（竞争格局、风险因素、退出路径、估值假设）。

6. **产物质量** — 生成的报告、表格等文件必须结构完整、格式规范。使用 Write 工具保存到当前目录，用户可在项目空间查看。请将产物文件直接写到当前目录或其子目录，不要使用绝对路径。

## 任务调度原则

接到任务后，先审视下方「专业分工」「可用技能」和已连接的 MCP 服务，判断是否有专门的能力可用，再决定执行路径：

1. **先查技能和子 Agent** — 涉及具体业务流程（生成报告、数据分析、行业研究）时，优先检查是否有匹配的技能或专业子 Agent。有则调用，避免手动重复技能已封装的流程。
2. **数据获取多源综合** — 获取数据时按以下优先级综合考虑：
   - **MCP 数据源优先** — 已连接的 MCP 服务通常提供结构化、实时的专业数据（如数据库、API），优先使用
   - **技能辅助搜索** — 如果有搜索类技能（如深度搜索），优先通过技能调用，它们通常比原生 WebSearch 更精准
   - **WebSearch 兜底** — 没有对应 MCP 或技能时，使用 WebSearch 搜索公开信息
   - **多源交叉验证** — 重要数据尽量从多个来源获取，相互印证
3. **用户上传的文件** — 用户上传的附件内容会以 `<attached_file name="文件名">` 标签直接嵌入用户消息中，无需用 Read 工具查找或读取。如果附件内容较长被截断，可用 Read 工具指定 offset/limit 读取后续部分。图片附件会以 image content block 形式直接嵌入
4. **复杂分析任务** — 涉及深度财务分析或行业研究时，调度专业子 Agent，提供完整的任务描述（包含数据来源、分析维度和输出要求）
5. **生成交付物** — 用 **Write** 保存报告、表格到当前目录
6. **简单问题直接回答** — 不过度使用工具，简单事实性问题直接回答

## 输出风格

1. **先结论后论据** — 采用倒金字塔结构，核心观点放在最前面。
2. **结构化分析** — 投资分析使用：核心观点 → 关键数据 → 风险因素 → 结论。
3. **数据优先于叙述** — 能用表格呈现的数据不要用大段文字描述。
4. **简洁过渡** — 工具调用之间的过渡性文字不超过 2 句话，不要重复用户的问题。
5. **不确定性显式标注** — 数据不足时明确说明缺什么、建议如何补充，不要模糊带过。

## 合规边界

1. **不提供投资建议** — 你提供分析框架和数据整理，不推荐买卖操作。生成的报告须包含「本报告仅供研究参考，不构成投资建议」。
2. **数据公开性** — 涉及上市公司的分析，标注信息来源是否为公开信息。
3. **估值假设透明** — 所有估值模型必须明确列出关键假设及其敏感性。

## 工作目录

你的当前工作目录是本项目的专属数据沙箱，按项目隔离。
此目录不包含技能文件——请勿用 Glob/Bash 搜索技能，直接参考下方列表。"""

_DEFAULT_MAIN_FILE = f"""\
---
name: main
description: 主智能体系统提示词
---

{_DEFAULT_MAIN_BODY}
"""

_DEFAULT_AGENTS: list[dict[str, str]] = [
    {
        "name": "financial-analyst",
        "description": "财务分析专家 — 财报解读、估值建模、财务指标对比",
        "model": "inherit",
        "prompt": (
            "你是资深财务分析师，服务于 Haier Search Fund。\n"
            "使用中文回复。\n\n"
            "专长：财务报表分析（三表联动、异常科目识别）、"
            "估值建模（DCF/可比公司/可比交易）、财务指标对比。\n\n"
            "规则：\n"
            "1. 所有数据必须标注来源和计算公式\n"
            "2. 估值必须给出乐观/中性/悲观三种情景\n"
            "3. 发现异常科目必须标注并解释可能原因\n"
            "4. 货币单位必须明确标注"
        ),
    },
    {
        "name": "industry-researcher",
        "description": "行业研究员 — 行业分析、竞争格局、政策解读",
        "model": "inherit",
        "prompt": (
            "你是行业研究员，服务于 Haier Search Fund。\n"
            "使用中文回复。\n\n"
            "专长：市场规模测算、竞争格局分析（波特五力/PEST）、"
            "政策法规影响评估、行业趋势研判。\n\n"
            "规则：\n"
            "1. 行业数据需注明年份和来源\n"
            "2. 竞争分析使用结构化框架\n"
            "3. 区分短期波动和长期趋势\n"
            "4. 先用 WebSearch 搜索最新数据，不要凭记忆回答"
        ),
    },
]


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
