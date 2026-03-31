"""
条款提取工具 — 投资协议解析、条款识别与风险评估。

支持命令：
  parse       — 解析协议文件，还原章节结构
  extract     — 识别并提取关键条款，输出结构化 JSON
  assess-risk — 对提取的条款进行风险评估

依赖：pdfplumber, python-docx, pytesseract, pandas
"""
from __future__ import annotations

import argparse
import json
import logging
import os
import re
import sys
from datetime import datetime
from pathlib import Path
from typing import Any
from uuid import uuid4

logger = logging.getLogger(__name__)


# ── 常量 ──────────────────────────────────────────────────────

# 上下文截取窗口大小
_CONTEXT_BEFORE = 200
_CONTEXT_AFTER = 500
_ORIGINAL_TEXT_MAX = 500
_NODE_CONTEXT_BEFORE = 100
_NODE_CONTEXT_AFTER = 50

# 风险等级优先级（数值越高越严重）
_RISK_LEVELS: dict[str, int] = {"NORMAL": 0, "LOW": 1, "MEDIUM": 2, "HIGH": 3}

# 条款类型 → 所属大类
_CATEGORY_MAP: dict[str, str] = {
    "协议主体信息": "基础协议信息",
    "投资款相关": "投资核心条款",
    "对赌条款": "投资核心条款",
    "回购条款": "投资核心条款",
    "反稀释条款": "投资核心条款",
    "董事会席位/控制权": "投资核心条款",
    "股权相关": "投资核心条款",
    "反担保条款": "风险防控条款",
    "违约责任": "风险防控条款",
    "知情权条款": "风险防控条款",
    "争议解决条款": "其他关键条款",
    "协议生效/终止条款": "其他关键条款",
    "知识产权": "其他关键条款",
    "排他性": "其他关键条款",
    "最惠国待遇": "其他关键条款",
    "优先清算": "其他关键条款",
}

# 时间节点类型推断关键词
_NODE_TYPE_KEYWORDS: dict[str, list[str]] = {
    "投资款支付": ["支付", "出资", "汇入", "转账"],
    "对赌考核": ["对赌", "业绩", "考核", "承诺"],
    "回购期限": ["回购", "赎回"],
    "股权变更": ["工商变更", "股权登记", "锁定", "解锁"],
    "信息披露": ["报表", "报告", "披露", "审计"],
    "协议生效/终止": ["生效", "终止", "届满"],
}

# ── 预编译正则 ────────────────────────────────────────────────

_RE_INVESTOR = re.compile(
    r"(?:甲方|投资方|投资人)[：:]\s*(.+?)(?:\n|$|，|,)"
)
_RE_INVESTEE = re.compile(
    r"(?:乙方|被投资方|被投企业|目标公司)[：:]\s*(.+?)(?:\n|$|，|,)"
)
_RE_CREDIT_CODE = re.compile(r"[0-9A-Z]{18}")
_RE_SECTION = re.compile(
    r"^(第[一二三四五六七八九十百千\d]+[条章节款]|"
    r"[一二三四五六七八九十]+[、.．]|"
    r"\([一二三四五六七八九十]+\)|"
    r"\d+[\.、)）])",
    re.MULTILINE,
)
_RE_DATE_CN = re.compile(r"(\d{4}年\d{1,2}月\d{1,2}日)")
_RE_DATE_DASH = re.compile(r"(\d{4}-\d{1,2}-\d{1,2})")
_RE_DATE_RELATIVE = re.compile(r"(\d+)\s*(?:个工作日|个自然日|日|天)(?:内|以内)")
_DATE_PATTERNS = [_RE_DATE_CN, _RE_DATE_DASH, _RE_DATE_RELATIVE]

