---
name: research-report
description: 帮助用户自动生成投资研究报告。当用户需要对某个行业或公司进行深度分析、撰写投研报告时使用此技能。支持数据采集、财务分析、行业对比和报告排版。
license: Apache-2.0 
compatibility: 需要 Python 3.11+ 和 pandas、matplotlib
allowed-tools: Bash(python:*) Read Write Glob Grep
metadata:
  category: research
  tags: 投研,报告,分析 
---

 # 投研报告生成助手

  当用户要求生成投研报告时，严格按以下流程执行。

  ## 第一步：明确需求

  向用户确认以下信息：
  - 研究标的（公司名称/行业）
  - 报告类型：深度研究 / 行业概览 / 财务分析 / 尽调摘要
  - 数据来源：用户提供的文件 或 公开信息

  ## 第二步：数据采集与整理

  1. 读取用户提供的数据文件（支持 CSV/Excel/PDF）
  2. 使用 `scripts/collect_data.py` 进行数据清洗和结构化
  3. 提取关键财务指标：营收、净利润、毛利率、ROE、PE 等

  ## 第三步：分析与建模

  1. 参考 `references/analysis-framework.md` 中的分析框架
  2. 进行同业对比分析（取 3-5 家可比公司）
  3. 使用 `scripts/chart_generator.py` 生成可视化图表

  ## 第四步：报告生成

  按照 `assets/report-template.md` 模板生成完整报告，包含：

  1. **摘要**：核心观点（3-5 句话）
  2. **公司/行业概览**：基本面数据
  3. **财务分析**：关键指标趋势图 + 解读
  4. **竞争格局**：同业对比矩阵
  5. **风险提示**：至少列出 3 个主要风险
  6. **投资建议**：明确给出评级（推荐/中性/回避）

  ## 注意事项

  - 所有数据必须标注来源和时间
  - 财务数据以最近 3 年为基准
  - 图表使用 matplotlib 生成，配色方案参考 assets/chart-style.json
  - 报告长度控制在 3000-5000 字
  - 输出格式为 Markdown，用户可要求导出 PDF