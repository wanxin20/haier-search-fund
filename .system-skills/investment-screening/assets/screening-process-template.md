# {track_name} 赛道投资标的筛选过程报告

> **报告类型**：筛选过程报告（底稿留痕）
> **报告日期**：{date}
> **分析师**：{author}
> **筛选赛道**：{track_name}
> **出品方**：{fund_name}
> **Run ID**：{run_id}

<!-- 封面可用 pptx skill 生成独立封面页；MD 版以本首页作封面 -->

---

## 01 模型配置

本节记录本次筛选采用的完整模型配置，用于复现与审计。

### 1.1 权重模板

| 编号 | 模型模块 | 权重（分） | 说明 |
|------|---------|-----------|------|
| 1 | 企业评价模型 | {enterprise_weight} | 经营能力 / 行业地位 / 财务健康 / 成长潜力 / 合规性（五大维度） |
| 2 | 技术评价模型 | {technology_weight} | 研发能力 / 技术壁垒 / 落地能力 / 布局能力（四大维度） |
| 3 | 集团合作赋分 | {cooperation_weight} | 6 级合作层级量化赋分 |
| — | **合计总分** | **{total_max}** | {total_max_note}（集团生态模板为 110 分⚠️） |

**数据来源**：本次筛选采用模板 = {template_name}

**结论：** 本次筛选总分上限为 {total_max} 分，采用 {template_name} 模板。

### 1.2 指标阈值与评分方式

| 编号 | 指标 | 阈值配置 | 评分方式 | 缺省值策略 |
|------|------|---------|---------|-----------|
| 1 | 营收增长率 | {revenue_growth_threshold} | {revenue_growth_method} | {revenue_growth_default} |
| 2 | 研发投入占比 | {rd_threshold} | {rd_method} | {rd_default} |
| 3 | 资产负债率 | {debt_ratio_threshold} | {debt_ratio_method} | {debt_ratio_default} |
| ... | ... | ... | ... | ... |

完整指标配置详见附录 A。

**结论：** 本次采用 {evaluation_method} 评分方式，缺省值策略 = {default_strategy}。

### 1.3 一票否决指标清单

| 编号 | 否决项 | 判定标准 | 启用 |
|------|--------|---------|------|
| 1 | 企业经营状态异常 | 列入经营异常名录 / 清算 | ✅ |
| 2 | 重大行政处罚 | 近 3 年 2 次及以上 / 重大处罚 | ✅ |
| 3 | 重大司法涉诉 | 近 3 年 2 次及以上民事 / 刑事涉诉 | ✅ |
| 4 | 资不抵债 | 资产负债率 ≥ 100% | ✅ |
| 5 | 资产负债率过高 | 资产负债率 ≥ 80% | {veto_5_enabled} |

**结论：** 共启用 {veto_count} 项一票否决指标。

### 1.4 单维度最低得分要求

| 编号 | 维度 | 最低得分 | 启用 |
|------|------|---------|------|
| 1 | 技术模型总分 | ≥ 10 分 | ✅ |
| 2 | 企业模型-财务健康 | ≥ 4 分 | ✅ |
| 3 | 合规性 | ≥ 6 分 | {min_3_enabled} |

**结论：** 共启用 {min_count} 项单维度最低得分要求。

### 1.5 国际性企业风险强制评估 ⚠️

| 编号 | 子项 | 判定标准 | 触发数 |
|------|------|---------|-------|
| 1 | 监管要求 | 被列入未经验证名单 / 实体清单 | {intl_1_count} 家 |
| 2 | 反垄断政策 | 近 3 年反垄断调查 / 处罚 | {intl_2_count} 家 |
| 3 | 地缘政治 | 敏感技术 / 数据跨境 | {intl_3_count} 家 |
| 4 | 过往案例舆情 | 近 3 年重大负面舆情未结案 | {intl_4_count} 家 |

**结论：** 本次筛选共 {intl_total_count} 家企业触发国际性风险预警。

---

## 02 数据来源

### 2.1 数据优先级落地

| 编号 | 优先级 | 数据源 | 使用数据量（条）| 占比 |
|------|--------|--------|----------------|------|
| 1 | 用户数据（最高）| 用户上传材料 | {user_data_count} | {user_data_ratio}% |
| 2 | 本地 MCP | {mcp_list} | {mcp_data_count} | {mcp_data_ratio}% |
| 3 | 本地 Skill | {skill_list} | {skill_data_count} | {skill_data_ratio}% |
| 4 | 外部 Web | WebSearch / WebFetch | {web_data_count} | {web_data_ratio}% |