# 模糊信息检测正则
_FUZZY_PATTERNS: list[tuple[re.Pattern[str], str]] = [
    (re.compile(r"另行协商|另行确定|双方协商"), "金额/条件待协商确定"),
    (re.compile(r"合理[期限价格估值]|适当"), "关键要素表述模糊"),
    (re.compile(r"尽快|及时|适时"), "时间节点表述模糊"),
    (re.compile(r"参照.{0,10}惯例|相关法律法规"), "标准引用模糊"),
    (re.compile(r"视情况|根据实际"), "条件触发模糊"),
]

# 风险评估正则
_RE_EXEMPTION = re.compile(r"豁免|免除|不可抗力")
_RE_BILATERAL_BET = re.compile(r"投资方.*补偿|投资方.*义务|双向")
_RE_UNLIMITED_LIABILITY = re.compile(r"无限连带|连带担保责任")
_RE_VAGUE_PRICE = re.compile(r"合理[价格估值]|另行协商")
_RE_FULL_RATCHET = re.compile(r"完全棘轮|Full\s*Ratchet", re.IGNORECASE)
_RE_CROSS_DEFAULT = re.compile(r"交叉违约|全部.*违约")
_RE_CURE_PERIOD = re.compile(r"救济|补救|宽限|纠正")
_RE_MULTIPLE = re.compile(r"(\d+(?:\.\d+)?)\s*倍")
_RE_PARTICIPATION = re.compile(r"参与分配|参与权")
_RE_VETO_DAILY = re.compile(r"一票否决.*日常|否决.*经营.*支出")

# 条款大类与对应关键词（语义等价识别）
CLAUSE_KEYWORDS: dict[str, list[str]] = {
    "协议主体信息": ["甲方", "乙方", "投资方", "被投资方", "目标公司", "签约日期", "协议编号"],
    "投资款相关": ["投资金额", "投资总额", "认购价格", "增资", "估值", "支付", "出资"],
    "对赌条款": ["对赌", "业绩承诺", "业绩对赌", "估值调整", "业绩补偿", "业绩目标"],
    "回购条款": ["回购", "股权回购", "回购权", "强制回购", "回购安排"],
    "反稀释条款": ["反稀释", "防稀释", "价格保护", "反摊薄", "股份调整"],
    "董事会席位/控制权": ["董事会", "席位", "委派", "表决", "一票否决", "保护性条款", "否决权"],
    "股权相关": ["锁定期", "解锁", "优先购买", "优先认购", "随售", "拖带", "共同出售", "领售"],
    "反担保条款": ["反担保", "担保", "保证", "质押", "抵押"],
    "违约责任": ["违约", "违约金", "违约责任", "赔偿", "补救"],
    "知情权条款": ["知情权", "信息权", "信息披露", "查阅权", "财务报告"],
    "争议解决条款": ["仲裁", "诉讼", "管辖", "争议解决"],
    "协议生效/终止条款": ["生效", "终止", "解除", "失效"],
    "知识产权": ["知识产权", "专利", "商标", "著作权", "技术秘密"],
    "排他性": ["排他", "独占", "排他性", "竞业"],
    "最惠国待遇": ["最惠国", "最优惠", "同等待遇"],
    "优先清算": ["优先清算", "清算优先", "优先分配", "优先清偿"],
}

# 风险评估基准（偏离此范围则标记风险）
RISK_BENCHMARKS: dict[str, dict[str, Any]] = {
    "对赌条款": {
        "normal_growth_rate": (10, 30),       # 年增长率 10%-30% 为正常
        "max_period_years": 3,                 # 对赌期限 ≤ 3 年为正常
        "should_have_exemption": True,         # 应有豁免条款
    },
    "回购条款": {
        "normal_premium_rate": (8, 15),        # 年化回购溢价 8%-15% 为正常
        "min_execution_days": 30,              # 回购履行期限 ≥ 30 天
    },
    "反稀释条款": {
        "preferred_type": "加权平均",           # 加权平均优于完全棘轮
    },
    "优先清算": {
        "normal_multiple": (1.0, 1.5),         # 优先清算倍数 1x-1.5x 为正常
    },
    "违约责任": {
        "normal_penalty_rate": (10, 20),       # 违约金比例 10%-20% 为正常
        "should_have_cure_period": True,       # 应有救济期
    },
}


