"""企业数据接入与标准化处理工具。

实现企业内部深度保密数据与外部公开数据的分类、安全、标准化接入，
完成数据清洗、整合，为后续分析与展示奠定基础。

使用方式：
    # 数据接入与清洗
    python data_processor.py ingest --company "XX公司" --files "file1.xlsx,file2.csv" --output company_data.json

    # 数据完整度检查
    python data_processor.py completeness --data company_data.json --output completeness_report.json

    # 数据合并（将新数据合并到已有数据）
    python data_processor.py merge --base company_data.json --new new_data.json --output merged_data.json
"""

from __future__ import annotations

import argparse
import copy
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


# ── 数据维度常量 ──────────────────────────────────────────────────

DIMENSION_KEYS: dict[str, str] = {
    "company_basic": "企业基础画像",
    "industry": "行业",
    "product_business": "产品业务",
    "future_planning": "未来规划",
    "financial_data": "财务数据",
    "equity_funding": "股权与投融资",
    "legal_compliance": "法务合规",
    "company_team": "公司和团队",
    "patent_tech": "专利与技术",
    "human_resources": "人力资源与招聘",
}

# 各维度核心必填字段（用于完整度计算）
REQUIRED_FIELDS: dict[str, list[str]] = {
    "company_basic": [
        "company_name", "credit_code", "founded_date", "company_type",
        "registered_capital", "track_name",
    ],
    "industry": [
        "market_size", "market_structure", "development_trend",
    ],
    "product_business": [
        "business_description", "product_intro", "business_model",
    ],
    "future_planning": [
        "strategy_plan", "product_roadmap",
    ],
    "financial_data": [
        "revenue", "net_profit", "gross_margin", "debt_ratio",
        "operating_cashflow",
    ],
    "equity_funding": [
        "shareholders", "funding_history",
    ],
    "legal_compliance": [
        "business_status",
    ],
    "company_team": [
        "company_history", "core_team",
    ],
    "patent_tech": [
        "patent_total", "invention_ratio",
    ],
    "human_resources": [
        "total_employees",
    ],
}


# ── 数据接入 ──────────────────────────────────────────────────────

def ingest_files(
    company_name: str,
    file_paths: list[str],
) -> dict[str, Any]:
    """读取并解析用户提供的数据文件，生成标准化企业数据结构。

    支持 CSV/Excel/JSON 格式，按维度分类整合。
    """
    result: dict[str, Any] = {
        "company_name": company_name,
        "ingested_at": datetime.now(timezone.utc).isoformat(),
        "data_sources": [],
        "dimensions": {key: {} for key in DIMENSION_KEYS},
    }

    for fp_str in file_paths:
        fp = Path(fp_str.strip())
        if not fp.exists():
            print(f"  ⚠️ 文件不存在，跳过: {fp}")
            continue

        suffix = fp.suffix.lower()
        source_info = {
            "file": str(fp),
            "type": _classify_data_type(fp),
            "format": suffix,
            "ingested_at": datetime.now(timezone.utc).isoformat(),
        }

        if suffix == ".json":
            data = _load_json(fp)
            _merge_into_dimensions(result["dimensions"], data)
            source_info["records"] = _count_records(data)
        elif suffix in (".csv", ".xlsx", ".xls"):
            data = _load_tabular(fp)
            _merge_into_dimensions(result["dimensions"], data)
            source_info["records"] = _count_records(data)
        elif suffix == ".pdf":
            # PDF 需要外部解析工具，此处标记待处理
            print(f"  📄 PDF 文件需手动解析或使用 OCR 工具: {fp}")
            source_info["records"] = 0
            source_info["status"] = "pending_parse"
        else:
            print(f"  ⚠️ 不支持的文件格式，跳过: {suffix}")
            continue

        result["data_sources"].append(source_info)
        print(f"  ✅ 已接入: {fp.name} ({source_info['type']})")

    return result


def _classify_data_type(fp: Path) -> str:
    """根据文件名和路径判断数据类型（内部/外部）。"""
    name_lower = fp.name.lower()
    # 包含以下关键词的视为内部数据
    internal_keywords = [
        "尽调", "财务", "股权", "内部", "保密", "台账",
        "预算", "人力", "组织架构", "花名册",
    ]
    for kw in internal_keywords:
        if kw in name_lower:
            return "内部"
    return "外部"


def _load_json(fp: Path) -> dict[str, Any]:
    """加载 JSON 文件。"""
    with open(fp, encoding="utf-8") as f:
        return json.load(f)


def _load_tabular(fp: Path) -> dict[str, Any]:
    """加载 CSV/Excel 文件，尝试用 pandas 解析。"""
    try:
        import pandas as pd

        if fp.suffix.lower() == ".csv":
            df = pd.read_csv(fp, encoding="utf-8")
        else:
            df = pd.read_excel(fp)

        # 将 DataFrame 转为嵌套 dict，按第一列分组
        records = df.to_dict(orient="records")
        return {"raw_records": records}

    except ImportError:
        print("  ⚠️ pandas 未安装，跳过表格解析，请安装: pip install pandas openpyxl")
        return {}


def _merge_into_dimensions(
    dimensions: dict[str, Any],
    data: dict[str, Any],
) -> None:
    """将解析后的数据合并到对应维度中。"""
    for key in DIMENSION_KEYS:
        if key in data:
            if isinstance(data[key], dict):
                dimensions[key].update(data[key])
            elif isinstance(data[key], list):
                existing = dimensions[key].get("items", [])
                existing.extend(data[key])
                dimensions[key]["items"] = existing

    # 未分类的数据放入 raw_records
    unclassified_keys = set(data.keys()) - set(DIMENSION_KEYS)
    if unclassified_keys:
        raw = dimensions.get("_raw", {})
        for k in unclassified_keys:
            raw[k] = data[k]
        dimensions["_raw"] = raw


