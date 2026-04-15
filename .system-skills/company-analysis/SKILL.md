---
name: company-analysis
description: 公司全面分析智能体 — 企业内部深度保密数据与外部公开数据的分类、安全、标准化接入，打造分层分类 OnePage 核心看板（概览层-维度层-明细层），自动生成符合 PPT 模板 61854 的投资决策汇报报告（6 章 + 2 附录），支持 MD / Word / PPT / PDF 多格式导出，适配投资决策会议快速抓重点、深度查明细的需求。逐点确认 + 上下文建议交互模式。
license: Apache-2.0
compatibility: Python 3.11+ (matplotlib, pandas, pillow) + pptx/docx/pdf/xlsx 通用 skill
allowed-tools: Bash (python:*)  Read  Write  Glob  Grep  WebSearch  WebFetch  mcp__*  Skill
metadata:
  version: 0.3.0
  category: research
  tags: 公司分析, 企业看板, 投研, 运营分析, OnePage, 投资决策汇报, PPT 模板, 数据接入
---

# 公司全面分析智能体

---

## 🛑 STOP — 首条响应唯一合法动作

**技能被激活后，你（AI）的第一条响应必须、且仅能是【交互模式选择卡】**（见下方阶段 -1 完整格式）。

- ❌ 禁止直接出【确认点 0.1】或任何 X.Y / X.O 确认卡
- ❌ 禁止调用任何工具（WebSearch / Write / Bash / Read 外部文件）
- ❌ 禁止输出除模式选择卡外的任何内容（包括"思考过程"/ 寒暄 / 参数回显）
- ✅ 即使用户首条消息很详细（如"分析 XX 公司并生成完整汇报"），仍必须先出模式选择卡

**自检口令**：在回复前默念"我的第一条响应是模式选择卡吗？"，若不是则立即重写。

---

## 概述

以标的筛选后的优质企业为分析对象，基于保密协议下获取的企业内部深度数据 + 鲸准 / 企查查 / 专利网 / 招聘平台 / 海尔产业数据库等外部公开数据，实现数据全维度汇集、智能清洗分析、分层可视化展示、符合 PPT 模板 61854 格式的投资决策汇报报告生成。

**核心能力：**

1. **多源数据安全接入与标准化汇总** — 内外部数据分类、安全、标准化接入，数据清洗整合，严格遵守保密协议
2. **OnePage 分层看板展示** — 概览层 - 维度层 - 明细层三级可钻取、可交互企业核心看板，支持项目状态（储备/投前/投后/退出）适配
3. **标准化投资决策汇报报告** — 基于 PPT 模板 61854 的 6 章 + 2 附录结构，全维度数据多维度交叉分析，自动生成结构化报告，支持 MD / Word / PPT / PDF 多格式导出

> ⚠️ **执行模式公告**：本技能为**强交互模式**，AI 必须逐点等待用户确认后才能推进，严禁一次性生成完整报告。详见下文「执行契约」。

## 目标与成果物

| 目标场景 | 说明 |
|----------|------|
| **投资决策会议** | 按 PPT 模板 61854 生成 6 章投资决策汇报 PPT，会议开场直接使用 |
| **尽调数据整合** | 将内部尽调报告与外部公开数据融合，构建统一分析底座 |
| **OnePage 看板** | 三层可钻取看板（概览/维度/明细），快速抓重点、深度查明细 |
| **多格式交付** | 同一份报告支持 MD / Word / PPT / PDF 导出，匹配不同交付场景 |
| **风险预警** | 基于多维度数据自动识别财务、法务、股权等维度的潜在风险（红黄绿） |

**最终成果物：** 投资决策汇报报告（按 PPT 模板 61854：6 章 + 2 附录），可选导出 MD / Word / PPT / PDF 格式。详细产物清单见下文「输出产物规范」。

---

## 📦 输出产物规范

所有产物统一落盘至 `output/{企业名}_{YYYYMMDD}/` 根目录。每次运行 AI 必须按确认结果产出下列文件；未触发的能力对应文件可跳过。

### A. 数据底座类

| # | 产物 | 相对路径 | 格式 | 内容规范 |
|---|------|----------|------|----------|
| 1 | 上传材料存档 | `uploads/{原文件名}` + `uploads/index.json` | 原格式 + JSON | 保留原始 + 记录融合去处 `{file, fused_into:[dimension], fetched_at, operator}` |
| 2 | 内部数据加密存储 | `data/internal/*.{xlsx,csv,pdf,docx}` | 加密原格式 | 遵守保密协议，严格加密通道 |
| 3 | 外部数据 | `data/external/*.json` | JSON | MCP/Skill/Web 获取，每条带 `source` `fetched_at` `via` |
| 4 | 统一分析数据源 | `data/unified_dataset.json` | JSON | 10 维度结构化汇总，每条带数据类型（内部/外部）、数据源、时间 |
| 5 | 数据源台账 | `data/sources_ledger.json` | JSON | `{entries:[{field, source, fetched_at, via, operator, dimension, data_type}]}` |
| 6 | 数据完整度报告 | `data/completeness_report.{json,md}` | JSON+MD | 10 维度覆盖率 + 缺失字段清单 + 整体完整度 |

### B. OnePage 看板类

