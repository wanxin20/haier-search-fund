# 架构文档说明

## 当前版本
- **权威来源**: `01-整体架构与设计原则.md` ~ `05-后台接口与管理系统实现方案.md`
- 这些文档从 `海尔搜索基金-系统架构设计-终版.md` 拆分而来，内容一致

## 技术栈（终版）
- 客户端: 纯 Python FastAPI + React（无 Electron）
- 服务端: Python FastAPI + PostgreSQL + pgvector
- 推理引擎: Claude Agent SDK

## ⚠️ 已废弃版本
以下技术栈在早期版本中出现过，**已全部废弃**：
- ❌ Electron 壳 + Python sidecar
- ❌ MySQL + Milvus + Redis + MinIO（初期）
- ❌ NestJS 服务端
- ❌ V1.1 PDF 版本

如有疑问，以 `01-05` 系列 .md 文件为准。
