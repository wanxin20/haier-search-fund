# {track_name} 赛道重点优势企业推荐名单

> **报告类型**：重点优势企业推荐名单（对外展示）
> **报告日期**：{date}
> **分析师**：{author}
> **筛选赛道**：{track_name}
> **出品方**：{fund_name}
> **TOP 数量**：{top_n}

> ⚠️ **模板总分提示**：本次筛选采用 {template_name}，综合得分上限为 {total_max} 分{total_max_note}

<!-- 封面可用 pptx skill 生成独立封面页；MD 版以本首页作封面 -->

---

## 01 推荐名单概览

### 1.1 筛选结果摘要

| 编号 | 项目 | 数据 |
|------|------|------|
| 1 | 目标赛道 | {track_name} |
| 2 | 企业池总数 | {total_companies} 家 |
| 3 | 初筛通过 | {initial_passed} 家（留存率 {initial_rate}%）|
| 4 | 复筛通过 | {advanced_passed} 家（留存率 {advanced_rate}%）|
| 5 | **最终推荐** | **{recommended} 家** |
| 6 | 高并购意向度 | {high_intent_count} 家 |
| 7 | 集团深度合作 | {deep_cooperation_count} 家 |

### 1.2 评分分布摘要

<!-- 插入图表：visuals/distribution.png -->

| 编号 | 统计指标 | 综合得分 | 企业模型 | 技术模型 | 集团合作 |
|------|---------|---------|---------|---------|---------|
| 1 | 平均分 | {avg_total} | {avg_enterprise} | {avg_tech} | {avg_cooperation} |
| 2 | 中位数 | {median_total} | {median_enterprise} | {median_tech} | {median_cooperation} |
| 3 | 最高分 | {max_total} | {max_enterprise} | {max_tech} | {max_cooperation} |
| 4 | 最低分（推荐池）| {min_total} | {min_enterprise} | {min_tech} | {min_cooperation} |

### 1.3 筛选漏斗可视化

<!-- 插入图表：visuals/funnel.png -->

```
赛道企业池: {total_companies} 家
    ↓ 初筛淘汰 {initial_eliminated} 家
初筛通过: {initial_passed} 家 (留存率 {initial_rate}%)
    ↓ 复筛淘汰 {advanced_eliminated} 家
终选名单: {advanced_passed} 家 (留存率 {advanced_rate}%)
```

**数据来源**：筛选过程报告 §03 + §04 🔗[查看](./{track_name}_screening_process_{YYYYMMDD}.md)

**结论：** 本赛道筛选漏斗留存率符合预期（60-70% → 20-30%）；最终推荐 {recommended} 家核心优势企业。

---

## 02 综合得分 TOP{top_n} 名单

按综合得分从高到低排序，展示全部推荐企业。

### 2.1 主名单（核心排序）

| 编号 | 企业名称 | 统一社会信用代码 | 赛道归属 | 综合得分 | 企业分 | 技术分 | 合作分 | 并购意向 | 数据来源 |
|------|---------|-----------------|---------|---------|-------|-------|-------|---------|---------|
| 1 | {top1_name} | {top1_credit_code} | {top1_track} | {top1_total} | {top1_ent} | {top1_tech} | {top1_coop} | 🔴 高 | 鲸准+企查查 🔗 |
| 2 | {top2_name} | {top2_credit_code} | {top2_track} | {top2_total} | {top2_ent} | {top2_tech} | {top2_coop} | 🟡 中 | 鲸准+企查查 🔗 |
| ... | ... | ... | ... | ... | ... | ... | ... | ... | ... |

### 2.2 基础信息档（5 字段完整呈现）