**数据来源标注规范**：所有数据项带 `via` 字段标识（`user` / `mcp:<name>` / `skill:<name>` / `web`）。

**结论：** 本次筛选共使用 {total_data_count} 条数据，其中 {high_priority_ratio}% 来自用户数据与 MCP（高优先级来源）。

### 2.2 外部数据源明细

| 编号 | 数据源 | 用途 | 同步时间 | 记录数 |
|------|--------|------|---------|-------|
| 1 | 企查查 | 工商 / 司法 / 经营数据 | {qichacha_time} 🔗 | {qichacha_count} |
| 2 | 鲸准 | 投融资 / 估值数据 | {jingdata_time} 🔗 | {jingdata_count} |
| 3 | 国家知识产权局专利网 | 专利数据 | {patent_time} 🔗 | {patent_count} |
| 4 | 上市公司公告 | 财务 / 经营数据 | {公告_time} 🔗 | {公告_count} |
| 5 | 政府监管平台 | 处罚 / 合规数据 | {gov_time} 🔗 | {gov_count} |

### 2.3 内部数据源明细

| 编号 | 数据源 | 用途 | 同步时间 | 记录数 |
|------|--------|------|---------|-------|
| 1 | 集团合作数据库 | 合作关系 / 持股 | {cooperation_db_time} 🔗 | {cooperation_db_count} |
| 2 | 产业图谱数据库 | 赛道匹配 / 产业链短板 | {graph_db_time} 🔗 | {graph_db_count} |
| 3 | 前期分析智能体数据库 | 行业分析数据 | {pre_analysis_time} 🔗 | {pre_analysis_count} |

### 2.4 数据质量校验

**校验模式**：{data_quality_mode}（对应阶段 5.5 确认结果）

| 编号 | 校验项 | 结果 | 处理 |
|------|--------|------|------|
| 1 | 重复数据去重 | 去重 {duplicate_count} 条 | 已处理 |
| 2 | 异常值检测 | {anomaly_count} 条警示 | 人工确认 |
| 3 | 缺失率统计 | 平均缺失率 {avg_missing}% | 按缺省策略处理 |
| 4 | 人工抽查（TOP10） | {manual_check_result} | 已完成 |

**结论：** 数据质量整体 {data_quality_summary}，人工调整次数 = {manual_adjust_count}。

---

## 03 初筛过程

### 3.1 初筛配置

| 编号 | 配置项 | 值 |
|------|--------|---|
| 1 | 基础门槛阈值 | {initial_threshold} |
| 2 | 数据缺失率上限 | ≤ {missing_rate_max}% |
| 3 | 期望留存率 | {target_retain_rate}% |
| 4 | 一票否决指标数 | {veto_count} 项 |

### 3.2 初筛结果

- **赛道企业池**：{total_companies} 家
- **初筛通过**：{initial_passed} 家（实际留存率 {initial_rate}%）
- **初筛淘汰**：{initial_eliminated} 家

### 3.3 淘汰原因分布

| 编号 | 淘汰原因 | 企业数量 | 占比 | 建议 |
|------|---------|---------|------|------|
| 1 | 一票否决-经营异常 | {reason_1_count} | {reason_1_ratio}% | 无挽回 |
| 2 | 一票否决-重大处罚 | {reason_2_count} | {reason_2_ratio}% | 无挽回 |
| 3 | 一票否决-重大涉诉 | {reason_3_count} | {reason_3_ratio}% | 无挽回 |
| 4 | 一票否决-资不抵债 | {reason_4_count} | {reason_4_ratio}% | 无挽回 |
| 5 | 基础门槛-营收增长率不足 | {reason_5_count} | {reason_5_ratio}% | 建议加入储备仓 |
| 6 | 基础门槛-研发投入占比不足 | {reason_6_count} | {reason_6_ratio}% | 建议加入储备仓 |
| 7 | 数据缺失率超标 | {reason_7_count} | {reason_7_ratio}% | **建议加入储备仓补充数据后重评** |

**结论：** 本次初筛淘汰 {initial_eliminated} 家，其中 {reserve_recommend_count} 家建议加入储备孵化仓（阶段 11）。

### 3.4 国际性风险预警企业清单

| 编号 | 企业名称 | 预警子项 | 预警级别 | 处理 |
|------|---------|---------|---------|------|
| 1 | {intl_company_1} | 监管要求 / 反垄断 | 🔴 红色 | 人工复核 |
| ... | ... | ... | ... | ... |