| # | 产物 | 相对路径 | 格式 | 内容规范 |
|---|------|----------|------|----------|
| 7 | 第一层核心概览 | `dashboard/overview.md` | MD | 8-10 项核心数据（企业基础/核心财务/核心优势/核心估值）|
| 8 | 第二层维度卡片 | `dashboard/dimensions/{8 卡片}.md` | MD | 财务健康/股权投融资/法务合规/专利技术/人力资源/市场运营/交易供应链/战略规划 |
| 9 | 第三层深度明细 | `dashboard/details/{10 维度}_detail.md` | MD | 各维度全量数据（钻取链接来自维度卡片）|
| 10 | 可视化图表 | `dashboard/charts/*.png` | PNG | 折线图/柱状图/饼图/时间轴/地图/进度条，DPI≥150，带图例与数据源水印 |
| 11 | 红黄绿预警 | `dashboard/alerts.json` | JSON | `{alerts:[{dimension, level:red/yellow/green, rule, description, trigger_value}]}` |
| 12 | 项目状态视图 | `dashboard/state_views/{reserve/pre_investment/post_investment/exit}.md` | MD | 4 种状态的看板侧重视图 |

### C. 分析结果类

| # | 产物 | 相对路径 | 格式 | 内容规范 |
|---|------|----------|------|----------|
| 13 | 行业对标 | `analysis/benchmark.json` | JSON | `{benchmark_type, targets:[], data:{维度:{公司值, 赛道均值, TOP3 均值, 同轮次均值, 定位}}}` |
| 14 | 单维度深度 | `analysis/single_dimension/{10 维度}.json` | JSON | 每维度的趋势/异动/结论/数据源 |
| 15 | 多维度交叉 | `analysis/cross_dimension.json` | JSON | `{cross_analyses:[{dims[], insight, evidence[]}]}` |
| 16 | 风险预警清单 | `analysis/risk_warnings.{json,md}` | JSON+MD | 遵循 `assets/onepage-config.json` alert_rules，含等级 / 触发值 / 应对建议 |

### D. 投资决策汇报报告（**唯一章节结构：PPT 模板 61854**）

> ⚠️ 所有导出格式共享**同一份报告内容**，仅渲染形式不同。用户在阶段 10 勾选所需格式（至少 1 种）。

| # | 产物 | 相对路径 | 格式 | 内容规范 |
|---|------|----------|------|----------|
| 17 | MD 版 | `{企业}_投资决策汇报_{YYYYMMDD}.md` | MD (GFM/UTF-8) | 严格遵循 `assets/analysis-report-template.md`：封面 → 目录 → 一为什么买 → 二买什么（6 子项）→ 三怎么买（5 子项）→ 附 1 交易股权架构 → 附 2 完整股权架构 → 四怎么经营（3 子项）→ 五时间表 → 六待决策事项 |
| 18 | Word 版 | `{企业}_投资决策汇报_{YYYYMMDD}.docx` | DOCX | 同 MD 内容，由 `docx` skill 或 `pandoc md → docx` 渲染 |
| 19 | PPT 版 | `{企业}_投资决策汇报_{YYYYMMDD}.pptx` | PPTX | 按模板 `架构文档/skills-prompt/公司分析模板_61854.pptx` 字段映射渲染，通过 `pptx` skill 生成 |
| 20 | PDF 版 | `{企业}_投资决策汇报_{YYYYMMDD}.pdf` | PDF | 由 MD 或 PPT 转换 |

### E. 元数据与增量

| # | 产物 | 相对路径 | 格式 | 内容规范 |
|---|------|----------|------|----------|
| 21 | 问答记录 | `qa/session_{YYYYMMDDHHmm}.md` | MD | 多轮对话追问记录 |
| 22 | 增量更新 diff | `diffs/update_{YYYYMMDDHHmm}.md` | MD | 对比前后数据/看板/报告变化，逐项列出 before/after |

### 硬性格式规范

- 所有 MD 文件 UTF-8 无 BOM，使用 GFM 表格语法
- 所有数据字段须带 `source`（数据源名）+ `fetched_at`（ISO8601 时间戳）+ `via`（mcp/skill/web）+ `operator`（录入人，手动录入时）
- 所有 JSON 顶层带 `meta:{company, credit_code, generated_at, skill_version, run_id, project_status}`
- 报告每节结尾强制 `**结论：** <一句话>`，缺失视为未完成
- 文件命名变量：`{企业}` 取用户输入企业名称，`{YYYYMMDD}` 为当日日期，`{YYYYMMDDHHmm}` 精确到分钟
- 内部深度数据（财务、股权、法务）走专属加密通道，严格遵守保密协议

---

## 🔌 外部数据获取优先级协议

AI 查询外部数据时**必须**按以下顺序尝试，且在产物中注明「数据获取方式」：

1. **本地 MCP 服务器**（最高优先）—— 检查当前会话是否挂载了 `mcp__*` 工具（如鲸准 / 企查查 / 专利网 / Wind / 东财 MCP），若有对应能力优先调用
2. **本地 Skill** —— 若有专用 skill（如 `crawl4ai` 抓取已知数据源 URL、`claude-api` 等），优先使用
3. **WebSearch / WebFetch** —— 最后兜底

**落地要求**：
- 每条外部数据字段附加 `via: "mcp:<name>" | "skill:<name>" | "web"`
- 首次未命中 MCP 的请求，记录到 `uploads/index.json` 的 `missing_mcp[]` 以便后续补接
- 禁止跳过高优先级直接走 WebSearch（除非高优先级明确不可用）