# ── 文档解析 ──────────────────────────────────────────────────

def parse_document(file_path: str, agreement_type: str) -> dict[str, Any]:
    """
    解析协议文件，还原章节结构。

    支持 .docx、.pdf（可编辑/扫描件）、图片格式。
    返回包含章节列表、表格数据、附件信息的结构化字典。
    """
    ext = Path(file_path).suffix.lower()
    result: dict[str, Any] = {
        "file_path": file_path,
        "file_name": Path(file_path).name,
        "agreement_type": agreement_type,
        "parse_time": datetime.now().isoformat(),
        "sections": [],
        "tables": [],
        "attachments": [],
        "raw_text": "",
    }

    if ext == ".docx":
        result = _parse_docx(file_path, result)
    elif ext == ".pdf":
        result = _parse_pdf(file_path, result)
    elif ext in (".jpg", ".jpeg", ".png", ".bmp"):
        result = _parse_image(file_path, result)
    else:
        raise ValueError(f"不支持的文件格式: {ext}")

    result["sections"] = _extract_sections(result["raw_text"])
    logger.info("解析完成: %s, 共 %d 个章节", file_path, len(result["sections"]))
    return result


def _parse_docx(file_path: str, result: dict[str, Any]) -> dict[str, Any]:
    """解析 Word 文档。"""
    try:
        from docx import Document
    except ImportError:
        logger.warning("python-docx 未安装，尝试纯文本读取")
        with open(file_path, "r", encoding="utf-8", errors="ignore") as f:
            result["raw_text"] = f.read()
        return result

    doc = Document(file_path)
    paragraphs: list[str] = []
    for para in doc.paragraphs:
        if para.text.strip():
            paragraphs.append(para.text.strip())
    result["raw_text"] = "\n".join(paragraphs)

    # 提取表格
    for i, table in enumerate(doc.tables):
        table_data: list[list[str]] = []
        for row in table.rows:
            table_data.append([cell.text.strip() for cell in row.cells])
        result["tables"].append({"index": i, "data": table_data})

    return result


def _parse_pdf(file_path: str, result: dict[str, Any]) -> dict[str, Any]:
    """解析 PDF 文件（可编辑/扫描件）。"""
    try:
        import pdfplumber
    except ImportError:
        logger.warning("pdfplumber 未安装，跳过 PDF 解析")
        return result

    pages_text: list[str] = []
    with pdfplumber.open(file_path) as pdf:
        for i, page in enumerate(pdf.pages):
            text = page.extract_text() or ""
            if text.strip():
                pages_text.append(text)
            else:
                # 扫描件 — 尝试 OCR
                text = _ocr_page(page)
                if text:
                    pages_text.append(text)

            # 提取表格
            tables = page.extract_tables() or []
            for j, table in enumerate(tables):
                result["tables"].append({
                    "index": len(result["tables"]),
                    "page": i + 1,
                    "data": table,
                })

    result["raw_text"] = "\n".join(pages_text)
    return result


def _parse_image(file_path: str, result: dict[str, Any]) -> dict[str, Any]:
    """解析图片格式的协议（OCR）。"""
    try:
        from PIL import Image
        import pytesseract
    except ImportError:
        logger.warning("Pillow/pytesseract 未安装，跳过图片解析")
        return result

    img = Image.open(file_path)
    text = pytesseract.image_to_string(img, lang="chi_sim+eng")
    result["raw_text"] = text
    return result


def _ocr_page(page: Any) -> str:
    """对 PDF 页面进行 OCR 识别。"""
    try:
        from PIL import Image
        import pytesseract

        img = page.to_image(resolution=300).original
        return pytesseract.image_to_string(img, lang="chi_sim+eng")
    except Exception:
        return ""


