# 风险预警模型

本文档定义公司全面分析中的红黄绿风险等级、各维度预警规则、打分逻辑和应对建议模板。

## 一、风险等级定义

| 等级 | 颜色 | 语义 | 对应动作 |
|------|------|------|---------|
| 🔴 红色 | `red` / `#EF4444` | 高风险 | 投决会必须讨论 / 否决条件 |
| 🟡 黄色 | `yellow` / `#F59E0B` | 关注 | 尽调重点关注 / 条款缓解 |
| 🟢 绿色 | `green` / `#22C55E` | 优势 | 投资亮点 / 正向打分 |

---

## 二、各维度预警规则

### 2.1 财务维度（最关键）

| 触发条件 | 等级 | 风险标签 | 应对建议 |
|---------|------|---------|---------|
| 资产负债率 ≥ 70% | 🔴 | 高负债风险 | 降低有息负债 / 增资扩股 / 债务重组 |
| 经营活动现金流连续 2 年为负 | 🔴 | 现金流紧张 | 改善回款 / 缩减非必要开支 / 融资补血 |
| 营收连续 2 年负增长 | 🔴 | 经营下滑 | 调整业务结构 / 开拓新客户 / 降本增效 |
| 毛利率同比下降 > 10pp | 🔴 | 盈利能力恶化 | 成本控制 / 价格调整 / 产品升级 |
| 50% ≤ 资产负债率 < 70% | 🟡 | 负债率偏高 | 关注偿债安排 |
| 毛利率低于赛道均值 | 🟡 | 盈利能力偏弱 | 对标分析差距原因 |
| 研发投入占比 < 3% | 🟡 | 创新投入不足 | 加大研发 |
| 应收账款周转率 < 行业均值 50% | 🟡 | 回款能力偏弱 | 加强应收管理 |
| 净利率 ≥ 20% | 🟢 | 高盈利能力 | - |
| 营收增速 ≥ 30% | 🟢 | 高速成长 | - |

### 2.2 股权维度

| 触发条件 | 等级 | 风险标签 | 应对建议 |
|---------|------|---------|---------|
| 实控人股权质押 ≥ 50% | 🔴 | 实控人股权质押风险 | 条款中加入平仓线披露 / 实控人增信 |
| 股权冻结 | 🔴 | 股权权属纠纷 | 排查纠纷来源 / 延期交割 |
| 股东名单含高风险主体（涉刑/失信）| 🔴 | 股东背景风险 | 股东剔除 / 延期交易 |
| 实控人股权质押 20%-50% | 🟡 | 部分股权质押 | 关注质押率变化 |
| 前 10 大股东持股合计 < 51% | 🟡 | 股权分散 | 关注决策效率 |
| 实控人持股 ≥ 50% | 🟢 | 控制权稳固 | - |
| 机构股东背景强（产业资本/政府引导基金）| 🟢 | 股东背景优势 | - |

### 2.3 法务维度

| 触发条件 | 等级 | 风险标签 | 应对建议 |
|---------|------|---------|---------|
| 重大涉诉（涉案金额 ≥ 注册资本 30%）| 🔴 | 重大诉讼风险 | 待判决后交割 / 设置对赌 |
| 行政处罚（近 3 年罚款 ≥ 500 万）| 🔴 | 重大监管风险 | 整改验收后交割 |
| 核心资质未持有（如特定行业许可）| 🔴 | 经营资质缺失 | 取得资质后交割 |
| 知识产权侵权诉讼在审 | 🔴 | IP 风险 | 延期交割 / 设置赔偿条款 |
| 多笔普通涉诉（近 1 年 ≥ 5 件）| 🟡 | 诉讼多发 | 排查共性原因 |
| 年报公示异常 | 🟡 | 合规意识偏弱 | 整改后交割 |
| 经营状态正常 + 无重大涉诉 | 🟢 | 合规良好 | - |

### 2.4 供应链维度

| 触发条件 | 等级 | 风险标签 | 应对建议 |
|---------|------|---------|---------|
| 前 3 大客户占比 ≥ 70% | 🔴 | 客户集中度过高 | 开拓新客户 / 设置业绩对赌 |
| 前 3 大供应商占比 ≥ 70% | 🔴 | 供应商集中度过高 | 多元化供应 |
| 产能利用率 < 50% | 🟡 | 产能过剩 | 关注扩产合理性 |
| 回款率 < 80% | 🟡 | 应收回款偏弱 | 强化客户信用管理 |
| 产能利用率 70%-95% | 🟢 | 产能健康 | - |

### 2.5 人力维度

