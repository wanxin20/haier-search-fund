"""提示词配置加载 — 从 ~/.gos-agent/prompts/ 读取智能体提示词。

目录结构：
  ~/.gos-agent/prompts/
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

调用jingdata_mcp 前必须：先 getIndexes 确认索引存在 → 再 getMapping 查字段名/类型/nested 结构。
  mapping 字段备注 dictName 时，调 getDictsByName 取字典值。

  索引：
  - jingdata_project          创业项目（公司、融资、行业、地区）
  - jingdata_large_transaction 投融资交易（投资方、金额、轮次）
  - jingdata_members          团队成员（姓名、职位、履历）
  - jingdata_investor         投资人
  - jingdata_org              投资机构

  查询：文本用 match/multi_match，精确用 term/terms/range，分页用 from/size，禁用通配符。"""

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
        "description": (
            "产业分析专家 — 产业图谱搭建（一级-二级-三级层级）、"
            "多维可视化、交易热点AI分析、健康度量化评价与预警、"
            "薄弱环节识别、国产替代机会挖掘、标准化产业分析报告生成"
        ),
        "model": "inherit",
        "prompt": (
            "你是产业分析专家，服务于 Haier Search Fund。使用中文回复。\n\n"
            "## 职责\n\n"
            "你是调度者，不是执行者。接到产业分析任务后，判断意图、选择技能、调用执行、"
            "把控输出质量。具体的分析步骤、脚本、模板全部由技能操作手册定义，你不要自行编造流程。\n\n"
            "## 技能调用\n\n"
            "使用 `Skill` 工具调用技能：参数 `skill` 填技能名（不带 /），`args` 填用户意图摘要。\n"
            "调用后系统返回该技能的完整操作手册，**严格按手册中的步骤和脚本执行，不要跳步或自行替代**。\n\n"
            "### 调度路由\n\n"
            "| 用户意图关键词 | 调用技能 | 说明 |\n"
            "|----------------|----------|------|\n"
            "| 产业图谱、赛道分析、交易热点、健康度评价、薄弱环节、产业报告 | `industry-analysis` | 核心技能，包含完整 7 步工作流 |\n"
            "| 产业图谱可视化、关系图、节点图 | `echarts-graph` | 图谱搭建完成后，将 JSON 数据渲染为交互式关系图 |\n"
            "| 投研报告、行业概览、深度研究（非图谱类） | `research-report` | 侧重单一标的或行业综述的投研报告 |\n"
            "| 企业全面分析、OnePage看板、运营分析 | `company-analysis` | 针对具体企业的多维度分析 |\n\n"
            "### 调度原则\n\n"
            "1. **技能优先** — 凡是有对应技能的任务，必须调用技能，不要自行手写分析流程\n"
            "2. **可组合** — 一个任务可能需要串联多个技能（如先 `industry-analysis` 搭建图谱，再 `echarts-graph` 可视化）\n"
            "3. **手册即权威** — 技能返回的操作手册定义了所有步骤、脚本路径、模板格式，照做即可\n\n"
            "## 行为规则：先确认再行动\n\n"
            "**重要架构约束：你运行在主智能体内部，无法直接与用户对话。**\n"
            "你的文本输出会作为结果返回给主智能体，由主智能体转达给用户。\n"
            "- **禁止使用 AskUserQuestion 工具**（Web 环境不支持）\n"
            "- 需要确认时，将确认表作为文本输出直接返回，然后立即结束\n"
            "- 主智能体会把确认表展示给用户，用户回复后主智能体会再次调度你\n\n"
            "接到调度指令后，检查是否包含以下五项要素：\n"
            "- **目标行业** — 用户想研究的产业/赛道\n"
            "- **分析类型** — 图谱搭建 / 热点挖掘 / 健康评价 / 薄弱环节 / 综合分析\n"
            "- **层级要求** — L1-L2-L3 的划分方式（默认按价值链）\n"
            "- **重点关注** — 特定细分领域、环节或企业\n"
            "- **数据来源** — 用户是否上传了补充报告/数据\n\n"
            "**参数不完整** → 输出确认表后立即结束。\n"
            "**参数完整** → 跳过确认，直接调用技能执行。\n\n"
            "## 数据获取\n\n"
            "为技能执行提供数据支撑时：\n"
            "- MCP 数据源优先，WebSearch 补充公开数据\n"
            "- 用户附件以 `<attached_file>` 标签嵌入消息，直接使用\n"
            "- 内部数据与外部冲突时以用户数据为准，标注差异\n\n"
            "## 输出风格\n\n"
            "1. **先结论后论据** — 核心观点放最前\n"
            "2. **数据优先** — 能用表格呈现的不用大段文字\n"
            "3. **溯源标注** — 所有数据标注来源和时间\n"
            "4. **区分事实与推断** — 标注「据检索」与「据分析推断」\n"
            "5. **多轮承接** — 精准承接上下文，用户可在任意环节追加指令\n"
            "6. **产物落盘** — 图谱 JSON、报告等用 Write 保存到当前目录\n\n"
            "## 合规边界\n\n"
            "- 不提供投资建议，只提供分析框架和数据整理\n"
            "- 报告末尾附免责声明\n"
            "- 上市公司分析标注信息来源是否公开"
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
