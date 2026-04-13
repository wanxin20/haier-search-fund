# BP 识别与初筛 — 标准化 API 接口参考规范

> 本文档为参考说明，定义 BP 识别与初筛智能体对外提供的标准化 API 接口规范，
> 用于指导业务系统集成时的接口设计。

## 一、接口总览

| 接口名称 | 方法 | 路径 | 说明 |
|----------|------|------|------|
| BP 上传解析 | POST | `/api/v1/bp/parse` | 上传 BP 文件，返回解析结果 |
| 批量上传解析 | POST | `/api/v1/bp/parse-batch` | 批量上传 BP 文件 |
| 结构化提取 | POST | `/api/v1/bp/extract` | 基于解析结果提取结构化信息 |
| 行业分析提取 | POST | `/api/v1/bp/extract-industry` | 提取行业深度分析信息 |
| 异常检测 | POST | `/api/v1/bp/validate` | 对提取结果进行异常检测 |
| 规则初筛 | POST | `/api/v1/bp/screen` | 执行规则化初筛 |
| 批量初筛 | POST | `/api/v1/bp/screen-batch` | 批量初筛 |
| 获取结果报告 | GET | `/api/v1/bp/report/{task_id}` | 获取完整结构化报告 |
| 企业主体入库 | POST | `/api/v1/bp/ingest` | 将通过初筛的项目入库 |
| 批量任务进度 | GET | `/api/v1/bp/task/{task_id}/progress` | 查询批量任务进度 |
| 反馈记录 | POST | `/api/v1/bp/feedback` | 记录用户修正反馈 |

## 二、接口核心特性

### 2.1 高兼容性

- 所有接口采用 **RESTful** 风格，请求/响应体统一使用 **JSON** 格式
- 支持跨语言调用（Java / Python / PHP / Go 等），提供接口调用示例代码与开发文档
- Content-Type 统一为 `application/json`（文件上传接口使用 `multipart/form-data`）
- 字符编码统一 UTF-8

### 2.2 高稳定性

- 接口可用率目标 ≥ 95%
- 支持超时重试（建议客户端配置重试策略：最多 3 次，指数退避）
- 批量接口支持任务进度查询（通过 `task_id` 轮询进度）
- 文件上传支持断点续传（通过 `Content-Range` 头部实现）
- 单次请求超时建议：解析接口 60s，批量接口 300s

### 2.3 高安全性

- 接口调用需 **Token 身份验证**（Bearer Token），通过 `Authorization` 头部传递
- Token 支持自定义有效期（默认 24 小时，可配置）
- 数据传输强制 **HTTPS** 加密
- 接口访问日志全记录（调用方、时间、接口、参数摘要、响应码）
- 敏感字段（如财务数据）在日志中自动脱敏

### 2.4 低耦合

- 与业务系统解耦，仅传递标准化数据结构
- 无需业务系统做额外开发适配
- 接口版本通过 URL 路径管理（`/api/v1/`），版本升级时旧版本保持兼容

## 三、通用响应格式

### 3.1 成功响应

```json
{
  "code": 200,
  "message": "success",
  "data": { ... },
  "request_id": "req_xxxxxxxx",
  "timestamp": "2026-04-10T10:00:00Z"
}
```

### 3.2 错误响应

```json
{
  "code": 400,
  "message": "参数错误：文件格式不支持",
  "error_code": "INVALID_FILE_FORMAT",
  "data": null,
  "request_id": "req_xxxxxxxx",
  "timestamp": "2026-04-10T10:00:00Z"
}
```

### 3.3 错误码定义

| HTTP 状态码 | error_code | 说明 |
|-------------|------------|------|
| 400 | INVALID_FILE_FORMAT | 文件格式不支持 |
| 400 | FILE_TOO_LARGE | 文件超过大小限制（默认 50MB） |
| 400 | BATCH_LIMIT_EXCEEDED | 批量文件数超过上限 |
| 400 | INVALID_RULE_CONFIG | 规则配置格式错误 |
| 401 | UNAUTHORIZED | Token 无效或过期 |
| 404 | TASK_NOT_FOUND | 任务不存在 |
| 422 | EXTRACTION_FAILED | 结构化提取失败 |
| 500 | INTERNAL_ERROR | 服务内部错误 |

