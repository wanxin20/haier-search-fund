/** SKILL.md 创建指南内容 — 精简自 架构文档/SKILL.md创建指南.md */
export const SKILL_GUIDE = `# SKILL.md 创建指南

## 一、Skill 是什么

Skill（技能）是 AI 智能体的一个独立能力单元。每个 Skill 以标准化的目录结构存放，包含：

- **SKILL.md** — 技能入口文件，定义"我是谁、我能做什么、我怎么做"
- **references/** — 方法论、规则、框架等参考文档
- **assets/** — 报告模板、配置文件
- **scripts/** — Python 脚本

## 二、SKILL.md 结构

SKILL.md 由两部分组成：**Frontmatter（元数据）** 和 **Markdown 正文**。

### Frontmatter（元数据头）

\`\`\`yaml
---
name: my-skill-name
description: >-
  一段话描述技能的完整能力范围。这段文字直接决定 AI
  能否正确匹配用户意图，应包含所有关键功能词。
license: Apache-2.0
compatibility: Python 3.11+ (依赖库)
allowed-tools: Bash(python:*) Read Write Glob Grep WebSearch WebFetch
metadata:
  category: research
  tags: 标签1, 标签2
---
\`\`\`

| 字段 | 必填 | 说明 |
|------|------|------|
| \`name\` | 是 | 技能唯一标识，与目录名一致 |
| \`description\` | 是 | 触发匹配的核心依据，包含用户可能使用的关键词 |
| \`allowed-tools\` | 是 | 空格分隔：Bash(python:*) Read Write Glob Grep WebSearch WebFetch |
| \`metadata.category\` | 否 | 分类：research / finance / screening 等 |
| \`metadata.tags\` | 否 | 逗号分隔的搜索标签 |

### 正文结构（4 个固定章节）

\`\`\`
# {技能名称}
## 概述              ← 定位与核心能力列表
## 核心能力 / 工作流  ← 步骤化流程（最核心）
## 多轮对话支持       ← 交互能力
## 重要注意事项       ← 硬约束
\`\`\`

## 三、工作流编写要点

工作流是 SKILL.md 最核心的部分。按 \`### 步骤 N：{标题}\` 格式编号。

**7 条规则：**

1. **第一步永远是需求确认** — 解析用户输入，模糊时主动确认
2. **每步只做一件事** — 一个步骤对应一个功能模块
3. **引用而非内联** — 详细规则放 references，步骤里写"参考 \`references/xxx.md\`"
4. **给出脚本调用示例** — 用 bash 代码块展示完整命令
5. **给出输出示例** — 用引用块展示 AI 反馈话术
6. **说明输入输出** — 每步明确来源和去向
7. **最后一步是输出** — 汇总结果，按模板生成交付物

**步骤模板：**

\`\`\`markdown
### 步骤 N：{步骤名称}

参考 \\\`references/{xxx}.md\\\` 中的{什么规则}。

**执行流程：**

1. {操作 — 输入来源}
2. {操作 — 处理逻辑}
3. 调用 \\\`scripts/{xxx}.py\\\` 进行{处理}
4. {输出 — 格式与存储}

**输出示例：**

> "已完成 {XX} 处理：{关键数据点}。"
\`\`\`

## 四、目录结构

\`\`\`
.system-skills/{skill-name}/
├── SKILL.md              # [必需] 技能定义与工作流
├── assets/               # [必需] 模板与配置
│   ├── {功能}-template.md
│   └── {功能}-config.json
├── references/           # [必需] 参考文档
│   ├── {主题}-framework.md
│   └── {主题}-rules.md
└── scripts/              # [按需] Python 脚本
    └── {功能}.py
\`\`\`

## 五、验证清单

- [ ] Frontmatter 所有必填字段已填写
- [ ] \`name\` 与目录名一致
- [ ] \`description\` 包含所有核心功能关键词
- [ ] \`allowed-tools\` 覆盖工作流需要的所有工具
- [ ] 工作流第一步是需求确认，最后一步是结果输出
- [ ] 每个步骤引用的文件路径都真实存在
- [ ] 脚本调用示例的参数与脚本实际参数一致
`;