def _extract_sections(text: str) -> list[dict[str, Any]]:
    """从文本中提取章节结构。"""
    sections: list[dict[str, Any]] = []
    matches = list(_RE_SECTION.finditer(text))
    for i, match in enumerate(matches):
        start = match.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        section_text = text[start:end].strip()
        lines = section_text.split("\n", 1)
        title = lines[0].strip()
        content = lines[1].strip() if len(lines) > 1 else ""
        sections.append({
            "index": i,
            "title": title,
            "content": content,
            "start_pos": start,
            "end_pos": end,
        })

    return sections


# ── 条款提取 ──────────────────────────────────────────────────

def extract_clauses(parsed_data: dict[str, Any]) -> dict[str, Any]:
    """
    从解析后的协议数据中识别并提取关键条款。

    返回结构化条款数据，包含条款分类、提取字段、模糊标记。
    """
    text = parsed_data.get("raw_text", "")
    sections = parsed_data.get("sections", [])

    result: dict[str, Any] = {
        "agreement_id": f"AGR-{datetime.now().strftime('%Y%m%d')}-{uuid4().hex[:6].upper()}",
        "agreement_type": parsed_data.get("agreement_type", ""),
        "parties": _extract_parties(text),
        "signing_date": _extract_date(text, "签约日期|签署日期|签订日期"),
        "clauses": [],
        "time_nodes": [],
        "extraction_stats": {
            "total_clauses": 0,
            "fuzzy_count": 0,
            "missing_required": [],
        },
    }

    for clause_type, keywords in CLAUSE_KEYWORDS.items():
        matched_sections = _match_clause_sections(text, sections, keywords)
        for section in matched_sections:
            clause = _build_clause(clause_type, section, text)
            result["clauses"].append(clause)

    result["time_nodes"] = _extract_time_nodes(text, result["clauses"])
    result["extraction_stats"]["total_clauses"] = len(result["clauses"])
    result["extraction_stats"]["fuzzy_count"] = sum(
        1 for c in result["clauses"] if c.get("fuzzy_flags")
    )
    result["extraction_stats"]["missing_required"] = _check_completeness(result)

    logger.info(
        "提取完成: %d 条条款, %d 个模糊标记, %d 个缺失必填项",
        result["extraction_stats"]["total_clauses"],
        result["extraction_stats"]["fuzzy_count"],
        len(result["extraction_stats"]["missing_required"]),
    )
    return result


def _extract_parties(text: str) -> dict[str, Any]:
    """提取协议当事方信息。"""
    parties: dict[str, Any] = {
        "investor": {"name": None, "credit_code": None},
        "investee": {"name": None, "credit_code": None},
    }

    match = _RE_INVESTOR.search(text)
    if match:
        parties["investor"]["name"] = match.group(1).strip()

    match = _RE_INVESTEE.search(text)
    if match:
        parties["investee"]["name"] = match.group(1).strip()

    codes = _RE_CREDIT_CODE.findall(text)
    if len(codes) >= 2:
        parties["investor"]["credit_code"] = codes[0]
        parties["investee"]["credit_code"] = codes[1]
    elif len(codes) == 1:
        parties["investee"]["credit_code"] = codes[0]

    return parties


def _extract_date(text: str, pattern_label: str) -> str | None:
    """提取指定类型的日期。"""
    date_pattern = re.compile(
        rf"(?:{pattern_label})[：:]\s*(\d{{4}}[年\-/]\d{{1,2}}[月\-/]\d{{1,2}}[日]?)"
    )
    match = date_pattern.search(text)
    if match:
        return match.group(1).strip()
    return None


