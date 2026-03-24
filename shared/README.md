# 协作契约 (Shared Contracts)

> **此目录下所有文件为甲乙双方共同维护的协作契约。任何修改须通知对方并经确认后方可合并到 main。**

## 文件清单

| 文件 | 说明 | 甲（客户端）使用处 | 乙（服务端）使用处 |
|------|------|-------------------|-------------------|
| `schemas/openapi.yaml` | 云端 API 契约（OpenAPI 3.0） | `sync/`, `api/proxy.py`, `services/server.ts` | `routers/`, `middleware/` |
| `schemas/skill.schema.json` | 技能包 skill.json 规范 | `skills/registry.py`, `skills/loader.py` | `services/skill_scanner.py`, `routers/skills.py` |
| `schemas/memory_sync.schema.json` | 记忆同步协议 | `memory/sync.py` | `routers/memory.py`, `services/memory_service.py` |
| `schemas/agent_event.schema.json` | SSE 事件格式 | `engine/events.py`, `hooks/useAgent.ts` | 管理后台监控（如需） |
| `schemas/error_codes.json` | 统一错误码全表 | `errors.py`, 前端错误处理 | `middleware/errors.py`, 全部 Router |
| `schemas/project_stages.json` | 项目阶段枚举 + 变更路径 + 优先级 | 前端 UI 展示、Agent 提示词 | 数据库校验、API 校验 |
| `schemas/conventions.json` | 通用约定：角色权限 + 文件白名单 + 时间格式 | 前端权限控制、文件上传校验 | `middleware/rbac.py`, 文件上传校验 |

## 修改流程

```
1. 在 shared/xxx 分支上修改
2. 通知对方审阅
3. 双方确认后合并到 main
4. 各自更新引用此契约的代码
```

## Git 分支规则

- `shared/` 目录的修改必须走 PR + 对方 Review
- 不允许单方面直接推送到 main

## 契约生效日期

Phase 0 定稿后生效，后续版本变更须记录在各文件的 changelog 中。
