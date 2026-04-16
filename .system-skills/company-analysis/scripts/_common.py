"""company-analysis 脚本共享工具。

集中化 5 个 CLI 脚本中的重复代码：JSON 读写、MD 渲染、matplotlib 初始化、10 维度常量。
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any


# ── 10 维度常量 ────────────────────────────────────────────────

DIMENSION_LABELS: dict[str, str] = {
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


# ── JSON 读写 ──────────────────────────────────────────────────

def load_json(path: str | Path) -> Any:
    """加载 JSON 文件；不存在则打印错误并退出。返回类型取决于 JSON 顶层（dict / list / ...）。"""
    p = Path(path)
    if not p.exists():
        print(f"❌ 文件不存在: {path}")
        sys.exit(1)
    return json.loads(p.read_text(encoding="utf-8"))


def write_json(obj: Any, path: str | Path) -> None:
    """写入 JSON 文件，自动创建父目录。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(json.dumps(obj, ensure_ascii=False, indent=2), encoding="utf-8")


def write_text(content: str, path: str | Path) -> None:
    """写入文本文件，自动创建父目录。"""
    p = Path(path)
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")


# ── 企业名提取 ────────────────────────────────────────────────

def get_company_name(data: dict[str, Any]) -> str:
    """从统一数据源中提取企业名，按优先级回退。"""
    return (
        data.get("meta", {}).get("company")
        or data.get("dimensions", {}).get("company_basic", {}).get("company_name")
        or data.get("company_name")
        or "未知"
    )


# ── matplotlib 初始化（带缓存）─────────────────────────────────

_MPL_CACHE: dict[str, Any] = {}


def init_matplotlib():
    """按 SimHei 中文字体配置初始化 matplotlib；未安装返回 None。"""
    if "plt" in _MPL_CACHE:
        return _MPL_CACHE["plt"]
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
        plt.rcParams["font.family"] = "SimHei"
        plt.rcParams["axes.unicode_minus"] = False
        _MPL_CACHE["plt"] = plt
        return plt
    except ImportError:
        print("⚠️ matplotlib 未安装，跳过图表生成")
        _MPL_CACHE["plt"] = None
        return None
