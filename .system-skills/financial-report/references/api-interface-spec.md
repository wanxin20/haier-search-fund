# 财务报告识别智能体 — API 接口规范

> 本文档定义财务报告识别智能体的标准化 API 接口规范（请求/响应格式），实际 API 由后端 `apps/server`（FastAPI）实现。
> 数值统一保留 2 位小数，货币单位：万元（人民币）。

---

## 一、接口总体设计

### 1.1 设计原则

| 原则 | 说明 |
|------|------|
| RESTful 风格 | 资源命名使用名词复数，HTTP 方法语义明确（GET 查询、POST 创建/触发、PUT 更新） |
| HTTPS 加密传输 | 所有接口强制 HTTPS，禁止明文 HTTP |
| Token 身份验证 | 使用 Bearer Token（JWT）进行身份认证，Token 通过登录接口获取 |
| 跨语言兼容 | 接口基于 HTTP + JSON，兼容 Java / Python / PHP / Go 等主流语言 |
| 高可用保障 | 接口可用率 ≥ 95%，支持超时重试（建议超时时间 30s，最多重试 3 次） |
| 访问日志全记录 | 所有接口调用记录完整访问日志，包含请求时间、用户、接口、参数摘要、响应状态 |

### 1.2 通用请求头

| Header | 必填 | 说明 | 示例 |
|--------|------|------|------|
| `Authorization` | 是 | Bearer Token 身份凭证 | `Bearer eyJhbGciOiJIUzI1NiIs...` |
| `Content-Type` | 是 | 请求内容类型 | `application/json` 或 `multipart/form-data`（上传） |
| `Accept` | 否 | 期望响应类型 | `application/json` |
| `X-Request-Id` | 否 | 请求追踪 ID，用于链路追踪 | `req-20260410-a1b2c3d4` |

### 1.3 通用响应格式

所有接口统一返回以下 JSON 结构：

```json
{
  "code": 200,
  "message": "操作成功",
  "data": { },
  "request_id": "req-20260410-a1b2c3d4",
  "timestamp": "2026-04-10T10:30:00+08:00"
}
```

| 字段 | 类型 | 说明 |
|------|------|------|
| `code` | int | 业务状态码，200 表示成功，其他见错误码定义 |
| `message` | string | 状态描述 |
| `data` | object / array / null | 业务数据 |
| `request_id` | string | 请求唯一标识 |
| `timestamp` | string | 服务端响应时间（ISO 8601） |

---

## 二、核心接口定义

---

### 2.1 财报上传与识别

**POST** `/api/v1/financial-reports/upload`

上传财务报告文件（PDF / Excel / 图片），触发异步识别任务，返回任务 ID。

#### 请求参数

Content-Type: `multipart/form-data`

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `file` | file | 是 | 财报文件，支持 `.pdf` / `.xlsx` / `.xls` / `.png` / `.jpg`，最大 50MB |
| `enterprise_id` | string (UUID) | 是 | 所属企业 ID |
| `enterprise_name` | string | 否 | 企业名称（冗余字段，便于展示） |
| `report_year` | int | 是 | 报告年度，如 `2025` |
| `report_period` | string | 是 | 报告期间：`annual`（年报）/ `semi_annual`（半年报）/ `q1` / `q2` / `q3` / `q4` |
| `report_type` | string | 否 | 报告类型：`audited`（审计报告）/ `unaudited`（未审计）/ `forecast`（预测），默认 `unaudited` |

#### 响应字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `task_id` | string (UUID) | 识别任务 ID |
| `status` | string | 任务状态：`pending` / `processing` / `completed` / `failed` |
| `file_name` | string | 原始文件名 |
| `file_size` | int | 文件大小（字节） |
| `created_at` | string | 任务创建时间 |

#### 请求示例

```
POST /api/v1/financial-reports/upload
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
Content-Type: multipart/form-data

------boundary
Content-Disposition: form-data; name="file"; filename="示例科技2025年度审计报告.pdf"
Content-Type: application/pdf

<binary data>
------boundary
Content-Disposition: form-data; name="enterprise_id"

e7a1b2c3-d4e5-6789-abcd-ef0123456789
------boundary
Content-Disposition: form-data; name="enterprise_name"

示例科技有限公司
------boundary
Content-Disposition: form-data; name="report_year"

2025
------boundary
Content-Disposition: form-data; name="report_period"

annual
------boundary
Content-Disposition: form-data; name="report_type"

audited
------boundary--
```

#### 响应示例

```json
{
  "code": 200,
  "message": "财报上传成功，识别任务已创建",
  "data": {
    "task_id": "f8a9b0c1-d2e3-4567-89ab-cdef01234567",
    "status": "pending",
    "file_name": "示例科技2025年度审计报告.pdf",
    "file_size": 2458624,
    "created_at": "2026-04-10T10:30:00+08:00"
  },
  "request_id": "req-20260410-a1b2c3d4",
  "timestamp": "2026-04-10T10:30:00+08:00"
}
```

---

### 2.2 识别结果查询

**GET** `/api/v1/financial-reports/{task_id}/result`

查询指定识别任务的结果，包含财务三表（资产负债表、利润表、现金流量表）的结构化数据。

#### 请求参数

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| `task_id` | path | string (UUID) | 是 | 识别任务 ID |

#### 响应字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `task_id` | string | 任务 ID |
| `status` | string | 任务状态：`pending` / `processing` / `completed` / `failed` |
| `enterprise_name` | string | 企业名称 |
| `report_year` | int | 报告年度 |
| `report_period` | string | 报告期间 |
| `recognition_confidence` | float | 整体识别置信度（0.00 ~ 1.00） |
| `statements` | object | 财务三表数据，包含 `balance_sheet` / `income_statement` / `cash_flow_statement` |
| `statements.balance_sheet` | object | 资产负债表 |
| `statements.income_statement` | object | 利润表 |
| `statements.cash_flow_statement` | object | 现金流量表 |
| `warnings` | array | 识别过程中的警告信息列表 |
| `completed_at` | string | 识别完成时间 |

