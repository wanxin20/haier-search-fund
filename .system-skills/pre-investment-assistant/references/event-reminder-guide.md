# 重要事件提醒规则配置指南

## 概述

本文档定义投资协议相关的时间节点提取规则、日程联动机制、
以及重要事件提醒的配置标准，覆盖五大提醒场景。

---

## 一、时间节点提取规则

### 1. 投资款相关节点

| 节点类型 | 提取字段 | 示例 |
|---------|---------|------|
| 投资款支付起始时间 | start_date | "自协议生效之日起 10 个工作日内" |
| 投资款支付截止时间 | end_date | "2024年6月30日前" |
| 分期支付节点 | installment_dates[] | "首期50%于签约后10日，尾期50%于工商变更后10日" |
| 逾期支付宽限期 | grace_period | "逾期超过30日视为违约" |

### 2. 对赌/业绩承诺节点

| 节点类型 | 提取字段 | 示例 |
|---------|---------|------|
| 业绩考核起始年度 | assessment_start | "2024年度" |
| 业绩考核结束年度 | assessment_end | "2026年度" |
| 年度考核截止日 | annual_deadline | "每年4月30日前提交审计报告" |
| 对赌到期日 | expiry_date | "2027年3月31日" |
| 补偿履行期限 | compensation_deadline | "确认未达标后60日内支付补偿款" |

### 3. 回购相关节点

| 节点类型 | 提取字段 | 示例 |
|---------|---------|------|
| 回购触发日 | trigger_date | "IPO未获批准之日起" |
| 回购通知期限 | notice_period | "触发后15日内书面通知" |
| 回购款支付节点 | payment_deadline | "回购通知送达后60日内" |
| 逾期回购宽限期 | grace_period | "逾期超过90日" |

### 4. 股权相关节点

| 节点类型 | 提取字段 | 示例 |
|---------|---------|------|
| 股权锁定起始 | lock_start | "自工商变更登记完成之日起" |
| 股权解锁节点 | unlock_dates[] | "每满一年解锁25%" |
| 工商变更期限 | registration_deadline | "签约后30日内完成工商变更" |
| 优先购买权行使期 | preemption_period | "收到通知后30日内" |

### 5. 信息披露节点

| 节点类型 | 提取字段 | 示例 |
|---------|---------|------|
| 月度报告 | monthly_report | "每月15日前提交上月经营简报" |
| 季度报告 | quarterly_report | "每季度结束后30日内提交季度财务报表" |
| 年度报告 | annual_report | "每年4月30日前提交经审计的年度财务报告" |
| 重大事项通知 | major_event_notice | "发生重大事项后3个工作日内书面通知" |

### 6. 其他时间节点

| 节点类型 | 提取字段 | 示例 |
|---------|---------|------|
| 协议生效日 | effective_date | "各方签署并加盖公章之日" |
| 协议终止日 | termination_date | "自生效之日起5年" |
| 争议解决期限 | dispute_deadline | "协商不成30日内提交仲裁" |
| 担保期限 | guarantee_period | "自主债务履行期限届满之日起2年" |

---

## 二、日程联动机制

### 提醒时间配置

> 提醒预设的规范定义见 `assets/clause-config.json` 中 `reminder_presets`。
> 以下为各预设的语义说明：

| 预设 | 提醒时间点 | 说明 |
|------|-----------|------|
| critical（关键节点） | 提前30天、7天、3天、1天、当天 | 涉及资金流转、退出等核心节点 |
| important（重要节点） | 提前7天、3天、1天、当天 | 影响股权结构、法定义务等 |
| regular（常规节点） | 提前3天、1天、当天 | 常规信息披露等 |
| periodic（周期性节点） | 提前3天、当天 | 定期走访等周期性事项 |

### 节点类型与提醒级别映射

| 节点类型 | 默认提醒级别 | 说明 |
|---------|------------|------|
| 投资款支付 | critical | 涉及资金流转，必须提前预警 |
| 对赌到期 | critical | 可能触发补偿，需提前评估 |
| 回购期限 | critical | 涉及退出，必须及时跟进 |
| 股权解锁 | important | 影响股权结构变化 |
| 工商变更 | important | 法定义务，逾期有法律风险 |
| 信息披露 | regular | 常规义务，定期提醒 |
| 协议终止 | important | 需提前评估续约或退出 |
| 担保到期 | important | 涉及担保责任解除 |

