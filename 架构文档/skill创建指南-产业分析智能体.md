# Skill 创建指南 — 产业分析智能体

> 本指南面向操作人员，说明如何基于需求文档创建一个完整的 Skill（以"产业分析智能体"为实例）。

---

## 一、Skill 整体结构

每个 Skill 是 `.system-skills/` 下的一个独立目录，包含以下标准文件结构：

```
.system-skills/{skill-name}/
├── SKILL.md                          # 核心文件：技能定义与工作流（必需）
├── assets/                           # 模板与配置文件
│   ├── {xxx}-template.md             #   报告输出模板
│   ├── {xxx}-config.json             #   样式/参数配置
│   └── ...
├── references/                       # 参考框架与规则文档
│   ├── {xxx}-framework.md            #   分析框架/方法论
│   ├── {xxx}-guide.md                #   操作指南
│   └── ...
└── scripts/                          # Python 脚本（数据处理/可视化）
    ├── {xxx}.py
    └── ...
```

### 目录命名规范

- Skill 目录名：**小写英文 + 连字符**，如 `industry-analysis`、`research-report`
- 文件名：**小写英文 + 连字符/下划线**，Python 文件用下划线（`graph_builder.py`），Markdown/JSON 用连字符（`industry-report-template.md`）

---

## 二、SKILL.md 编写规范（核心文件）

SKILL.md 是 Skill 的入口文件，AI 通过读取此文件来理解技能的能力与执行流程。

### 2.1 Frontmatter（元数据头）

文件开头必须包含 YAML frontmatter，格式如下：

```yaml
---
name: industry-analysis                    # 技能唯一标识（与目录名一致）
description: >-                            # 一段话描述技能用途（触发匹配用）
  产业分析智能体 — 支持产业图谱搭建（一级-二级-三级层级）、
  多维可视化、交易热点AI分析、健康度量化评价与预警、
  薄弱环节识别与投资方向参考，输出标准化产业分析报告。
license: Apache-2.0                        # 许可证
compatibility: Python 3.11+ (matplotlib, numpy)   # 运行环境要求
allowed-tools: Bash(python:*) Read Write Glob Grep WebSearch WebFetch  # 允许使用的工具
metadata:
  category: research                       # 分类（research/screening/analysis 等）
  tags: 产业分析, 产业图谱, 投研, 热点挖掘, 健康度评价   # 标签（逗号分隔）
---
```

**各字段说明：**

| 字段 | 必填 | 说明 |
|------|------|------|
| `name` | 是 | 技能唯一标识，与目录名保持一致 |
| `description` | 是 | 详细描述技能能力，AI 用此匹配用户意图，越具体越好 |
| `license` | 是 | 许可证类型 |
| `compatibility` | 是 | Python 版本及依赖库要求 |
| `allowed-tools` | 是 | 该技能可调用的工具列表，用空格分隔 |
| `metadata.category` | 是 | 技能分类 |
| `metadata.tags` | 是 | 搜索标签，逗号分隔 |

### 2.2 正文结构

Frontmatter 之后是 Markdown 正文，需包含以下章节：

#### (1) 标题与概述

```markdown
# 产业分析智能体

## 概述

以投资行业一级-二级-三级层级架构的产业图谱为数据基座，通过 LLM 构建语义化的交互层...

**重点关注领域：** 具身智能、脑机接口、低空经济、新材料、新能源、氢能和核聚变能、大健康
```

- 概述用 2-3 句话说明技能的核心价值定位
- 列出重点关注领域/约束条件（如有）

#### (2) 核心能力清单

```markdown
## 核心能力

1. **产业图谱层级配置与结构化搭建** — 一句话描述
2. **多维度产业链图谱可视化绘制** — 一句话描述
3. **产业交易热点挖掘与成因AI分析** — 一句话描述
4. **细分产业健康程度量化评价与预警** — 一句话描述
```

- 直接对应需求文档的"核心能力"部分
- 每项用 **粗体名称** + 短破折号 + 一句话描述