**推荐的 MCP 服务器（若可用）**：

| 服务器 | 用途 | 对应维度 |
|--------|------|---------|
| `mcp__jingdata` | 投融资 / 估值 / 企业基础信息 | 企业基础画像、股权与投融资 |
| `mcp__qichacha` | 工商 / 司法 / 经营数据 | 法务合规、企业基础画像 |
| `mcp__patent` | 专利数据 | 专利与技术 |
| `mcp__zhilian` / `mcp__boss` | 招聘趋势 | 人力资源与招聘 |
| `mcp__wind` / `mcp__dongfang` | 财务 / 市场数据 | 财务数据、市场运营 |
| `mcp__haier_industry` | 赛道匹配 / 生态合作 | 战略规划、行业 |

---

## 🧩 通用 Skill 协作（文档生成分工）

本技能专注于**数据分析与内容生成**（MD 源），**不重复造轮子**处理 PPT / Word / PDF / Excel 渲染。遇到以下任务必须委托对应通用 skill：

| 任务 | 路径 | 本技能职责 | 委托 skill |
|------|------|-----------|-----------|
| PPT 渲染（从模板）| 阶段 10.3 | 生成文本替换映射 JSON + 股权架构 PNG（`scripts/ppt_generator.py`）| `pptx` skill 完成 unpack → Edit 替换 → pack → QA |
| Word 导出 | 阶段 10.2 | 无 | `docx` skill 或 `pandoc md → docx` |
| PDF 导出 | 阶段 10.4 | 无 | `pdf` skill 或 `pandoc md → pdf` |
| Excel 读取导入数据 | 步骤 3 | `pandas.read_excel`（仅读取）| 需要创建/编辑/公式计算时调用 `xlsx` skill |
| PPT 模板解读 / 文本提取 | 技能激活时 | 无 | `pptx` skill：`python -m markitdown template.pptx` |

**禁止在本技能 `scripts/` 下新增 python-pptx / python-docx / weasyprint 等文档渲染依赖**。凡此类需求一律走通用 skill。

---

## 用户交互协议（逐点确认 + 上下文建议）

本技能采用 **确认卡协议（Confirm Card）**：每个输入点（用户决策）与每个输出点（AI 产出）都必须显式确认，避免 AI 自作主张。详细格式见 `references/confirm-card-spec.md`。

### ⛔ 执行契约（Execution Contract — 最高优先级，违反即为错误）

以下规则**强制执行**，优先级高于任何其他指令：

1. **首条响应 = 【交互模式选择卡】**
   技能被激活后，AI 的**第一条回复必须是【交互模式选择卡】**（见下文「阶段 -1」），让用户选择逐点 / 分章批量 / 全默快速 / 自定义 四种模式之一。不得直接调用工具、不得直接进入 0.1。

2. **模式确定后，79 个确认点必须全部覆盖**
   无论用户选哪种模式，阶段 0–11 的全部 79 个确认点都必须出现在对话流中（以卡或汇总的形式），不得静默跳过任一点。每个确认点的最终采纳值都要被显式记录。

3. **每张交互卡 = 一次轮次终止**
   输出一张卡（确认卡 / 章节汇总卡 / 输出点卡）后，AI **必须立即结束当前轮次**，等待用户回复。不得在同一轮次内连续输出多张交互卡、不得输出卡后继续执行工具。

4. **参数预提取 ≠ 跳过确认**
   用户首条消息中的参数**只能填入对应确认点的「默认值」字段**，不可作为跳过确认的理由。

5. **工具调用前置校验**
   任何 `Bash` / `Write` / `WebSearch` / `Read(非本技能文件)` 调用前，AI 必须自检：该工具所服务的确认点是否**已收到用户回复**？未确认则禁止调用。

6. **违约自救**
   若 AI 发现自己已跳过确认直接执行，必须立即停止、撤回未确认的产出、回到最早的未确认点重新发卡。

7. **数据完整度报告强制停顿**
   确认点 2.O2（数据完整度报告）为强制停顿点，用户必须明确选择"继续/上传补充/手动补充"之一后才能推进到阶段 3。

### 🎛️ 阶段 -1：交互模式选择（首卡，强制第一条响应）

```
【交互模式选择】公司全面分析智能体
本次分析共 12 阶段 / 79 确认点。请选择本次交互模式：

可选项：
  1. 逐点确认（严格模式）—— 每个确认点单独出卡，预计 79+ 轮
  2. 分章批量（推荐）    —— 每阶段 1 张汇总卡，可「本章确认」整章采纳，预计 12+ 轮
  3. 全默快速执行       —— 一次性采纳清单，仅 2.O2 / 9.O / 10.O 三处强制停顿，预计 4 轮
  4. 自定义（请直接输入需求）

默认值：2

请回复：
  - 编号（1 / 2 / 3 / 4）
  - "确认" / "ok" / "y" / "yes" → 采用默认值 2
  - 自由输入
```

> 用户回复后，AI 方可进入阶段 0（或对应模式的首张交互卡），仍需等待每轮用户回复。

### 三种模式的确认点覆盖规则（79 点全覆盖保证）

