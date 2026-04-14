# {industry_name} — 细分产业健康度评分卡

> 评估日期：{date} | 评估对象：{target_segment}（L{level}）

---

## 综合评分

| 指标 | 值 |
|------|-----|
| **加权总分** | {total_score}/100 |
| **健康等级** | {health_level} |
| **等级说明** | {level_description} |
| **行动建议** | {action_suggestion} |

## 六维度评分明细

### 1. 市场规模与增速（权重 20%）

| 评分项 | 数据 | 得分 |
|--------|------|------|
| 当前市场规模 | {market_size}亿元 | /25 |
| 近3年 CAGR | {cagr}% | /25 |
| 市场渗透率 | {penetration}% | /25 |
| 天花板预估 | {ceiling}亿元 | /25 |
| **小计** | | **{sub_score}/100** |

**分析说明：** {market_analysis}

### 2. 竞争格局（权重 20%）

| 评分项 | 数据 | 得分 |
|--------|------|------|
| CR5 集中度 | {cr5}% | /25 |
| 价格战烈度 | {price_war_level} | /25 |
| 产品差异化程度 | {differentiation} | /25 |
| 进入壁垒 | {entry_barrier} | /25 |
| **小计** | | **{sub_score}/100** |

**分析说明：** {competition_analysis}

### 3. 技术壁垒（权重 15%）

| 评分项 | 数据 | 得分 |
|--------|------|------|
| 核心专利数量 | {patent_count} | /25 |
| 研发投入占比 | {rd_ratio}% | /25 |
| 技术迭代周期 | {tech_cycle} | /25 |
| 国产化率 | {localization}% | /25 |
| **小计** | | **{sub_score}/100** |

**分析说明：** {tech_analysis}

### 4. 政策环境（权重 15%）

| 评分项 | 数据 | 得分 |
|--------|------|------|
| 产业政策支持力度 | {policy_support} | /25 |
| 监管趋势 | {regulation_trend} | /25 |
| 补贴退坡风险 | {subsidy_risk} | /25 |
| 国际政策协调 | {intl_policy} | /25 |
| **小计** | | **{sub_score}/100** |

**分析说明：** {policy_analysis}

### 5. 供应链稳定性（权重 15%）

| 评分项 | 数据 | 得分 |
|--------|------|------|
| 关键原材料集中度 | {material_concentration}% | /25 |
| 进口依赖度 | {import_dependency}% | /25 |
| 替代方案成熟度 | {alternative_maturity} | /25 |
| 库存周转健康度 | {inventory_health} | /25 |
| **小计** | | **{sub_score}/100** |

**分析说明：** {supply_chain_analysis}

### 6. ESG 合规（权重 15%）

| 评分项 | 数据 | 得分 |
|--------|------|------|
| 环境合规（碳足迹/排放） | {env_compliance} | /33 |
| 社会责任 | {social_responsibility} | /33 |
| 公司治理 | {governance} | /34 |
| **小计** | | **{sub_score}/100** |

**ESG 专项说明：** {esg_analysis}

<!-- 海尔智家相关板块额外关注项 -->
| 海尔专项 | 评价 |
|-----------|------|
| 绿色智能家电合规 | {green_appliance} |
| 产品碳足迹管理 | {carbon_footprint} |
| 循环经济实践 | {circular_economy} |

## 风险预警清单

| 预警等级 | 维度 | 得分 | 风险描述 | 建议措施 |
|----------|------|------|----------|----------|
| {alert_level} | {dimension} | {score} | {risk_desc} | {action} |

<!-- 预警等级：🔴 高风险(< 50) / 🟡 关注(50-69) / 🟢 正常(≥ 70) -->

## 评分方法说明

- 各维度满分 100 分，加权计算总分
- 权重分配：市场(20%) + 竞争(20%) + 技术(15%) + 政策(15%) + 供应链(15%) + ESG(15%) = 100%
- 四级分级标准：**优质健康(90-100) / 良好健康(70-89) / 亚健康(50-69) / 不健康(0-49)**
- ESG 维度为强制评估项，不可跳过；ESG < 30 触发一票否决降为「不健康」

---

> **数据来源：** {data_sources}
> **评估时间：** {evaluated_at}
