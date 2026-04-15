"""关键字搜索公用工具 —— 将关键字构造为跨多个字段的 OR ILIKE 过滤条件。"""

from __future__ import annotations

from sqlalchemy import ColumnElement, or_
from sqlalchemy.sql.elements import ColumnClause


def keyword_ilike_clause(keyword: str | None, *columns: ColumnClause) -> ColumnElement[bool] | None:
    """把 keyword 构造为 `OR(col ILIKE %kw%, ...)`。

    空字符串 / None 返回 None，调用方据此决定是否追加 where。
    """
    if not keyword or not keyword.strip():
        return None
    pattern = f"%{keyword.strip()}%"
    return or_(*(col.ilike(pattern) for col in columns))
