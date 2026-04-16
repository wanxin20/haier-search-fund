# 产业图谱搭建框架

## 一、三级层级标准

```
L1（一级行业）
 └── L2（二级产业环节）
      └── L3（三级细分领域）
```

### 层级定义

| 层级 | 定义 | 划分依据 | 典型数量 |
|------|------|----------|----------|
| L1 | 产业大类 | 行业分类标准（国标/自定义） | 1 个 |
| L2 | 产业链环节 | 价值链位置（上游/中游/下游/支撑层） | 3-8 个 |
| L3 | 细分领域 | 技术路线/应用场景/产品形态 | 每个 L2 下 3-10 个 |

### 常见 L2 划分模式

**按价值链位置：**
- 上游：原材料、核心零部件、基础设施
- 中游：制造/集成、算法/软件、平台/系统
- 下游：终端应用、服务运维、渠道分销
- 支撑层：标准/认证、检测/测试、人才/教育

**按技术栈分层：**
- 基础层：底层技术、核心算法、基础研究
- 平台层：中间件、开发工具、系统集成
- 应用层：行业解决方案、终端产品、服务

## 二、节点属性标准

每个图谱节点必须包含以下标准属性：

### 必填属性

| 属性 | 字段名 | 类型 | 说明 | 示例 |
|------|--------|------|------|------|
| 唯一标识 | `id` | string | 格式：{l1缩写}_{l2缩写}_{l3缩写} | `bci_mfg_electrode` |
| 节点名称 | `name` | string | 中文名称 | "植入式电极" |
| 层级 | `level` | int | 1/2/3 | 3 |
| 父节点ID | `parent_id` | string | 上级节点ID，L1 为 null | `bci_mfg` |
| 节点描述 | `description` | string | 一句话描述该环节/领域 | "脑信号采集的核心硬件" |

### 选填属性（数据可得时填充）

| 属性 | 字段名 | 类型 | 说明 | 示例 |
|------|--------|------|------|------|
| 市场规模 | `market_size` | float | 单位：亿元（人民币） | 12.5 |
| 近3年CAGR | `growth_rate` | float | 百分比 | 0.35 |
| 龙头企业 | `key_players` | list[string] | 前3-5家核心企业 | ["博睿康","NeuroXess"] |
| 技术成熟度 | `tech_maturity` | int | 1-5（1=早期研究，5=成熟商用） | 3 |
| 进口依赖度 | `import_dependency` | float | 0-1（0=完全国产，1=完全进口） | 0.6 |
| 集中度 | `cr5` | float | CR5 百分比 | 0.45 |
| 融资热度 | `funding_heat` | int | 1-5（基于近12个月融资频次） | 4 |
| 政策支持 | `policy_support` | int | 1-5（1=限制，5=强扶持） | 5 |

## 三、图谱 JSON 结构规范

```json
{
  "meta": {
    "industry": "脑机接口",
    "created_at": "2026-03-31",
    "author": "AI 分析师",
    "version": "1.0",
    "node_count": {
      "l1": 1,
      "l2": 4,
      "l3": 15
    }
  },
  "nodes": [
    {
      "id": "bci",
      "name": "脑机接口",
      "level": 1,
      "parent_id": null,
      "description": "通过脑信号采集与解码实现人脑与外部设备直接通信的技术体系",
      "market_size": 150.0,
      "growth_rate": 0.28
    },
    {
      "id": "bci_mfg",
      "name": "制造层",
      "level": 2,
      "parent_id": "bci",
      "description": "脑机接口核心硬件制造环节"
    },
    {
      "id": "bci_mfg_electrode",
      "name": "植入式电极",
      "level": 3,
      "parent_id": "bci_mfg",
      "description": "侵入式脑信号采集的核心传感器件",
      "market_size": 12.5,
      "growth_rate": 0.35,
      "key_players": ["博睿康", "NeuroXess", "Neuralink"],
      "tech_maturity": 3,
      "import_dependency": 0.6
    }
  ],
  "edges": [
    {
      "source": "bci",
      "target": "bci_mfg",
      "relation": "contains"
    },
    {
      "source": "bci_mfg",
      "target": "bci_mfg_electrode",
      "relation": "contains"
    }
  ]
}
```

## 四、重点关注领域预置框架

以下领域已预置 L1-L2 骨架，使用时按需展开 L3：

### 1. 具身智能
- L2：感知层、决策层、执行层、系统集成、应用场景

### 2. 脑机接口
- L2：制造层（硬件）、算法层（信号处理）、应用层（医疗/消费）、支撑层（标准/伦理）

### 3. 低空经济
- L2：飞行器制造、动力系统、飞控与导航、空域管理、运营服务、基础设施

### 4. 新材料
- L2：金属材料、高分子材料、无机非金属材料、复合材料、功能材料

### 5. 新能源
- L2：光伏、风电、储能、智能电网、充换电基础设施

