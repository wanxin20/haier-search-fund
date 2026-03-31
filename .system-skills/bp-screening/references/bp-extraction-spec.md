# BP 结构化提取维度规范

## 一、提取原则

- **精准定位**：基于 NLP 语义分析 + 关键词匹配（可自定义关键词库），自动定位各维度信息在 BP 中的位置，不受章节名称影响
- **模糊信息处理**：对模糊表述信息（如"融资金额数千万"），自动提取并标记模糊标签或转化为数字范围，同时保留原文表述
- **表格数据提取**：对 BP 内财务表、市场数据表、股权表，自动识别表头与内容，转化为 Key-Value 结构化数据
- **缺失信息标记**：对缺失的核心信息自动标记为 `null`，并提示缺失维度

## 二、企业基础信息提取维度

### 2.1 项目主体基础信息

| 字段 | 说明 | 数据类型 | 必填 |
|------|------|----------|------|
| project_name | 项目名称 | string | 是 |
| company_name | 公司名称 | string | 是 |
| credit_code | 统一社会信用代码 | string | 否 |
| registered_date | 注册时间 | date | 否 |
| registered_location | 注册地 | string | 否 |
| registered_capital | 注册资本（万元） | number | 否 |
| registered_capital_raw | 注册资本原文表述 | string | 否 |
| equity_structure | 股权结构 | array[object] | 否 |
| core_team | 核心团队 | array[object] | 是 |

**核心团队子结构：**

| 字段 | 说明 | 数据类型 |
|------|------|----------|
| name | 姓名 | string |
| position | 职位 | string |
| background | 背景描述 | string |
| education | 教育背景 | string |
| experience | 从业经历 | string |
| stake_ratio | 持股比例 | number |
| experience_level | 经验标签（资深/中等/初级） | string |

### 2.2 财务/业务核心信息

| 字段 | 说明 | 数据类型 | 必填 |
|------|------|----------|------|
| industry | 所属行业 | string | 是 |
| sub_track | 赛道细分 | string | 否 |
| core_products | 核心产品/服务 | array[string] | 是 |
| business_model | 商业模式 | string | 是 |
| target_customers | 目标客群 | string | 否 |
| market_positioning | 市场定位 | string | 否 |
| core_competitiveness | 核心竞争力（技术/渠道/品牌） | array[string] | 否 |
| supply_chain_position | 产业链位置 | string | 否 |

### 2.3 市场分析信息

| 字段 | 说明 | 数据类型 | 必填 |
|------|------|----------|------|
| market_size_total | 市场规模-整体（亿元） | number | 否 |
| market_size_segment | 市场规模-细分（亿元） | number | 否 |
| market_size_raw | 市场规模原文表述 | string | 否 |
| growth_rate | 增长率 | number | 否 |
| market_share | 市场份额 | number | 否 |
| competitive_landscape | 竞争格局描述 | string | 否 |
| top_players | 头部玩家 | array[string] | 否 |
| competitive_advantage | 自身优势 | string | 否 |
| industry_policy | 行业政策 | string | 否 |
| market_pain_points | 市场痛点 | array[string] | 否 |
| solution | 解决方案 | string | 否 |

### 2.4 运营数据信息

| 字段 | 说明 | 数据类型 | 必填 |
|------|------|----------|------|
| revenue_history | 成立至今营收（万元） | array[object] | 否 |
| profit_history | 成立至今利润（万元） | array[object] | 否 |
| mau | 月活用户 | number | 否 |
| dau | 日活用户 | number | 否 |
| user_growth_data | 用户增长数据 | string | 否 |
| repurchase_rate | 复购率 | number | 否 |
| arpu | 客单价（元） | number | 否 |
| cac | 获客成本（元） | number | 否 |
| production_capacity | 产能 | string | 否 |
| sales_volume | 销量 | string | 否 |
| key_customers | 合作客户（头部） | array[string] | 否 |

### 2.5 财务数据信息

| 字段 | 说明 | 数据类型 | 必填 |
|------|------|----------|------|
| financial_statements | 近 1-3 年财务报表关键指标 | array[object] | 否 |
| financial_forecast | 财务预测（未来 3-5 年） | array[object] | 否 |
| gross_margin | 毛利率 | number | 否 |
| net_margin | 净利率 | number | 否 |
| roi | 投资回报率 | number | 否 |
| cashflow_status | 现金流状况 | string | 否 |

**财务报表子结构：**

| 字段 | 说明 | 数据类型 |
|------|------|----------|
| year | 年份 | number |
| revenue | 营收（万元） | number |
| cost | 成本（万元） | number |
| profit | 利润（万元） | number |
| total_assets | 总资产（万元） | number |
| total_liabilities | 总负债（万元） | number |

### 2.6 融资相关信息