| 触发条件 | 等级 | 风险标签 | 应对建议 |
|---------|------|---------|---------|
| 核心管理层近 1 年变动 ≥ 30% | 🔴 | 团队不稳定 | 深入访谈 / 股权激励绑定 |
| 员工总流失率 ≥ 25% | 🔴 | 人员稳定性差 | 排查组织文化/薪酬问题 |
| 核心岗位流失率 ≥ 15% | 🟡 | 核心人员流失风险 | 股权激励 + 竞业协议 |
| 研发团队占比 < 10%（科技公司）| 🟡 | 研发实力偏弱 | 关注技术壁垒 |
| 核心团队平均从业 ≥ 10 年 | 🟢 | 团队经验丰富 | - |
| 股权激励覆盖核心岗位 ≥ 80% | 🟢 | 激励机制完善 | - |

---

## 三、综合风险评分

### 3.1 评分算法

```python
def risk_score(warnings: list[dict]) -> dict:
    """
    综合风险评分（0-100）
    - 每个红色风险 -15 分
    - 每个黄色风险 -5 分
    - 每个绿色优势 +3 分
    - 基础分 80
    """
    score = 80
    red = sum(1 for w in warnings if w["level"] == "red")
    yellow = sum(1 for w in warnings if w["level"] == "yellow")
    green = sum(1 for w in warnings if w["level"] == "green")

    score -= red * 15
    score -= yellow * 5
    score += green * 3
    score = max(0, min(100, score))

    grade = "A" if score >= 85 else "B" if score >= 70 else "C" if score >= 55 else "D"
    return {
        "score": score,
        "grade": grade,
        "red_count": red,
        "yellow_count": yellow,
        "green_count": green,
        "recommendation": _recommendation_by_grade(grade)
    }

def _recommendation_by_grade(grade: str) -> str:
    return {
        "A": "优质标的，建议推进投资",
        "B": "良好标的，关注黄色风险并设置条款",
        "C": "风险较高，建议谨慎决策，必须先解决红色风险",
        "D": "不建议投资，或需要根本性改善后重新评估"
    }[grade]
```

### 3.2 分级对应

| 综合评分 | 等级 | 投资建议 |
|---------|------|---------|
| 85-100 | A | 优质标的，建议推进投资 |
| 70-84 | B | 良好标的，关注黄色风险并设置条款 |
| 55-69 | C | 风险较高，必须先解决红色风险 |
| < 55 | D | 不建议投资，或需根本性改善 |

---

## 四、输出格式

### 4.1 `analysis/risk_warnings.json`

```json
{
  "meta": {
    "company": "XX 科技",
    "generated_at": "2026-04-15T10:00:00+08:00"
  },
  "overall": {
    "score": 72,
    "grade": "B",
    "red_count": 1,
    "yellow_count": 3,
    "green_count": 5,
    "recommendation": "良好标的，关注黄色风险并设置条款"
  },
  "warnings": [
    {
      "dimension": "financial",
      "level": "red",
      "label": "高负债风险",
      "rule": "资产负债率 ≥ 70%",
      "trigger_value": 72.5,
      "description": "2025 年末资产负债率为 72.5%，高于赛道均值 55% 和预警阈值 70%",
      "mitigation": "降低有息负债 / 增资扩股 / 债务重组",
      "evidence_source": "财务数据.core_financial_metrics.debt_ratio",
      "fetched_at": "2026-04-15T09:30:00+08:00"
    }
  ]
}
```

### 4.2 `analysis/risk_warnings.md`（简报）

```markdown
# XX 科技 风险预警简报

**综合评分**：72/100（B 级）
**投资建议**：良好标的，关注黄色风险并设置条款

## 🔴 高风险（1 项）
- **高负债风险** — 资产负债率 72.5%，超预警线
  - **应对**：降低有息负债 / 增资扩股 / 债务重组

## 🟡 关注（3 项）
- 毛利率低于赛道均值
- 核心岗位流失率 18%
- 前 3 大客户占比 65%

## 🟢 优势（5 项）
- 营收增速 35%
- 实控人持股 62%
- 股东背景优势（产业资本）
- 核心团队平均从业 12 年
- 股权激励覆盖核心岗位 85%
```

---

## 五、用户自定义阈值

阶段 8.2 支持用户自定义阈值，覆盖默认规则：

```json
{
  "custom_thresholds": {
    "financial": {
      "debt_ratio_red": 65,
      "debt_ratio_yellow": 45,
      "operating_cashflow_red_years": 1,
      "revenue_decline_red_years": 1
    },
    "equity": {
      "controller_pledge_red": 40,
      "controller_pledge_yellow": 15
    }
  }
}
```

**保存位置**：`config/custom_risk_rules.json`（用户配置，Git 忽略）

---

## 六、脚本调用

```bash
# 默认阈值打分
python scripts/risk_scorer.py score \
  --data data/unified_dataset.json \
  --config assets/onepage-config.json \
  --dims "financial,legal,equity,supply,hr" \
  --output analysis/risk_warnings.json

# 自定义阈值打分
python scripts/risk_scorer.py score \
  --data data/unified_dataset.json \
  --custom-rules config/custom_risk_rules.json \
  --output analysis/risk_warnings.json

# 生成简报
python scripts/risk_scorer.py report \
  --input analysis/risk_warnings.json \
  --output analysis/risk_warnings.md
```