#### (3) 工作流（最关键部分）

工作流定义了 AI 执行任务的具体步骤，是 SKILL.md 最核心的内容。

**编写原则：**

- 按 `### 步骤 N：标题` 格式编号
- 每个步骤包含：执行流程（操作清单）、脚本调用示例、输出示例
- 步骤之间保持清晰的先后顺序
- 涉及外部引用时指向 `references/` 或 `assets/` 中的文件

**步骤模板：**

```markdown
### 步骤 N：步骤名称

参考 `references/xxx-framework.md` 中的分析框架。

**执行流程：**

1. 第一个操作（说明输入/来源）
2. 第二个操作（说明处理逻辑）
3. 调用 `scripts/xxx.py` 进行 XX 处理
4. 输出结果（说明格式与存储位置）

\```bash
# 脚本调用示例
python scripts/xxx.py --input data.json --output result.json
\```

**输出示例：**

> "已完成 {行业} 产业图谱搭建，包含 L2 环节 {n} 个，L3 细分 {m} 个。"
```

**产业分析智能体的完整步骤链路：**

| 步骤 | 名称 | 主要操作 | 依赖文件 |
|------|------|----------|----------|
| 1 | 需求解析与意图识别 | 解析用户输入，确认分析类型 | — |
| 2 | 产业图谱搭建 | 构建 L1→L2→L3 层级架构 | `references/industry-graph-framework.md`、`scripts/graph_builder.py` |
| 3 | 核心企业标注与数据关联 | 关联企业与市场数据 | 外部数据源 |
| 4 | 交易热点挖掘与成因分析 | 识别热点并分析成因 | `references/transaction-analysis-guide.md` |
| 5 | 健康度量化评价与预警 | 六维度评分与五级分级 | `references/health-evaluation-model.md`、`scripts/health_scorer.py` |
| 6 | 薄弱环节识别与投资方向 | 识别弱点、机会排序 | 步骤 2-5 的综合结果 |
| 7 | 报告生成与导出 | 汇总输出报告与图表 | `assets/industry-report-template.md`、`scripts/heatmap_generator.py` |

#### (4) 多轮对话支持

```markdown
## 多轮对话支持

| 用户指令示例         | 系统响应                         |
| -------------------- | -------------------------------- |
| "补充 XX 环节的分析" | 在现有图谱基础上扩展指定环节     |
| "上传补充报告"       | 提取报告数据，整合至图谱与评分中 |
| "导出当前分析报告"   | 触发步骤 7 报告生成              |
```

- 列出常见的追加指令及对应响应，展示技能的增量交互能力

#### (5) 注意事项

```markdown
## 重要注意事项

1. **数据溯源**：所有输出数据必须标注来源和时间戳
2. **ESG 不可跳过**：健康度评价必须包含 ESG 维度
3. **合规预警内嵌**：交易分析自动关联反垄断 + 数据安全法规
4. **用户数据优先**：用户上传数据与外部数据冲突时以用户为准
```

- 列出 AI 执行时必须遵守的硬性约束

---

## 三、References（参考文档）编写

放在 `references/` 目录下，为工作流各步骤提供详细的方法论和规则。

### 3.1 产业分析智能体需要的 references

| 文件 | 用途 | 核心内容 |
|------|------|----------|
| `industry-graph-framework.md` | 图谱搭建规范 | 三级层级标准、节点属性定义、JSON 结构规范、质量校验规则 |
| `health-evaluation-model.md` | 健康度评价模型 | 六大维度定义与权重、评分标准细则、五级分级表、预警机制 |
| `transaction-analysis-guide.md` | 交易分析方法论 | 热点识别维度、语义分析模板、信号分类标准、合规风险清单 |

### 3.2 编写要点

- **结构化表格优先**：评分标准、维度定义等用表格而非纯文字
- **可量化**：尽量给出具体数值范围和评分区间（如 `>30%(25分) / 20-30%(20分)`）
- **层次清晰**：用 `## 一/二/三` 分区，每区聚焦一个主题
- **包含示例**：给出 JSON 结构示例、评分示例等具体范例