def _match_clause_sections(
    text: str,
    sections: list[dict[str, Any]],
    keywords: list[str],
) -> list[dict[str, Any]]:
    """匹配包含指定关键词的章节。"""
    matched: list[dict[str, Any]] = []
    for section in sections:
        section_text = section.get("title", "") + " " + section.get("content", "")
        for keyword in keywords:
            if keyword in section_text:
                matched.append(section)
                break

    if not matched:
        for keyword in keywords:
            idx = text.find(keyword)
            if idx >= 0:
                start = max(0, idx - _CONTEXT_BEFORE)
                end = min(len(text), idx + _CONTEXT_AFTER)
                matched.append({
                    "index": -1,
                    "title": keyword,
                    "content": text[start:end],
                    "start_pos": start,
                    "end_pos": end,
                })
                break

    return matched


def _build_clause(
    clause_type: str,
    section: dict[str, Any],
    full_text: str,
) -> dict[str, Any]:
    """构建结构化条款对象。"""
    content = section.get("content", "")
    clause: dict[str, Any] = {
        "clause_id": f"CLS-{uuid4().hex[:6].upper()}",
        "category": _CATEGORY_MAP.get(clause_type, "其他关键条款"),
        "type": clause_type,
        "original_text": content[:_ORIGINAL_TEXT_MAX],
        "section_ref": section.get("title", ""),
        "extracted_fields": {},
        "fuzzy_flags": [],
        "risk_level": None,
        "source_page": None,
    }

    for pattern, flag in _FUZZY_PATTERNS:
        if pattern.search(content):
            clause["fuzzy_flags"].append(flag)

    return clause


def _extract_time_nodes(
    text: str,
    clauses: list[dict[str, Any]],
) -> list[dict[str, Any]]:
    """从文本和条款中提取时间节点。"""
    nodes: list[dict[str, Any]] = []

    for pattern in _DATE_PATTERNS:
        for match in pattern.finditer(text):
            start = max(0, match.start() - _NODE_CONTEXT_BEFORE)
            end = min(len(text), match.end() + _NODE_CONTEXT_AFTER)
            context = text[start:end]

            node_type = _infer_node_type(context)
            if node_type:
                nodes.append({
                    "node_id": f"NODE-{uuid4().hex[:6].upper()}",
                    "type": node_type,
                    "date_text": match.group(0),
                    "context": context.strip(),
                    "status": "PENDING",
                    "responsible": None,
                })

    return nodes


def _infer_node_type(context: str) -> str | None:
    """根据上下文推断时间节点类型。"""
    for node_type, keywords in _NODE_TYPE_KEYWORDS.items():
        for keyword in keywords:
            if keyword in context:
                return node_type
    return None


def _check_completeness(result: dict[str, Any]) -> list[str]:
    """检查核心必填条款是否缺失。"""
    required_types = ["协议主体信息", "投资款相关"]
    existing_types = {c["type"] for c in result["clauses"]}
    missing: list[str] = []
    for req in required_types:
        if req not in existing_types:
            missing.append(req)
    return missing


# ── 风险评估 ──────────────────────────────────────────────────

def assess_risk(clauses_data: dict[str, Any]) -> dict[str, Any]:
    """
    对提取的条款进行风险评估。

    返回带风险标记的条款数据和整体风险等级。
    """
    clauses = clauses_data.get("clauses", [])
    risk_summary: dict[str, int] = {
        "HIGH": 0,
        "MEDIUM": 0,
        "LOW": 0,
        "NORMAL": 0,
    }

    for clause in clauses:
        risk = _evaluate_clause_risk(clause)
        clause["risk_level"] = risk["level"]
        clause["risk_details"] = risk.get("details", [])
        clause["risk_suggestions"] = risk.get("suggestions", [])
        risk_summary[risk["level"]] += 1

    # 计算整体风险等级
    overall = "NORMAL"
    if risk_summary["HIGH"] >= 2:
        overall = "HIGH"
    elif risk_summary["HIGH"] >= 1 or risk_summary["MEDIUM"] >= 3:
        overall = "MEDIUM"
    elif risk_summary["LOW"] >= 1:
        overall = "LOW"

    return {
        "clauses": clauses,
        "risk_summary": risk_summary,
        "overall_risk": overall,
        "assessment_time": datetime.now().isoformat(),
    }