#### 请求示例

```
GET /api/v1/financial-reports/f8a9b0c1-d2e3-4567-89ab-cdef01234567/result
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

#### 响应示例

```json
{
  "code": 200,
  "message": "操作成功",
  "data": {
    "task_id": "f8a9b0c1-d2e3-4567-89ab-cdef01234567",
    "status": "completed",
    "enterprise_name": "示例科技有限公司",
    "report_year": 2025,
    "report_period": "annual",
    "recognition_confidence": 0.96,
    "statements": {
      "balance_sheet": {
        "report_date": "2025-12-31",
        "assets": {
          "current_assets": {
            "cash_and_equivalents": 1200.00,
            "accounts_receivable": 3500.00,
            "inventory": 2800.00,
            "prepaid_expenses": 450.00,
            "other_current_assets": 350.00,
            "total_current_assets": 8300.00
          },
          "non_current_assets": {
            "fixed_assets": 6500.00,
            "intangible_assets": 1800.00,
            "long_term_investments": 2200.00,
            "goodwill": 500.00,
            "other_non_current_assets": 200.00,
            "total_non_current_assets": 11200.00
          },
          "total_assets": 19500.00
        },
        "liabilities": {
          "current_liabilities": {
            "short_term_borrowings": 2000.00,
            "accounts_payable": 2800.00,
            "advance_receipts": 600.00,
            "employee_benefits_payable": 350.00,
            "taxes_payable": 280.00,
            "other_current_liabilities": 470.00,
            "total_current_liabilities": 6500.00
          },
          "non_current_liabilities": {
            "long_term_borrowings": 3000.00,
            "bonds_payable": 0.00,
            "deferred_tax_liabilities": 180.00,
            "other_non_current_liabilities": 120.00,
            "total_non_current_liabilities": 3300.00
          },
          "total_liabilities": 9800.00
        },
        "equity": {
          "paid_in_capital": 5000.00,
          "capital_reserves": 1500.00,
          "surplus_reserves": 800.00,
          "retained_earnings": 2400.00,
          "total_equity": 9700.00
        }
      },
      "income_statement": {
        "period_start": "2025-01-01",
        "period_end": "2025-12-31",
        "revenue": 50000.00,
        "cost_of_revenue": 35000.00,
        "gross_profit": 15000.00,
        "selling_expenses": 3500.00,
        "administrative_expenses": 2800.00,
        "research_expenses": 2500.00,
        "financial_expenses": 450.00,
        "operating_profit": 5750.00,
        "non_operating_income": 120.00,
        "non_operating_expenses": 80.00,
        "profit_before_tax": 5790.00,
        "income_tax_expense": 1447.50,
        "net_profit": 4342.50
      },
      "cash_flow_statement": {
        "period_start": "2025-01-01",
        "period_end": "2025-12-31",
        "operating_activities": {
          "cash_received_from_sales": 48500.00,
          "cash_received_from_other_operating": 350.00,
          "total_cash_inflow_operating": 48850.00,
          "cash_paid_for_goods_and_services": 33000.00,
          "cash_paid_to_employees": 6800.00,
          "cash_paid_for_taxes": 1680.00,
          "cash_paid_for_other_operating": 1200.00,
          "total_cash_outflow_operating": 42680.00,
          "net_cash_flow_operating": 6170.00
        },
        "investing_activities": {
          "cash_received_from_investment_returns": 180.00,
          "cash_received_from_disposal_of_assets": 50.00,
          "total_cash_inflow_investing": 230.00,
          "cash_paid_for_acquisition_of_assets": 3200.00,
          "cash_paid_for_investments": 1500.00,
          "total_cash_outflow_investing": 4700.00,
          "net_cash_flow_investing": -4470.00
        },
        "financing_activities": {
          "cash_received_from_borrowings": 2000.00,
          "cash_received_from_investors": 0.00,
          "total_cash_inflow_financing": 2000.00,
          "cash_paid_for_debt_repayment": 1500.00,
          "cash_paid_for_dividends": 800.00,
          "cash_paid_for_interest": 450.00,
          "total_cash_outflow_financing": 2750.00,
          "net_cash_flow_financing": -750.00
        },
        "net_increase_in_cash": 950.00,
        "cash_at_beginning": 250.00,
        "cash_at_end": 1200.00
      }
    },
    "warnings": [
      "第 15 页利润表小计金额与明细项合计存在 0.50 万元差异，已自动修正"
    ],
    "completed_at": "2026-04-10T10:32:15+08:00"
  },
  "request_id": "req-20260410-b2c3d4e5",
  "timestamp": "2026-04-10T10:32:16+08:00"
}
```

---

### 2.3 财报数据编辑

**PUT** `/api/v1/financial-reports/{task_id}/statements/{statement_type}`

编辑指定识别任务中某张财务报表的数据，用于人工修正识别结果。

#### 请求参数

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| `task_id` | path | string (UUID) | 是 | 识别任务 ID |
| `statement_type` | path | string | 是 | 报表类型：`balance_sheet` / `income_statement` / `cash_flow_statement` |

Body（`application/json`）：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `updates` | array | 是 | 修改项列表 |
| `updates[].field_path` | string | 是 | 字段路径，使用点号分隔，如 `assets.current_assets.cash_and_equivalents` |
| `updates[].old_value` | float | 是 | 原值（用于乐观锁校验，防止并发覆盖） |
| `updates[].new_value` | float | 是 | 新值 |
| `updates[].reason` | string | 否 | 修改原因 |

#### 响应字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `task_id` | string | 任务 ID |
| `statement_type` | string | 报表类型 |
| `updated_fields` | int | 成功更新的字段数量 |
| `auto_recalculated` | array | 联动自动重算的字段列表 |
| `updated_at` | string | 更新时间 |

#### 请求示例

```json
{
  "updates": [
    {
      "field_path": "assets.current_assets.cash_and_equivalents",
      "old_value": 1200.00,
      "new_value": 1350.00,
      "reason": "核对银行对账单后修正"
    },
    {
      "field_path": "assets.current_assets.accounts_receivable",
      "old_value": 3500.00,
      "new_value": 3420.00,
      "reason": "扣除已确认的坏账损失"
    }
  ]
}
```

#### 响应示例

```json
{
  "code": 200,
  "message": "财报数据更新成功",
  "data": {
    "task_id": "f8a9b0c1-d2e3-4567-89ab-cdef01234567",
    "statement_type": "balance_sheet",
    "updated_fields": 2,
    "auto_recalculated": [
      {
        "field_path": "assets.current_assets.total_current_assets",
        "old_value": 8300.00,
        "new_value": 8370.00
      },
      {
        "field_path": "assets.total_assets",
        "old_value": 19500.00,
        "new_value": 19570.00
      }
    ],
    "updated_at": "2026-04-10T11:00:30+08:00"
  },
  "request_id": "req-20260410-c3d4e5f6",
  "timestamp": "2026-04-10T11:00:30+08:00"
}
```

---

### 2.4 财报数据校验

**POST** `/api/v1/financial-reports/{task_id}/validate`

对指定识别任务的财报数据执行完整性和逻辑一致性校验。

#### 请求参数

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| `task_id` | path | string (UUID) | 是 | 识别任务 ID |

Body（`application/json`）：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `validation_rules` | array | 否 | 自定义校验规则列表，为空则执行全部默认规则 |
| `strict_mode` | bool | 否 | 严格模式，默认 `false`。开启后警告级别也视为校验失败 |

#### 响应字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `task_id` | string | 任务 ID |
| `is_valid` | bool | 校验是否全部通过 |
| `total_rules` | int | 执行的校验规则总数 |
| `passed_rules` | int | 通过的规则数 |
| `failed_rules` | int | 失败的规则数 |
| `results` | array | 校验结果明细列表 |
| `results[].rule_id` | string | 规则 ID |
| `results[].rule_name` | string | 规则名称 |
| `results[].level` | string | 级别：`error` / `warning` / `info` |
| `results[].passed` | bool | 是否通过 |
| `results[].message` | string | 校验结果描述 |
| `results[].details` | object | 详细信息（含期望值、实际值、差异等） |

#### 请求示例

```json
{
  "validation_rules": [],
  "strict_mode": false
}
```

#### 响应示例

```json
{
  "code": 200,
  "message": "校验完成",
  "data": {
    "task_id": "f8a9b0c1-d2e3-4567-89ab-cdef01234567",
    "is_valid": false,
    "total_rules": 18,
    "passed_rules": 16,
    "failed_rules": 2,
    "results": [
      {
        "rule_id": "BS_001",
        "rule_name": "资产负债表平衡校验",
        "level": "error",
        "passed": false,
        "message": "资产总计与负债及所有者权益合计不平衡，差异 70.00 万元",
        "details": {
          "expected": 19500.00,
          "actual": 19570.00,
          "difference": 70.00,
          "related_fields": [
            "assets.total_assets",
            "liabilities.total_liabilities",
            "equity.total_equity"
          ]
        }
      },
      {
        "rule_id": "IS_003",
        "rule_name": "毛利率合理性校验",
        "level": "warning",
        "passed": false,
        "message": "毛利率 30.00% 高于行业均值 25.00%，偏差超过 5 个百分点，建议复核",
        "details": {
          "gross_profit_margin": 30.00,
          "industry_average": 25.00,
          "deviation": 5.00,
          "threshold": 5.00
        }
      }
    ]
  },
  "request_id": "req-20260410-d4e5f6a7",
  "timestamp": "2026-04-10T11:15:00+08:00"
}
```

---

### 2.5 财报确认与入库

**POST** `/api/v1/financial-reports/{task_id}/confirm`

确认财报数据无误后，将识别结果正式入库（写入企业财务数据表），不可撤销。

#### 请求参数

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| `task_id` | path | string (UUID) | 是 | 识别任务 ID |

Body（`application/json`）：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `confirm_note` | string | 否 | 确认备注 |
| `storage_mode` | string | 否 | 入库模式：`incremental`（增量更新，默认）/ `overwrite`（覆盖入库，需管理员权限） |
| `skip_validation` | bool | 否 | 跳过入库前校验，默认 `false`（仅管理员可设置为 `true`） |

#### 响应字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `task_id` | string | 任务 ID |
| `financial_report_id` | string (UUID) | 入库后的财报记录 ID |
| `enterprise_id` | string (UUID) | 所属企业 ID |
| `enterprise_name` | string | 企业名称 |
| `report_year` | int | 报告年度 |
| `report_period` | string | 报告期间 |
| `confirmed_by` | string | 确认人用户名 |
| `confirmed_at` | string | 确认时间 |

#### 请求示例

```json
{
  "confirm_note": "已与审计报告原件核对，数据准确无误",
  "storage_mode": "incremental",
  "skip_validation": false
}
```

#### 响应示例

```json
{
  "code": 200,
  "message": "财报数据已确认入库",
  "data": {
    "task_id": "f8a9b0c1-d2e3-4567-89ab-cdef01234567",
    "financial_report_id": "a1b2c3d4-e5f6-7890-abcd-ef0123456789",
    "enterprise_id": "e7a1b2c3-d4e5-6789-abcd-ef0123456789",
    "enterprise_name": "示例科技有限公司",
    "report_year": 2025,
    "report_period": "annual",
    "confirmed_by": "张投资",
    "confirmed_at": "2026-04-10T11:30:00+08:00"
  },
  "request_id": "req-20260410-e5f6a7b8",
  "timestamp": "2026-04-10T11:30:00+08:00"
}
```

---

### 2.6 财务经营分析

**POST** `/api/v1/financial-reports/{task_id}/analyze`

基于已识别的财报数据，执行 AI 驱动的多维度财务经营分析。

#### 请求参数

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| `task_id` | path | string (UUID) | 是 | 识别任务 ID |

Body（`application/json`）：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `dimensions` | array | 否 | 分析维度列表，为空则执行全部维度。可选值见下方维度说明 |
| `compare_year` | int | 否 | 对比年度，用于同比分析 |
| `industry_code` | string | 否 | 行业代码，用于行业对标分析 |

分析维度可选值：

| 维度标识 | 说明 |
|----------|------|
| `profitability` | 盈利能力分析 |
| `solvency` | 偿债能力分析 |
| `operations` | 营运能力分析 |
| `cashflow` | 现金流分析 |
| `growth` | 成长能力分析 |
| `industry_comparison` | 行业对标分析 |
| `historical_verification` | 历史数据验证 |
| `asset_quality` | 资产质量分析 |
| `valuation` | 估值分析 |
| `synergy` | 协同效应分析 |
| `roi_review` | 投资回报复盘 |

#### 响应字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `task_id` | string | 任务 ID |
| `enterprise_name` | string | 企业名称 |
| `report_year` | int | 报告年度 |
| `overall_score` | float | 综合评分（0.00 ~ 100.00） |
| `overall_rating` | string | 综合评级：`excellent` / `good` / `average` / `below_average` / `poor` |
| `analyses` | array | 各维度分析结果列表 |
| `analyses[].dimension` | string | 维度标识 |
| `analyses[].dimension_name` | string | 维度中文名 |
| `analyses[].score` | float | 维度评分（0.00 ~ 100.00） |
| `analyses[].indicators` | array | 该维度下的指标列表 |
| `analyses[].summary` | string | AI 分析摘要 |
| `analyses[].suggestions` | array | AI 建议列表 |

#### 请求示例

```json
{
  "dimensions": ["profitability", "solvency", "cashflow", "growth", "industry_comparison"],
  "compare_year": 2024,
  "industry_code": "I65"
}
```

#### 响应示例

```json
{
  "code": 200,
  "message": "财务经营分析完成",
  "data": {
    "task_id": "f8a9b0c1-d2e3-4567-89ab-cdef01234567",
    "enterprise_name": "示例科技有限公司",
    "report_year": 2025,
    "overall_score": 78.50,
    "overall_rating": "good",
    "analyses": [
      {
        "dimension": "profitability",
        "dimension_name": "盈利能力分析",
        "score": 82.00,
        "indicators": [
          {
            "name": "毛利率",
            "value": 30.00,
            "unit": "%",
            "yoy_change": 2.50,
            "industry_average": 25.00,
            "rating": "优于行业"
          },
          {
            "name": "净利率",
            "value": 8.69,
            "unit": "%",
            "yoy_change": 1.20,
            "industry_average": 7.50,
            "rating": "优于行业"
          },
          {
            "name": "净资产收益率（ROE）",
            "value": 44.77,
            "unit": "%",
            "yoy_change": 5.30,
            "industry_average": 15.00,
            "rating": "显著优于行业"
          }
        ],
        "summary": "示例科技有限公司 2025 年度盈利能力表现良好。毛利率 30.00% 高于行业均值 5 个百分点，主要得益于核心产品议价能力提升和成本管控优化。净资产收益率达 44.77%，同比提升 5.30 个百分点，资本运用效率较高。",
        "suggestions": [
          "建议关注毛利率持续性，评估原材料价格波动对成本端的影响",
          "ROE 水平较高，需进一步分析杠杆贡献占比，排除高杠杆驱动因素"
        ]
      },
      {
        "dimension": "solvency",
        "dimension_name": "偿债能力分析",
        "score": 72.00,
        "indicators": [
          {
            "name": "资产负债率",
            "value": 50.26,
            "unit": "%",
            "yoy_change": -1.80,
            "industry_average": 55.00,
            "rating": "优于行业"
          },
          {
            "name": "流动比率",
            "value": 1.28,
            "unit": "倍",
            "yoy_change": 0.05,
            "industry_average": 1.50,
            "rating": "低于行业"
          },
          {
            "name": "速动比率",
            "value": 0.85,
            "unit": "倍",
            "yoy_change": 0.03,
            "industry_average": 1.00,
            "rating": "低于行业"
          }
        ],
        "summary": "资产负债率 50.26% 处于合理区间，但流动比率 1.28 倍和速动比率 0.85 倍均低于行业均值，短期偿债压力需关注。存货占流动资产比例达 33.73%，对流动性形成一定制约。",
        "suggestions": [
          "建议优化存货周转效率，降低存货对流动资金的占用",
          "关注短期借款到期偿还压力，评估融资渠道多样性"
        ]
      },
      {
        "dimension": "cashflow",
        "dimension_name": "现金流分析",
        "score": 80.00,
        "indicators": [
          {
            "name": "经营性现金流净额",
            "value": 6170.00,
            "unit": "万元",
            "yoy_change": 850.00,
            "industry_average": null,
            "rating": "良好"
          },
          {
            "name": "现金流净利润比",
            "value": 1.42,
            "unit": "倍",
            "yoy_change": 0.15,
            "industry_average": 1.20,
            "rating": "优于行业"
          },
          {
            "name": "自由现金流",
            "value": 2970.00,
            "unit": "万元",
            "yoy_change": 520.00,
            "industry_average": null,
            "rating": "良好"
          }
        ],
        "summary": "经营性现金流净额 6170.00 万元，现金流净利润比 1.42 倍，盈利质量较高，利润有充足的现金流支撑。自由现金流 2970.00 万元为正，企业具备自我造血能力。",
        "suggestions": [
          "投资活动现金净流出 4470.00 万元，需关注资本开支回报周期",
          "建议评估未来 1-2 年资本开支计划对自由现金流的影响"
        ]
      },
      {
        "dimension": "growth",
        "dimension_name": "成长能力分析",
        "score": 76.00,
        "indicators": [
          {
            "name": "营业收入增长率",
            "value": 12.50,
            "unit": "%",
            "yoy_change": 3.20,
            "industry_average": 8.00,
            "rating": "优于行业"
          },
          {
            "name": "净利润增长率",
            "value": 18.30,
            "unit": "%",
            "yoy_change": 4.50,
            "industry_average": 10.00,
            "rating": "优于行业"
          },
          {
            "name": "总资产增长率",
            "value": 9.80,
            "unit": "%",
            "yoy_change": 1.20,
            "industry_average": 7.50,
            "rating": "优于行业"
          }
        ],
        "summary": "营业收入同比增长 12.50%，净利润同比增长 18.30%，利润增速高于收入增速，说明企业在规模扩张的同时实现了效益提升。各项成长指标均优于行业平均水平。",
        "suggestions": [
          "收入增长驱动因素需进一步拆解：量价贡献、新客户拓展 vs 老客户增购",
          "关注研发费用投入占比（当前 5.00%）是否支撑长期增长目标"
        ]
      },
      {
        "dimension": "industry_comparison",
        "dimension_name": "行业对标分析",
        "score": 78.00,
        "indicators": [
          {
            "name": "行业排名（营收规模）",
            "value": 15.00,
            "unit": "名",
            "yoy_change": 3.00,
            "industry_average": null,
            "rating": "中上游"
          },
          {
            "name": "行业排名（净利率）",
            "value": 8.00,
            "unit": "名",
            "yoy_change": 2.00,
            "industry_average": null,
            "rating": "上游"
          }
        ],
        "summary": "在 I65 行业中，示例科技有限公司营收规模排名第 15 位（较上年提升 3 位），净利率排名第 8 位，整体处于行业中上游水平。盈利能力指标领先，但规模仍有提升空间。",
        "suggestions": [
          "可关注行业前 10 名企业的业务布局，寻找规模突破的切入点",
          "利润率领先优势可考虑适度转化为市场份额扩张"
        ]
      }
    ]
  },
  "request_id": "req-20260410-f6a7b8c9",
  "timestamp": "2026-04-10T11:45:00+08:00"
}
```

---

### 2.7 风险预警

**POST** `/api/v1/financial-reports/{task_id}/risk-assessment`

基于财报数据执行 AI 风险预警分析，识别潜在的财务风险和经营风险。

#### 请求参数

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| `task_id` | path | string (UUID) | 是 | 识别任务 ID |

Body（`application/json`）：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `risk_categories` | array | 否 | 风险类别列表，为空则执行全部类别。可选值：`financial`（财务风险）/ `operational`（经营风险）/ `compliance`（合规风险）/ `fraud`（舞弊风险） |
| `sensitivity` | string | 否 | 灵敏度：`high` / `medium` / `low`，默认 `medium` |

#### 响应字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `task_id` | string | 任务 ID |
| `enterprise_name` | string | 企业名称 |
| `overall_risk_level` | string | 综合风险等级：`critical` / `high` / `medium` / `low` |
| `risk_score` | float | 综合风险评分（0.00 ~ 100.00，越高风险越大） |
| `risks` | array | 风险项列表 |
| `risks[].risk_id` | string (UUID) | 风险项 ID |
| `risks[].category` | string | 风险类别 |
| `risks[].level` | string | 风险等级 |
| `risks[].title` | string | 风险标题 |
| `risks[].description` | string | 风险描述 |
| `risks[].evidence` | array | 证据数据列表 |
| `risks[].suggestion` | string | 应对建议 |
| `risks[].status` | string | 处理状态：`pending` / `acknowledged` / `mitigated` / `resolved` |

#### 请求示例

```json
{
  "risk_categories": ["financial", "operational"],
  "sensitivity": "medium"
}
```

#### 响应示例

```json
{
  "code": 200,
  "message": "风险预警分析完成",
  "data": {
    "task_id": "f8a9b0c1-d2e3-4567-89ab-cdef01234567",
    "enterprise_name": "示例科技有限公司",
    "overall_risk_level": "medium",
    "risk_score": 42.00,
    "risks": [
      {
        "risk_id": "r1a2b3c4-d5e6-7890-abcd-ef0123456789",
        "category": "financial",
        "level": "high",
        "title": "短期偿债能力不足",
        "description": "流动比率 1.28 倍、速动比率 0.85 倍，均低于安全阈值（流动比率 1.50 倍、速动比率 1.00 倍）。短期借款 2000.00 万元，占流动负债 30.77%，若应收账款回收不及预期，可能面临短期偿债压力。",
        "evidence": [
          {"indicator": "流动比率", "value": 1.28, "threshold": 1.50, "unit": "倍"},
          {"indicator": "速动比率", "value": 0.85, "threshold": 1.00, "unit": "倍"},
          {"indicator": "短期借款占流动负债比", "value": 30.77, "threshold": 25.00, "unit": "%"}
        ],
        "suggestion": "建议优化流动资产结构，加快应收账款回收，考虑将部分短期借款置换为中长期融资，降低短期偿债压力。",
        "status": "pending"
      },
      {
        "risk_id": "r2b3c4d5-e6f7-8901-abcd-ef0123456789",
        "category": "financial",
        "level": "medium",
        "title": "存货积压风险",
        "description": "存货 2800.00 万元，占流动资产 33.73%，较上年增长 15.20%，增速高于营收增速（12.50%）。存货周转天数 29.20 天，较上年增加 3.50 天，存在一定滞销风险。",
        "evidence": [
          {"indicator": "存货占流动资产比", "value": 33.73, "threshold": 30.00, "unit": "%"},
          {"indicator": "存货增长率", "value": 15.20, "threshold": 12.50, "unit": "%"},
          {"indicator": "存货周转天数变化", "value": 3.50, "threshold": 3.00, "unit": "天"}
        ],
        "suggestion": "建议分析存货结构（原材料、在产品、产成品），评估产成品滞销情况，必要时计提存货跌价准备。",
        "status": "pending"
      },
      {
        "risk_id": "r3c4d5e6-f7a8-9012-abcd-ef0123456789",
        "category": "operational",
        "level": "low",
        "title": "客户集中度偏高",
        "description": "根据应收账款及收入结构推算，前 5 大客户收入占比约 62.00%，客户集中度偏高，存在大客户流失导致收入大幅下滑的风险。",
        "evidence": [
          {"indicator": "前5大客户收入占比", "value": 62.00, "threshold": 50.00, "unit": "%"}
        ],
        "suggestion": "建议持续拓展客户群体，降低对大客户的依赖度，同时加强大客户关系维护。",
        "status": "pending"
      }
    ]
  },
  "request_id": "req-20260410-a7b8c9d0",
  "timestamp": "2026-04-10T12:00:00+08:00"
}
```

---

### 2.8 偏差分析

**POST** `/api/v1/financial-reports/deviation-analysis`

对多份财报进行横向/纵向偏差分析，支持同一企业不同期间对比或不同企业同期对比。

#### 请求参数

Body（`application/json`）：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `task_ids` | array | 是 | 待分析的任务 ID 列表（至少 2 个） |
| `analysis_type` | string | 是 | 分析类型：`temporal`（同一企业不同期间）/ `cross_enterprise`（不同企业同期） |
| `focus_fields` | array | 否 | 重点关注的字段路径列表，为空则分析全部关键指标 |
| `deviation_threshold` | float | 否 | 偏差阈值（百分比），超过此值的指标才纳入结果，默认 `5.00` |

#### 响应字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `analysis_type` | string | 分析类型 |
| `reports_compared` | array | 参与对比的报告摘要列表 |
| `total_deviations` | int | 发现的偏差总数 |
| `deviations` | array | 偏差项列表 |
| `deviations[].field_path` | string | 指标字段路径 |
| `deviations[].field_name` | string | 指标中文名 |
| `deviations[].values` | array | 各报告中该指标的值 |
| `deviations[].max_deviation` | float | 最大偏差幅度（%） |
| `deviations[].level` | string | 偏差级别：`significant`（重大）/ `moderate`（中等）/ `minor`（轻微） |
| `deviations[].ai_explanation` | string | AI 对偏差原因的分析 |

#### 请求示例

```json
{
  "task_ids": [
    "f8a9b0c1-d2e3-4567-89ab-cdef01234567",
    "a1b2c3d4-e5f6-7890-abcd-ef0123456789"
  ],
  "analysis_type": "temporal",
  "focus_fields": [
    "income_statement.revenue",
    "income_statement.net_profit",
    "balance_sheet.assets.total_assets"
  ],
  "deviation_threshold": 5.00
}
```

#### 响应示例

```json
{
  "code": 200,
  "message": "偏差分析完成",
  "data": {
    "analysis_type": "temporal",
    "reports_compared": [
      {
        "task_id": "f8a9b0c1-d2e3-4567-89ab-cdef01234567",
        "enterprise_name": "示例科技有限公司",
        "report_year": 2025,
        "report_period": "annual"
      },
      {
        "task_id": "a1b2c3d4-e5f6-7890-abcd-ef0123456789",
        "enterprise_name": "示例科技有限公司",
        "report_year": 2024,
        "report_period": "annual"
      }
    ],
    "total_deviations": 3,
    "deviations": [
      {
        "field_path": "income_statement.revenue",
        "field_name": "营业收入",
        "values": [
          {"task_id": "f8a9b0c1-d2e3-4567-89ab-cdef01234567", "year": 2025, "value": 50000.00},
          {"task_id": "a1b2c3d4-e5f6-7890-abcd-ef0123456789", "year": 2024, "value": 44444.44}
        ],
        "max_deviation": 12.50,
        "level": "moderate",
        "ai_explanation": "营业收入同比增长 12.50%，高于行业平均增速 8.00%。主要驱动因素为新产品线贡献收入约 3000.00 万元，以及老产品提价约 5.00% 带来的增量。增长结构相对健康。"
      },
      {
        "field_path": "income_statement.net_profit",
        "field_name": "净利润",
        "values": [
          {"task_id": "f8a9b0c1-d2e3-4567-89ab-cdef01234567", "year": 2025, "value": 4342.50},
          {"task_id": "a1b2c3d4-e5f6-7890-abcd-ef0123456789", "year": 2024, "value": 3670.00}
        ],
        "max_deviation": 18.33,
        "level": "moderate",
        "ai_explanation": "净利润同比增长 18.33%，增速高于营收增速（12.50%），表明盈利能力在改善。主要贡献来自毛利率提升 2.50 个百分点和管理费用率下降 0.80 个百分点。"
      },
      {
        "field_path": "balance_sheet.assets.total_assets",
        "field_name": "资产总计",
        "values": [
          {"task_id": "f8a9b0c1-d2e3-4567-89ab-cdef01234567", "year": 2025, "value": 19570.00},
          {"task_id": "a1b2c3d4-e5f6-7890-abcd-ef0123456789", "year": 2024, "value": 17780.00}
        ],
        "max_deviation": 10.07,
        "level": "moderate",
        "ai_explanation": "总资产同比增长 10.07%，主要增量来自固定资产新增投入（新建生产线）约 1200.00 万元和长期投资增加约 600.00 万元，资产扩张节奏与业务增长匹配。"
      }
    ]
  },
  "request_id": "req-20260410-b8c9d0e1",
  "timestamp": "2026-04-10T12:15:00+08:00"
}
```

---

### 2.9 批量查询企业财报

**GET** `/api/v1/enterprises/{enterprise_id}/financial-reports`

分页查询指定企业的已入库财报列表。

#### 请求参数

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| `enterprise_id` | path | string (UUID) | 是 | 企业 ID |
| `page` | query | int | 否 | 页码，默认 `1` |
| `page_size` | query | int | 否 | 每页数量，默认 `20`，最大 `100` |
| `report_year` | query | int | 否 | 按报告年度筛选 |
| `report_period` | query | string | 否 | 按报告期间筛选：`annual` / `semi_annual` / `q1` / `q2` / `q3` / `q4` |
| `report_type` | query | string | 否 | 按报告类型筛选：`audited` / `unaudited` / `forecast` |
| `sort_by` | query | string | 否 | 排序字段：`report_year`（默认）/ `confirmed_at` / `created_at` |
| `sort_order` | query | string | 否 | 排序方向：`desc`（默认）/ `asc` |

#### 响应字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `total` | int | 总记录数 |
| `page` | int | 当前页码 |
| `page_size` | int | 每页数量 |
| `items` | array | 财报记录列表 |
| `items[].financial_report_id` | string (UUID) | 财报记录 ID |
| `items[].report_year` | int | 报告年度 |
| `items[].report_period` | string | 报告期间 |
| `items[].report_type` | string | 报告类型 |
| `items[].revenue` | float | 营业收入（万元） |
| `items[].net_profit` | float | 净利润（万元） |
| `items[].total_assets` | float | 资产总计（万元） |
| `items[].confirmed_by` | string | 确认人 |
| `items[].confirmed_at` | string | 确认时间 |

#### 请求示例

```
GET /api/v1/enterprises/e7a1b2c3-d4e5-6789-abcd-ef0123456789/financial-reports?page=1&page_size=10&sort_by=report_year&sort_order=desc
Authorization: Bearer eyJhbGciOiJIUzI1NiIs...
```

#### 响应示例

```json
{
  "code": 200,
  "message": "操作成功",
  "data": {
    "total": 3,
    "page": 1,
    "page_size": 10,
    "items": [
      {
        "financial_report_id": "a1b2c3d4-e5f6-7890-abcd-ef0123456789",
        "report_year": 2025,
        "report_period": "annual",
        "report_type": "audited",
        "revenue": 50000.00,
        "net_profit": 4342.50,
        "total_assets": 19570.00,
        "confirmed_by": "张投资",
        "confirmed_at": "2026-04-10T11:30:00+08:00"
      },
      {
        "financial_report_id": "b2c3d4e5-f6a7-8901-abcd-ef0123456789",
        "report_year": 2024,
        "report_period": "annual",
        "report_type": "audited",
        "revenue": 44444.44,
        "net_profit": 3670.00,
        "total_assets": 17780.00,
        "confirmed_by": "李分析",
        "confirmed_at": "2025-04-15T14:20:00+08:00"
      },
      {
        "financial_report_id": "c3d4e5f6-a7b8-9012-abcd-ef0123456789",
        "report_year": 2023,
        "report_period": "annual",
        "report_type": "audited",
        "revenue": 38500.00,
        "net_profit": 2980.00,
        "total_assets": 15200.00,
        "confirmed_by": "李分析",
        "confirmed_at": "2024-05-08T09:45:00+08:00"
      }
    ]
  },
  "request_id": "req-20260410-c9d0e1f2",
  "timestamp": "2026-04-10T12:30:00+08:00"
}
```

---

### 2.10 风险处理状态更新

**PUT** `/api/v1/financial-reports/risks/{risk_id}/status`

更新指定风险项的处理状态。

#### 请求参数

| 参数 | 位置 | 类型 | 必填 | 说明 |
|------|------|------|------|------|
| `risk_id` | path | string (UUID) | 是 | 风险项 ID |

Body（`application/json`）：

| 参数 | 类型 | 必填 | 说明 |
|------|------|------|------|
| `status` | string | 是 | 目标状态：`acknowledged`（已知悉）/ `mitigated`（已缓解）/ `resolved`（已解决） |
| `handler` | string | 否 | 处理人姓名（为空则取当前登录用户） |
| `resolution_note` | string | 否 | 处理说明 |
| `attachments` | array | 否 | 附件 URL 列表（佐证材料） |

#### 响应字段

| 字段 | 类型 | 说明 |
|------|------|------|
| `risk_id` | string (UUID) | 风险项 ID |
| `previous_status` | string | 变更前状态 |
| `current_status` | string | 变更后状态 |
| `handler` | string | 处理人 |
| `updated_at` | string | 更新时间 |

#### 请求示例

```json
{
  "status": "mitigated",
  "handler": "王财务",
  "resolution_note": "已与银行协商将 1000 万元短期借款转为 2 年期中期贷款，流动比率预计提升至 1.45 倍",
  "attachments": [
    "https://oss.example.com/docs/loan-restructure-agreement-2026.pdf"
  ]
}
```

#### 响应示例

```json
{
  "code": 200,
  "message": "风险处理状态更新成功",
  "data": {
    "risk_id": "r1a2b3c4-d5e6-7890-abcd-ef0123456789",
    "previous_status": "pending",
    "current_status": "mitigated",
    "handler": "王财务",
    "updated_at": "2026-04-10T14:00:00+08:00"
  },
  "request_id": "req-20260410-d0e1f2a3",
  "timestamp": "2026-04-10T14:00:00+08:00"
}
```

---

## 三、错误码定义

| 错误码 | HTTP 状态码 | 说明 |
|--------|-------------|------|
| 200 | 200 | 操作成功 |
| 400001 | 400 | 请求参数缺失或格式错误 |
| 400002 | 400 | 文件格式不支持（仅支持 PDF / Excel / 图片） |
| 400003 | 400 | 文件大小超过限制（最大 50MB） |
| 400004 | 400 | 任务 ID 列表不足（偏差分析至少需要 2 个） |
| 400005 | 400 | 报表类型参数无效 |
| 400006 | 400 | 风险状态流转不合法（如从 `resolved` 回退到 `pending`） |
| 401001 | 401 | 未提供身份凭证（缺少 Authorization 头） |
| 401002 | 401 | Token 已过期，请重新登录 |
| 401003 | 401 | Token 无效或已被吊销 |
| 403001 | 403 | 无权访问该企业的财报数据 |
| 403002 | 403 | 仅管理员可跳过入库前校验 |
| 404001 | 404 | 识别任务不存在 |
| 404002 | 404 | 财报记录不存在 |
| 404003 | 404 | 企业不存在 |
| 404004 | 404 | 风险项不存在 |
| 409001 | 409 | 该文件已上传过（重复上传检测） |
| 409002 | 409 | 财报数据已确认入库，不可重复确认 |
| 409003 | 409 | 数据编辑冲突，原值不匹配（乐观锁校验失败） |
| 422001 | 422 | 财报数据校验未通过，无法入库（存在 error 级别的校验失败项） |
| 422002 | 422 | 识别任务尚未完成，无法执行此操作 |
| 429001 | 429 | 请求频率超限，请稍后重试（限流：单用户 60 次/分钟） |
| 500001 | 500 | 文件识别服务异常 |
| 500002 | 500 | AI 分析服务异常 |
| 500003 | 500 | 数据库服务异常 |

错误响应示例：

```json
{
  "code": 409003,
  "message": "数据编辑冲突：字段 assets.current_assets.cash_and_equivalents 的当前值为 1350.00，与提交的原值 1200.00 不匹配，可能已被其他用户修改",
  "data": null,
  "request_id": "req-20260410-e1f2a3b4",
  "timestamp": "2026-04-10T14:30:00+08:00"
}
```

---

## 四、接口调试说明

### 4.1 调试环境

| 环境 | 基础 URL | 说明 |
|------|----------|------|
| 开发环境 | `https://dev-api.example.com` | 用于开发联调，数据可随时重置 |
| 测试环境 | `https://test-api.example.com` | 用于集成测试和 UAT |
| 生产环境 | `https://api.example.com` | 正式环境，需生产权限 |