**示例 — 健康度维度定义格式：**

```markdown
### 维度 1：市场规模与增速（权重 20%）

| 评分项 | 满分 | 评分标准 |
|--------|------|----------|
| 当前市场规模 | 25 | >500亿(25) / 100-500亿(20) / 30-100亿(15) / 10-30亿(10) / <10亿(5) |
| 近3年 CAGR | 25 | >30%(25) / 20-30%(20) / 10-20%(15) / 5-10%(10) / <5%(5) |
```

---

## 四、Assets（资产文件）编写

放在 `assets/` 目录下，包含报告模板和配置文件。

### 4.1 报告模板（Markdown 格式）

报告模板使用 `{placeholder}` 占位符标记需要填充的内容。

**编写要点：**

- 每个章节用 `## 一/二/三` 编号
- 数据展示用表格，占位符标明字段名
- 插图位置用注释标记：`<!-- 插入树状图：tree.png -->`
- 模板末尾包含：数据来源、生成时间、免责声明

**产业分析报告模板的章节结构：**

```
一、核心观点          — 3-5句话概括
二、产业图谱          — 层级架构表 + 核心企业分布表
三、交易热点分析      — 投融资概览 + 热点成因 + 高价值信号 + 合规风险
四、健康度评价        — 综合评分 + 六维度评分卡 + 风险预警
五、产业链薄弱环节    — 结构性弱点 + 国产替代机会 + 企业定位分析
六、投资建议          — 推荐方向排序 + 风险提示
```

### 4.2 配置文件（JSON 格式）

配置文件控制可视化样式、评分参数等。

**产业分析的 graph-config.json 包含：**

```json
{
  "graph_style": {
    "color_scheme": {
      "l1_color": "#1a365d",     // 一级节点颜色
      "l2_color": "#2563eb",     // 二级节点颜色
      "l3_color": "#60a5fa",     // 三级节点颜色
      "highlight_color": "#dc2626",  // 高亮色（热点/风险）
      "healthy_color": "#22c55e"     // 健康色
    },
    "font": { "family": "SimHei", "title_size": 16 },
    "figure": { "tree_size": [16, 12], "heatmap_size": [14, 10], "dpi": 150 }
  },
  "health_colors": {
    "level_1_excellent": "#22c55e",
    "level_5_high_risk": "#dc2626"
  }
}
```

---

## 五、Scripts（Python 脚本）编写

放在 `scripts/` 目录下，处理数据计算和可视化生成。

### 5.1 产业分析智能体需要的脚本

| 脚本 | 功能 | 输入 | 输出 |
|------|------|------|------|
| `graph_builder.py` | 构建/导入/校验产业图谱 | 行业名称 或 CSV/JSON 文件 | `graph.json` |
| `health_scorer.py` | 计算六维度健康度评分 | 维度数据 JSON | `scorecard.json` |
| `heatmap_generator.py` | 生成热力图和树状图 | `graph.json` + 指标名 | PNG 图片文件 |

### 5.2 脚本编写要点

- **CLI 接口**：每个脚本提供 `argparse` 命令行参数，支持 `--input`、`--output` 等标准参数
- **子命令模式**：一个脚本可支持多个子命令（如 `graph_builder.py build/import/validate`）
- **中文注释**：函数 docstring 和关键逻辑使用中文注释
- **错误提示**：输出中文错误信息
- **配置读取**：从 `assets/` 下的 JSON 配置文件读取样式参数

**脚本调用示例：**

```bash
# 构建图谱
python scripts/graph_builder.py build --industry "脑机接口" --output graph.json

# 计算健康度
python scripts/health_scorer.py --data dimensions.json --output scorecard.json

# 生成热力图
python scripts/heatmap_generator.py heatmap --data graph.json --metric market_size --output heatmap.png

# 生成树状图
python scripts/heatmap_generator.py tree --data graph.json --output tree.png
```