def _count_records(data: dict[str, Any]) -> int:
    """统计数据记录数。"""
    count = 0
    for v in data.values():
        if isinstance(v, list):
            count += len(v)
        elif isinstance(v, dict):
            count += 1
    return max(count, 1)


# ── 数据完整度检查 ──────────────────────────────────────────────────

def check_completeness(data: dict[str, Any]) -> dict[str, Any]:
    """检查各维度数据完整度，生成完整度报告。"""
    dimensions = data.get("dimensions", {})
    report: dict[str, Any] = {
        "company_name": data.get("company_name", "未知"),
        "checked_at": datetime.now(timezone.utc).isoformat(),
        "overall_completeness": 0.0,
        "dimensions": {},
    }

    total_required = 0
    total_filled = 0

    for dim_key, dim_label in DIMENSION_KEYS.items():
        dim_data = dimensions.get(dim_key, {})
        required = REQUIRED_FIELDS.get(dim_key, [])

        if not required:
            # 无必填字段的维度，检查是否有任何数据
            has_data = bool(dim_data)
            report["dimensions"][dim_key] = {
                "label": dim_label,
                "has_data": has_data,
                "completeness": 100.0 if has_data else 0.0,
                "missing_fields": [],
            }
            total_required += 1
            total_filled += 1 if has_data else 0
            continue

        filled = 0
        missing: list[str] = []
        for field in required:
            if field in dim_data and dim_data[field] not in (None, "", [], {}):
                filled += 1
            else:
                missing.append(field)

        completeness = round(filled / len(required) * 100, 1) if required else 0.0
        report["dimensions"][dim_key] = {
            "label": dim_label,
            "has_data": filled > 0,
            "completeness": completeness,
            "total_fields": len(required),
            "filled_fields": filled,
            "missing_fields": missing,
        }

        total_required += len(required)
        total_filled += filled

    report["overall_completeness"] = (
        round(total_filled / total_required * 100, 1)
        if total_required > 0 else 0.0
    )

    return report


# ── 数据合并 ──────────────────────────────────────────────────────

def merge_data(
    base: dict[str, Any],
    new: dict[str, Any],
) -> dict[str, Any]:
    """将新数据合并到已有企业数据中。"""
    result = copy.deepcopy(base)

    # 合并数据源
    result["data_sources"].extend(new.get("data_sources", []))
    result["ingested_at"] = datetime.now(timezone.utc).isoformat()

    # 合并各维度数据
    new_dims = new.get("dimensions", {})
    for key in DIMENSION_KEYS:
        if key in new_dims and new_dims[key]:
            if isinstance(new_dims[key], dict):
                result["dimensions"].setdefault(key, {}).update(new_dims[key])

    return result


# ── CLI 入口 ──────────────────────────────────────────────────────

def cmd_ingest(args: argparse.Namespace) -> None:
    """执行数据接入与清洗。"""
    files = [f.strip() for f in args.files.split(",") if f.strip()]
    if not files:
        print("❌ 请提供至少一个数据文件路径")
        sys.exit(1)

    print(f"📥 开始接入 {args.company} 的数据...")
    result = ingest_files(args.company, files)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    source_count = len(result["data_sources"])
    print(f"✅ 数据接入完成: 共处理 {source_count} 个数据源 → {output_path}")


def cmd_completeness(args: argparse.Namespace) -> None:
    """执行数据完整度检查。"""
    data = _load_json(Path(args.data))
    report = check_completeness(data)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(report, f, ensure_ascii=False, indent=2)

    # 输出摘要
    print(f"\n📊 {report['company_name']} 数据完整度报告")
    print(f"   整体完整度: {report['overall_completeness']}%\n")
    for dim_key, dim_info in report["dimensions"].items():
        status = "✅" if dim_info["completeness"] >= 80 else ("⚠️" if dim_info["completeness"] >= 50 else "❌")
        print(f"   {status} {dim_info['label']}: {dim_info['completeness']}%")
        if dim_info.get("missing_fields"):
            print(f"      缺失: {', '.join(dim_info['missing_fields'])}")

    print(f"\n✅ 完整度报告已生成: {output_path}")


def cmd_merge(args: argparse.Namespace) -> None:
    """合并数据。"""
    base = _load_json(Path(args.base))
    new = _load_json(Path(args.new))
    result = merge_data(base, new)

    output_path = Path(args.output)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)

    print(f"✅ 数据合并完成 → {output_path}")


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="企业数据接入与标准化处理工具")
    subparsers = parser.add_subparsers(dest="command", help="处理命令")

    # ingest
    p_ingest = subparsers.add_parser("ingest", help="数据接入与清洗")
    p_ingest.add_argument("--company", required=True, help="企业名称")
    p_ingest.add_argument("--files", required=True, help="数据文件路径，逗号分隔")
    p_ingest.add_argument("--output", required=True, help="输出 JSON 路径")
    p_ingest.set_defaults(func=cmd_ingest)

    # completeness
    p_complete = subparsers.add_parser("completeness", help="数据完整度检查")
    p_complete.add_argument("--data", required=True, help="企业数据 JSON")
    p_complete.add_argument("--output", required=True, help="输出报告路径")
    p_complete.set_defaults(func=cmd_completeness)

    # merge
    p_merge = subparsers.add_parser("merge", help="合并数据")
    p_merge.add_argument("--base", required=True, help="基础数据 JSON")
    p_merge.add_argument("--new", required=True, help="新增数据 JSON")
    p_merge.add_argument("--output", required=True, help="输出合并结果路径")
    p_merge.set_defaults(func=cmd_merge)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