### 6. 氢能和核聚变能
- L2：制氢、储运、加注、燃料电池、核聚变装置、等离子体控制

### 7. 大健康
- L2：创新药、医疗器械、基因治疗、数字医疗、健康管理、康复养老

## 五、语义意图解析与图谱查询

### 语义化激活入口

产业图谱作为"数据基座"，通过 LLM 构建语义化交互层，解决复杂图谱"检索门槛高、信息噪音大、逻辑难以直观理解"的痛点。

### 意图解析流程

1. **自然语言理解**：接收用户非标投资需求（如"寻找某新兴赛道中具备国产替代潜力的关键环节"）
2. **要素识别**：提取行业领域、逻辑关系（上下游/竞争/替代）、约束条件（国产替代/政策支持）
3. **图谱映射**：将语义要素自动映射至底层产业图谱的标准化节点与关系类型
4. **视图生成**：根据查询意图选择最合适的可视化形式（树状图/热力图/链条图）

### 常见查询模式

| 查询意图 | 映射方式 | 输出形式 |
|----------|----------|----------|
| "XX 赛道全景" | 查询 L1 下全部 L2/L3 节点 | 树状图 |
| "哪些环节国产化率低" | 筛选 import_dependency > 0.6 的 L3 节点 | 热力图(进口依赖度) |
| "融资最活跃的环节" | 按 funding_heat 排序 L3 节点 | 热力图(融资热度) |
| "XX 的上下游关系" | 基于图谱 edges 遍历关联节点 | 链条图 |
| "技术壁垒最高的细分" | 筛选 tech_maturity ≥ 4 的 L3 节点 | 表格 + 排序 |

## 六、图谱质量校验规则

构建完成后，需通过以下校验：

1. **层级完整性**：每个 L2 节点至少有 2 个 L3 子节点
2. **ID 唯一性**：所有节点 ID 不重复
3. **父子关系**：所有 parent_id 指向有效的上级节点
4. **属性完整度**：L3 节点的必填属性覆盖率 ≥ 80%
5. **数据合理性**：市场规模 > 0、增长率在 [-0.5, 5.0] 区间内、技术成熟度 1-5

## 七、图谱可视化规范（chain.md 强制）

产业链条图是报告 2.2 章节的核心视觉产物，采用**图 + 表双轨**：

- **图（Mermaid）**：直觉传达层级结构与关键标签
- **表（Markdown）**：紧跟图后，提供精确数据 + 溯源链接

### 7.1 Mermaid 骨架（subgraph 分组）

```mermaid
graph LR
  classDef l1 fill:#1a365d,color:#fff,stroke-width:3px,font-size:18px
  classDef l2 fill:#2563eb,color:#fff,stroke-width:2px
  classDef excellent  fill:#22c55e,stroke:#0a5c2a,color:#fff
  classDef good       fill:#84cc16,stroke:#456309,color:#fff
  classDef subhealthy fill:#f59e0b,stroke:#7a4a00,color:#fff
  classDef unhealthy  fill:#dc2626,stroke:#7a1a1a,color:#fff

  ROOT["{L1图标} {L1名称}"]:::l1

  subgraph L2A [ {L2图标} {L2-A名称} ]
    direction TB
    N1["{L3图标} <b>{L3名称}</b><br/>{热度图标} {金额}亿 · {事件数}起 · {亮点?}<br/>🏢 {龙头1} · {龙头2}<br/>{风险/ESG 标签?}"]:::excellent
    N2["..."]:::subhealthy
  end

  subgraph L2B [ {L2图标} {L2-B名称} ]
    direction TB
    N3["..."]:::good
  end

  ROOT --> L2A --> N1
  L2A --> N2
  ROOT --> L2B --> N3

  subgraph LEG [图例]
    direction LR
    LG1[🟢 优质 90-100]:::excellent
    LG2[🟡 良好 70-89]:::good
    LG3[🟠 亚健康 50-69]:::subhealthy
    LG4[🔴 不健康 0-49]:::unhealthy
  end
```

### 7.2 节点标签 4 行格式（强制）

```
Row 1: {L3 行业图标} <b>{L3 名称}</b>
Row 2: {融资热度图标} {金额}亿 · {事件数}起 · {亮点标签?}
Row 3: 🏢 {龙头1} · {龙头2}   ←（无 → 填"—"）
Row 4: {⚠️/🚨/🌱 风险或 ESG 标签?}   ←（按需，可省略）
```

### 7.3 图标语义规范