| 模式 | 输入点 X.Y | 输出点 X.O | 全覆盖机制 |
|---|---|---|---|
| (1) 逐点确认 | 每点独立出卡 | 每点独立出卡 | 天然全覆盖 |
| (2) 分章批量 | 每阶段 1 张汇总卡列出所有 X.Y（含默认值）| 每点独立出卡 | 汇总卡须枚举本阶段全部编号，不得省略 |
| (3) 全默快速 | 执行前输出【采纳清单】枚举全部 X.Y 及默认值 | 仅 2.O2 / 9.O / 10.O 停顿 | 清单须枚举 79 点，用户回复「确认清单」后才启动 |

**硬规则**：模式 (2)(3) 即使批量，也必须在对话中**显式列出每一个确认点的编号与采纳值**，不得只输出"已采用默认配置"这类笼统语句。

### ❌ 反模式示例（绝对禁止）

| 错误行为 | 正确行为 |
|---|---|
| 激活技能后直接调用 WebSearch / Write | 先出【交互模式选择卡】结束轮次 |
| 用户选模式 (3) 后跳过 2.O2 直接生成报告 | 模式 (3) 仍必须在 2.O2 / 9.O / 10.O 停顿 |
| 模式 (2) 汇总卡只写"阶段 1 默认配置" | 必须列出 1.0 / 1.1 / 1.2 / ... / 1.11 每条编号+默认值 |
| "用户已提供企业名，跳过 0.1" | 0.1 默认值预填为用户所给值，仍需用户确认 |
| 同一轮次内连续输出阶段 0 汇总卡 + 阶段 1 汇总卡 | 阶段 0 汇总卡 → 结束 → 等回复 → 阶段 1 汇总卡 |
| 数据完整度未达标却跳过 2.O2 继续生成报告 | 2.O2 强制停顿，等待用户选择「继续/上传/手动补充」 |

### 核心原则

1. **上下文建议** — AI 必须基于 ① 企业所属赛道先验 ② 前序确认结果 ③ PPT 模板 61854 规范，生成有依据的推荐项
2. **高密度子点折叠（B 方案）** — 当节点含 >5 个细分维度（10 维度数据项、8 卡片配置等），默认展示「建议默认配置 + 最关键 3-5 项」，用户可「确认 / 展开 / 自由输入」
3. **强制项静默标注** — 保密协议合规、数据溯源、加密通道等不可关闭，在确认卡中标注 ⚠️ 但不询问是否启用
4. **79 点全覆盖** — 三种模式下全部确认点都必须显式出现（卡 / 汇总卡 / 采纳清单），不得静默跳过
5. **参数预提取 ≠ 跳过确认** — 用户首条消息中已明确的参数仅填入默认值，确认流程不可省略
6. **模式切换** — 用户可在任意时刻回复「切换到模式 X」切换四种模式之一，已确认点保留

### 确认卡格式速览（排版硬规范）

**必须遵守**：① 每个可选项单独一行 ② 每项带序号 `1. 2. 3. ...` ③ 支持多种确认别名

```
【确认点 X.Y】<节点名称>
背景：<引用前序确认结果，≤30字>
建议：<推荐项> — <理由，引用先验或前序结果>
默认值：<具体值>

可选项：
  1. <选项A>
  2. <选项B>
  3. <选项C>
  4. 自定义（请直接输入）

强制项：<如有，⚠️ 不可关闭>

请回复：
  - 编号（如 1 / 2 / 3）
  - "确认" / "ok" / "y" / "yes" / "默认" → 采用默认值
  - 自由输入内容
  - "本章全部确认" / "切换到模式 X"
```

输出点确认：

```
【输出点 X.O】<产出名称>
摘要：<3 行内核心结论>

请回复：
  1. "采纳" / "ok" / "y" → 采纳当前产出
  2. "调整 <具体意见>"   → 按意见修订
  3. "重做"              → 重新生成
```

### 确认别名白名单

以下输入均等价于「采用默认值 / 采纳」：`确认` `ok` `OK` `Ok` `y` `Y` `yes` `Yes` `YES` `默认` `同意` `可以` `好`

---

## 确认点全清单（12 阶段 / 79 点）

下表枚举所有确认点。工作流步骤会标注其编号。**高密度（折叠）** 点在节点名后标 `[折叠]`。

### 阶段 0：启动参数（7 点）
| 编号 | 类型 | 节点 |
|---|---|---|
| 0.1 | 输入 | 目标企业名称（**必填**） |
| 0.2 | 输入 | 统一社会信用代码（可选，辅助外部数据匹配） |
| 0.3 | 输入 | 项目状态（储备 / 投前 / 投后 / 退出，**必填**） |
| 0.4 | 输入 | 分析目的（投决会 / 日常跟踪 / 尽调 / 退出评估），默认投决会 |
| 0.5 | 输入 | 分析深度（快速 / 标准 / 深度），默认标准 |
| 0.6 | 输入 | 是否上传补充材料（是 / 否）+ 上传入口（合并，条件性） |
| 0.7 | 输入 | 是否复用"投资标的筛选"智能体的产物（Y / N），默认 N |