### 逾期预警机制

```json
{
  "overdue_rules": {
    "level_1": {
      "days_overdue": 1,
      "color": "orange",
      "action": "推送至责任主体",
      "escalation": false
    },
    "level_2": {
      "days_overdue": 7,
      "color": "red",
      "action": "推送至责任主体及直属上级",
      "escalation": true
    },
    "level_3": {
      "days_overdue": 30,
      "color": "red",
      "action": "推送至责任主体、直属上级及风控人员",
      "escalation": true,
      "additional": "触发风控审查流程"
    }
  }
}
```

### 节点状态管理

> 节点状态的规范定义（含颜色）见 `assets/clause-config.json` 中 `node_statuses`。
> 以下为状态语义说明：

| 状态 | 标识 | 说明 |
|-----|------|------|
| 未到期 | PENDING | 截止日期未到 |
| 即将到期 | UPCOMING | 距截止日期 ≤ 7 天 |
| 已到期 | DUE | 截止日期当天 |
| 逾期 | OVERDUE | 已超过截止日期 |
| 已完成 | COMPLETED | 已确认履约完成 |
| 已取消 | CANCELLED | 条款失效或协商取消 |

---

## 三、五大提醒场景配置

### 场景 1：关键条款到期提醒

```json
{
  "scene": "clause_expiry",
  "triggers": [
    {
      "type": "对赌到期",
      "template": "'{company}'业绩对赌条款将于{days}天后到期，请准备评估对赌完成情况。",
      "preset": "critical",
      "recipients": ["投资经理", "风控人员"]
    },
    {
      "type": "回购期限",
      "template": "'{company}'回购条款将于{days}天后到期，请及时跟进回购意向。",
      "preset": "critical",
      "recipients": ["投资经理", "法务"]
    },
    {
      "type": "投资款支付",
      "template": "'{company}'投资款第{n}期支付节点将于{days}天后到期，请确认资金准备情况。",
      "preset": "critical",
      "recipients": ["投资经理", "财务"]
    }
  ]
}
```

### 场景 2：重要事项提醒

```json
{
  "scene": "important_event",
  "_note": "SKILL.md --types 参数中对应 important_event",
  "triggers": [
    {
      "type": "季度走访",
      "template": "请安排对'{company}'的季度走访和高管访谈，了解最新经营情况。",
      "preset": "periodic",
      "frequency": "quarterly",
      "recipients": ["投资经理"]
    },
    {
      "type": "信息披露",
      "template": "'{company}'的{report_type}提交截止日为{deadline}，请关注提交情况。",
      "preset": "regular",
      "recipients": ["投资经理"]
    },
    {
      "type": "投后管理计划",
      "template": "'{company}'投后管理计划中的'{task}'即将到期，请安排执行。",
      "preset": "important",
      "recipients": ["投资经理"]
    }
  ]
}
```

### 场景 3：风险事项提醒

```json
{
  "scene": "risk_alert",
  "_note": "SKILL.md --types 参数中对应 risk_alert",
  "triggers": [
    {
      "type": "财务指标下滑",
      "template": "'{company}'连续{n}个季度{metric}为负/下滑，请注意潜在的财务风险。",
      "condition": "连续两个季度核心财务指标（现金流、毛利率等）下滑",
      "preset": "critical",
      "recipients": ["投资经理", "风控人员"]
    },
    {
      "type": "非主业项目退出",
      "template": "非主业类行业项目需逐渐退出，请及时关注{projects}项目。",
      "condition": "项目标记为非主业类行业",
      "preset": "important",
      "recipients": ["投资经理", "投资总监"]
    },
    {
      "type": "合规风险",
      "template": "'{company}'涉及{risk_type}合规风险，请及时评估影响。",
      "condition": "监测到行政处罚、司法涉诉、监管处分",
      "preset": "critical",
      "recipients": ["投资经理", "法务", "风控人员"]
    }
  ]
}
```

### 场景 4：退出提醒

