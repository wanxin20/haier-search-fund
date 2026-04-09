"""Workflow CRUD + execution endpoints."""

from __future__ import annotations

import asyncio
from typing import Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field

from . import error_response
from ..server.security import verify_local_token
from ..engine.workflow_runner import WorkflowRunner
from ..utils.streaming import sse_encode, sse_comment
from ..utils.logger import get_logger

logger = get_logger(__name__)

# ── Preset workflow templates ──

PRESET_WORKFLOWS: list[dict] = [
    {
        "id": "industry_analysis",
        "name": "产业分析",
        "description": "行业输入 → 报告检索 → 政策分析 → 五力模型 → 报告生成",
        "category": "研究分析",
        "steps": [
            {
                "id": "market_overview",
                "name": "市场概况检索",
                "type": "agent",
                "config": {"prompt": "请检索并分析该行业的市场概况，包括：市场规模、增长率、主要参与者、产业链上下游结构。使用图表工具生成产业链可视化图。"},
            },
            {
                "id": "policy_analysis",
                "name": "政策与监管分析",
                "type": "agent",
                "config": {"prompt": "分析该行业的政策环境，包括：最新监管政策、政府支持力度、行业准入门槛、合规要求。"},
            },
            {
                "id": "five_forces",
                "name": "五力模型分析",
                "type": "agent",
                "config": {"prompt": "使用波特五力模型分析该行业：供应商议价能力、买方议价能力、新进入者威胁、替代品威胁、现有竞争者。请生成雷达图展示五维评分。"},
            },
            {
                "id": "report_generation",
                "name": "研究报告生成",
                "type": "agent",
                "config": {"prompt": "基于前述分析，生成一份结构化的产业分析报告，包括：执行摘要、市场概况、竞争格局、政策环境、投资建议。输出 Markdown 格式。"},
            },
        ],
    },
    {
        "id": "target_screening",
        "name": "标的筛选",
        "description": "筛选条件 → 企业检索 → 财务预筛 → 排序 → 简报",
        "category": "标的发现",
        "steps": [
            {
                "id": "criteria_setup",
                "name": "筛选条件确认",
                "type": "agent",
                "config": {"prompt": "根据用户输入的行业和偏好，确定筛选标准：行业、地区、收入规模、成长性、盈利能力等关键指标。列出明确的筛选漏斗标准。"},
            },
            {
                "id": "company_search",
                "name": "企业检索与初筛",
                "type": "agent",
                "config": {"prompt": "根据筛选标准检索候选企业，进行初步筛选。列出通过初筛的企业名单，附简要理由。使用表格展示。"},
            },
            {
                "id": "financial_screen",
                "name": "财务预筛",
                "type": "agent",
                "config": {"prompt": "对通过初筛的企业进行财务维度分析：收入增速、毛利率、净利率、负债率、现金流。生成评分排序表。"},
            },
            {
                "id": "shortlist_report",
                "name": "筛选简报",
                "type": "agent",
                "config": {"prompt": "生成标的筛选简报：筛选漏斗统计（全量→初筛→复筛→推荐），推荐标的 Top 5 及推荐理由。使用图表展示漏斗。"},
            },
        ],
    },
    {
        "id": "company_deep_dive",
        "name": "公司深度分析",
        "description": "公司输入 → 数据提取 → 多维分析 → 估值建模 → 投资备忘录",
        "category": "尽职调查",
        "steps": [
            {
                "id": "data_extraction",
                "name": "基础数据提取",
                "type": "agent",
                "config": {"prompt": "提取目标公司的基础信息：公司概况、创始团队、融资历史、核心产品/服务、客户结构、竞争对手。"},
            },
            {
                "id": "multi_dimension",
                "name": "多维度分析",
                "type": "agent",
                "config": {"prompt": "从以下维度分析目标公司：团队能力、技术壁垒、市场空间、商业模式、财务健康度、ESG。为每个维度评分(1-10)，生成雷达图。"},
            },
            {
                "id": "valuation",
                "name": "估值建模",
                "type": "agent",
                "config": {"prompt": "基于可获取的财务数据和行业可比公司，进行估值分析：市场法(P/E、P/S、EV/EBITDA)、DCF 假设与敏感性分析。"},
            },
            {
                "id": "investment_memo",
                "name": "投资备忘录",
                "type": "agent",
                "config": {"prompt": "生成投资备忘录：交易概要、投资亮点(3-5条)、主要风险(3-5条)、估值总结、建议投资条款。使用 Markdown 格式。"},
            },
        ],
    },
    {
        "id": "project_management",
        "name": "项目管理",
        "description": "项目初始化 → 文档关联 → 风险评估 → 进度同步 → 状态报告",
        "category": "投后管理",
        "steps": [
            {
                "id": "project_init",
                "name": "项目信息汇总",
                "type": "agent",
                "config": {"prompt": "汇总当前项目的基本信息：项目名称、投资阶段、投资金额、关键里程碑、团队联系方式。"},
            },
            {
                "id": "risk_assessment",
                "name": "风险评估",
                "type": "agent",
                "config": {"prompt": "对该项目进行风险评估：市场风险、运营风险、财务风险、团队风险、退出风险。评估每项风险的可能性和影响程度。"},
            },
            {
                "id": "status_report",
                "name": "项目状态报告",
                "type": "agent",
                "config": {"prompt": "生成项目状态报告：项目概览、最新进展、关键指标变化、风险预警、后续行动建议。适合在投委会汇报使用。"},
            },
        ],
    },
]