## 四、核心接口详情

### 4.1 BP 上传解析

**请求：**

```
POST /api/v1/bp/parse
Content-Type: multipart/form-data
Authorization: Bearer {token}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| file | file | 是 | BP 文件（.docx / .pdf / .pptx） |
| ocr_enabled | boolean | 否 | 是否启用 OCR（默认 true） |

**响应 data：**

```json
{
  "task_id": "parse_xxxxxxxx",
  "file_name": "XX公司BP.pdf",
  "file_format": "pdf",
  "file_size_mb": 2.5,
  "sections_count": 12,
  "tables_count": 5,
  "is_scanned": false,
  "parsed_at": "2026-04-10T10:00:00Z"
}
```

### 4.2 规则初筛

**请求：**

```
POST /api/v1/bp/screen
Content-Type: application/json
Authorization: Bearer {token}
```

```json
{
  "extracted_data_id": "ext_xxxxxxxx",
  "rule_group": "default",
  "custom_rules": null
}
```

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| extracted_data_id | string | 是 | 提取结果 ID |
| rule_group | string | 否 | 规则组（default / hard_tech / consumer / early_stage） |
| custom_rules | object | 否 | 自定义规则（与 rule_group 二选一） |

**响应 data：**

```json
{
  "screening_result": "pass",
  "screening_level": "A",
  "screening_level_label": "良好项目",
  "screening_action": "建议进一步接触，安排初步沟通",
  "rule_group_used": "default",
  "completeness_score": 75,
  "veto_rules_triggered": [],
  "admission_rules_passed": ["A001", "A002"],
  "admission_rules_failed": [],
  "pending_rules_triggered": ["P001"],
  "anomaly_flags": [],
  "screened_at": "2026-04-10T10:01:00Z"
}
```

### 4.3 企业主体入库

**请求：**

```
POST /api/v1/bp/ingest
Content-Type: application/json
Authorization: Bearer {token}
```

```json
{
  "extracted_data_id": "ext_xxxxxxxx",
  "screening_result_id": "scr_xxxxxxxx",
  "source": "中介推荐",
  "notes": "XXX基金推荐项目"
}
```

**响应 data：**

```json
{
  "entity_id": "ent_xxxxxxxx",
  "company_name": "XX智能科技有限公司",
  "industry": "人工智能",
  "screening_level": "A",
  "status": "储备中",
  "created_at": "2026-04-10T10:02:00Z",
  "files": {
    "entity_profile": "XX智能科技有限公司_企业档案.json",
    "extracted_data": "XX智能科技有限公司_提取数据.json",
    "screening_report": "XX智能科技有限公司_初筛报告.json"
  }
}
```

### 4.4 反馈记录

**请求：**

```
POST /api/v1/bp/feedback
Content-Type: application/json
Authorization: Bearer {token}
```

```json
{
  "type": "extraction",
  "bp_file": "XX公司BP.pdf",
  "field": "basic_info.company_name",
  "original_value": "XX科技",
  "corrected_value": "XX智能科技有限公司",
  "reason": "公司全称识别不完整"
}
```

## 五、接口调试

- 提供在线接口调试平台，支持模拟请求/返回
- 每个接口附带 cURL 调用示例
- 开发文档包含 Python / Java / Go 调用示例代码

### cURL 示例

```bash
# 上传解析
curl -X POST https://api.example.com/api/v1/bp/parse \
  -H "Authorization: Bearer {token}" \
  -F "file=@XX公司BP.pdf"

# 初筛
curl -X POST https://api.example.com/api/v1/bp/screen \
  -H "Authorization: Bearer {token}" \
  -H "Content-Type: application/json" \
  -d '{"extracted_data_id": "ext_xxx", "rule_group": "default"}'
```
