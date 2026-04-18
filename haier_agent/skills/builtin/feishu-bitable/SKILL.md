---
name: feishu-bitable
description: >-
  飞书多维表格（Bitable）管理工具。支持表格字段的创建、更新、删除，
  记录的批量写入、读取、清空，以及数据表列表查看。适用于将抓取数据
  上传飞书、管理飞书多维表格结构、批量导入导出飞书数据等场景。
license: Apache-2.0
compatibility: Python 3.11+ (urllib, json — 纯标准库，无第三方依赖)
allowed-tools: Bash(python:*) Read Write Glob Grep
metadata:
  category: data-management
  tags: 飞书, Bitable, 多维表格, API, 数据上传, 字段管理, 记录管理
---

# 飞书多维表格管理工具

## 概述

本技能提供飞书多维表格（Bitable）的完整 CRUD 能力，封装为 Python API 工具库，解决在 Windows MSYS/Git Bash 环境下中文编码问题（禁用 curl，使用 Python urllib 保证 UTF-8）。

**核心能力：**

1. **字段管理** — 创建、更新、删除、列出表格字段，支持批量建表
2. **记录管理** — 批量创建、读取、删除记录，自动分批处理
3. **表管理** — 列出多维表格中的所有数据表
4. **自动建表** — 一键设置完整表结构（含主键重命名、字段跳过已存在）

**约束条件：**
- 必须使用 Python urllib 发送请求，禁止在 MSYS/Git Bash 中用 curl 发送含中文的请求体
- 需要有效的飞书应用凭据（APP_ID / APP_SECRET）

## 工作流

### 步骤 1：需求解析与确认

解析用户自然语言输入，识别以下关键要素：

- **操作类型**：字段管理 / 记录管理 / 表管理 / 建表
- **目标表格**：app_token 和 table_id
- **数据内容**：要写入的字段定义或记录数据
- **处理模式**：创建 / 更新 / 删除 / 查询 / 清空

若用户指令模糊，主动确认：

> "请确认：
>
> 1. 操作目标：哪个飞书多维表格？（请提供 app_token 和 table_id）
> 2. 操作类型：创建字段 / 写入记录 / 查询 / 清空？
> 3. 数据来源：从文件读取还是手动指定？"

### 步骤 2：凭据与连接验证

参考 `references/bitable-api-spec.md` 中的字段类型定义。

**执行流程：**

1. 检查 `scripts/feishu_api.py` 中的 APP_ID 和 APP_SECRET 是否有效
2. 实例化 `FeishuBitableAPI`，自动获取 tenant_access_token
3. 调用 `list_tables(app_token)` 验证连接

```bash
python -c "
import sys; sys.path.insert(0, '.system-skills/feishu-bitable/scripts')
from feishu_api import FeishuBitableAPI
api = FeishuBitableAPI()
tables = api.list_tables('APP_TOKEN')
for t in tables: print(t['name'], t['table_id'])
"
```

**输出示例：**

> "已连接飞书，表格 `{app_token}` 下共有 {N} 个数据表。"

### 步骤 3：字段管理（按需）

**执行流程：**

1. 调用 `list_fields(app_token, table_id)` 查看现有字段
2. 根据需求创建/更新/删除字段
3. 使用 `setup_fields()` 批量创建并自动跳过已存在字段

```bash
python -c "
import sys, json; sys.path.insert(0, '.system-skills/feishu-bitable/scripts')
from feishu_api import FeishuBitableAPI
api = FeishuBitableAPI()
fields = [
    {'field_name': '标题', 'type': 1},
    {'field_name': '数量', 'type': 2, 'property': {'formatter': '0'}},
]
api.setup_fields('APP_TOKEN', 'TABLE_ID', fields, rename_primary='标题')
"
```

参考 `references/bitable-api-spec.md` 中的字段类型编码和 property 配置。

**输出示例：**

> "已创建 {N} 个字段，跳过 {M} 个已存在字段。"

### 步骤 4：记录操作（按需）

**执行流程：**

1. 准备记录数据（从 JSON 文件或用户输入）
2. 转换为飞书格式：`[{"fields": {"字段名": 值}}, ...]`
3. 调用 `batch_create_records()` 批量写入（自动分批，每批 100 条）
4. 特殊字段格式处理：
   - 日期字段：毫秒时间戳
   - URL 字段：`{"link": "...", "text": "..."}`
   - 多选字段：字符串数组

```bash
python -c "
import sys, json; sys.path.insert(0, '.system-skills/feishu-bitable/scripts')
from feishu_api import FeishuBitableAPI
api = FeishuBitableAPI()
records = [{'fields': {'标题': '测试', '数量': 100}}]
count = api.batch_create_records('APP_TOKEN', 'TABLE_ID', records)
print(f'成功写入 {count} 条')
"
```

**输出示例：**

> "已成功写入 {N}/{total} 条记录到飞书表格。"

### 步骤 5：结果确认

**执行流程：**

1. 调用 `list_records()` 验证写入结果
2. 汇总操作结果（成功数、失败数、跳过数）
3. 输出操作日志

**输出示例：**

> "操作完成：创建 {N} 个字段，写入 {M} 条记录，表格当前共 {total} 条记录。"

## 多轮对话支持

本技能支持增量式交互，用户可在任意步骤后追加指令：

| 用户指令示例 | 系统响应 |
|---|---|
| "查看表格有哪些字段" | 调用 list_fields 并展示字段名、类型列表 |
| "新增一个'来源'文本字段" | 调用 create_field 创建字段 |
| "删除'备注'字段" | 找到 field_id 后调用 delete_field |
| "清空表格所有记录" | 调用 clear_all_records 并确认 |
| "把这个 JSON 文件的数据写入表格" | 读取文件，转换格式，batch_create_records |
| "刷新 token" | 调用 refresh_token 重新获取凭据 |
| "列出所有数据表" | 调用 list_tables 展示表名和 ID |

每轮对话精准承接上下文，无需重复输入 app_token 和 table_id。

## 重要注意事项

1. **编码安全**：在 Windows MSYS/Git Bash 环境下，必须使用 Python urllib 发送请求，禁止使用 bash curl 发送含中文字段名的请求体（UTF-8 会被错误转为 GBK）
2. **凭据保护**：APP_ID 和 APP_SECRET 为敏感信息，不应出现在日志或输出中
3. **速率限制**：字段创建间隔 0.2 秒，批量记录写入间隔 0.5 秒，避免触发飞书 API 限流
4. **字段类型编码**：1=文本, 2=数字, 3=单选, 4=多选, 5=日期, 15=URL，详见 references
5. **日期格式**：飞书日期字段接收毫秒时间戳，非标准日期字符串
6. **URL 格式**：URL 字段必须传 `{"link": "...", "text": "..."}` 对象，非纯字符串
7. **主键不可删除**：表格主键字段只能重命名，不能删除
