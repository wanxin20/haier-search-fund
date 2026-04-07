"""子 Agent 定义 — 投研专业分工。

通过 SDK 的 agents 参数注册，主 Agent 可按需调度子 Agent。
每个子 Agent 有独立的 prompt 和模型配置。
"""

from __future__ import annotations

from claude_agent_sdk.types import AgentDefinition


def build_agents() -> dict[str, AgentDefinition]:
    """构建子 Agent 定义，传入 ClaudeAgentOptions.agents。"""
    return {
        "financial-analyst": AgentDefinition(
            description="财务分析专家 — 财报解读、估值建模、财务指标对比",
            prompt=(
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
            model="inherit",
        ),
        "industry-researcher": AgentDefinition(
            description="行业研究员 — 行业分析、竞争格局、政策解读",
            prompt=(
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
            model="inherit",
        ),
    }