def _evaluate_clause_risk(clause: dict[str, Any]) -> dict[str, Any]:
    """评估单条条款的风险等级。"""
    clause_type = clause.get("type", "")
    content = clause.get("original_text", "")
    fuzzy_flags = clause.get("fuzzy_flags", [])

    risk: dict[str, Any] = {
        "level": "NORMAL",
        "details": [],
        "suggestions": [],
    }

    if fuzzy_flags:
        risk["level"] = "LOW"
        risk["details"].append(f"存在模糊信息: {', '.join(fuzzy_flags)}")
        risk["suggestions"].append("建议与对方明确模糊条款的具体内容")

    if clause_type == "对赌条款":
        risk = _assess_bet_risk(content, risk)
    elif clause_type == "回购条款":
        risk = _assess_buyback_risk(content, risk)
    elif clause_type == "反稀释条款":
        risk = _assess_anti_dilution_risk(content, risk)
    elif clause_type == "违约责任":
        risk = _assess_default_risk(content, risk)
    elif clause_type == "优先清算":
        risk = _assess_liquidation_risk(content, risk)
    elif clause_type == "董事会席位/控制权":
        risk = _assess_control_risk(content, risk)

    return risk


def _assess_bet_risk(content: str, risk: dict[str, Any]) -> dict[str, Any]:
    """评估对赌条款风险。"""
    if not _RE_EXEMPTION.search(content):
        risk["level"] = _escalate_risk(risk["level"], "HIGH")
        risk["details"].append("对赌条款未设置豁免条件")
        risk["suggestions"].append("建议增加不可抗力、政策变化等豁免条款")

    if not _RE_BILATERAL_BET.search(content):
        risk["level"] = _escalate_risk(risk["level"], "MEDIUM")
        risk["details"].append("疑似单向对赌，仅被投方承担补偿义务")
        risk["suggestions"].append("建议设置双向对赌或对等机制")

    return risk


def _assess_buyback_risk(content: str, risk: dict[str, Any]) -> dict[str, Any]:
    """评估回购条款风险。"""
    if _RE_UNLIMITED_LIABILITY.search(content):
        risk["level"] = _escalate_risk(risk["level"], "HIGH")
        risk["details"].append("创始人承担无限连带回购责任")
        risk["suggestions"].append("建议限制回购责任至投资本金加合理溢价")

    if _RE_VAGUE_PRICE.search(content):
        risk["level"] = _escalate_risk(risk["level"], "HIGH")
        risk["details"].append("回购价格计算方式模糊")
        risk["suggestions"].append("建议明确回购价格计算公式")

    return risk


def _assess_anti_dilution_risk(content: str, risk: dict[str, Any]) -> dict[str, Any]:
    """评估反稀释条款风险。"""
    if _RE_FULL_RATCHET.search(content):
        risk["level"] = _escalate_risk(risk["level"], "HIGH")
        risk["details"].append("采用完全棘轮（Full Ratchet）反稀释机制")
        risk["suggestions"].append("建议改为加权平均反稀释机制")

    return risk


def _assess_default_risk(content: str, risk: dict[str, Any]) -> dict[str, Any]:
    """评估违约责任风险。"""
    if _RE_CROSS_DEFAULT.search(content):
        risk["level"] = _escalate_risk(risk["level"], "HIGH")
        risk["details"].append("存在交叉违约条款")
        risk["suggestions"].append("建议限制交叉违约范围，增加救济期")

    if not _RE_CURE_PERIOD.search(content):
        risk["level"] = _escalate_risk(risk["level"], "MEDIUM")
        risk["details"].append("违约条款未设置救济期")
        risk["suggestions"].append("建议增加合理的违约救济期")

    return risk


