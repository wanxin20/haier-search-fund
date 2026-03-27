# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概览

海尔搜索基金 — 投资基金管理平台，包含三个子项目：

| 子项目 | 技术栈 | 路径 |
|--------|--------|------|
| 后端 API | Python 3.11+ / FastAPI / SQLAlchemy 2.0 / PostgreSQL + pgvector | `apps/server/` |
| 管理后台 | React 18 / TypeScript 5.6 / Ant Design 5 / Vite | `apps/admin/` |
| 客户端 Agent | Python / Claude Agent SDK / ChromaDB | `haier_agent/` |

## 常用命令

```bash
# ── 后端 (apps/server) ──
cd apps/server
uv pip install --python .venv/Scripts/python.exe -r requirements.txt   # 安装依赖
.venv/Scripts/python.exe -m uvicorn apps.server.main:app --reload      # 启动开发服务器
psql -h HOST -U USER -d DB -f apps/server/db/migrations/003_xxx.sql   # 执行迁移

# ── 前端 (apps/admin) ──
cd apps/admin
npm install          # 安装依赖
npm run dev          # 启动开发服务器 (Vite)
npm run build        # 构建生产版本 (tsc -b && vite build)
```

## 架构关键路径

**后端请求链路**: Router → Depends(get_current_user) → Service(静态方法) → ORM/Raw SQL → DB
- `get_db()` 自动 commit/rollback，Service 层通常不需要显式 commit（后台任务除外）
- `get_current_user` 解析 JWT → 查 User 表 → 返回 User ORM 对象
- `require_role(UserRole.ADMIN)` 用于 RBAC 权限校验

**知识库搜索链路**: 文件上传 → 自动/手动索引 → `KnowledgeService.index_file()` → processors 解析 → DashScope embedding → pgvector 存储 → 混合搜索(向量+全文+RRF)
- 模型配置存在 `system_config` 表的 `embedding_model` key 中，非 .env
- `EmbeddingService` 适配阿里云 DashScope 专有协议（非 OpenAI 兼容）

**前端数据流**: `services/*.ts`(Axios 封装) → `pages/*.tsx`(useState + useEffect) → Ant Design 组件
- `AuthContext` 提供全局登录状态和权限
- `services/api.ts` 拦截器自动处理 JWT 附加和 401 刷新

## 代码风格规范

### 核心原则

1. **禁止循环内查询数据库** — 批量操作使用 `IN` 查询或 `asyncio.gather`，绝不在 for 循环中执行 `db.execute`
2. **公共代码必须提取公共模块** — 相同逻辑出现两次就应该抽取，config 读取用 `load_xxx_config()`，向量序列化用 `_to_pgvector()`
3. **必须使用枚举，禁止硬编码字符串** — 状态值、类型标识、角色等一律使用 `models/enums.py` 中的 `StrEnum`
4. **中文注释必须详细** — 模块 docstring、方法 docstring、参数说明、字段用途、关键逻辑的"为什么"都需要注释

### Python 后端 (apps/server)

**命名**:
- 文件/函数/变量: `snake_case` — `knowledge_service.py`, `index_file()`, `file_record`
- 类: `PascalCase` — `KnowledgeService`, `EmbeddingService`
- 枚举值: `UPPER_SNAKE_CASE` — `UserRole.SUPER_ADMIN`, `IndexStatus.COMPLETED`
- 私有函数/变量: 下划线前缀 — `_storage`, `_dispatch_processor()`, `_to_pgvector()`
- 路由内不使用的依赖参数: 下划线前缀 — `_user: User = Depends(get_current_user)`

**类型标注**:
- 所有函数参数、返回值、关键局部变量必须有完整类型标注
- 使用 Python 3.10+ 语法: `str | None` 而非 `Optional[str]`, `list[str]` 而非 `List[str]`
- 文件顶部使用 `from __future__ import annotations` 支持前向引用
- dict 不允许裸类型，必须写明泛型: `dict[str, Any]` 而非 `dict`