### 4.2 快速验证（cURL 示例）

**上传财报：**

```bash
curl -X POST https://dev-api.example.com/api/v1/financial-reports/upload \
  -H "Authorization: Bearer <your_token>" \
  -F "file=@示例科技2025年度审计报告.pdf" \
  -F "enterprise_id=e7a1b2c3-d4e5-6789-abcd-ef0123456789" \
  -F "report_year=2025" \
  -F "report_period=annual" \
  -F "report_type=audited"
```

**查询识别结果：**

```bash
curl -X GET https://dev-api.example.com/api/v1/financial-reports/f8a9b0c1-d2e3-4567-89ab-cdef01234567/result \
  -H "Authorization: Bearer <your_token>"
```

**触发财务分析：**

```bash
curl -X POST https://dev-api.example.com/api/v1/financial-reports/f8a9b0c1-d2e3-4567-89ab-cdef01234567/analyze \
  -H "Authorization: Bearer <your_token>" \
  -H "Content-Type: application/json" \
  -d '{
    "dimensions": ["profitability", "solvency", "cashflow"],
    "compare_year": 2024,
    "industry_code": "I65"
  }'
```

### 4.3 注意事项

1. **Token 有效期**：默认 2 小时，过期后需通过登录接口重新获取。开发环境可通过管理后台手动生成长期 Token。
2. **文件上传**：Content-Type 必须为 `multipart/form-data`，其他接口统一使用 `application/json`。
3. **异步任务**：上传接口返回后，识别任务在后台异步执行。建议使用轮询（间隔 3-5 秒）或 WebSocket 订阅方式获取任务完成通知。
4. **超时与重试**：建议客户端设置 30 秒超时，失败后最多重试 3 次，重试间隔采用指数退避（1s、2s、4s）。
5. **幂等性**：`PUT` 接口天然幂等；`POST` 接口中，`confirm` 通过状态判断防止重复入库，`upload` 通过文件哈希检测重复上传。
6. **并发控制**：数据编辑接口（2.3）采用乐观锁机制，提交时需携带原值，若原值与当前值不匹配则返回 `409003` 错误。