---

## 04 复筛过程

### 4.1 复筛配置

| 编号 | 配置项 | 值 |
|------|--------|---|
| 1 | 排序权重 | 综合 {sort_total}% + 成长 {sort_growth}% + 技术壁垒 {sort_tech_barrier}% |
| 2 | 综合得分硬阈值 | ≥ {advanced_score_threshold} 分 |
| 3 | 技术得分硬阈值 | ≥ {advanced_tech_threshold} 分 |
| 4 | 稀缺性加分 | {scarcity_bonus}（默认 +5 分）|
| 5 | 人工复核模式 | {manual_review_mode} |
| 6 | 期望留存率 | {advanced_retain_rate}% |

### 4.2 复筛结果

- **初筛通过池**：{initial_passed} 家
- **复筛通过（终选）**：{advanced_passed} 家（留存率 {advanced_rate}%）
- **复筛淘汰**：{advanced_eliminated} 家

### 4.3 淘汰原因分布

| 编号 | 淘汰原因 | 企业数量 | 占比 | 建议 |
|------|---------|---------|------|------|
| 1 | 综合得分 < {advanced_score_threshold} | {adv_reason_1_count} | {adv_reason_1_ratio}% | 储备仓季度观察 |
| 2 | 技术得分 < {advanced_tech_threshold} | {adv_reason_2_count} | {adv_reason_2_ratio}% | 储备仓关注技术突破 |
| 3 | 单维度最低分未达 | {adv_reason_3_count} | {adv_reason_3_ratio}% | 具体分析 |
| 4 | 人工复核淘汰 | {adv_reason_4_count} | {adv_reason_4_ratio}% | 复核意见见附录 |
| 5 | 人工复核"待调研" | {adv_reason_5_count} | {adv_reason_5_ratio}% | 自动加入储备仓 |

### 4.4 稀缺性加分明细

| 编号 | 企业 | 稀缺性依据 | 加分 | 数据来源 |
|------|------|-----------|------|---------|
| 1 | {scarcity_company_1} | {scarcity_reason_1} | +{scarcity_bonus_1} | 产业图谱 🔗 |
| ... | ... | ... | ... | ... |

### 4.5 人工复核记录

| 编号 | 企业 | 复核标注 | 复核人 | 复核意见 |
|------|------|---------|-------|---------|
| 1 | {review_company_1} | 重点关注 | {reviewer_1} | {review_opinion_1} |
| 2 | {review_company_2} | 淘汰 | {reviewer_2} | {review_opinion_2} |
| ... | ... | ... | ... | ... |

**结论：** 复筛共淘汰 {advanced_eliminated} 家；人工复核标注「重点关注」{keyfocus_count} 家、「淘汰」{manual_elim_count} 家、「待调研」{pending_count} 家。

---

## 05 淘汰原因汇总

合并初筛 + 复筛两阶段的淘汰原因统计。

### 5.1 全量淘汰分布

| 编号 | 淘汰环节 | 淘汰原因 | 企业数量 | 占全池比 |
|------|---------|---------|---------|---------|
| 1 | 初筛 | 一票否决 | {total_veto_count} | {total_veto_ratio}% |
| 2 | 初筛 | 基础门槛 | {total_threshold_count} | {total_threshold_ratio}% |
| 3 | 初筛 | 数据缺失 | {total_missing_count} | {total_missing_ratio}% |
| 4 | 复筛 | 综合分不足 | {total_score_count} | {total_score_ratio}% |
| 5 | 复筛 | 技术分不足 | {total_tech_count} | {total_tech_ratio}% |
| 6 | 复筛 | 人工淘汰 | {total_manual_count} | {total_manual_ratio}% |

### 5.2 建议加入储备仓的企业清单

本轮筛选中建议加入储备孵化仓的企业（阶段 11 联动）：

| 编号 | 企业 | 淘汰环节 | 建议原因 | 建议跟踪指标 |
|------|------|---------|---------|-------------|
| 1 | {reserve_candidate_1} | 初筛（数据缺失）| 补充数据后重评 | 营收 + 专利 |
| 2 | {reserve_candidate_2} | 复筛（综合分 75）| 等待评分突破 80 | 融资 + 营收 |
| ... | ... | ... | ... | ... |

**结论：** 共 {total_reserve_count} 家企业建议加入储备孵化仓，占淘汰总数 {reserve_ratio}%。

---

## 06 配置模板归档

