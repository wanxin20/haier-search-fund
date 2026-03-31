# {track_name} 赛道投资标的筛选报告

> 报告日期：{date} | 分析师：{author} | 筛选赛道：{track_name}

---

## 一、筛选概要

| 项目 | 数据 |
|------|------|
| 目标赛道 | {track_name} |
| 企业池总数 | {total_companies} 家 |
| 初筛通过 | {initial_passed} 家（留存率 {initial_rate}%） |
| 复筛通过 | {advanced_passed} 家（留存率 {advanced_rate}%） |
| 最终推荐 | {recommended} 家 |

### 模型配置

| 模型 | 权重 | 说明 |
|------|------|------|
| 企业评价模型 | {enterprise_weight} 分 | 经营能力/行业地位/财务健康/成长潜力/合规性 |
| 技术评价模型 | {technology_weight} 分 | 研发能力/技术壁垒/落地能力/布局能力 |
| 集团合作赋分 | {cooperation_weight} 分 | 合作层级量化赋分 |

### 筛选阈值

| 阈值 | 设定值 |
|------|--------|
| 初筛门槛 | {initial_threshold} |
| 复筛综合得分阈值 | {advanced_score_threshold} 分 |
| 复筛技术得分阈值 | {advanced_tech_threshold} 分 |

---

## 二、筛选漏斗

<!-- 插入漏斗图：funnel.png -->

```
赛道企业池: {total_companies} 家
    ↓ 初筛淘汰 {initial_eliminated} 家
初筛通过: {initial_passed} 家 (留存率 {initial_rate}%)
    ↓ 复筛淘汰 {advanced_eliminated} 家
终选名单: {advanced_passed} 家 (留存率 {advanced_rate}%)
```

### 初筛淘汰原因分布

| 淘汰原因 | 企业数量 | 占比 |
|----------|----------|------|
| {veto_reason} | {count} | {percentage}% |

---

## 三、评分分布

<!-- 插入评分分布图：distribution.png -->

| 统计指标 | 综合得分 | 企业模型 | 技术模型 | 集团合作 |
|----------|----------|----------|----------|----------|
| 平均分 | {avg_total} | {avg_enterprise} | {avg_tech} | {avg_cooperation} |
| 中位数 | {median_total} | {median_enterprise} | {median_tech} | {median_cooperation} |
| 最高分 | {max_total} | {max_enterprise} | {max_tech} | {max_cooperation} |
| 最低分 | {min_total} | {min_enterprise} | {min_tech} | {min_cooperation} |

---

## 四、重点优势企业推荐名单

### 4.1 综合得分 TOP{top_n} 名单

| 排名 | 企业名称 | 统一社会信用代码 | 赛道归属 | 综合得分 | 企业得分 | 技术得分 | 集团合作 |
|------|----------|------------------|----------|----------|----------|----------|----------|
| {rank} | {company_name} | {credit_code} | {track} | {total_score} | {enterprise_score} | {tech_score} | {cooperation_score} |

### 4.2 企业详细评分卡

#### {company_name}

**综合得分：{total_score} 分**

<!-- 插入雷达图：radar_{company_id}.png -->

| 评价维度 | 得分 | 满分 | 核心指标 |
|----------|------|------|----------|
| 经营能力 | {score} | 12 | 营收{revenue}亿，增长率{growth}% |
| 行业地位 | {score} | 12 | 行业排名第{rank}，客户集中度{concentration}% |
| 财务健康 | {score} | 12 | 负债率{debt_ratio}%，毛利率{margin}% |
| 成长潜力 | {score} | 12 | {funding_stage}轮，研发占比{rd_ratio}% |
| 合规性 | {score} | 12 | {compliance_status} |
| 技术研发能力 | {score} | 9 | 专利{patent_count}件，发明占比{invention_ratio}% |
| 技术壁垒 | {score} | 9 | 核心专利{core_patent}件，授权率{grant_rate}% |
| 技术落地能力 | {score} | 6 | 转化收入占比{conversion_ratio}% |
| 技术布局能力 | {score} | 6 | 覆盖{geo_count}个国家/地区 |
| 集团合作 | {score} | 10 | {cooperation_level} |

**投资亮点：**
1. {highlight_1}
2. {highlight_2}
3. {highlight_3}

**潜在风险：**
1. {risk_1}
2. {risk_2}

**筛选依据：**
- 初筛：{initial_status}
- 复筛：{advanced_status}
- 人工复核：{review_status}

---

## 五、赛道细分 TOP 名单

| 三级赛道 | TOP1 | TOP2 | TOP3 | 赛道平均分 |
|----------|------|------|------|------------|
| {l3_track} | {top1_name}({top1_score}) | {top2_name}({top2_score}) | {top3_name}({top3_score}) | {avg_score} |

---

## 六、集团生态合作名单

| 排名 | 企业名称 | 合作层级 | 合作赋分 | 综合得分 | 合作详情 |
|------|----------|----------|----------|----------|----------|
| {rank} | {company_name} | {cooperation_level} | {cooperation_score} | {total_score} | {cooperation_detail} |

---

## 七、并购意向度分析

| 排名 | 企业名称 | 综合得分 | 并购意向度 | 意向等级 | 关键信号 |
|------|----------|----------|-----------|----------|----------|
| {rank} | {company_name} | {total_score} | {intent_score} | {intent_level} | {key_signals} |

---

## 八、筛选过程溯源

### 模型配置记录

```json
{model_config_json}
```

### 数据来源清单

| 数据类型 | 数据源 | 数据时间 | 更新频率 |
|----------|--------|----------|----------|
| {data_type} | {source} | {data_time} | {frequency} |

---

> **报告生成时间：** {generated_at}
> **免责声明：** 本报告基于公开信息与量化模型生成，仅供内部投研参考，不构成投资建议。投资决策请结合实际尽调结果。
