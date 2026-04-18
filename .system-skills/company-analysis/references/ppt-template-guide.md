# 投资决策汇报 PPT 模板解读指南

本指南详细解读投资决策汇报 PPT 模板的章节结构、字段要求和渲染规范。

---

## 零、PPT 模板路径统一管理（单一入口）

> ⚠️ **SKILL.md 与 `assets/ppt-template-mapping.md` 不再直接引用 PPT 模板物理文件路径**。所有脚本与 `pptx` skill 调用均通过环境变量 `{PPT_TEMPLATE_PATH}` 访问，该变量由本 §零统一定义。

### 变量定义

| 变量 | 默认值 | 说明 |
|------|-------|------|
| `{PPT_TEMPLATE_PATH}` | `架构文档/skills-prompt/公司分析模板_61854.pptx` | 项目内置的投资决策汇报 PPT 模板（相对于仓库根目录）|

### 路径来源

- 模板由海尔搜索基金投研团队提供，存放于项目仓库 `架构文档/skills-prompt/` 目录
- 文件命名带编号 `_61854`（版本号），未来可被新版本替换
- **若模板升级**：只需在本 §零更新 `{PPT_TEMPLATE_PATH}` 默认值，SKILL.md 与脚本无需修改

### 使用方式（两处引用）

1. **`pptx` skill 的 unpack 调用**：`python .system-skills/pptx/scripts/office/unpack.py {PPT_TEMPLATE_PATH} unpacked/`
2. **模板内容提取（激活技能时一次性）**：`python -m markitdown {PPT_TEMPLATE_PATH}`

> 注：本技能 `scripts/ppt_generator.py` 不直接操作 PPT 模板文件（只产出 `ppt_text_map.json` 和 `equity_*.png` 素材），PPT 渲染交给 `pptx` skill 完成。

### 校验命令

```bash
# 检查模板文件是否存在
test -f "架构文档/skills-prompt/公司分析模板_61854.pptx" && echo "✅ 模板存在" || echo "❌ 模板缺失"

# 提取模板结构（QA 用）
python -m markitdown "架构文档/skills-prompt/公司分析模板_61854.pptx" | head -200
```

---

## 一、模板总览

**模板用途**：投资决策汇报专用模板
**模板路径**：`{PPT_TEMPLATE_PATH}`（见 §零）
**总页数**：10 页（封面 + 目录 + 6 章正文 + 2 附录）
**章节结构**：6 章 + 2 附录

---

## 二、逐页结构解读

### Slide 1：封面页

| 字段 | 示例 | 数据来源 | 必填 |
|------|------|---------|------|
| 标题 | "XXXX 项目投资决策汇报" | 用户输入（阶段 9.0） | ✅ |
| 领域-行业 | "领域-行业：XXX-XXX" | 企业基础画像.所属赛道（阶段 0 推断） | ✅ |
| 汇报人 | "汇报人：XXX" | 用户输入（阶段 9.0） | ✅ |

### Slide 2：目录页

固定目录（AI 自动填充，无需用户确认）：
```
一、为什么买（简述投资 XXX 公司的原因）
二、买什么 - XXX 公司（标的核心的核心分析）
三、怎么买 - XXXXX（投资方案）
四、怎么经营 - XXXXX（经营方案）
五、时间表
六、待决策事项
```

### Slide 3：一、为什么买 — XXX（简述原因）

**对应确认点**：【9.1】
**内容要求**：1 页简述，核心投资逻辑 + 赛道判断 + 海尔协同（若涉及智家）

**字段映射**：
| 字段 | 数据来源 |
|------|---------|
| 投资原因 | AI 整合：行业 + 核心优势 + 海尔协同 |
| 赛道判断 | 企业基础画像.所属赛道 + 行业.核心定位 |
| 标的亮点 | 单维度深度分析.核心优势 |
| 海尔协同 | 未来规划.haier_cooperation_projects |

**AI 生成模板**：
```
核心投资逻辑：{核心逻辑}
赛道判断：{赛道名称} 赛道处于 {行业阶段}，预计 {未来趋势}
标的亮点：{3-5 个核心亮点}
海尔协同：{海尔生态协同点，如有}
```

### Slide 4：二、买什么 — 公司名称（标的核心分析）

**对应确认点**：【9.2】（折叠 6 子项）

**子项清单**：
| 子项 | 对应维度 | 数据来源 |
|------|---------|---------|
| 标的基本信息 | 企业基础画像 + 公司和团队 | `data/unified_dataset.json → company_basic + company_team` |
| 标的业务分析 | 产品业务 + 行业（市占率/竞对） | `product_business + industry + market_operations` |
| 标的核心能力 | 专利与技术 + 人力资源 | `patent_tech + human_resources` |
| 标的财务分析 | 财务数据（5 子维） | `financial_data` 全部 |
| 标的法律分析 | 法务合规（3 子维） | `legal_compliance` 全部 |
| 尽调核心结论 | 风险预警 + 应对建议 | `analysis/risk_warnings.json` |

