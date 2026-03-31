---
name: pre-investment-assistant
description: 投前助手智能体 — 投资协议关键条款自动识别与结构化提取、条款风险智能提示、  时间节点提取与日程联动、投后条款履约跟踪，以及重要事件及时提醒。  覆盖"上传-解析-条款提取-AI风险提醒-日程联动-投后跟进"全流程。
license: Apache-2.0
compatibility: Python 3.11+ (pandas, pdfplumber, python-docx, pytesseract, matplotlib)
allowed-tools: Bash(python:*) Read Write Glob Grep WebSearch WebFetch
metadata:
  category: research
  tags: 投前助手, 条款识别, 风险提示, 履约跟踪, 事件提醒, 投资协议
---

# 投前助手智能体

## 概述

核心解决投资协议关键条款自动化识别、专业风险提醒、时间节点联动、接口化对接投资业务系统
四大核心需求，覆盖"上传 → 解析 → 条款提取 → AI 风险提醒 → 日程联动 → 投后跟进"全流程，
替代人工逐句筛选条款、手动录入关键信息，降低协议审核成本，规避履约风险，辅助投后管理高效落地。

**两大核心场景：**

- **场景一：关键条款识别** — 投资协议智能解析 → 核心条款提取 → 风险提示 → 履约跟踪
- **场景二：重要事件及时提醒** — 关键条款到期 / 重要事项 / 风险事项 / 退出时机 / 上市公司重大事项

## 核心能力

1. **投资协议智能解析** — 兼容 Word/PDF/扫描件/图片，自动还原章节结构、分离附件表格
2. **核心条款自动识别与结构化提取** — 基于 NLP 语义分析 + 投资协议专属知识库，精准提取 15+ 类条款
3. **条款风险智能提示** — 依据行业惯例与内部风控规则，自动标记异常/苛刻/高风险条款
4. **时间节点提取与日程联动** — 自动提取履约时间节点，通过 API 同步至投资管理系统
5. **投后条款履约跟踪** — 全流程跟踪履约进度，自动识别履约风险并触发预警
6. **重要事件及时提醒** — 关键条款到期、风险事项、退出时机、上市公司重大事项智能推送

---

## 场景一：关键条款识别

### 步骤 1：文件上传与需求确认

向用户确认以下信息：

- 上传文件类型：Word (.docx) / PDF（可编辑/扫描件）/ 图片 (JPG/PNG/BMP)
- 协议类型：TS（投资条款清单）/ 投资协议 / 股东协议 / 补充协议 / 其他
- 分析范围：全量条款提取 / 指定条款类型（如仅提取对赌、回购条款）
- 输出需求：结构化条款摘要 / 风险提示报告 / 履约监测规则 / 全部

若用户指令模糊，主动确认：

> "请确认分析参数：
>
> 1. 协议类型：{TS/投资协议/股东协议}
> 2. 分析范围：全量条款提取（是否仅关注特定条款类型？）
> 3. 输出需求：结构化条款摘要 + 风险提示（是否需要生成履约监测规则？）"

### 步骤 2：投资协议智能解析

参考 `references/clause-taxonomy.md` 中的条款分类体系。

**执行流程：**

1. 读取用户上传的协议文件
2. 调用 `scripts/clause_extractor.py parse` 进行文档解析：
   - 自动识别章节结构（鉴于条款、投资款支付、关键条款、违约责任、争议解决等）
   - 保留原文格式、条款编号、附件信息
   - 分离表格（股权比例表、支付计划表等）和附件（补充协议、公司章程等）
3. 生成"原文还原预览"+"结构化章节预览"双视图

```bash
# 解析协议文件
python scripts/clause_extractor.py parse \
  --input "{协议文件路径}" \
  --type "{协议类型}" \
  --output parsed_agreement.json
```

**解析效率要求：** 单份电子协议（≤50 页）解析 ≤ 3 分钟

### 步骤 3：核心条款自动识别与结构化提取

参考 `references/clause-taxonomy.md` 中的条款分类与提取规则。

**执行流程：**

1. 调用 `scripts/clause_extractor.py extract` 识别并提取关键条款
2. 按条款大类逐项提取：
   - **基础协议信息**：投资方/被投企业名称、信用代码、签约日期/编号/地点
   - **投资核心条款**：投资金额、估值、股权比例、支付节点、对赌、回购、反稀释、董事会席位/控制权、股权锁定/转让/优先权
   - **风险防控条款**：反担保、违约责任、知情权
   - **履约相关条款**：所有明确时间要求的节点
   - **其他关键条款**：争议解决、生效/终止条款、知识产权、排他性、最惠国待遇、优先清算