### 6.1 本次配置快照

```json
{
  "template_name": "{template_name}",
  "created_at": "{generated_at}",
  "weights": {
    "enterprise": {enterprise_weight},
    "technology": {technology_weight},
    "cooperation": {cooperation_weight}
  },
  "total_max": {total_max},
  "thresholds": {
    "initial_threshold": "{initial_threshold}",
    "advanced_score": {advanced_score_threshold},
    "advanced_tech": {advanced_tech_threshold},
    "missing_rate_max": {missing_rate_max}
  },
  "extended_indicators": [{extended_indicators_list}],
  "veto_rules": [{veto_rules_list}],
  "retain_targets": {
    "initial": {target_retain_rate},
    "advanced": {advanced_retain_rate}
  }
}
```

### 6.2 模板派生记录

**基础模板**：{base_template}（如"硬科技 50+40+10"）
**派生说明**：{derivation_note}（如"技术权重 +2，企业权重 -2，适配 AI 赛道"）
**保存名称**：`{template_name}`
**保存路径**：`assets/scoring-config.json.templates.{template_name}`

**结论：** 本次配置已派生保存为 `{template_name}`，可在后续筛选中通过"调用模板 {template_name}"快速复用。

---

## 附录 A：数据来源统计

本次筛选共使用数据 {total_data_count} 条，来源分布：

| 编号 | 数据源 | via 标识 | 记录数 | 占比 | 首次同步时间 |
|------|--------|---------|-------|------|-------------|
| 1 | 用户上传 | user | {user_count} | {user_ratio}% | {user_first_time} |
| 2 | 鲸准 MCP | mcp:jingdata | {jingdata_count} | {jingdata_ratio}% | {jingdata_first_time} |
| 3 | 企查查 skill | skill:qichacha | {qichacha_count} | {qichacha_ratio}% | {qichacha_first_time} |
| 4 | 专利网 | web | {patent_count} | {patent_ratio}% | {patent_first_time} |
| ... | ... | ... | ... | ... | ... |

### 未命中 MCP 记录

以下 MCP 服务器在本次筛选中预期可用但未挂载，已记录供后续补接：

| 编号 | 预期 MCP | 实际 Fallback | 查询次数 |
|------|---------|--------------|---------|
| 1 | {missing_mcp_1} | {fallback_1} | {query_count_1} |
| ... | ... | ... | ... |

---

## 附录 B：筛选日志时间线

| 编号 | 时间 | 阶段 | 事件 |
|------|------|------|------|
| 1 | {time_0} | 阶段 0 | 启动参数确认（目标赛道 = {track_name}） |
| 2 | {time_1} | 阶段 1 | 产业数据同步完成 |
| 3 | {time_2} | 阶段 2 | 评价模型配置完成 |
| 4 | {time_3} | 阶段 3 | 集团合作赋分规则确认 |
| 5 | {time_4} | 阶段 4 | 打分模型配置锁定 |
| 6 | {time_5} | 阶段 5 | 数据对接与评分计算完成 |
| 7 | {time_6} | 阶段 6 | 初筛完成（通过 {initial_passed} 家） |
| 8 | {time_7} | 阶段 7 | 复筛完成（通过 {advanced_passed} 家） |
| 9 | {time_8} | 阶段 8 | 并购意向度评估完成 |
| 10 | {time_9} | 阶段 9 | 推荐名单生成 |
| 11 | {time_10} | 阶段 10 | 可视化图表生成 |
| 12 | {time_11} | 阶段 11 | 储备仓更新（{reserve_total_count} 家在孵） |
| 13 | {time_12} | 阶段 12 | 报告导出 |

---

## 免责声明

本报告基于公开信息与量化模型生成，数据截至 {data_cutoff_time}，仅供海创汇基金内部投研参考，不构成投资建议。

所有评分数据带 via 标识可追溯；所有配置可在 `assets/scoring-config.json.templates.{template_name}` 复现。

投资决策请结合实际尽调结果与最新市场动态。

---

> **报告生成时间**：{generated_at}
> **Skill 版本**：{skill_version}
> **Run ID**：{run_id}
> **配套产物**：推荐名单总报告 `{track_name}_recommendation_{YYYYMMDD}.md`

---

## 谢谢

🙏 感谢使用海创汇投资标的筛选智能体。如有疑问或需调整筛选参数，请在对话中回复"回到 X.Y"或"切换到模式 1/2"。

下一轮筛选可直接调用本次保存的模板：`{template_name}`。
