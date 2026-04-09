"""子 Agent 定义 — 从配置文件加载投研专业分工。

通过 SDK 的 agents 参数注册，主 Agent 可按需调度子 Agent。
每个子 Agent 有独立的 prompt 和模型配置。

配置文件位于 ~/.haier-agent/prompts/agents/ 目录下，
每个 .md 文件定义一个子 Agent（frontmatter 元数据 + body 作为 prompt）。
"""

from __future__ import annotations

from claude_agent_sdk.types import AgentDefinition

from .prompt_loader import load_agent_configs


def build_agents() -> dict[str, AgentDefinition]:
    """构建子 Agent 定义，传入 ClaudeAgentOptions.agents。

    从 ~/.haier-agent/prompts/agents/*.md 加载配置（30s 缓存）。
    """
    configs = load_agent_configs()
    agents: dict[str, AgentDefinition] = {}
    for cfg in configs:
        agents[cfg["name"]] = AgentDefinition(
            description=cfg["description"],
            prompt=cfg["prompt"],
            model=cfg["model"],
        )
    return agents