| 编号 | 企业名称 | 统一社会信用代码 | 赛道归属 | 企业规模 | 存续时间 | 数据来源 |
|------|---------|-----------------|---------|---------|---------|---------|
| 1 | {top1_name} | {top1_credit_code} | {top1_track} | {top1_size}（营收 {top1_revenue} 亿 / 员工 {top1_employees} 人）| {top1_established_years} 年（{top1_founded_year} 成立）| 企查查 🔗 |
| 2 | {top2_name} | {top2_credit_code} | {top2_track} | {top2_size} | {top2_established_years} 年 | 企查查 🔗 |
| ... | ... | ... | ... | ... | ... | ... |

**说明**：
- 并购意向：🔴 高 / 🟡 中 / 🟢 低（详见阶段 8 评估结果）
- 集团合作：深度控股(10) / 战略并购(8) / 深度生态(6-7) / 普通生态(4-5) / 潜在(2-3) / 无(0)
- 企业规模：按赛道分位划分（大型/中型/小微），辅以营收与员工数双指标
- 存续时间：从注册成立至报告生成年度的年数

**结论：** 综合得分 TOP{top_n} 平均分 {top_n_avg_score}，较赛道均值高 {score_gap} 分。

---

## 03 赛道细分 TOP 名单

按三级赛道分别生成 TOP 企业名单，适配赛道专项投资。

### 3.1 {l3_track_1}

| 编号 | 企业名称 | 综合得分 | 核心优势 | 投资建议 |
|------|---------|---------|---------|---------|
| 1 | {l3_1_top1_name} | {l3_1_top1_score} | {l3_1_top1_strength} | {l3_1_top1_advice} |
| 2 | {l3_1_top2_name} | {l3_1_top2_score} | {l3_1_top2_strength} | {l3_1_top2_advice} |
| 3 | {l3_1_top3_name} | {l3_1_top3_score} | {l3_1_top3_strength} | {l3_1_top3_advice} |

**赛道均分**：{l3_1_avg} | **数据来源**：产业图谱 2026-Q2 🔗

**结论：** {l3_track_1} 细分赛道 TOP3 企业聚焦 {l3_1_focus_theme}。

### 3.2 {l3_track_2}

<!-- 同上结构 -->

---

## 04 集团生态合作名单

按集团合作层级 + 综合得分排序，聚焦集团生态内 / 潜在合作优质标的。

| 编号 | 企业名称 | 合作层级 | 合作赋分 | 综合得分 | 合作详情 | 协同潜力 | 数据来源 |
|------|---------|---------|---------|---------|---------|---------|---------|
| 1 | {coop1_name} | 深度控股 | 10 | {coop1_total} | {coop1_detail} | {coop1_synergy} | 集团合作库 🔗 |
| 2 | {coop2_name} | 战略并购 | 8 | {coop2_total} | {coop2_detail} | {coop2_synergy} | 集团合作库 🔗 |
| 3 | {coop3_name} | 深度生态 | 7 | {coop3_total} | {coop3_detail} | {coop3_synergy} | 集团合作库 🔗 |
| ... | ... | ... | ... | ... | ... | ... | ... |

### 4.1 海尔智家专项（如涉及智能家电/家居赛道）⚠️

| 编号 | 企业 | 绿色家电认证 | 碳足迹披露 | 循环经济参与 | 专项加分 |
|------|------|-------------|-----------|-------------|---------|
| 1 | {home1_name} | {home1_green} | {home1_carbon} | {home1_circular} | +{home1_bonus} |

**结论：** 集团生态合作名单聚焦 {coop_focus}，{deep_coop_count} 家深度合作企业建议优先推进。

---

## 05 投资亮点与风险总览

### 5.1 核心投资亮点 TOP5

| 编号 | 企业 | 投资亮点 | 支撑数据 |
|------|------|---------|---------|
| 1 | {highlight1_company} | {highlight1_text} | {highlight1_data} 🔗 |
| 2 | {highlight2_company} | {highlight2_text} | {highlight2_data} 🔗 |
| 3 | {highlight3_company} | {highlight3_text} | {highlight3_data} 🔗 |
| 4 | {highlight4_company} | {highlight4_text} | {highlight4_data} 🔗 |
| 5 | {highlight5_company} | {highlight5_text} | {highlight5_data} 🔗 |

