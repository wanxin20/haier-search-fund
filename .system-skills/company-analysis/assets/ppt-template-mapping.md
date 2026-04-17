# PPT 模板 61854 字段映射表

本文档定义 **10 维度数据 ↔ 投资决策汇报 PPT 模板（6 章 + 2 附录）** 的精确字段映射关系。

用于 `scripts/ppt_generator.py` 按规则自动填充 PPT。

> 📌 **PPT 模板路径**：由 `references/ppt-template-guide.md` §零统一管理（变量 `{PPT_TEMPLATE_PATH}`）。本映射表不直接引用物理路径。

---

## Slide 1：封面页

| PPT 占位符 | 数据源字段 | 说明 | 示例 |
|-----------|-----------|------|------|
| `{project_title}` | 用户输入（9.0） | 项目标题 | "海尔智家战略投资 XX 科技项目投资决策汇报" |
| `{domain}` | `company_basic.domain` 或用户输入 | 领域 | "智慧住居" |
| `{industry}` | `company_basic.track_name` | 行业 | "全屋智能" |
| `{author}` | 用户输入（9.0） | 汇报人 | "张三" |
| `{report_date}` | 系统日期 | 报告日期 | "2026 年 4 月" |

---

## Slide 2：目录页

固定文本，无需映射（自动生成）。

---

## Slide 3：一、为什么买 — XXX（简述原因）

**对应确认点**：【9.1】
**数据来源**：多维度交叉分析 + 核心优势

| PPT 占位符 | 数据源字段 | 生成逻辑 |
|-----------|-----------|---------|
| `{core_reason}` | AI 生成 | 整合：行业阶段 + 核心优势 + 海尔协同，3-5 句话 |
| `{track_judgment}` | `industry.core_positioning` + `industry.development_trend` | 赛道阶段判断 + 未来趋势 |
| `{highlights[]}` | `analysis/single_dimension/*.json → core_advantages` | 3-5 个核心亮点 |
| `{haier_synergy}` | `future_planning.haier_cooperation_projects` | 海尔生态协同点（若涉及智家）|

**模板文本**：
```
核心投资逻辑：{core_reason}

赛道判断：{track_name} 赛道处于 {industry_stage}，预计 {future_trend}

标的亮点：
  • {highlight_1}
  • {highlight_2}
  • {highlight_3}

海尔协同：{haier_synergy}
```

---

## Slide 4：二、买什么 — 公司名称（6 子项）

**对应确认点**：【9.2】

### 4.1 标的基本信息

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{company_name}` | `company_basic.company_name` |
| `{credit_code}` | `company_basic.credit_code` |
| `{founded_year}` | `company_basic.founded_date` (year) |
| `{development_stage}` | `company_basic.development_stage` |
| `{registered_capital}` | `company_basic.registered_capital` |
| `{controller}` | `equity_funding.shareholders[is_controller=true].shareholder_name` |
| `{equity_structure_summary}` | AI 整合：前 5 大股东 |
| `{funding_history_summary}` | `equity_funding.funding_history` 简表 |

### 4.2 标的业务分析

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{business_description}` | `product_business.business_description` |
| `{core_products}` | `product_business.product_intro` |
| `{business_model}` | `product_business.business_model` |
| `{market_share}` | `market_operations.market_share` |
| `{industry_rank}` | `market_operations.industry_rank` |
| `{competitor_analysis}` | `product_business.competitor_comparison` |

### 4.3 标的核心能力

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{core_team_summary}` | AI 整合 `human_resources.core_team[]` 核心 3-5 人 |
| `{tech_capabilities}` | `patent_tech.rd_summary.core_tech_areas` |
| `{rd_team_size}` | `patent_tech.rd_summary.rd_team_size` |
| `{core_patent_count}` | 从 `patent_tech.patent_list[]` 统计 `is_core=true` |
| `{channel_capability}` | `product_business.customer_development` |
| `{supply_chain_capability}` | `supply_chain.supply_chain_capability` |

### 4.4 标的财务分析（投前）

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{income_statement_3y}` | `financial_data[]` 近 3 年损益表 |
| `{balance_sheet_3y}` | `financial_data[]` 近 3 年资产负债表 |
| `{cashflow_3y}` | `financial_data[]` 近 3 年现金流量表 |
| `{financial_trend_chart}` | 由 `dashboard/charts/financial_trend.png` 嵌入 |
| `{benchmark_financial}` | `analysis/benchmark.json → comparison.financial` |

**图表嵌入**：
- 财务趋势折线图（营收/净利/毛利率 3 条线）
- 对标雷达图（6 维）