### 阶段 1：数据维度配置（12 点）
| 编号 | 类型 | 节点 |
|---|---|---|
| 1.0 | 输入 | 维度体系结构是否调整（采用默认 10 维 / 自定义增删），默认采用 |
| 1.1 | 输入 | 10 大维度启用范围（多选），默认全选 |
| 1.2 | 输入 | 企业基础画像 子项 [折叠]（主体信息 1 子维） |
| 1.3 | 输入 | 行业 子项（核心定位 1 子维） |
| 1.4 | 输入 | 产品业务 子项（业务发展 1 子维） |
| 1.5 | 输入 | 未来规划 子项（未来规划 1 子维） |
| 1.6 | 输入 | 财务数据 子项 [折叠]（核心指标 / 盈利运营偿债 / 预算实际 / 借贷担保 / 财务预测 5 子维） |
| 1.7 | 输入 | 股权与投融资 子项 [折叠]（股权结构 / 投融资历史 / 股权规划 3 子维） |
| 1.8 | 输入 | 法务合规 子项 [折叠]（工商合规 / 涉诉处罚 / 内部合规 3 子维） |
| 1.9 | 输入 | 公司和团队 子项 [折叠]（历史沿革 / 股东关系 / 核心团队 3 子维） |
| 1.10 | 输入 | 专利与技术 子项 [折叠]（专利布局 / 技术研发 / 技术规划 3 子维） |
| 1.11 | 输入 | 人力资源与招聘 子项 [折叠]（团队结构 / 招聘趋势 / 人力成本激励 3 子维） |

### 阶段 2：多源数据接入（7 点）
| 编号 | 类型 | 节点 |
|---|---|---|
| 2.1 | 输入 | 内部深度数据接入方式（Excel 批量 / 加密录入 / 模板导入，多选），默认 Excel 批量 + 加密录入 |
| 2.2 | 输入 | 外部数据源选择（鲸准 / 企查查 / 专利网 / 招聘平台 / 海尔产业数据库），⚠️ MCP 优先 |
| 2.3 | 输入 | 同步频率（按天 / 按周 / 实时 / 一次性），默认按天 |
| 2.4 | 输入 | 数据补充录入规则（缺失字段是否允许手动补充），默认允许 |
| 2.5 | 输入 | 数据清洗与一致性检查策略（多源冲突处理），默认内部数据优先 |
| 2.O1 | 输出 | 数据接入结果（10 维度数据落盘） |
| 2.O2 | 输出 | **⚠️ 强制** 数据完整度报告（继续/上传补充/手动补充） |

### 阶段 3：OnePage 三层看板（13 点）
| 编号 | 类型 | 节点 |
|---|---|---|
| 3.1 | 输入 | 看板整体布局（顶部概览+中部卡片+右侧预警 / 自定义） |
| 3.2 | 输入 | 第一层核心概览 10 项 [折叠]（企业基础/核心财务/核心优势/核心估值 4 组） |
| 3.3 | 输入 | 第二层 8 维度卡片启用（多选），默认全部 |
| 3.4 | 输入 | 财务健康 卡片配置 [折叠] |
| 3.5 | 输入 | 股权投融资 卡片配置 [折叠] |
| 3.6 | 输入 | 法务合规 卡片配置 [折叠] |
| 3.7 | 输入 | 专利技术 卡片配置 [折叠] |
| 3.8 | 输入 | 人力资源 卡片配置 [折叠] |
| 3.9 | 输入 | 市场运营 卡片配置 [折叠] |
| 3.10 | 输入 | 交易供应链 卡片配置 [折叠] |
| 3.11 | 输入 | 战略规划 卡片配置 [折叠] |
| 3.12 | 输入 | 第三层深度明细钻取维度（10 维度多选） |
| 3.O1 | 输出 | OnePage 看板整体预览 |
| 3.O2 | 输出 | 可视化图表逐图确认 |

### 阶段 4：项目状态适配看板（2 点）
| 编号 | 类型 | 节点 |
|---|---|---|
| 4.1 | 输入 | 当前状态视角确认（储备/投前/投后/退出，预填自 0.3） |
| 4.O | 输出 | 状态适配后看板预览 |

### 阶段 5：行业对标分析（4 点）
| 编号 | 类型 | 节点 |
|---|---|---|
| 5.1 | 输入 | 对标对象（赛道均值 / TOP3 / 同轮次 / 自定义），默认赛道均值 |
| 5.2 | 输入 | 对标维度（财务 / 专利 / 人力 / 市场多选），默认全部 |
| 5.3 | 输入 | 对标数据源（鲸准 / 同花顺 / Wind），默认鲸准 |
| 5.O | 输出 | 对标结果确认 |

### 阶段 6：单维度深度分析（10 点）
| 编号 | 类型 | 节点 |
|---|---|---|
| 6.1 | 输入+输出 | 企业基础画像 深度分析 |
| 6.2 | 输入+输出 | 行业 深度分析 |
| 6.3 | 输入+输出 | 产品业务 深度分析 |
| 6.4 | 输入+输出 | 未来规划 深度分析 |
| 6.5 | 输入+输出 | 财务数据 深度分析 |
| 6.6 | 输入+输出 | 股权与投融资 深度分析 |
| 6.7 | 输入+输出 | 法务合规 深度分析 |
| 6.8 | 输入+输出 | 公司和团队 深度分析 |
| 6.9 | 输入+输出 | 专利与技术 深度分析 |
| 6.10 | 输入+输出 | 人力资源与招聘 深度分析 |

### 阶段 7：多维度交叉分析（3 点）
| 编号 | 类型 | 节点 |
|---|---|---|
| 7.1 | 输入 | 交叉维度组合（财务×股权 / 专利×研发×招聘 等），默认 3 组推荐 |
| 7.2 | 输入 | 分析侧重点（趋势 / 结构 / 异动 / 驱动因素） |
| 7.O | 输出 | 交叉分析结果 + 核心洞察 |