| 字段 | 说明 | 数据类型 | 必填 |
|------|------|----------|------|
| current_funding_amount | 本次融资金额（万元） | number | 是 |
| current_funding_amount_raw | 融资金额原文表述 | string | 否 |
| current_funding_amount_fuzzy | 是否模糊表述 | boolean | 否 |
| equity_dilution | 出让股权比例 | number | 否 |
| valuation | 估值（万元） | number | 否 |
| valuation_raw | 估值原文表述 | string | 否 |
| funding_usage | 融资用途 | array[object] | 否 |
| funding_history | 历史融资轮次 | array[object] | 否 |
| exit_strategy | 退出方式 | string | 否 |
| exit_timeline | 退出周期 | string | 否 |

**融资用途子结构：**

| 字段 | 说明 | 数据类型 |
|------|------|----------|
| purpose | 用途（研发/市场/团队/产能） | string |
| ratio | 占比 | number |
| amount | 金额（万元） | number |

**历史融资子结构：**

| 字段 | 说明 | 数据类型 |
|------|------|----------|
| round | 轮次 | string |
| amount | 金额（万元） | number |
| amount_raw | 原文表述 | string |
| investor | 投资方 | string |
| date | 融资日期 | string |

### 2.7 风险与规划信息

| 字段 | 说明 | 数据类型 | 必填 |
|------|------|----------|------|
| risks | 潜在风险 | array[object] | 否 |
| risk_mitigation | 风险应对措施 | array[string] | 否 |
| plan_short | 短期规划（1年） | string | 否 |
| plan_mid | 中期规划（3年） | string | 否 |
| plan_long | 长期规划（5年） | string | 否 |
| milestone_progress | 落地进度 | string | 否 |

**风险子结构：**

| 字段 | 说明 | 数据类型 |
|------|------|----------|
| type | 风险类型（行业/政策/市场/技术） | string |
| description | 风险描述 | string |
| severity | 严重程度（高/中/低） | string |

## 三、行业分析提取维度

| 字段 | 说明 | 数据类型 |
|------|------|----------|
| industry_summary | 一句话总结行业 | string |
| development_history | 行业发展轨迹描述 | string |
| development_stage | 所处阶段（导入期/积累期/集中期/寡头期） | string |
| policies | 行业政策法规 | array[string] |
| key_technologies | 关键技术维度 | array[object] |
| tech_route_diff | 技术路线差异化程度 | string |
| business_model_drivers | 驱动因素（政策/国产替代/技术创新/需求驱动） | array[string] |
| business_model_constraints | 限制因素（原材料/成本等） | array[string] |
| market_ceiling | 行业天花板（亿元） | number |
| market_penetration | 行业渗透率 | number |
| market_size_actual | 实际市场规模（亿元） | number |
| market_growth_forecast | 未来 3-5 年增速预测 | string |
| player_types | 行业玩家类型 | array[string] |
| localization_rate | 行业国产化率 | number |
| concentration_cr3 | 行业集中度 CR3 | number |
| concentration_cr5 | 行业集中度 CR5 | number |
| market_shares | 各家市场份额/梯队 | array[object] |
| new_entrants | 是否存在新玩家 | boolean |
| substitutes | 是否存在替代品 | boolean |

## 四、企业深度分析维度

| 字段 | 说明 | 数据类型 |
|------|------|----------|
| team_match_analysis | 团队匹配度分析 | string |
| strategy_fit | 战略适配性分析 | string |
| model_stability | 生意模式稳定性判定（累积型/易颠覆） | string |
| disruption_analysis | 颠覆性分析 | string |
| cashflow_stage | 现金流特征推断阶段（投入期/成长期/平稳期/成熟期） | string |
| growth_quality | 增长质量评估（健康/连续/不稳定） | string |
| growth_constraints | 增长约束（产业空间/产业生态/企业禀赋与资源） | array[string] |
| growth_driver | 增长驱动力（内生/并购/结构/战略驱动） | string |

## 五、信息完整度评分

对提取结果进行完整度评估，各维度权重如下：

| 维度 | 权重 | 核心字段 |
|------|------|----------|
| 项目主体基础信息 | 20% | project_name, company_name, core_team |
| 财务/业务核心信息 | 15% | industry, core_products, business_model |
| 市场分析信息 | 10% | market_size_total, growth_rate, competitive_landscape |
| 运营数据信息 | 10% | revenue_history |
| 财务数据信息 | 15% | financial_statements, gross_margin |
| 融资相关信息 | 20% | current_funding_amount, valuation, funding_history |
| 风险与规划信息 | 10% | risks, plan_short |

**完整度评分 = Σ(维度填充率 × 维度权重) × 100**

评分等级：
- ≥80 分：信息充分，可直接进入初筛
- 60-79 分：信息基本完整，部分维度缺失
- 40-59 分：信息不足，建议补充后再筛
- <40 分：信息严重缺失，无法有效评估