### 4.5 标的法律分析

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{business_status}` | `legal_compliance.business_status` |
| `{litigation_summary}` | `legal_compliance.litigation[]` 汇总 |
| `{major_litigations}` | 过滤 `amount ≥ 500 万` 的涉诉 |
| `{penalties}` | `legal_compliance.penalty[]` 汇总 |
| `{qualification_status}` | `legal_compliance.qualifications[]` |
| `{ip_issues}` | `legal_compliance.ip_disputes[]` |

### 4.6 尽调核心结论（含风险评估）

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{risk_summary}` | `analysis/risk_warnings.json → overall` |
| `{red_warnings}` | `analysis/risk_warnings.json → warnings[level=red]` |
| `{yellow_warnings}` | `analysis/risk_warnings.json → warnings[level=yellow]` |
| `{green_advantages}` | `analysis/risk_warnings.json → warnings[level=green]` |
| `{overall_grade}` | `analysis/risk_warnings.json → overall.grade` |
| `{investment_recommendation}` | `analysis/risk_warnings.json → overall.recommendation` |

---

## Slide 5：三、怎么买 — XXXXX（5 子项）

**对应确认点**：【9.3】

### 5.1 投资方案

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{valuation}` | `equity_funding.funding_history[latest].valuation` |
| `{investment_amount}` | 用户输入（9.3 补录） |
| `{transaction_structure}` | 用户输入（9.3 补录） |
| `{core_terms}` | 用户输入（9.3 补录） |
| `{equity_acquired_pct}` | 计算：`investment_amount / valuation × 100%` |

### 5.2 经营预测

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{financial_forecast_3_5y}` | `financial_data[type=forecast]` 或 `future_planning.financial_forecast_model` |
| `{input_output_projection}` | AI 生成：基于未来规划 + 行业增速 |
| `{business_development_projection}` | `future_planning.strategy_plan` |
| `{revenue_projection_chart}` | 自动生成折线图 |

### 5.3 对赌目标

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{bet_targets}` | 用户输入（9.3 补录）|
| `{bet_trigger_mechanism}` | 用户输入（9.3 补录）|
| `{bet_covenants}` | 用户输入（9.3 补录）|

### 5.4 风险控制

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{risk_types}` | `analysis/risk_warnings.json → warnings[].dimension` |
| `{risk_control_plans}` | `analysis/risk_warnings.json → warnings[].mitigation` |
| `{contract_clauses}` | 用户输入（9.3 补录） |

### 5.5 股权架构说明

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{equity_structure_explanation}` | AI 整合：`equity_funding.shareholders` + `company_team.shareholder_relationship` |
| `{fund_penetration_note}` | 穿透说明（若涉及契约型基金/信托/资管）|

---

## Slide 6：附 1 — 交易股权架构图

**对应确认点**：【9.4】

**图形元素规范**：
- 节点样式：
  - 集团内部公司 → 蓝色实心框 (`#1E2761`)
  - 外部公司 / 股东 → 灰色框 (`#6B7280`)
  - 股权收购标的公司 → 橙色实心框 (`#F97316`) + 粗边框
- 边样式：
  - 持股关系 → 实线箭头 + 百分比标注
- 布局：
  - 顶部：控股公司
  - 中部：业务板块公司
  - 底部：标的公司

**数据源**：`equity_funding.shareholders` + 用户补录（集团/板块关系）

**自动生成**：
```python
python scripts/ppt_generator.py gen-equity-chart \
  --data data/unified_dataset.json \
  --type transaction \
  --output dashboard/charts/equity_transaction.png
```

---

## Slide 7：附 2 — 完整股权架构图（业务板块全公司）

**对应确认点**：【9.5】

**图形元素规范**：
- 节点样式（比附 1 多两种）：
  - 集团内部公司 → 蓝色实心框
  - 拟新设公司 → 绿色虚线框 + 标签"新设"
  - 拟注销公司 → 红色虚线框 + 标签"待注销"
  - 外部公司 / 股东 → 灰色框
- 标注：每家公司下方显示"主营业务/定位"（如"销售平台"、"工厂"等）

**数据源**：
- `company_team.org_structure`（组织架构）
- `future_planning.new_entity_plan`（新设计划）
- `future_planning.dissolve_entity_plan`（注销计划）
- 用户补录

**自动生成**：
```python
python scripts/ppt_generator.py gen-equity-chart \
  --data data/unified_dataset.json \
  --type full_panel \
  --output dashboard/charts/equity_full_panel.png
```

---

## Slide 8：四、怎么经营 — XXXXX（3 子项）

**对应确认点**：【9.6】

### 8.1 目标（战略定位、引领目标等）

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{strategic_positioning}` | `future_planning.strategy_plan` |
| `{leading_targets}` | AI 生成：基于战略规划 + 行业标杆 |
| `{3y_targets}` | `future_planning.financial_forecast_model` |

### 8.2 路径（业务整合方案、关键项目、里程碑计划等）

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{business_integration_plan}` | `future_planning.product_roadmap` |
| `{key_projects}` | AI 整合：未来规划 + 投资方案 |
| `{milestones}` | `future_planning.milestones` 或 AI 生成 |