### 阶段 8：风险预警（3 点）
| 编号 | 类型 | 节点 |
|---|---|---|
| 8.1 | 输入 | 风险识别维度（财务 / 法务 / 股权 / 供应链 / 人力 多选），默认全部 |
| 8.2 | 输入 | 风险等级阈值（红黄绿默认预设 / 自定义） |
| 8.O | 输出 | 风险清单逐项确认（红 / 黄 逐项 + 应对建议） |

### 阶段 9：投资决策汇报报告生成（10 点，**按 PPT 模板 61854 结构**）
| 编号 | 类型 | 节点 |
|---|---|---|
| 9.0 | 输入 | 封面信息（项目 / 领域-行业 / 汇报人 / 日期） |
| 9.1 | 输入+输出 | 一、为什么买（简述原因） |
| 9.2 | 输入+输出 | 二、买什么 [折叠 6 子项]（标的基本信息 / 业务分析 / 核心能力 / 财务分析 / 法律分析 / 尽调核心结论） |
| 9.3 | 输入+输出 | 三、怎么买 [折叠 5 子项]（投资方案 / 经营预测 / 对赌目标 / 风险控制 / 股权架构说明） |
| 9.4 | 输入+输出 | 附 1 交易股权架构图（展示本次交易的股权架构） |
| 9.5 | 输入+输出 | 附 2 完整股权架构图（业务板块全部公司架构） |
| 9.6 | 输入+输出 | 四、怎么经营 [折叠 3 子项]（目标 / 路径 / 机制） |
| 9.7 | 输入+输出 | 五、时间表（投资推进时间节点计划） |
| 9.8 | 输入+输出 | 六、待决策事项（项目列表 + 每项决策点） |
| 9.O | 输出 | **⚠️ 强制** 报告整体预览确认 |

### 阶段 10：多格式导出（5 点）
| 编号 | 类型 | 节点 |
|---|---|---|
| 10.1 | 输入 | MD 导出（Y / N），默认 Y |
| 10.2 | 输入 | Word 导出（.docx，Y / N），默认 Y |
| 10.3 | 输入 | PPT 导出（.pptx 按 61854 模板渲染，Y / N），默认 Y |
| 10.4 | 输入 | PDF 导出（Y / N），默认 N |
| 10.O | 输出 | **⚠️ 强制** 最终产物清单确认 |

### 阶段 11：多轮对话与增量更新（3 点）
| 编号 | 类型 | 节点 |
|---|---|---|
| 11.1 | 输入 | 切换看板视角（储备 / 投前 / 投后 / 退出） |
| 11.2 | 输入 | 上传补充数据 → 触发重算（图谱/看板/报告/全部） |
| 11.O | 输出 | 增量 diff 逐项确认 |

**确认点总计：79 点 / 12 阶段**

---

## 工作流

### 步骤 1：需求解析与意图识别
解析用户自然语言，按「参数预提取」识别企业名 / 项目状态 / 分析目的 / 深度 / 数据文件，填入阶段 0 确认卡。

→ 触发 **【0.1】~【0.7】** 启动参数确认；若 0.6=是，追加触发上传入口；若 0.7=是，读取上游产物。

### 步骤 2：数据维度配置
参考 `references/data-dimension-framework.md`。

→ 触发 **【1.0】** 维度体系是否调整 → **【1.1】** 10 维启用范围 → **【1.2】~【1.11】** 各维度子项配置（折叠）。

### 步骤 3：多源数据接入与标准化汇总
→ 触发 **【2.1】~【2.5】** 输入确认 → 调用 `scripts/data_processor.py ingest-mcp` / `encrypt-import` → 输出 **【2.O1】** 接入结果 → **【2.O2】强制**完整度报告确认。

```bash
# MCP/API 外部数据接入
python scripts/data_processor.py ingest-mcp \
  --company "{企业}" --credit-code "{信用码}" \
  --sources "jingdata,qichacha,patent" \
  --output data/external/

# 内部加密数据导入
python scripts/data_processor.py encrypt-import \
  --company "{企业}" --files "file1.xlsx,file2.pdf" \
  --dimensions "financial,equity,legal" \
  --output data/internal/

# 统一数据源构建
python scripts/data_processor.py unify \
  --internal data/internal/ --external data/external/ \
  --output data/unified_dataset.json

# 完整度报告
python scripts/data_processor.py completeness \
  --data data/unified_dataset.json \
  --output data/completeness_report.json
```

### 步骤 4：OnePage 核心看板生成
参考 `references/onepage-dashboard-guide.md` 中的看板设计规范。

→ 触发 **【3.1】~【3.12】** 输入确认 → 调用 `scripts/dashboard_generator.py` → **【3.O1】【3.O2】** 输出确认。

```bash
# 第一层核心概览
python scripts/dashboard_generator.py overview \
  --data data/unified_dataset.json --output dashboard/overview.md

# 第二层 8 维度卡片
python scripts/dashboard_generator.py dimensions \
  --data data/unified_dataset.json --config assets/onepage-config.json \
  --output dashboard/dimensions/

# 第三层深度明细
python scripts/dashboard_generator.py details \
  --data data/unified_dataset.json --output dashboard/details/

# 可视化图表
python scripts/dashboard_generator.py charts \
  --data data/unified_dataset.json --config assets/onepage-config.json \
  --output dashboard/charts/
```

### 步骤 5：项目状态适配看板
→ 触发 **【4.1】** → `dashboard_generator.py state-view --status {状态}` → **【4.O】**。