**SQLAlchemy**:
- ORM 模型统一继承 `UUIDMixin, TimestampMixin, Base`
- 使用 `Mapped[T]` + `mapped_column()` 声明字段（SQLAlchemy 2.0 风格）
- JSONB 字段用 `metadata_: Mapped[dict[str, Any] | None] = mapped_column("metadata", JSONB)`（避免与 Python 内置 metadata 冲突）
- 外键级联: 通常使用 `ondelete="CASCADE"`，owner 关系使用 `ondelete="SET NULL"`
- pgvector 和 tsvector 列在迁移脚本中用 raw SQL 创建，ORM 中只留注释

**Service 层模式**:
- Service 类使用 `@staticmethod` 方法，第一个参数是 `db: AsyncSession`
- 返回 ORM 对象或 `list[dict[str, Any]]`，由 Router 层转换为 Schema
- 配置读取使用带缓存的 `load_xxx_config()` 函数 + `invalidate_xxx_cache()` 失效机制

**错误处理**:
- 使用自定义异常层次: `AppError` → `NotFoundError` / `ForbiddenError` / `ConflictError` / `BusinessError`
- 错误消息使用中文: `raise NotFoundError("文件不存在")`
- 错误码使用 `UPPER_SNAKE_CASE` 英文: `code="INVALID_FILE_TYPE"`

**Import 顺序** (每组之间空一行):
```python
# 1. 标准库
from __future__ import annotations
import json
import logging
from uuid import UUID
from typing import Any

# 2. 第三方库
from fastapi import APIRouter, Depends
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

# 3. 项目内部（使用绝对路径）
from apps.server.config import settings
from apps.server.models.enums import ContentType, IndexStatus
from apps.server.services.knowledge_service import KnowledgeService
```

**注释风格**:
```python
# 模块级: 中英混合 docstring
"""知识库服务 — 多模态索引 + 混合搜索（向量语义 + 全文检索 + RRF 融合）。"""

# 分区分隔符
# ── 搜索 ──────────────────────────────────────────────────────

# 枚举成员行内注释
SUPER_ADMIN = "super_admin"  # 系统最高权限，可管理全局配置

# 方法 docstring（简明描述功能，不重述代码可见的"what"）
async def index_file(...) -> int:
    """索引单个文件到知识库。返回索引的 chunk 数量。"""

# 关键逻辑注释（解释"为什么"而非"是什么"）
# DashScope 单请求最多 20 个 content，需要分批
batch_size = 20
```

### TypeScript 前端 (apps/admin)

**命名**:
- 类型/接口: `PascalCase` + 描述性后缀 — `UserRecord`, `TokenResponse`, `CreateUserRequest`
- 函数: `camelCase` — `listUsers()`, `handleCreate()`, `fetchPermissions()`
- 常量映射: `SCREAMING_SNAKE_CASE` — `ROLE_COLORS`
- 事件处理器: `handle` 前缀 — `handleCreate()`, `handleDelete()`

**组件模式**:
- 页面组件使用 `export default function XxxPage()` 默认导出
- Hook 使用 `export function useXxx()` 命名导出
- 类型导入使用 `import type { ... }` 显式标识

**API 服务模式**:
- 每个业务实体一个 service 文件: `services/users.ts`, `services/projects.ts`
- 函数返回 `Promise<AxiosResponse<T>>` 带明确泛型
- 错误处理: `(err as AxiosError<ApiErrorResponse>).response?.data?.message`

**样式**: 内联 `style={{}}` + Ant Design 组件 props，不使用外部 CSS 文件

**Import 顺序**:
```typescript
// 1. React 核心
import { useEffect, useState } from "react";
// 2. 第三方 UI 组件
import { Table, Button, Space, Tag, Modal, Form } from "antd";
import { PlusOutlined } from "@ant-design/icons";
// 3. 第三方类型
import type { ColumnsType } from "antd/es/table";
import type { AxiosError } from "axios";
// 4. 项目内部
import type { UserRecord, CreateUserRequest } from "../types";
import { listUsers, deleteUser } from "../services/users";
```

### 数据库迁移

- 迁移脚本放在 `apps/server/db/migrations/` 下，按序号命名: `001_init.sql`, `002_align_protocol.sql`, `003_multimodal_knowledge.sql`
- 所有 DDL 使用 `IF NOT EXISTS` / `IF EXISTS` 保证幂等
- 数据迁移使用 `ON CONFLICT ... DO UPDATE` 保证可重复执行
- 脚本末尾附带验证 SQL 注释
