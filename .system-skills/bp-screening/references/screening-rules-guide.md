# BP 智能初筛规则配置指南

## 一、规则体系概述

BP 初筛规则引擎实现"准入/否决/待定"三级判定，支持可视化配置，业务人员可自主管理。

### 规则类型

| 规则类型 | 说明 | 触发逻辑 |
|----------|------|----------|
| **基础准入规则** | 必须满足的条件 | 全部满足 → 通过准入 |
| **否决项规则** | 一票否决条件 | 触达任一 → 直接否决 |
| **待定规则** | 需人工判断的条件 | 无法自动判定 → 标记待定 |

### 规则优先级

```
否决项 > 准入规则 > 待定规则
```

即：先检查否决项（任一触达即否决），再检查准入规则（全部满足才通过），最后对无法判断的维度标记待定。

## 二、规则配置维度

### 2.1 数值对比规则

支持 `>`, `>=`, `<`, `<=`, `==`, `!=` 操作符。

```json
{
  "rule_id": "R001",
  "type": "admission",
  "field": "registered_capital",
  "operator": ">=",
  "value": 100,
  "unit": "万元",
  "label": "注册资本≥100万元"
}
```

**常用数值对比规则示例：**

| 规则 | 字段 | 条件 | 类型 |
|------|------|------|------|
| 注册资本门槛 | registered_capital | ≥100万元 | 准入 |
| 融资金额上限 | current_funding_amount | ≤5000万元 | 准入 |
| 成立年限 | company_age_years | ≥1年 | 准入 |
| 毛利率底线 | gross_margin | ≥10% | 准入 |
| 估值上限 | valuation | ≤100000万元 | 准入 |

### 2.2 区间匹配规则

支持枚举列表匹配和数值区间匹配。

```json
{
  "rule_id": "R002",
  "type": "admission",
  "field": "industry",
  "operator": "in",
  "value": ["智能家居", "生物医药", "机器人", "新能源", "人工智能"],
  "label": "所属行业在集团主业投资方向内"
}
```

```json
{
  "rule_id": "R003",
  "type": "admission",
  "field": "company_age_years",
  "operator": "between",
  "value": [1, 10],
  "label": "成立时间1-10年"
}
```

### 2.3 关键词匹配规则

支持 `contains`, `not_contains` 匹配模式。

```json
{
  "rule_id": "R004",
  "type": "admission",
  "field": "core_competitiveness",
  "operator": "contains",
  "value": "自主专利",
  "label": "核心竞争力包含自主专利"
}
```

### 2.4 逻辑组合规则

支持 `AND`, `OR`, `NOT` 逻辑组合。

```json
{
  "rule_id": "R005",
  "type": "admission",
  "logic": "AND",
  "conditions": [
    {"field": "industry", "operator": "==", "value": "人工智能"},
    {"field": "core_team_has_big_company_bg", "operator": "==", "value": true},
    {"field": "has_policy_risk", "operator": "==", "value": false}
  ],
  "label": "人工智能赛道 + 核心团队大厂背景 + 无政策风险"
}
```

## 三、默认规则组

### 3.1 通用默认否决项

| 规则编号 | 否决条件 | 字段 | 说明 |
|----------|----------|------|------|
| V001 | 行业不在投资方向内 | business_info.industry | 非集团主业投资方向（not_in 白名单） |
| V002 | 公司名称缺失 | basic_info.company_name | 无法识别项目主体（is_null） |
| V003 | 融资信息完全缺失 | funding_info.current_funding_amount | 无法评估融资需求（is_null） |

### 3.2 通用默认准入规则

| 规则编号 | 准入条件 | 字段 | 说明 |
|----------|----------|------|------|
| A001 | 注册资本≥100万元 | basic_info.registered_capital.value | 基本资本门槛 |
| A002 | 信息完整度≥40分 | completeness.total_score | 最低信息要求 |

### 3.3 通用默认待定规则