### 5.2 潜在风险预警

| 编号 | 企业 | 风险类型 | 风险详情 | 建议 |
|------|------|---------|---------|------|
| 1 | {risk1_company} | 财务风险 | {risk1_detail} | {risk1_advice} |
| 2 | {risk2_company} | 合规风险 | {risk2_detail} | {risk2_advice} |
| 3 | {risk3_company} | 国际性风险 ⚠️ | {risk3_detail} | {risk3_advice} |
| ... | ... | ... | ... | ... |

### 5.3 国际性企业风险专项

本名单中涉及国际性业务的企业，按 4 子项风险评估：

| 编号 | 企业 | 监管要求 | 反垄断 | 地缘政治 | 舆情 | 整体 |
|------|------|---------|-------|---------|------|------|
| 1 | {intl1_company} | 🟢 正常 | 🟡 关注 | 🟢 正常 | 🟢 正常 | 🟡 中度关注 |
| ... | ... | ... | ... | ... | ... | ... |

**结论：** 本名单共 {intl_company_count} 家企业涉及国际性业务，其中 {intl_warning_count} 家需重点关注合规风险。

---

## 06 并购意向度分布

详见 `ma_intent/scores.json`。

| 意向度 | 数量 | 占比 | 代表企业（TOP3）|
|--------|------|------|--------------|
| 🔴 高  | {high_intent_count} | {high_intent_ratio}% | {high_intent_top3} |
| 🟡 中  | {medium_intent_count} | {medium_intent_ratio}% | {medium_intent_top3} |
| 🟢 低  | {low_intent_count} | {low_intent_ratio}% | {low_intent_top3}（建议储备仓观察）|

**结论：** 本次筛选高意向度企业 {high_intent_count} 家，建议优先接触；低意向度但评分高 {low_intent_high_score_count} 家建议纳入储备仓。

---

## 附录 A：企业评分雷达图

<!-- 对每家 TOP N 企业（由 10.3 决定，默认 TOP10）生成雷达图 -->

### A.1 {top1_name}（综合得分 {top1_total} 分）

**基础信息档**：

| 编号 | 字段 | 值 | 数据来源 |
|------|------|---|---------|
| 1 | 企业名称 | {top1_name} | 企查查 🔗 |
| 2 | 统一社会信用代码 | {top1_credit_code} | 企查查 🔗 |
| 3 | 赛道归属 | {top1_track}（三级）/ {top1_l2_track}（二级）| 产业图谱 🔗 |
| 4 | 企业规模 | {top1_size}（营收 {top1_revenue} 亿 / 员工 {top1_employees} 人）| 鲸准+企查查 🔗 |
| 5 | 存续时间 | {top1_established_years} 年（成立于 {top1_founded_year}）| 企查查 🔗 |

<!-- 插入图表：visuals/radar/{top1_id}.png -->

**评分雷达**：