3. 所有信息转化为 Key-Value 结构化数据
4. 模糊信息标记"模糊信息"提示人工复核

```bash
# 提取关键条款
python scripts/clause_extractor.py extract \
  --input parsed_agreement.json \
  --rules references/clause-taxonomy.md \
  --output extracted_clauses.json
```

**提取结果校验：**

1. **自动校验**：投资金额与股权比例匹配性、对赌补偿计算完整性、时间节点合理性
2. **完整性校验**：核心必填条款（投资金额、签约日期等）是否缺失
3. **人工校验**：支持在线勾选提取错误/遗漏的条款，手动修正

### 步骤 4：条款风险智能提示

参考 `references/risk-assessment-rules.md` 中的风险评估规则。

**执行流程：**

1. 调用 `scripts/clause_extractor.py assess-risk` 对提取的条款进行风险评估
2. 依据行业惯例与内部风控规则：
   - 异常条款标记（偏离市场常规的条款表述）
   - 苛刻条款标记（对投资方明显不利的条款）
   - 高风险条款标记（可能导致重大损失的条款）
3. 输出风险等级（高/中/低）+ 风险说明 + 建议处理方式

```bash
# 评估条款风险
python scripts/clause_extractor.py assess-risk \
  --input extracted_clauses.json \
  --rules references/risk-assessment-rules.md \
  --output risk_assessment.json
```

### 步骤 5：时间节点提取与日程联动

参考 `references/event-reminder-guide.md` 中的时间节点规则。

**执行流程：**

1. 调用 `scripts/compliance_tracker.py extract-dates` 提取时间节点：
   - 投资款支付节点（起始、截止、分期、逾期宽限期）
   - 对赌/业绩承诺到期提醒
   - 回购触发后履行期限、回购款支付节点
   - 股权锁定/解锁/工商变更登记期限
   - 信息披露节点（财务报表/经营数据披露日期）
   - 协议生效/终止/争议解决/担保期限
2. 生成日程联动规则，支持：
   - 多维度提醒方式：系统消息 / 邮件 / 飞书 / 业务系统弹窗
   - 自定义提醒时间（节点前 3 天、前 1 天、当天）
   - 逾期预警：红色提醒 + 推送至责任主体及风控人员
3. 按"未到期 / 已到期 / 逾期 / 已完成"分类展示

```bash
# 提取时间节点并生成日程规则
python scripts/compliance_tracker.py extract-dates \
  --input extracted_clauses.json \
  --output date_nodes.json

# 生成日程联动配置
python scripts/compliance_tracker.py generate-schedule \
  --input date_nodes.json \
  --reminder-config references/event-reminder-guide.md \
  --output schedule_rules.json
```

### 步骤 6：投后条款履约跟踪

**执行流程：**

1. 调用 `scripts/compliance_tracker.py track` 建立履约跟踪台账
2. 跟踪内容：
   - **条款履约进度**：对赌/回购/投资款支付/股权变更等核心条款履约情况
   - **业绩承诺跟踪**：关键条款持续跟进
   - **异常情况跟踪**：异常原因、处理措施、处理结果
   - **凭证留存**：上传履约证明材料，关联条款与时间节点
3. 跟踪机制：
   - 基于时间节点的自动提醒跟踪
   - 手动补充跟踪记录、更新履约进度
4. 投后风险预警：
   - 自动识别履约风险（如"被投企业连续两个季度业绩下滑，可能触发对赌补偿"）
   - 触发红色/橙色预警，推送至相关负责人
   - 预警处理闭环（已处理/待跟踪/无需处理）

```bash
# 建立履约跟踪台账
python scripts/compliance_tracker.py track \
  --input extracted_clauses.json \
  --dates date_nodes.json \
  --output compliance_ledger.json

# 生成履约跟踪报告
python scripts/compliance_tracker.py report \
  --input compliance_ledger.json \
  --output compliance_report.md
```

### 步骤 7：结构化报告生成

按 `assets/clause-extraction-template.md` 模板生成条款提取报告。

**执行流程：**

1. 调用 `scripts/reminder_generator.py report` 汇总所有分析结果
2. 生成包含以下内容的完整报告：
   - **协议基础信息总览**：协议主体、签约日期、协议类型
   - **核心条款结构化摘要**：按分类展示所有提取的条款
   - **风险提示清单**：按风险等级排列，附处理建议
   - **时间节点一览表**：按时间排序的所有履约节点
   - **履约监测规则**：自动生成的监测规则配置

```bash
# 生成综合报告
python scripts/reminder_generator.py report \
  --clauses extracted_clauses.json \
  --risks risk_assessment.json \
  --dates date_nodes.json \
  --output final_report.md
```