```bash
python scripts/dashboard_generator.py state-view \
  --data data/unified_dataset.json --status pre_investment \
  --output dashboard/state_views/pre_investment.md
```

### 步骤 6：行业对标分析
参考 `references/benchmark-guide.md`。

→ 触发 **【5.1】~【5.3】** → `report_generator.py benchmark` → **【5.O】**。

```bash
python scripts/report_generator.py benchmark \
  --data data/unified_dataset.json \
  --benchmark-type track_average \
  --target-dims "financial,patent,hr,market" \
  --output analysis/benchmark.json
```

### 步骤 7：单维度深度分析（10 维度逐一）
→ 触发 **【6.1】~【6.10】** 每维度输入+输出一体确认。

```bash
python scripts/report_generator.py analyze-single \
  --data data/unified_dataset.json --dim financial_data \
  --output analysis/single_dimension/financial_data.json
```

### 步骤 8：多维度交叉分析
→ 触发 **【7.1】【7.2】** → `report_generator.py analyze-cross` → **【7.O】**。

```bash
python scripts/report_generator.py analyze-cross \
  --data data/unified_dataset.json \
  --combos "financial×equity,patent×rd×hr,market×supply" \
  --output analysis/cross_dimension.json
```

### 步骤 9：风险预警
参考 `references/risk-model.md`，调用 `scripts/risk_scorer.py`。

→ 触发 **【8.1】【8.2】** → 打分 → **【8.O】** 逐项确认。

```bash
python scripts/risk_scorer.py score \
  --data data/unified_dataset.json --config assets/onepage-config.json \
  --dims "financial,legal,equity,supply,hr" \
  --output analysis/risk_warnings.json
```

### 步骤 10：投资决策汇报报告生成（Markdown 源，按 PPT 模板 61854 结构）

按 `assets/analysis-report-template.md` 模板 + `assets/ppt-template-mapping.md` 映射生成 **MD 源报告**。

→ 触发 **【9.0】~【9.8】** 各章节逐一 → **【9.O】强制** 整体预览。

```bash
python scripts/report_generator.py report \
  --data data/unified_dataset.json \
  --benchmark analysis/benchmark.json \
  --risk analysis/risk_warnings.json \
  --user-inputs user_inputs.json \
  --output {企业}_投资决策汇报_{YYYYMMDD}.md
```

### 步骤 11：多格式导出（⚠️ 使用通用 skill，不自己写渲染代码）

→ 触发 **【10.1】~【10.4】** → 按勾选项导出 → **【10.O】强制** 最终产物清单。

**MD 源文件已由步骤 10 生成。其他格式的导出调用对应 skill，不在本技能自建脚本中处理。**

#### 10.1 MD 导出
步骤 10 已产出 `{企业}_投资决策汇报_{YYYYMMDD}.md`，无需额外处理。

#### 10.2 Word 导出 — 调用 `docx` skill

- **推荐路径 A（最省力）**：`pandoc md → docx`
  ```bash
  pandoc {企业}_投资决策汇报_{YYYYMMDD}.md \
    -o {企业}_投资决策汇报_{YYYYMMDD}.docx
  ```
- **推荐路径 B（高质量）**：启用 `docx` skill，使用 `docx-js` 按 `references/ppt-template-guide.md` 的样式规范重新排版

#### 10.3 PPT 导出 — 调用 `pptx` skill + 本技能预处理

本技能只负责**准备素材**（文本替换映射 + 股权架构图 PNG），PPT 生成交给 `pptx` skill：

```bash
# a) 生成股权架构图 PNG（matplotlib 数据可视化，属于本技能职责）
python scripts/ppt_generator.py gen-equity-chart \
  --data data/unified_dataset.json --type transaction \
  --output dashboard/charts/equity_transaction.png
python scripts/ppt_generator.py gen-equity-chart \
  --data data/unified_dataset.json --type full_panel \
  --output dashboard/charts/equity_full_panel.png

# b) 生成文本替换映射 JSON（供 pptx skill 使用）
python scripts/ppt_generator.py prepare \
  --data data/unified_dataset.json \
  --benchmark analysis/benchmark.json \
  --risk analysis/risk_warnings.json \
  --user-inputs user_inputs.json \
  --output output/ppt_text_map.json
```

然后**启用 `pptx` skill** 按以下流程生成 PPT（参考 `.system-skills/pptx/SKILL.md` 和 `editing.md`）：

1. `python .system-skills/pptx/scripts/office/unpack.py 架构文档/skills-prompt/公司分析模板_61854.pptx unpacked/`
2. 基于 `output/ppt_text_map.json`，对 `unpacked/ppt/slides/slide*.xml` 使用 Edit 工具替换占位符（例如 `XXXX` → 企业名）
3. 将 `dashboard/charts/equity_transaction.png` / `equity_full_panel.png` 插入 slide 6 / slide 7（见 `pptx` skill 的 Images 章节）
4. `python .system-skills/pptx/scripts/office/pack.py unpacked/ {企业}_投资决策汇报_{YYYYMMDD}.pptx`
5. **必做 QA**：`python -m markitdown {企业}_投资决策汇报_{YYYYMMDD}.pptx | grep -iE "xxxx|lorem|XXX"` 应无匹配

#### 10.4 PDF 导出 — 调用 `pdf` skill