| 规则编号 | 待定条件 | 字段 | 说明 |
|----------|----------|------|------|
| P001 | 融资金额模糊表述 | funding_info.current_funding_amount_fuzzy | 需确认具体金额 |
| P002 | 信息完整度 40-60 分 | completeness.total_score | 信息不足，需补充（between [40,60]） |

## 四、行业专用规则组

### 4.1 硬科技赛道规则组（生物医药/机器人/新材料）

| 规则编号 | 条件 | 类型 | 说明 |
|----------|------|------|------|
| HT001 | 核心团队有技术背景 | 准入 | 技术型赛道必需 |
| HT002 | 有自主知识产权/专利 | 准入 | 技术壁垒验证 |
| HT003 | 研发投入占比≥5% | 准入 | 研发投入门槛 |
| HT004 | 无核心技术描述 | 否决 | 缺乏技术实力证据 |

### 4.2 消费/服务赛道规则组

| 规则编号 | 条件 | 类型 | 说明 |
|----------|------|------|------|
| CS001 | 有明确的商业模式 | 准入 | 盈利路径清晰 |
| CS002 | 有运营数据支撑 | 准入 | 需有营收/用户数据 |
| CS003 | 复购率≥20% | 准入 | 用户粘性验证 |
| CS004 | 获客成本/客单价比>1 | 否决 | 单位经济模型不成立 |

### 4.3 早期项目规则组（天使/种子/Pre-A）

| 规则编号 | 条件 | 类型 | 说明 |
|----------|------|------|------|
| EP001 | 团队匹配度评估为"高" | 准入 | 早期看团队 |
| EP002 | 融资金额≤2000万元 | 准入 | 早期融资规模合理 |
| EP003 | 无产品/无用户 | 待定 | 早期可接受但需评估 |

## 五、规则配置文件格式

```json
{
  "rule_group_name": "通用默认规则组",
  "rule_group_id": "default",
  "version": "1.0",
  "created_at": "2026-03-31",
  "rules": {
    "veto": [
      {
        "rule_id": "V001",
        "field": "business_info.industry",
        "operator": "not_in",
        "value": ["智能家居", "生物医药", "机器人", "新能源", "人工智能", "新材料", "大健康", "具身智能", "脑机接口", "低空经济", "氢能", "核聚变能", "半导体", "工业软件"],
        "label": "行业不在集团主业投资方向内",
        "severity": "critical"
      }
    ],
    "admission": [
      {
        "rule_id": "A001",
        "field": "basic_info.registered_capital.value",
        "operator": ">=",
        "value": 100,
        "label": "注册资本≥100万元"
      }
    ],
    "pending": [
      {
        "rule_id": "P001",
        "field": "funding_info.current_funding_amount_fuzzy",
        "operator": "==",
        "value": true,
        "label": "融资金额为模糊表述，需确认具体金额"
      }
    ]
  }
}
```

## 六、初筛结果输出规范

```json
{
  "bp_file": "XX公司BP.pdf",
  "screening_result": "pass|veto|pending",
  "screening_level": "S|A|B|C|D",
  "veto_rules_triggered": [],
  "admission_rules_passed": [],
  "admission_rules_failed": [],
  "pending_rules_triggered": [],
  "completeness_score": 85,
  "anomaly_flags": [],
  "screened_at": "2026-03-31T10:00:00Z",
  "rule_group_used": "default",
  "reviewer": null,
  "review_notes": null
}
```

### 初筛等级定义

| 等级 | 条件 | 说明 |
|------|------|------|
| S | 通过全部准入 + 完整度≥80 + 无异常 | 优质项目，建议重点关注 |
| A | 通过全部准入 + 完整度≥60 | 良好项目，建议进一步接触 |
| B | 通过准入但有待定项 | 需投资经理判断 |
| C | 未通过部分准入但非否决 | 暂不符合，可跟踪 |
| D | 触达否决项 | 否决，标注原因 |