**AI 生成要点**：
- 每子项 2-4 个要点，数据配图表（折线/饼/柱）
- 必须标注数据来源和时间
- 财务分析需含近 3 年趋势
- 法律分析需逐项列示重大涉诉/处罚

### Slide 5：三、怎么买 — XXXXX（投资方案）

**对应确认点**：【9.3】（折叠 5 子项）

**子项清单**：
| 子项 | 对应维度 | 数据来源 |
|------|---------|---------|
| 投资方案 | 股权与投融资.估值 + 历史 | `equity_funding.funding_history` |
| 经营预测 | 未来规划 + 财务预测 | `future_planning + financial_data.forecast` |
| 对赌目标 | 需用户补充 | 用户输入（阶段 9.3 确认时） |
| 风险控制 | 风险预警 + 应对建议 | `analysis/risk_warnings.json` |
| 股权架构说明 | 股权与投融资.股权结构 | `equity_funding.shareholders` |

**必填字段**：
- 估值、投资金额、交易架构、核心条款
- 财务预测（未来 3-5 年）
- 投入产出、业务发展预测
- 对赌目标、对赌跟投机制
- 风险类型评估、风险控制预案

**备注**（Slide 5 原文）：
> 股权架构要有两部分的内容，一部分展示本次交易的股权架构（附 1），一部分展示业务板块全部公司的架构（附 2），用于领导了解业务板块布局。

### Slide 6：附 1 — 交易股权架构模板

**对应确认点**：【9.4】
**用途**：展示本次交易的股权架构

**必须包含的元素**：
- 集团内部公司（如 A 公司业务板块控股公司）
- 外部公司 / 股东（按持股比例标注）
- 股权收购标的公司
- 持股比例线（如 100% / 60% / 40%）
- 图例：集团内部公司（颜色 A）/ 外部公司或股东（颜色 B）

**AI 生成要点**：
- 调用 `scripts/ppt_generator.py gen-equity-chart --type transaction` 生成 PNG
- 实现：matplotlib 矩形 + 箭头（见 `_draw_box` / `_draw_arrow`）
- 布局：从上到下（控股 → 持股公司 → 标的），连线标注比例

### Slide 7：附 2 — 股权架构模板（完整）

**对应确认点**：【9.5】
**用途**：完整展现业务板块下的公司架构

**必须包含的元素**：
- A 公司（业务板块控股公司）
- 所有 B/C/D/E/F/G 子公司及每个公司的主营业务/定位（销售平台/工厂等）
- 拟新设公司 / 拟注销公司 标记（特殊颜色/边框）
- 持股比例
- 图例：集团内部公司 / 拟新设公司 / 拟注销公司 / 外部公司或股东

**注释（原文）**：
1. 需呈现该业务板块下所有的公司及每个公司的主营业务/定位
2. 新设公司需本着"注销一家才能新设一家"的原则，需标注本板块待注销的公司

### Slide 8：四、怎么经营 — XXXXX（经营方案）

**对应确认点**：【9.6】（折叠 3 子项）

**子项清单**：
| 子项 | 对应维度 | 数据来源 |
|------|---------|---------|
| 目标（战略定位、引领目标等） | 未来规划.strategy_plan | `future_planning` |
| 路径（业务整合方案、关键项目、里程碑计划等） | 未来规划.product_roadmap | `future_planning` |
| 机制（团队分工、关差及短中长激励机制等） | 人力资源.核心团队 + 股权激励 | `human_resources.core_team + equity_funding.stock_incentive` |

### Slide 9：五、时间表

**对应确认点**：【9.7】
**内容**：投资推进时间节点计划

**AI 生成要点**：
- 甘特图或时间轴形式
- 从"立项"到"交割"的关键节点
- 每个节点含：时间、事项、负责方、交付物

**典型节点**：
```
T+0     立项会议
T+1w    启动尽调
T+4w    尽调报告交付
T+6w    投委会审议
T+8w    SPA 签署
T+10w   交割
```

### Slide 10：六、待决策事项

**对应确认点**：【9.8】
**内容**：各项目需领导决策的事项

**模板结构**：
```
项目一：XX 项目
  - XX 事项：请领导同意，XXXXXXX
  - XX 事项：请领导同意，XXXXXXX
  - XX 事项：请领导同意，XXXXXXX

项目二：XX 项目
  - XX 事项：请领导同意，XXXXXXX
  - XX 事项：请领导同意，XXXXXXX
```

**AI 生成要点**：
- 每项决策事项需明确：事由 + 建议 + 影响
- 按重要性排序（投委会决策点靠前）
- 预留用户补充占位

---

## 三、PPT 渲染规范

### 3.1 样式规范