---

## 场景二：重要事件及时提醒

### 步骤 1：提醒需求配置

向用户确认以下信息：

- 被投企业名称/项目编号
- 提醒类型：关键条款到期 / 重要事项 / 风险事项 / 退出提醒 / 上市公司重大事项
- 提醒方式：系统消息 / 邮件 / 飞书 / 业务系统弹窗
- 提醒频率：自定义（默认：节点前 30 天、7 天、3 天、1 天、当天）

### 步骤 2：事件监测与提醒规则生成

参考 `references/event-reminder-guide.md` 中的提醒规则配置。

**执行流程：**

1. 调用 `scripts/reminder_generator.py configure` 配置提醒规则
2. 支持五类提醒场景：

   **关键条款到期提醒：**
   - 业绩对赌条款到期提醒
   - 回购条款触发期限提醒
   - 投资款支付节点提醒
   - 股权解锁/变更节点提醒

   **重要事项提醒：**
   - 季度走访和高管访谈安排
   - 投后管理计划定期事项
   - 定期信息披露事项

   **风险事项提醒：**
   - 核心财务指标（现金流、毛利率等）连续下滑预警
   - 非主业类行业项目退出关注
   - 合规风险事项

   **退出提醒：**
   - 行业并购热潮监测
   - 企业符合 IPO 条件提醒
   - 退出窗口期提示

   **上市公司重大事项：**
   - 重大资产重组节点（停牌申请、董事会决议、股东大会通知等）
   - 关联交易审批流程节点
   - 对外担保监管节点
   - 信息披露时点合规校验

```bash
# 配置提醒规则
python scripts/reminder_generator.py configure \
  --company "{被投企业名称}" \
  --types "clause_expiry,important,risk,exit,major_event" \
  --config references/event-reminder-guide.md \
  --output reminder_rules.json

# 生成提醒日程
python scripts/reminder_generator.py generate \
  --rules reminder_rules.json \
  --output reminders.json
```

### 步骤 3：提醒结果输出

1. 按时间线展示所有待触发的提醒事项
2. 按优先级排序：红色（紧急）/ 橙色（重要）/ 蓝色（常规）
3. 输出标准化提醒消息，包含：
   - 提醒标题
   - 关联协议/条款
   - 触发时间与截止时间
   - 责任主体
   - 建议操作

---

## 标准化 API 接口

本智能体通过 RESTful API 接口与投资管理系统双向交互：

| 接口类型     | 说明                          |
| ------------ | ----------------------------- |
| 协议上传接口 | 接收协议文件，返回解析任务 ID |
| 条款提取接口 | 返回结构化条款数据（JSON）    |
| 风险评估接口 | 返回风险标记与建议            |
| 时间节点接口 | 返回标准化日程数据            |
| 履约跟踪接口 | 双向同步履约状态              |
| 提醒推送接口 | 推送提醒至多渠道              |

**接口核心特性：**

- 高兼容性：支持跨语言调用（Java/Python/PHP/Go），提供接口调用示例与开发文档
- 高稳定性：接口可用率 ≥ 95%，支持超时重试、断点续传
- 高安全性：Token 身份验证 + HTTPS 加密 + 访问日志全记录
- 低耦合：仅传递标准化数据，无需业务系统做额外适配

---

## 多轮对话支持

本技能支持增量式交互，用户可在任意步骤后追加指令：

| 用户指令示例             | 系统响应                 |
| ------------------------ | ------------------------ |
| "上传一份新的投资协议"   | 接收文件并启动解析流程   |
| "仅提取对赌和回购条款"   | 按指定条款类型过滤提取   |
| "查看高风险条款详情"     | 展示高风险条款清单及建议 |
| "导出时间节点一览表"     | 生成标准化时间节点报告   |
| "配置业绩对赌到期提醒"   | 生成对应日程提醒规则     |
| "更新履约跟踪记录"       | 添加/更新履约进度记录    |
| "查看即将到期的提醒事项" | 按时间线展示待触发提醒   |

每轮对话精准承接上下文，无需重复输入历史指令。

## 重要注意事项

1. **条款识别准确性**：基于投资协议专属语义模型 + 关键词库，不受条款表述差异影响
2. **模糊信息处理**：对表述模糊的条款自动标记，提示人工复核
3. **数据安全**：协议文件加密存储，接口调用 Token 验证 + HTTPS 加密
4. **全链路追溯**：条款提取、风险评估、履约跟踪全流程数据可追溯
5. **自定义规则**：支持管理员配置提取规则、风险阈值、提醒频率
6. **幂等性**：同一协议重复解析结果一致，不产生重复数据