```json
{
  "scene": "exit_reminder",
  "_note": "SKILL.md --types 参数中对应 exit_reminder",
  "triggers": [
    {
      "type": "IPO条件达成",
      "template": "'{company}'已符合IPO申报条件，建议评估退出时机。",
      "condition": "企业满足IPO申报核心财务指标",
      "preset": "important",
      "recipients": ["投资经理", "投资总监"]
    },
    {
      "type": "行业并购热潮",
      "template": "'{company}'所在行业近期出现并购活跃信号，建议关注退出窗口。",
      "condition": "行业内季度并购交易数量环比增长>50%",
      "preset": "important",
      "recipients": ["投资经理"]
    },
    {
      "type": "基金到期",
      "template": "基金存续期将于{days}天后到期，请加速推进{company}退出安排。",
      "preset": "critical",
      "recipients": ["投资经理", "投资总监", "风控人员"]
    }
  ]
}
```

### 场景 5：上市公司重大事项

**流程节点参数化配置：** 以下流程节点均默认启用，用户可在交互确认轮次中逐项开启/关闭，
也可调整各节点的提醒级别（critical/important/regular）。

```json
{
  "scene": "major_event",
  "configurable": true,
  "description": "用户可在第2轮确认中选择启用/关闭具体流程节点",
  "triggers": [
    {
      "type": "重大资产重组",
      "nodes": [
        {"name": "停牌申请", "enabled": true, "preset": "critical", "description": "向交易所提交停牌申请"},
        {"name": "董事会决议", "enabled": true, "preset": "critical", "description": "审议重组方案"},
        {"name": "股东大会通知", "enabled": true, "preset": "important", "description": "提前15日发出通知"},
        {"name": "股东大会表决", "enabled": true, "preset": "critical", "description": "表决重组方案"},
        {"name": "监管沟通/审批", "enabled": true, "preset": "critical", "description": "向证监会/交易所提交审批"},
        {"name": "信息披露", "enabled": true, "preset": "critical", "description": "公告日信息披露"},
        {"name": "复牌", "enabled": true, "preset": "important", "description": "审批通过后复牌"}
      ],
      "compliance_check": true,
      "recipients": ["投资经理", "法务", "合规"]
    },
    {
      "type": "关联交易",
      "nodes": [
        {"name": "关联关系认定", "enabled": true, "preset": "important", "description": "确认关联方关系"},
        {"name": "独立董事意见", "enabled": true, "preset": "important", "description": "独立董事发表独立意见"},
        {"name": "董事会审议", "enabled": true, "preset": "critical", "description": "审议关联交易方案"},
        {"name": "股东大会审议", "enabled": true, "preset": "critical", "description": "如需，提交股东大会审议"},
        {"name": "信息披露", "enabled": true, "preset": "critical", "description": "按规定进行信息披露"}
      ],
      "compliance_check": true,
      "recipients": ["投资经理", "法务", "合规"]
    },
    {
      "type": "对外担保",
      "nodes": [
        {"name": "担保事项审议", "enabled": true, "preset": "important", "description": "审议担保事项合理性"},
        {"name": "董事会决议", "enabled": true, "preset": "critical", "description": "审议担保方案"},
        {"name": "股东大会决议", "enabled": true, "preset": "critical", "description": "如需，提交股东大会表决"},
        {"name": "信息披露", "enabled": true, "preset": "critical", "description": "按规定进行信息披露"},
        {"name": "担保合同签署", "enabled": true, "preset": "important", "description": "签署担保合同"}
      ],
      "compliance_check": true,
      "recipients": ["投资经理", "法务", "风控人员"]
    }
  ]
}
```

---

## 四、提醒消息标准格式

### 常规提醒

```
📋 {提醒类型}提醒
━━━━━━━━━━━━━━━━
企业：{被投企业名称}
事项：{具体事项描述}
截止日期：{YYYY-MM-DD}
剩余天数：{N}天
责任人：{投资经理姓名}
关联协议：{协议编号}
建议操作：{具体建议}
```

### 逾期预警

```
🚨 逾期预警
━━━━━━━━━━━━━━━━
企业：{被投企业名称}
事项：{具体事项描述}
截止日期：{YYYY-MM-DD}
逾期天数：{N}天
关联条款：{条款类型} - {条款编号}
责任人：{投资经理姓名}
风险影响：{可能产生的后果}
建议操作：{紧急处理建议}
```

### 风险预警

```
⚠️ 风险事项预警
━━━━━━━━━━━━━━━━
企业：{被投企业名称}
风险类型：{财务风险/合规风险/经营风险}
风险描述：{具体描述}
严重程度：{高/中/低}
关联条款：{可能触发的条款}
监测数据：{支撑风险判断的数据}
建议操作：{处理建议}
```
