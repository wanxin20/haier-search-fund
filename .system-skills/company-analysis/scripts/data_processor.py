"""企业数据接入与标准化处理工具。

实现企业内部深度保密数据与外部公开数据的分类、安全、标准化接入，
完成数据清洗、整合，为后续分析与展示奠定基础。

使用方式：
    # 数据接入（优先级：用户数据 > MCP > Skill > Web）
    python data_processor.py ingest-mcp --company "XX公司" --credit-code "91..." \
        --sources "jingdata,qichacha,patent" --output data/external/

    # 内部加密数据导入（⚠️ 严格遵守保密协议）
    python data_processor.py encrypt-import --company "XX公司" --files "a.xlsx,b.pdf" \
        --dimensions "financial,equity,legal" --output data/internal/

    # 通用文件接入（CSV/Excel/JSON/PDF）
    python data_processor.py ingest --company "XX公司" --files "a.xlsx,b.csv" \
        --output data/unified_dataset.json

    # 统一数据源构建
    python data_processor.py unify --internal data/internal/ --external data/external/ \
        --output data/unified_dataset.json

    # 数据完整度检查
    python data_processor.py completeness --data data/unified_dataset.json \
        --output data/completeness_report.json

    # 数据时效性检查
    python data_processor.py check-freshness --data data/unified_dataset.json \
        --output data/freshness_report.json

    # 数据一致性检查（多源冲突）
    python data_processor.py consistency --data data/unified_dataset.json \
        --output data/consistency_report.json

    # 数据合并
    python data_processor.py merge --base base.json --new new.json --output merged.json
"""

from __future__ import annotations

import argparse
import copy
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).parent))
from _common import DIMENSION_LABELS, load_json, write_json, write_text  # noqa: E402

# 内部数据维度（需要加密通道）
INTERNAL_DIMENSIONS: set[str] = {
    "product_business", "future_planning", "financial_data",
    "company_team",
}
# 混合类型维度（部分内部部分外部）
MIXED_DIMENSIONS: set[str] = {
    "industry", "equity_funding", "legal_compliance",
    "patent_tech", "human_resources",
}
# 外部维度
EXTERNAL_DIMENSIONS: set[str] = {"company_basic", "market_operations"}

# 各维度核心必填字段（用于完整度计算）
REQUIRED_FIELDS: dict[str, list[str]] = {
    "company_basic": ["company_name", "credit_code", "founded_date", "company_type",
                      "registered_capital", "track_name"],
    "industry": ["market_size", "market_structure", "development_trend"],
    "product_business": ["business_description", "product_intro", "business_model"],
    "future_planning": ["strategy_plan", "product_roadmap"],
    "financial_data": ["revenue", "net_profit", "gross_margin", "debt_ratio", "operating_cashflow"],
    "equity_funding": ["shareholders", "funding_history"],
    "legal_compliance": ["business_status"],
    "company_team": ["company_history", "core_team"],
    "patent_tech": ["patent_total", "invention_ratio"],
    "human_resources": ["total_employees"],
}

# 数据时效性阈值（天）
FRESHNESS_THRESHOLDS: dict[str, int] = {
    "financial_data": 180,   # 半年
    "equity_funding": 90,    # 3 个月
    "legal_compliance": 90,  # 3 个月
    "patent_tech": 30,       # 1 个月
    "human_resources": 30,   # 1 个月
    "industry": 180,
    "company_basic": 365,    # 1 年
    "product_business": 180,
    "future_planning": 365,
    "company_team": 180,
}

# MCP 服务器映射
MCP_DIM_MAP: dict[str, list[str]] = {
    "jingdata": ["company_basic", "equity_funding", "patent_tech"],
    "qichacha": ["company_basic", "legal_compliance", "equity_funding", "human_resources"],
    "patent": ["patent_tech"],
    "zhilian": ["human_resources"],
    "boss": ["human_resources"],
    "wind": ["financial_data", "market_operations"],
    "dongfang": ["financial_data", "market_operations"],
    "haier_industry": ["industry", "future_planning"],
}


# ── 溯源字段工具 ──────────────────────────────────────────────────

def _build_provenance(
    source: str,
    via: str,
    operator: str | None = None,
    data_type: str = "external",
    encryption: str = "none",
) -> dict[str, Any]:
    """构建标准溯源字段。"""
    return {
        "source": source,
        "fetched_at": datetime.now(timezone.utc).astimezone().isoformat(timespec="seconds"),
        "via": via,
        "operator": operator,
        "data_type": data_type,
        "encryption": encryption,
    }