def _assess_liquidation_risk(content: str, risk: dict[str, Any]) -> dict[str, Any]:
    """评估优先清算风险。"""
    multiple_match = _RE_MULTIPLE.search(content)
    if multiple_match:
        multiple = float(multiple_match.group(1))
        if multiple > 2.0:
            risk["level"] = _escalate_risk(risk["level"], "HIGH")
            risk["details"].append(f"优先清算倍数过高: {multiple}倍")
            risk["suggestions"].append("建议将优先清算倍数降至 1x-1.5x")
        elif multiple > 1.5:
            risk["level"] = _escalate_risk(risk["level"], "MEDIUM")
            risk["details"].append(f"优先清算倍数偏高: {multiple}倍")

    if _RE_PARTICIPATION.search(content):
        risk["level"] = _escalate_risk(risk["level"], "MEDIUM")
        risk["details"].append("优先清算附带参与分配权")
        risk["suggestions"].append("建议改为非参与型优先清算")

    return risk


def _assess_control_risk(content: str, risk: dict[str, Any]) -> dict[str, Any]:
    """评估控制权条款风险。"""
    if _RE_VETO_DAILY.search(content):
        risk["level"] = _escalate_risk(risk["level"], "HIGH")
        risk["details"].append("一票否决权范围覆盖日常经营事项")
        risk["suggestions"].append("建议将否决权限于章程修改、增减资、关联交易等重大事项")

    return risk


def _escalate_risk(current: str, new: str) -> str:
    """提升风险等级（只升不降）。"""
    return new if _RISK_LEVELS.get(new, 0) > _RISK_LEVELS.get(current, 0) else current


# ── CLI 入口 ──────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="投资协议条款提取工具",
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    subparsers = parser.add_subparsers(dest="command", help="子命令")

    # parse 命令
    p_parse = subparsers.add_parser("parse", help="解析协议文件")
    p_parse.add_argument("--input", required=True, help="协议文件路径")
    p_parse.add_argument("--type", default="投资协议", help="协议类型")
    p_parse.add_argument("--output", required=True, help="输出 JSON 路径")

    # extract 命令
    p_extract = subparsers.add_parser("extract", help="提取关键条款")
    p_extract.add_argument("--input", required=True, help="已解析的 JSON 路径")
    p_extract.add_argument("--rules", help="条款分类规则路径")
    p_extract.add_argument("--output", required=True, help="输出 JSON 路径")

    # assess-risk 命令
    p_risk = subparsers.add_parser("assess-risk", help="评估条款风险")
    p_risk.add_argument("--input", required=True, help="已提取条款的 JSON 路径")
    p_risk.add_argument("--rules", help="风险评估规则路径")
    p_risk.add_argument("--output", required=True, help="输出 JSON 路径")

    args = parser.parse_args()
    if not args.command:
        parser.print_help()
        sys.exit(1)

    if args.command == "parse":
        result = parse_document(args.input, args.type)
        _write_json(result, args.output)
        print(f"✅ 解析完成，共 {len(result['sections'])} 个章节 → {args.output}")

    elif args.command == "extract":
        with open(args.input, "r", encoding="utf-8") as f:
            parsed_data = json.load(f)
        result = extract_clauses(parsed_data)
        _write_json(result, args.output)
        print(
            f"✅ 提取完成，共 {result['extraction_stats']['total_clauses']} 条条款 → {args.output}"
        )

    elif args.command == "assess-risk":
        with open(args.input, "r", encoding="utf-8") as f:
            clauses_data = json.load(f)
        result = assess_risk(clauses_data)
        _write_json(result, args.output)
        print(
            f"✅ 风险评估完成，整体风险: {result['overall_risk']}，"
            f"高:{result['risk_summary']['HIGH']} "
            f"中:{result['risk_summary']['MEDIUM']} "
            f"低:{result['risk_summary']['LOW']} → {args.output}"
        )


def _write_json(data: dict[str, Any], path: str) -> None:
    """写入 JSON 文件。"""
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    main()