| 编号 | 评价维度 | 得分 | 满分 | 核心指标 | 数据来源 |
|------|---------|------|------|---------|---------|
| 1 | 经营能力 | {top1_biz_score} | 12 | 营收 {top1_revenue} 亿，增长率 {top1_growth}% | 鲸准 🔗 |
| 2 | 行业地位 | {top1_pos_score} | 12 | 行业排名第 {top1_rank}，客户集中度 {top1_concentration}% | 企查查 🔗 |
| 3 | 财务健康 | {top1_fin_score} | 12 | 负债率 {top1_debt}%，毛利率 {top1_margin}% | 公告 🔗 |
| 4 | 成长潜力 | {top1_growth_score} | 12 | {top1_funding_stage} 轮，研发占比 {top1_rd}% | 鲸准 🔗 |
| 5 | 合规性 | {top1_comp_score} | 12 | {top1_compliance_status} | 监管平台 🔗 |
| 6 | 技术研发能力 | {top1_rd_cap_score} | 9 | 专利 {top1_patent} 件，发明占比 {top1_invention}% | 专利网 🔗 |
| 7 | 技术壁垒 | {top1_tech_barrier_score} | 9 | 核心专利 {top1_core_patent} 件，授权率 {top1_grant_rate}% | 专利网 🔗 |
| 8 | 技术落地能力 | {top1_tech_landing_score} | 6 | 转化收入占比 {top1_conversion}% | 公告 🔗 |
| 9 | 技术布局能力 | {top1_tech_layout_score} | 6 | 覆盖 {top1_geo} 个国家 / 地区 | 专利网 🔗 |
| 10 | 集团合作 | {top1_coop_score} | 10 | {top1_coop_level} | 集团合作库 🔗 |

**投资亮点：**
1. {top1_highlight_1}
2. {top1_highlight_2}
3. {top1_highlight_3}

**潜在风险：**
1. {top1_risk_1}
2. {top1_risk_2}

**筛选依据：**
- 初筛：✅ 通过（{top1_initial_detail}）
- 复筛：✅ 通过（综合 {top1_total} / 技术 {top1_tech}，达硬阈值）
- 人工复核：{top1_review_status}
- 稀缺性加分：{top1_scarcity_bonus}
- 并购意向度：{top1_intent_level}

**结论：** {top1_name} 是本赛道综合实力最强的标的，建议 {top1_recommendation}。

<!-- ───── 对每家 TOP N 企业重复 A.1 的结构 ───── -->

### A.2 {top2_name}（综合得分 {top2_total} 分）

<!-- 同 A.1 结构 -->

---

## 附录 B：数据来源

| 编号 | 数据类型 | 数据源 | 数据时间 | via 标识 | 跳转链接 |
|------|---------|--------|---------|---------|---------|
| 1 | 工商 / 司法 | 企查查 | {qichacha_time} | mcp:qichacha 或 skill:crawl4ai | 🔗 |
| 2 | 投融资 / 估值 | 鲸准 | {jingdata_time} | mcp:jingdata 或 web | 🔗 |
| 3 | 专利 | 国家知识产权局 | {patent_time} | web | 🔗 |
| 4 | 公告 / 财务 | 东方财富 / 巨潮 | {eastmoney_time} | mcp:eastmoney 或 web | 🔗 |
| 5 | 合规 | 政府监管平台 | {gov_time} | web | 🔗 |
| 6 | 集团合作 | 集团合作数据库 | {coop_db_time} | internal | 🔗 |
| 7 | 产业图谱 | 产业图谱数据库 | {graph_db_time} | internal | 🔗 |
| 8 | 用户上传材料 | {uploads_list} | {uploads_time} | user | 🔗 |

**数据质量保证**：本报告所有数据带 `via` 标识，可追溯至原始数据源；详细校验记录见筛选过程报告 §02。

---

## 免责声明

本报告基于公开信息与量化模型生成，数据截至 {data_cutoff_time}，仅供海创汇基金内部投研参考，不构成投资建议。

所有评分数据带 via 标识可追溯；筛选过程详见 `{track_name}_screening_process_{YYYYMMDD}.md`。

投资决策请结合实际尽调结果与最新市场动态。

---

> **报告生成时间**：{generated_at}
> **Skill 版本**：{skill_version}
> **Run ID**：{run_id}
> **配套产物**：筛选过程报告 `{track_name}_screening_process_{YYYYMMDD}.md`

---

## 谢谢

🙏 感谢使用海创汇投资标的筛选智能体。

- 如需查看筛选过程底稿，请打开配套的筛选过程报告
- 如需调整筛选参数，请在对话中回复"回到 X.Y"或发起新一轮筛选
- 如需对某家企业做深度分析，可切换至 `company-analysis` 技能