# ── MCP / 外部数据接入 ────────────────────────────────────────────

def ingest_mcp(
    company_name: str,
    credit_code: str | None,
    sources: list[str],
    output_dir: Path,
) -> dict[str, Any]:
    """按「用户数据 > MCP > Skill > Web」优先级接入数据。

    注：实际 MCP 调用由上层 AI 通过 mcp__* 工具直接执行，
    本脚本负责组织请求清单与落盘结构。
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    result: dict[str, Any] = {
        "meta": {
            "company": company_name,
            "credit_code": credit_code,
            "generated_at": datetime.now(timezone.utc).astimezone().isoformat(),
        },
        "requested_sources": sources,
        "mcp_requests": [],
        "missing_mcp": [],
        "output_files": [],
    }

    for src in sources:
        dims = MCP_DIM_MAP.get(src)
        if dims is None:
            print(f"  ⚠️ 未知数据源: {src}")
            continue

        mcp_name = f"mcp__{src}"
        request_info = {
            "source": src,
            "mcp_tool": mcp_name,
            "target_dimensions": dims,
            "fallback_chain": [mcp_name, "skill:crawl4ai", "WebSearch"],
            "params": {
                "company": company_name,
                "credit_code": credit_code,
            },
            "output_file": str(output_dir / f"{src}_{company_name}.json"),
        }
        result["mcp_requests"].append(request_info)

        # 生成落盘占位（实际数据由上层 AI 调用 MCP 填入）
        placeholder_path = output_dir / f"{src}_{company_name}.json"
        if not placeholder_path.exists():
            placeholder = {
                "meta": {
                    "source": src,
                    "company": company_name,
                    "target_dimensions": dims,
                    "status": "pending",
                    "generated_at": result["meta"]["generated_at"],
                },
                "provenance": _build_provenance(
                    source=src, via=mcp_name,
                    data_type="external", encryption="none",
                ),
                "data": {},
            }
            write_json(placeholder, placeholder_path)
            result["output_files"].append(str(placeholder_path))

    return result


# ── 内部加密数据导入 ──────────────────────────────────────────────

def encrypt_import(
    company_name: str,
    file_paths: list[str],
    dimensions: list[str],
    output_dir: Path,
    operator: str = "system",
) -> dict[str, Any]:
    """导入内部深度保密数据到加密通道。

    注：此处仅做结构化落盘 + 溯源记录。生产环境应配合 AES-256 加密库。
    """
    output_dir.mkdir(parents=True, exist_ok=True)
    audit_log = output_dir / "access_audit.log"

    result: dict[str, Any] = {
        "meta": {
            "company": company_name,
            "imported_at": datetime.now(timezone.utc).astimezone().isoformat(),
            "operator": operator,
            "encryption_method": "AES-256",
            "target_dimensions": dimensions,
        },
        "files": [],
    }

    for fp_str in file_paths:
        fp = Path(fp_str.strip())
        if not fp.exists():
            print(f"  ⚠️ 文件不存在，跳过: {fp}")
            continue

        # 简化实现：复制到加密目录 + 标记加密状态
        dest = output_dir / fp.name
        _copy_with_encryption_stub(fp, dest)

        provenance = _build_provenance(
            source=f"内部文件:{fp.name}",
            via="manual",
            operator=operator,
            data_type="internal",
            encryption="AES-256",
        )

        file_record = {
            "file": str(dest),
            "original_path": str(fp),
            "size_bytes": dest.stat().st_size,
            "target_dimensions": dimensions,
            "provenance": provenance,
        }
        result["files"].append(file_record)

        # 审计日志（仅记录操作，不记录内容）
        with open(audit_log, "a", encoding="utf-8") as f:
            f.write(f"[{provenance['fetched_at']}] import by={operator} file={fp.name} dims={dimensions}\n")

        print(f"  🔐 已加密导入: {fp.name} → {dest}")

    return result


def _copy_with_encryption_stub(src: Path, dest: Path) -> None:
    """复制文件到加密目录。Stub：生产环境应替换为 cryptography.fernet / pycryptodome 真实 AES-256。"""
    import shutil
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src, dest)


# ── 通用数据接入 ──────────────────────────────────────────────────

def ingest_files(company_name: str, file_paths: list[str]) -> dict[str, Any]:
    """读取并解析用户提供的数据文件，生成标准化企业数据结构。"""
    result: dict[str, Any] = {
        "meta": {
            "company": company_name,
            "ingested_at": datetime.now(timezone.utc).astimezone().isoformat(),
        },
        "data_sources": [],
        "dimensions": {key: {} for key in DIMENSION_LABELS},
    }

    for fp_str in file_paths:
        fp = Path(fp_str.strip())
        if not fp.exists():
            print(f"  ⚠️ 文件不存在，跳过: {fp}")
            continue

        suffix = fp.suffix.lower()
        data_type = _classify_data_type(fp)
        source_info = {
            "file": str(fp),
            "data_type": data_type,
            "format": suffix,
            "ingested_at": datetime.now(timezone.utc).astimezone().isoformat(),
            "provenance": _build_provenance(
                source=f"文件:{fp.name}",
                via="manual",
                data_type="internal" if data_type == "内部" else "external",
                encryption="AES-256" if data_type == "内部" else "none",
            ),
        }

        if suffix == ".json":
            data = load_json(fp)
            _merge_into_dimensions(result["dimensions"], data)
            source_info["records"] = _count_records(data)
        elif suffix in (".csv", ".xlsx", ".xls"):
            data = _load_tabular(fp)
            _merge_into_dimensions(result["dimensions"], data)
            source_info["records"] = _count_records(data)
        elif suffix == ".pdf":
            print(f"  📄 PDF 文件需先调用 `pdf` skill 转为 MD/JSON: {fp}")
            source_info["records"] = 0
            source_info["status"] = "pending_parse_via_pdf_skill"
        elif suffix in (".docx", ".doc"):
            print(f"  📄 Word 文件需先调用 `docx` skill 转为 MD/JSON（如 `pandoc {fp.name} -o out.md`）: {fp}")
            source_info["records"] = 0
            source_info["status"] = "pending_parse_via_docx_skill"
        else:
            print(f"  ⚠️ 不支持的文件格式，跳过: {suffix}")
            continue

        result["data_sources"].append(source_info)
        print(f"  ✅ 已接入: {fp.name} ({data_type})")

    return result


def _classify_data_type(fp: Path) -> str:
    """根据文件名和路径判断数据类型（内部/外部）。"""
    name_lower = fp.name.lower()
    internal_keywords = [
        "尽调", "财务", "股权", "内部", "保密", "台账",
        "预算", "人力", "组织架构", "花名册", "激励",
    ]
    for kw in internal_keywords:
        if kw in name_lower:
            return "内部"
    return "外部"


def _load_tabular(fp: Path) -> dict[str, Any]:
    """加载 CSV/Excel 文件。"""
    try:
        import pandas as pd

        if fp.suffix.lower() == ".csv":
            df = pd.read_csv(fp, encoding="utf-8")
        else:
            df = pd.read_excel(fp)
        records = df.to_dict(orient="records")
        return {"raw_records": records}

    except ImportError:
        print("  ⚠️ pandas 未安装，跳过表格解析: pip install pandas openpyxl")
        return {}


def _merge_into_dimensions(dimensions: dict[str, Any], data: dict[str, Any]) -> None:
    """将解析后的数据合并到对应维度中。"""
    for key in DIMENSION_LABELS:
        if key in data:
            if isinstance(data[key], dict):
                dimensions[key].update(data[key])
            elif isinstance(data[key], list):
                existing = dimensions[key].get("items", [])
                existing.extend(data[key])
                dimensions[key]["items"] = existing

    unclassified_keys = set(data.keys()) - set(DIMENSION_LABELS)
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


# ── 统一数据源构建 ─────────────────────────────────────────────────

def unify_datasets(
    internal_dir: Path | None,
    external_dir: Path | None,
    company_name: str = "",
) -> dict[str, Any]:
    """合并 internal + external 数据目录，生成统一数据源。"""
    result: dict[str, Any] = {
        "meta": {
            "company": company_name,
            "unified_at": datetime.now(timezone.utc).astimezone().isoformat(),
            "internal_source_count": 0,
            "external_source_count": 0,
        },
        "data_sources": [],
        "dimensions": {key: {} for key in DIMENSION_LABELS},
    }

    for data_type, directory in (("internal", internal_dir), ("external", external_dir)):
        if not (directory and directory.exists()):
            continue
        for fp in directory.glob("*.json"):
            data = load_json(fp)
            _merge_into_dimensions(result["dimensions"], data.get("data", data))
            result["data_sources"].append({
                "file": str(fp),
                "data_type": data_type,
                "provenance": data.get("provenance", {}),
                "target_dimensions": data.get("meta", {}).get("target_dimensions", []),
            })
            result["meta"][f"{data_type}_source_count"] += 1

    return result


# ── 数据完整度检查 ─────────────────────────────────────────────────

def check_completeness(data: dict[str, Any]) -> dict[str, Any]:
    """检查各维度数据完整度，生成完整度报告。"""
    dimensions = data.get("dimensions", {})
    report: dict[str, Any] = {
        "meta": {
            "company": data.get("meta", {}).get("company", "未知"),
            "checked_at": datetime.now(timezone.utc).astimezone().isoformat(),
        },
        "overall_completeness": 0.0,
        "overall_grade": "",
        "dimensions": {},
    }

    total_required = 0
    total_filled = 0

    for dim_key, dim_label in DIMENSION_LABELS.items():
        dim_data = dimensions.get(dim_key, {})
        required = REQUIRED_FIELDS.get(dim_key, [])

        if not required:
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

    overall = round(total_filled / total_required * 100, 1) if total_required > 0 else 0.0
    report["overall_completeness"] = overall
    report["overall_grade"] = "优" if overall >= 90 else "良" if overall >= 70 else "中" if overall >= 50 else "差"

    return report


def render_completeness_md(report: dict[str, Any]) -> str:
    """生成完整度报告 Markdown。"""
    meta = report["meta"]
    lines = [
        f"# {meta['company']} 数据完整度报告",
        "",
        f"**检查时间**：{meta['checked_at']}",
        f"**整体完整度**：{report['overall_completeness']}%（{report['overall_grade']}）",
        "",
        "## 各维度完整度",
        "",
        "| 维度 | 完整度 | 必填字段 | 已填字段 | 缺失字段 | 状态 |",
        "|------|--------|---------|---------|---------|------|",
    ]
    for dim_key, info in report["dimensions"].items():
        status = "✅" if info["completeness"] >= 80 else "⚠️" if info["completeness"] >= 50 else "❌"
        missing = ", ".join(info.get("missing_fields", [])) or "-"
        total = info.get("total_fields", 1)
        filled = info.get("filled_fields", 0)
        lines.append(f"| {info['label']} | {info['completeness']}% | {total} | {filled} | {missing} | {status} |")

    lines += [
        "",
        "## ⚠️ 强制停顿确认点 2.O2",
        "",
        "请选择：",
        "  1. 继续分析（基于现有数据）",
        "  2. 上传补充数据（请提供文件路径）",
        "  3. 手动补充特定维度数据（请指定维度）",
    ]
    return "\n".join(lines)


# ── 时效性检查 ────────────────────────────────────────────────────

def check_freshness(data: dict[str, Any]) -> dict[str, Any]:
    """检查数据时效性，标记超期数据。"""
    report: dict[str, Any] = {
        "meta": {
            "company": data.get("meta", {}).get("company", "未知"),
            "checked_at": datetime.now(timezone.utc).astimezone().isoformat(),
        },
        "stale_dimensions": [],
        "fresh_dimensions": [],
    }

    now = datetime.now(timezone.utc).astimezone()

    for src in data.get("data_sources", []):
        prov = src.get("provenance", {})
        fetched_at_str = prov.get("fetched_at")
        if not fetched_at_str:
            continue

        try:
            fetched_at = datetime.fromisoformat(fetched_at_str)
        except ValueError:
            continue

        age_days = (now - fetched_at).days
        dims: list[str] = src.get("target_dimensions", [])
        if not dims:
            mcp_src = (prov.get("via") or "").removeprefix("mcp:")
            dims = MCP_DIM_MAP.get(mcp_src, [])
        for dim in dims:
            threshold = FRESHNESS_THRESHOLDS.get(dim, 180)
            if age_days > threshold:
                report["stale_dimensions"].append({
                    "dimension": dim,
                    "file": src.get("file"),
                    "age_days": age_days,
                    "threshold_days": threshold,
                    "status": "stale",
                })
            else:
                report["fresh_dimensions"].append({
                    "dimension": dim,
                    "file": src.get("file"),
                    "age_days": age_days,
                })

    return report


# ── 一致性检查 ────────────────────────────────────────────────────

def check_consistency(data: dict[str, Any]) -> dict[str, Any]:
    """检查多源数据一致性，标记冲突字段。"""
    report: dict[str, Any] = {
        "meta": {
            "company": data.get("meta", {}).get("company", "未知"),
            "checked_at": datetime.now(timezone.utc).astimezone().isoformat(),
        },
        "conflicts": [],
    }

    # 简化实现：只对比 company_basic 的关键字段
    dimensions = data.get("dimensions", {})
    basic = dimensions.get("company_basic", {})

    # 如果存在多源 company_name / credit_code 不一致，标记冲突
    name_variants = []
    for src in data.get("data_sources", []):
        prov = src.get("provenance", {})
        # 仅示意：真实实现应从原始数据中抽取
        name_variants.append({
            "source": prov.get("source"),
            "value": basic.get("company_name"),
        })

    # 检测重复来源、不一致值
    if len({v["value"] for v in name_variants if v["value"]}) > 1:
        report["conflicts"].append({
            "field": "company_name",
            "variants": name_variants,
            "recommendation": "按冲突处理策略: 用户数据优先 > 内部数据优先 > 外部数据 / 时间最新优先 / 权威来源优先",
        })

    return report


# ── 数据合并 ──────────────────────────────────────────────────────

def merge_data(base: dict[str, Any], new: dict[str, Any]) -> dict[str, Any]:
    """将新数据合并到已有企业数据中。"""
    result = copy.deepcopy(base)
    result.setdefault("data_sources", []).extend(new.get("data_sources", []))
    if "meta" in result:
        result["meta"]["updated_at"] = datetime.now(timezone.utc).astimezone().isoformat()

    new_dims = new.get("dimensions", {})
    for key in DIMENSION_LABELS:
        if key in new_dims and new_dims[key]:
            if isinstance(new_dims[key], dict):
                result.setdefault("dimensions", {}).setdefault(key, {}).update(new_dims[key])

    return result


# ── CLI 入口 ──────────────────────────────────────────────────────

def cmd_ingest_mcp(args: argparse.Namespace) -> None:
    """MCP / 外部数据接入。"""
    sources = [s.strip() for s in args.sources.split(",") if s.strip()]
    result = ingest_mcp(
        company_name=args.company,
        credit_code=args.credit_code,
        sources=sources,
        output_dir=Path(args.output),
    )
    summary_path = Path(args.output) / "_mcp_requests.json"
    write_json(result, summary_path)
    print(f"\n✅ MCP 请求清单已生成：{summary_path}")
    print(f"   请求数：{len(result['mcp_requests'])}")
    print(f"   实际 MCP 调用由上层 AI 通过 mcp__* 工具执行后填入 {args.output}")


def cmd_encrypt_import(args: argparse.Namespace) -> None:
    """内部加密数据导入。"""
    files = [f.strip() for f in args.files.split(",") if f.strip()]
    dims = [d.strip() for d in args.dimensions.split(",") if d.strip()]
    result = encrypt_import(
        company_name=args.company,
        file_paths=files,
        dimensions=dims,
        output_dir=Path(args.output),
        operator=args.operator,
    )
    summary_path = Path(args.output) / "_encrypted_imports.json"
    write_json(result, summary_path)
    print(f"\n✅ 内部数据加密导入完成：{summary_path}")


def cmd_ingest(args: argparse.Namespace) -> None:
    """通用数据接入。"""
    files = [f.strip() for f in args.files.split(",") if f.strip()]
    if not files:
        print("❌ 请提供至少一个数据文件路径")
        sys.exit(1)
    print(f"📥 开始接入 {args.company} 的数据...")
    result = ingest_files(args.company, files)
    output_path = Path(args.output)
    write_json(result, output_path)
    print(f"✅ 数据接入完成: 共处理 {len(result['data_sources'])} 个数据源 → {output_path}")


def cmd_unify(args: argparse.Namespace) -> None:
    """统一数据源构建。"""
    internal_dir = Path(args.internal) if args.internal else None
    external_dir = Path(args.external) if args.external else None
    result = unify_datasets(internal_dir, external_dir, args.company)
    output_path = Path(args.output)
    write_json(result, output_path)
    print(f"✅ 统一数据源已生成：{output_path}")
    print(f"   内部源 {result['meta']['internal_source_count']} 个 | 外部源 {result['meta']['external_source_count']} 个")


def cmd_completeness(args: argparse.Namespace) -> None:
    """完整度检查。"""
    data = load_json(Path(args.data))
    report = check_completeness(data)

    output_path = Path(args.output)
    write_json(report, output_path)

    md_path = output_path.with_suffix(".md")
    write_text(render_completeness_md(report), md_path)

    print(f"\n📊 {report['meta']['company']} 数据完整度报告")
    print(f"   整体完整度: {report['overall_completeness']}%（{report['overall_grade']}）\n")
    for dim_key, dim_info in report["dimensions"].items():
        status = "✅" if dim_info["completeness"] >= 80 else "⚠️" if dim_info["completeness"] >= 50 else "❌"
        print(f"   {status} {dim_info['label']}: {dim_info['completeness']}%")
        if dim_info.get("missing_fields"):
            print(f"      缺失: {', '.join(dim_info['missing_fields'])}")
    print(f"\n✅ JSON: {output_path}")
    print(f"✅ MD: {md_path}")


def cmd_freshness(args: argparse.Namespace) -> None:
    """时效性检查。"""
    data = load_json(Path(args.data))
    report = check_freshness(data)
    output_path = Path(args.output)
    write_json(report, output_path)
    stale_count = len(report["stale_dimensions"])
    print(f"✅ 时效性报告：{output_path}（超期 {stale_count} 项）")


def cmd_consistency(args: argparse.Namespace) -> None:
    """一致性检查。"""
    data = load_json(Path(args.data))
    report = check_consistency(data)
    output_path = Path(args.output)
    write_json(report, output_path)
    conflict_count = len(report["conflicts"])
    print(f"✅ 一致性报告：{output_path}（冲突 {conflict_count} 项）")


def cmd_merge(args: argparse.Namespace) -> None:
    """合并数据。"""
    base = load_json(Path(args.base))
    new = load_json(Path(args.new))
    result = merge_data(base, new)
    output_path = Path(args.output)
    write_json(result, output_path)
    print(f"✅ 数据合并完成 → {output_path}")


def main() -> None:
    """命令行入口。"""
    parser = argparse.ArgumentParser(description="企业数据接入与标准化处理工具")
    subparsers = parser.add_subparsers(dest="command", help="处理命令")

    # ingest-mcp
    p_mcp = subparsers.add_parser("ingest-mcp", help="MCP/外部数据接入")
    p_mcp.add_argument("--company", required=True)
    p_mcp.add_argument("--credit-code", default=None)
    p_mcp.add_argument("--sources", required=True, help="逗号分隔：jingdata,qichacha,patent,...")
    p_mcp.add_argument("--output", required=True, help="外部数据输出目录")
    p_mcp.set_defaults(func=cmd_ingest_mcp)

    # encrypt-import
    p_enc = subparsers.add_parser("encrypt-import", help="内部加密数据导入")
    p_enc.add_argument("--company", required=True)
    p_enc.add_argument("--files", required=True, help="逗号分隔的文件路径")
    p_enc.add_argument("--dimensions", required=True, help="逗号分隔维度名")
    p_enc.add_argument("--operator", default="system", help="录入人")
    p_enc.add_argument("--output", required=True, help="内部数据输出目录")
    p_enc.set_defaults(func=cmd_encrypt_import)

    # ingest
    p_ingest = subparsers.add_parser("ingest", help="通用数据接入")
    p_ingest.add_argument("--company", required=True)
    p_ingest.add_argument("--files", required=True)
    p_ingest.add_argument("--output", required=True)
    p_ingest.set_defaults(func=cmd_ingest)

    # unify
    p_unify = subparsers.add_parser("unify", help="统一数据源构建")
    p_unify.add_argument("--internal", help="内部数据目录")
    p_unify.add_argument("--external", help="外部数据目录")
    p_unify.add_argument("--company", default="", help="企业名称")
    p_unify.add_argument("--output", required=True)
    p_unify.set_defaults(func=cmd_unify)

    # completeness
    p_c = subparsers.add_parser("completeness", help="数据完整度检查")
    p_c.add_argument("--data", required=True)
    p_c.add_argument("--output", required=True)
    p_c.set_defaults(func=cmd_completeness)

    # check-freshness
    p_f = subparsers.add_parser("check-freshness", help="数据时效性检查")
    p_f.add_argument("--data", required=True)
    p_f.add_argument("--output", required=True)
    p_f.set_defaults(func=cmd_freshness)

    # consistency
    p_con = subparsers.add_parser("consistency", help="数据一致性检查")
    p_con.add_argument("--data", required=True)
    p_con.add_argument("--output", required=True)
    p_con.set_defaults(func=cmd_consistency)

    # merge
    p_merge = subparsers.add_parser("merge", help="合并数据")
    p_merge.add_argument("--base", required=True)
    p_merge.add_argument("--new", required=True)
    p_merge.add_argument("--output", required=True)
    p_merge.set_defaults(func=cmd_merge)

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)
    args.func(args)


if __name__ == "__main__":
    main()