_WORKFLOW_MAP = {w["id"]: w for w in PRESET_WORKFLOWS}


# ── Models ──

class WorkflowInfo(BaseModel):
    id: str
    name: str
    description: str
    category: str
    steps: list[dict]


class ExecuteRequest(BaseModel):
    workflow_id: str
    user_input: str
    project_id: str = "default"
    user_id: str = ""
    model: str | None = None


# ── Router ──

def create_workflows_router() -> APIRouter:
    router = APIRouter()

    @router.get("/workflows", response_model=list[WorkflowInfo])
    async def list_workflows(_=Depends(verify_local_token)):
        return [WorkflowInfo(**w) for w in PRESET_WORKFLOWS]

    @router.get("/workflows/{workflow_id}", response_model=WorkflowInfo)
    async def get_workflow(workflow_id: str, _=Depends(verify_local_token)):
        wf = _WORKFLOW_MAP.get(workflow_id)
        if not wf:
            return error_response(404, "RESOURCE_NOT_FOUND", "工作流不存在")
        return WorkflowInfo(**wf)

    @router.post("/workflows/execute")
    async def execute_workflow(
        body: ExecuteRequest,
        request: Request,
        _=Depends(verify_local_token),
    ):
        wf = _WORKFLOW_MAP.get(body.workflow_id)
        if not wf:
            return error_response(404, "RESOURCE_NOT_FOUND", "工作流不存在")

        runner = WorkflowRunner(wf, project_id=body.project_id, user_id=body.user_id)

        async def event_stream():
            _SENTINEL = object()
            queue: asyncio.Queue = asyncio.Queue()

            async def _producer():
                try:
                    async for event in runner.run(body.user_input):
                        await queue.put(event)
                finally:
                    await queue.put(_SENTINEL)

            task = asyncio.create_task(_producer())
            try:
                while True:
                    try:
                        item = await asyncio.wait_for(queue.get(), timeout=15)
                    except asyncio.TimeoutError:
                        yield sse_comment("keepalive")
                        continue
                    if item is _SENTINEL:
                        break
                    yield sse_encode(item)
            finally:
                task.cancel()
                try:
                    await task
                except asyncio.CancelledError:
                    pass
            yield sse_encode({"type": "done"})

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Execution-Id": runner.execution_id,
            },
        )

    return router