- **封面**：深色背景（`#1E2761` 海尔投资标准深蓝），白色标题文字
- **正文**：白色背景，深灰文字（`#333333`）
- **强调色**：橙色 `#F97316`（风险）/ 绿色 `#22C55E`（优势）/ 蓝色 `#2563EB`（数据）
- **字体**：标题 36pt 加粗（微软雅黑），正文 16-18pt，图注 10-12pt

### 3.2 图表要求

| 图表类型 | 使用场景 | 技术实现 |
|---------|---------|---------|
| 折线图 | 营收/净利润趋势、员工规模、专利申请趋势 | matplotlib |
| 饼图 | 股权结构、岗位占比、产品销售结构 | matplotlib |
| 柱状图 | 专利总量对比、对标分析、招聘趋势 | matplotlib |
| 时间轴 | 投融资历程、公司沿革 | matplotlib + `pptx` skill 插图 |
| 架构图 | 股权架构、组织架构 | matplotlib（本技能 `ppt_generator.py gen-equity-chart`）|
| 地图 | 营收区域分布 | matplotlib + geopandas |
| 雷达图 | 行业对标多维度对比 | matplotlib polar |

### 3.3 字段映射规则

**内容字段替换**：
- `{company_name}` → 企业名称
- `{credit_code}` → 统一社会信用代码
- `{project_title}` → `{company_name} 项目投资决策汇报`
- `{domain}-{industry}` → 领域-行业
- `{author}` → 汇报人
- `{date}` → 报告日期

**数据字段替换**：
- `{revenue_current_year}` → 当年营业收入
- `{revenue_yoy}` → 营业收入同比增速
- `{valuation}` → 最新估值
- `{latest_round}` → 最新融资轮次

**动态内容**：
- `{shareholder_structure}` → 股权结构（动态生成架构图）
- `{financial_chart}` → 财务趋势图（动态生成折线图）

### 3.4 渲染流程（调用 `pptx` skill，本技能不自建 PPT 渲染）

**本技能职责**：只产出素材（文本替换映射 + 股权架构图 PNG）。
**`pptx` skill 职责**：基于模板与素材完成 unpack → 替换 → pack → QA 全流程。

```bash
# 1) 本技能：生成股权架构图 PNG + 文本替换映射 JSON
python scripts/ppt_generator.py gen-equity-chart \
  --data data/unified_dataset.json --type transaction \
  --output dashboard/charts/equity_transaction.png
python scripts/ppt_generator.py gen-equity-chart \
  --data data/unified_dataset.json --type full_panel \
  --output dashboard/charts/equity_full_panel.png
python scripts/ppt_generator.py prepare \
  --data data/unified_dataset.json --benchmark analysis/benchmark.json \
  --risk analysis/risk_warnings.json --user-inputs user_inputs.json \
  --output output/ppt_text_map.json

# 2) pptx skill：unpack → Edit 替换 → 插图 → pack
#    详见 .system-skills/pptx/SKILL.md 与 editing.md
```

---

## 四、合规与质量检查

PPT 生成后，AI 必须执行以下检查（9.O 预览前）：

1. **内容完整度**：6 章 + 2 附录 各页是否都有实质内容（非占位）
2. **数据溯源**：每个数据点/图表标注 `数据来源：XXX（时间戳）`
3. **样式统一**：字体、颜色、间距符合 3.1 样式规范
4. **图表清晰度**：DPI ≥ 150，无文字溢出
5. **股权架构图**：附 1 附 2 两张图都必须生成，不可缺失
6. **数字准确性**：与 `data/unified_dataset.json` 数据源一致
7. **占位符清理**：无 `XXXX` / `XXX` / `Lorem` 等模板原始占位符

**QA 命令**：
```bash
# 提取 PPT 文本检查占位符
python -m markitdown output/{企业}_投资决策汇报_{YYYYMMDD}.pptx | grep -iE "XXXX|Lorem|lorem|{.*}"

# 应返回空，如有匹配必须修复
```

---

## 五、与 MD / Word / PDF 格式的一致性

**核心原则**：同一份报告内容，多格式渲染。

| 格式 | 章节顺序 | 数据一致性 |
|------|---------|-----------|
| MD | 严格对齐 PPT 6 章 + 2 附录 | 源文档，其他格式由此衍生 |
| Word | 同 MD | `docx` skill / `pandoc md → docx` |
| PPT | 6 章 + 2 附录（一页一节或合并）| 从 MD 提取，按本指南字段映射 |
| PDF | 同 MD 或从 PPT 转换 | 二选一 |

**章节顺序强制一致**：
1. 封面
2. 目录
3. 一、为什么买
4. 二、买什么（含 6 子项）
5. 三、怎么买（含 5 子项）
6. 附 1 交易股权架构
7. 附 2 完整股权架构
8. 四、怎么经营（含 3 子项）
9. 五、时间表
10. 六、待决策事项