### 8.3 机制（团队分工、关差及短中长激励机制等）

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{team_roles}` | `human_resources.core_team[]` |
| `{kpi_assessment}` | 用户补录 |
| `{incentive_short_term}` | `human_resources.team_structure.avg_salary` |
| `{incentive_mid_term}` | `future_planning.equity_incentive_plan` |
| `{incentive_long_term}` | `future_planning.ipo_plan` + 股权激励 |

---

## Slide 9：五、时间表

**对应确认点**：【9.7】

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{investment_timeline}` | 用户输入（9.7 补录）|

**默认模板**：
```
T+0      立项会议
T+1w     启动尽调
T+4w     尽调报告交付
T+6w     投委会审议
T+8w     SPA 签署
T+10w    交割
T+12w    投后管理启动
```

**可视化**：自动生成甘特图或时间轴

---

## Slide 10：六、待决策事项

**对应确认点**：【9.8】

| PPT 占位符 | 数据源字段 |
|-----------|-----------|
| `{decision_items}` | 用户输入（9.8 补录）|

**生成要点**：
- 按项目分组（项目一、项目二...）
- 每项含：事由 + 建议 + 需领导同意的具体内容
- 从 `analysis/risk_warnings.json → warnings[level=red].dimension` 自动提取待讨论事项

**默认骨架**（AI 生成占位）：
```
项目一：投资决策事项
  - 估值与投资金额：请领导同意按 {valuation} 估值投资 {amount}
  - 交易架构：请领导同意采用 {structure} 交易架构
  - 核心条款：请领导同意 {terms}

项目二：风险控制事项
  - {red_risk_1}：请领导同意 {mitigation_1}
  - {red_risk_2}：请领导同意 {mitigation_2}
```

---

## 图表生成清单

| 图表 | 用途 Slide | 技术 | 输出路径 |
|------|----------|------|---------|
| 财务趋势折线图 | Slide 4.4 | matplotlib | `dashboard/charts/financial_trend.png` |
| 股权结构饼图 | Slide 4.1 | matplotlib | `dashboard/charts/equity_pie.png` |
| 对标雷达图 | Slide 4.4 | matplotlib polar | `dashboard/charts/benchmark_radar.png` |
| 专利趋势柱状图 | Slide 4.3 | matplotlib | `dashboard/charts/patent_trend.png` |
| 岗位占比饼图 | Slide 4.3 | matplotlib | `dashboard/charts/staff_structure.png` |
| 营收区域地图 | Slide 4.2 | matplotlib + geopandas | `dashboard/charts/revenue_map.png` |
| 交易股权架构图 | Slide 6 | matplotlib（`ppt_generator.py gen-equity-chart`）| `dashboard/charts/equity_transaction.png` |
| 完整股权架构图 | Slide 7 | matplotlib（`ppt_generator.py gen-equity-chart`）| `dashboard/charts/equity_full_panel.png` |
| 投资时间轴甘特图 | Slide 9 | matplotlib | `dashboard/charts/investment_timeline.png` |

---

## PPT 生成流程（由 `pptx` skill 负责渲染）

**本技能只产出素材**（文本替换映射 + 股权架构图 PNG），不直接生成 PPT 文件。实际 PPT 生成调用 `pptx` skill 完成。

### 步骤 1：本技能生成素材

```bash
# 1a. 股权架构图 PNG
python scripts/ppt_generator.py gen-equity-chart \
  --data data/unified_dataset.json --type transaction \
  --output dashboard/charts/equity_transaction.png
python scripts/ppt_generator.py gen-equity-chart \
  --data data/unified_dataset.json --type full_panel \
  --output dashboard/charts/equity_full_panel.png

# 1b. 文本替换映射 JSON（key=模板占位符，value=实际内容）
python scripts/ppt_generator.py prepare \
  --data data/unified_dataset.json \
  --benchmark analysis/benchmark.json \
  --risk analysis/risk_warnings.json \
  --user-inputs user_inputs.json \
  --output output/ppt_text_map.json
```

### 步骤 2：启用 `pptx` skill 完成渲染

参考 `.system-skills/pptx/SKILL.md` 与 `.system-skills/pptx/editing.md`：

```bash
# a) 解包模板（{PPT_TEMPLATE_PATH} 见 references/ppt-template-guide.md §零）
python .system-skills/pptx/scripts/office/unpack.py \
  {PPT_TEMPLATE_PATH} unpacked/

# b) 基于 output/ppt_text_map.json 使用 Edit 工具逐条替换 unpacked/ppt/slides/slide*.xml 中的占位符

# c) 按本映射表 "图表生成清单" 将 PNG 插入对应 slide（参考 pptx skill 的 Images 章节）

# d) 打包
python .system-skills/pptx/scripts/office/pack.py \
  unpacked/ output/{企业}_投资决策汇报_{YYYYMMDD}.pptx

# e) QA（pptx skill 要求）
python -m markitdown output/{企业}_投资决策汇报_{YYYYMMDD}.pptx | grep -iE "xxxx|lorem|XXX"
# 应无匹配；若有，回到步骤 b 继续替换
```