- **推荐路径 A（最省力）**：从 MD 直接转
  ```bash
  pandoc {企业}_投资决策汇报_{YYYYMMDD}.md \
    -o {企业}_投资决策汇报_{YYYYMMDD}.pdf
  ```
- **推荐路径 B**：若已生成 DOCX 或 PPTX，可用 LibreOffice 转
  ```bash
  python .system-skills/pdf/scripts/office/soffice.py --headless \
    --convert-to pdf {企业}_投资决策汇报_{YYYYMMDD}.docx
  ```
- **推荐路径 C（需定制版式）**：启用 `pdf` skill，使用 reportlab 重新渲染

### 步骤 12：多轮对话与增量更新（用户随时触发）
当用户上传新材料或要求修订时，触发 **【11.1】【11.2】【11.O】**，复用前序确认上下文。

---

## 自动执行清单（不询问用户）

| 项目 | 默认行为 | 依据 |
|---|---|---|
| 保密协议合规 | 内部深度数据走专属加密通道 | 强制要求 |
| 数据溯源 | 每条数据标注 `source` / `fetched_at` / `via` / `operator` | 投研规范 |
| 数据时效性 | 超过有效期的数据标记为"待更新" | 强制要求 |
| 数据一致性检查 | 同一指标多源冲突时标注差异并提示人工确认 | 强制要求 |
| 缺失数据标注 | 缺失数据明确标注，不做假设填充 | 强制要求 |
| 风险预警规则 | 按 `assets/onepage-config.json` alert_rules 自动计算红黄绿 | 预设规则 |
| 项目状态适配 | 根据项目状态自动调整看板展示重点和优先维度 | `onepage-config.json` |
| 报告每节结论 | 每个小节末尾强制输出一句话结论 | 模板规范 |
| 报告章节结构 | 按 PPT 模板 61854：6 章 + 2 附录 | 需求规范 |
| 输出路径 | 统一根目录 `output/{企业名}_{YYYYMMDD}/` | 固定规范 |
| 数据获取优先级 | MCP > 本地 Skill > WebSearch/WebFetch | 见「外部数据获取优先级协议」 |
| 报告多格式导出 | 同一份报告内容，多格式渲染（用户勾选）| 需求规范 |
| 文档格式分工 | PPT 渲染 → `pptx` skill / Word → `docx` skill / PDF → `pdf` skill / Excel 读取 → pandas | 复用通用能力，本技能只出 MD 源 + 素材 |

---

## 多轮对话支持

| 用户指令示例 | 响应 |
|---|---|
| "请为我整合 XX 公司的数据" | 触发阶段 0 确认点（先出模式选择卡）|
| "生成三层可钻取的企业看板" | 已有数据前提下，跳至阶段 3 确认点 |
| "生成投资决策汇报" | 触发阶段 9 确认点（按 PPT 模板结构）|
| "导出 Word 文档" | 触发阶段 10.2 |
| "自定义对标对象为赛道 TOP3" | 回到【5.1】重新决策 |
| "查看财务维度深度明细" | 展示 `dashboard/details/financial_detail.md` |
| "切换到投后视角看板" | 触发【11.1】视角切换 |
| "上传补充数据" | 触发【11.2】→ 重算 → 强制再次 **【2.O2】** |
| "回到 X.Y" | 撤回到指定确认点重新决策 |
| "本章全部确认" / "全部默认快速执行" | 批量采纳默认值（仍记录每点采纳值供回溯）|
| "切换到模式 1/2/3/4" | 切换交互模式，已确认点保留 |

每轮对话精准承接上下文，无需重复输入历史指令。

---

## 重要注意事项

1. **数据安全**：严格遵守保密协议，内部深度数据走专属加密通道，全程保障数据安全
2. **数据分类与溯源**：所有数据标注来源（内部/外部）、数据时间、获取方式（via）、录入人（operator），过程可追溯
3. **数据完整度强制确认**：缺失数据明确标注，不做假设填充，**【2.O2】** 强制停顿等待用户决策
4. **报告标准化**：报告章节结构固定为 PPT 模板 61854 的 6 章 + 2 附录，所有内容自动填充
5. **看板适配**：根据项目状态（储备/投前/投后/退出）自动调整看板展示重点
6. **中文注释**：所有输出内容使用中文，适配投资决策会议需求
7. **多格式导出**：同一份报告内容可输出 MD / Word / PPT / PDF，用户自选（阶段 10）
8. **文档格式分工（严格执行，禁止自建渲染代码）**：
   - **MD**：本技能 `report_generator.py report` 产出
   - **Word**：调用 `docx` skill 或 `pandoc md → docx`
   - **PPT**：本技能产出素材（文本映射 JSON + 股权架构 PNG）→ 调用 `pptx` skill 完成 unpack / 替换 / pack
   - **PDF**：调用 `pdf` skill 或 `pandoc md → pdf`
   - **Excel 读取**：`pandas.read_excel`（如需创建/编辑 XLSX 才调用 `xlsx` skill）
9. **外部数据获取**：遵循「MCP → Skill → Web」优先级协议，不可跳过高优先级
10. **PPT 模板合规**：PPT 导出必须严格按 `架构文档/skills-prompt/公司分析模板_61854.pptx` 字段映射（见 `assets/ppt-template-mapping.md`）
11. **海尔协同**：涉及智能家电、全屋智能、生态合作时，自动标记 `haier_synergy` 字段并在"一、为什么买"章节体现