| 维度 | 图标 | 含义 | 触发条件 |
|------|------|------|---------|
| **融资热度** | 🔥 | TOP 20% 活跃 | `funding_heat ≥ 4` 或金额排名前 20% |
| | 💰 | 中等活跃 | 有融资但非头部 |
| | 📉 | 冷淡 / 无新增 | 近窗口期 0 起 或金额 < 行业均值 30% |
| **风险 / 合规** | 🚨 | 卡脖子 / 国产替代 | `import_dependency > 0.6` |
| | ⚠️ | 薄弱环节 / 未验证 | 健康度 ≤ 亚健康 且商业化未成熟 |
| | 🌱 | ESG / 智家重点 | 涉及绿色家电 / 碳足迹 / 循环经济 |
| **L1 / L2 前缀**（按行业选用）| 🧬 生物/医疗 · 🧠 算法/软件 · 🏭 制造/硬件 · 📡 传感/硬件 · ⚡ 能源/新材料 · 🤖 具身智能/机器人 · 🚁 低空经济 · ⚕️ 医疗康复 · 🏥 医院/应用 · 🎮 消费级 · 🏢 企业/机构 | | 可按 L1 领域扩展 |
| **亮点标签**（Row 2 尾部）| "Q1 峰值" · "CVC 入场" · "政策加持" · "首个 B 轮" · "并购整合" | | AI 基于 hotspots.signals 提取 |

### 7.4 硬要求

1. **图例必出**：`subgraph LEG [图例]` 四档颜色不可省略（首次阅读者定位依据）
2. **L2 分组必 subgraph**：不得平铺所有 L3 到同一层级（失去产业链结构感）
3. **classDef 色值**统一引用：`excellent #22c55e / good #84cc16 / subhealthy #f59e0b / unhealthy #dc2626`（与 `assets/graph-config.json.health_colors` 对齐）
4. **无挂链龙头**填"—"，禁止留空（视觉留空=数据缺失，破坏对齐）
5. **图后紧跟对照表**（见 `assets/industry-report-template.md` 2.2 节表结构），图给直觉、表给精确，缺一不可

### 7.5 渲染降级策略（解决 Mermaid 跨平台兼容问题）

**问题**：PPTX / Word / 多数企业 wiki / 未装插件的 VS Code 不支持 Mermaid，会暴露原始代码。

**三级产物**（缺一不可）：

| 优先级 | 产物 | 用途 | 兼容环境 |
|--------|------|------|----------|
| P1 | `visuals/chain.png` | 报告主显示 | ✅ 全部环境（PPTX/Word/MD/Web）|
| P2 | `visuals/chain.md` | 源码备份 + 可编辑 | ✅ GitHub MD / VS Code+插件 |
| P3 | `visuals/chain_ascii.md` | 终极兜底文本视图 | ✅ 任何文本环境（含纯文本终端）|

**渲染流程**（按顺序执行）：

```bash
# 步骤 1：AI 生成 Mermaid 源码到 chain.md
#         （含 classDef 着色 + 节点 4 行标签 + 图例）

# 步骤 2：调 mmdc 渲染为 PNG（推荐用 npx，无需全局安装）
npx -p @mermaid-js/mermaid-cli mmdc \
    -i visuals/chain.md \
    -o visuals/chain.png \
    -b transparent \
    -w 1600

# 备用：若 mmdc 全局已装，直接用 mmdc -i ... -o ...
# 备用：若 npx 不可用，降级到方案 B 仅输出 ASCII 视图

# 步骤 3：同时生成 ASCII 兜底视图（结构化树）
#         AI 基于 graph.json 直接生成 chain_ascii.md
```

**ASCII 兜底视图模板**（`visuals/chain_ascii.md`）：

```
🧬 {L1 名称}
├─ 🏭 {L2-A 名称}
│  ├─ 🟢 {L3-1 名称}    {金额}亿 / CAGR {x}% / 龙头：{企业1}·{企业2}
│  ├─ 🟢 {L3-2 名称}    {金额}亿 / CAGR {x}% / 龙头：{企业1}·{企业2}
│  ├─ 🟠 {L3-3 名称}    {金额}亿 / CAGR {x}% / 龙头：—
│  └─ 🔴 {L3-N 名称}    ⚠️ 卡脖子 / 进口依赖 80%
├─ 🧠 {L2-B 名称}
│  └─ ...
└─ 🏥 {L2-C 名称}
   └─ ...

颜色图例：🟢 优质(90+) · 🟡 良好(70-89) · 🟠 亚健康(50-69) · 🔴 不健康(<50)
```

ASCII 兜底**强制要求**：
- 用 Box Drawing 字符 `├ │ └ ─` 体现层级
- 健康度用 `🟢🟡🟠🔴` emoji 替代颜色
- 每行节点跟一行简要数据（金额 / CAGR / 龙头 / 标签）
- 末尾必含图例

**报告引用规范**（见 `assets/industry-report-template.md` 2.2.A）：

```markdown
#### 2.2.A 产业三级图谱

![{行业} 产业三级图谱](visuals/chain.png)

> 💡 若上图无法显示，请查看下方 ASCII 视图或 Mermaid 源码：

<details>
<summary>📋 ASCII 文本视图（兜底）</summary>

```
{visuals/chain_ascii.md 内容}
```

</details>

<details>
<summary>📄 Mermaid 源码（可编辑）</summary>

```mermaid
{visuals/chain.md 内容}
```

</details>
```