---

## 六、从需求文档到 Skill 的映射规则

以 `1-产业分析智能体.txt` 为例，说明如何将需求文档各部分映射到 Skill 结构：

| 需求文档章节 | 映射到 Skill 的位置 | 处理方式 |
|-------------|---------------------|----------|
| 2.1.1 核心能力 | `SKILL.md` → `## 核心能力` | 直接转写为编号列表 |
| 2.1.2 应用场景 | `SKILL.md` → `## 多轮对话支持` + 工作流中的交互示例 | 提取典型指令 → 系统响应对 |
| 2.1.3 目标和成果物 | `SKILL.md` → `## 概述` + 报告模板 | 成果物决定模板结构 |
| 2.1.4 功能概述（框架/约束） | `SKILL.md` → `## 重要注意事项` + references | ESG/合规等硬约束写入注意事项 |
| 2.1.5 功能详情 | `SKILL.md` → `## 工作流` 各步骤 | 每个功能模块 → 一个步骤 |
| 行业分析模板引用 | `assets/industry-report-template.md` | 按模板 PPT 结构转写为 Markdown |
| 重点关注领域 | `references/industry-graph-framework.md` | 预置 L1-L2 骨架 |
| 六大维度/五级分级 | `references/health-evaluation-model.md` | 完整的评分标准表 |

---

## 七、创建新 Skill 的完整操作步骤

### Step 1：创建目录结构

```bash
mkdir -p .system-skills/{skill-name}/assets
mkdir -p .system-skills/{skill-name}/references
mkdir -p .system-skills/{skill-name}/scripts
```

### Step 2：编写 SKILL.md

按第二章的规范，依次编写：
1. Frontmatter（元数据）
2. 概述与核心能力
3. 工作流（步骤 1 → 步骤 N）
4. 多轮对话支持表
5. 注意事项

### Step 3：编写 references

为工作流中引用的方法论、评分模型、分析框架各创建一个 `.md` 文件。

### Step 4：编写 assets

1. 创建报告输出模板（`.md`），使用占位符
2. 创建配置文件（`.json`），定义样式参数
3. 如有评分模板等，单独创建

### Step 5：编写 scripts

为需要计算或可视化的功能编写 Python 脚本，确保：
- 提供 CLI 接口
- 脚本间解耦，可独立运行
- 依赖库记录在 `compatibility` 字段中

### Step 6：验证

- [ ] SKILL.md frontmatter 字段完整
- [ ] 工作流步骤中引用的文件路径都存在
- [ ] 脚本可独立运行 `python scripts/xxx.py --help`
- [ ] 报告模板占位符与工作流输出对应
- [ ] references 中的评分标准、框架定义完整
- [ ] 注意事项覆盖了需求文档中的所有硬约束（ESG、合规等）

---

## 八、常见问题

**Q: description 怎么写效果最好？**
A: 尽量包含用户可能使用的关键词，如"产业图谱""健康度评价""交易热点"。AI 通过 description 匹配用户意图，越具体触发越精准。

**Q: 工作流步骤是否需要覆盖需求文档的所有场景？**
A: 是的。需求文档的"应用场景"和"功能详情"中的每个独立功能模块都应对应一个工作流步骤。

**Q: 参考模板（如 PPT 行业分析模板）怎么处理？**
A: 将 PPT 的章节结构转写为 Markdown 报告模板，放在 `assets/` 下。PPT 中的图表部分用脚本生成替代。

**Q: allowed-tools 怎么确定？**
A: 根据工作流实际需要：
- 需要运行 Python → `Bash(python:*)`
- 需要读写文件 → `Read Write`
- 需要搜索文件 → `Glob Grep`
- 需要联网查询 → `WebSearch WebFetch`

**Q: 多个 Skill 之间可以互相引用吗？**
A: 不直接引用，但可以在 SKILL.md 中说明与其他技能的协作关系（如"完成产业分析后，可使用 investment-screening 技能进行标的筛选"）。
