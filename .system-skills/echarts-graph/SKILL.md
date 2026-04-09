---
name: echarts-graph
description: ECharts 关系图可视化 — 将结构化数据（节点+边）渲染为交互式关系图。支持产业图谱、股权穿透、组织架构、投资链路、竞争格局、供应链关系、技术依赖、人物关系网络等场景。输出 ECharts graph option JSON，由前端实时渲染，支持节点拖拽、缩放漫游、悬停详情、PNG 导出。
license: Apache-2.0
compatibility: 无外部依赖（纯 JSON 输出，前端 ECharts 渲染）
allowed-tools: Read Write WebSearch WebFetch
metadata:
  category: visualization
  tags: 关系图, 产业图谱, 股权穿透, 组织架构, 网络图, 可视化, ECharts
---

# ECharts 关系图可视化

## 概述

将结构化关系数据转化为交互式图可视化，帮助投资人员直观理解实体间的关联关系。
通过构造 ECharts graph option JSON 并以 `_artifact` 信封输出，前端自动渲染为
可交互的关系图（拖拽节点、缩放漫游、悬停查看详情、导出 PNG）。

**核心能力：**

1. **多场景关系图构建** — 产业图谱、股权穿透、组织架构、投资链路、供应链、竞争格局
2. **多种布局自动选择** — 力导向（通用关系网络）、环形（对等节点）、树形层级（上下游/组织）
3. **智能样式映射** — 根据节点类型/权重自动映射颜色、大小、边粗细
4. **标准化输出** — 输出符合前端 artifact 协议的 JSON，零额外开发

## 工作流

### 步骤 1：需求解析与确认

解析用户自然语言输入，识别以下关键要素：

- **图谱类型**：产业图谱 / 股权关系 / 组织架构 / 投资链路 / 供应链 / 竞争格局 / 自定义
- **目标实体**：行业名称、公司名称、人物等核心主体
- **层级深度**：展示几层关系（默认 2-3 层）
- **数据来源**：用户上传文件 / 联网搜索 / 对话上下文中已有数据
- **侧重维度**：规模、资金流向、技术路线、竞争关系等

若用户指令模糊，主动确认：

> "请确认：
>
> 1. 您希望展示哪种关系图？（产业图谱 / 股权穿透 / 组织架构 / 其他）
> 2. 核心主体是什么？（如：具身智能产业链）
> 3. 需要展示到第几层级？（默认 3 层）"

### 步骤 2：数据采集与结构化

根据数据来源获取原始数据，转化为节点（nodes）和边（edges）结构。

**执行流程：**

1. 若用户上传了文件（CSV/JSON/Excel），读取并解析实体与关系
2. 若需联网，使用 WebSearch 采集目标实体的关联信息
3. 将原始数据整理为标准节点列表和边列表：
   - 节点：`{ name, category, value, description }`
   - 边：`{ source, target, label, value }`
4. 去重、合并同名节点，校验边的 source/target 均有对应节点

**输出示例：**

> "已整理 {行业} 产业图谱数据：{n} 个实体节点，{m} 条关联关系。"

### 步骤 3：布局与样式选择

参考 `references/echarts-graph-guide.md` 中的布局选型指南与样式配置规范。
参考 `assets/graph-config.json` 中的预设配色方案与节点样式。

**布局自动选型规则：**

| 场景 | 推荐布局 | 理由 |
|------|----------|------|
| 通用关系网络（股权、投资、人物关系） | `force`（力导向） | 自动聚类，节点可拖拽 |
| 产业链上下游、组织架构 | 自定义坐标 + `none` 布局 | 体现层级关系 |
| 对等节点对比（竞争格局、同行分析） | `circular`（环形） | 突出节点间的两两关系 |

**样式映射规则：**

- 节点大小（`symbolSize`）：按 value 字段映射，范围 30-80
- 节点颜色：按 category 字段从 `graph-config.json` 的配色方案中取色
- 边粗细（`lineStyle.width`）：按关系强度/金额映射，范围 1-5
- 边标签（`edgeLabel`）：显示关系类型（如"投资"、"供应"、"控股 51%"）

### 步骤 4：构造 ECharts Option 并输出

参考 `references/echarts-graph-guide.md` 中的完整 option 结构规范。

**执行流程：**

1. 按步骤 3 选定的布局和样式，组装完整的 ECharts option JSON
2. 确保包含以下必要配置：
   - `tooltip` — 悬停显示节点/边详情
   - `legend` — 节点分类图例
   - `series[0].roam: true` — 启用缩放漫游
   - `series[0].draggable: true` — 启用节点拖拽
   - `series[0].label.show: true` — 显示节点名称
   - `series[0].edgeLabel.show: true` — 显示边标签（如有）
3. 以 `_artifact` 信封格式输出，并指定 `height`（关系图建议 500-600）

**输出格式（严格遵守）：**

输出一个 JSON 代码块，内容如下：

```json
{
  "_artifact": "echarts",
  "height": 500,
  "option": {
    "title": { "text": "图谱标题", "left": "center", "textStyle": { "color": "#e4e4e7" } },
    "tooltip": { "trigger": "item" },
    "legend": { "data": ["类别1", "类别2"], "textStyle": { "color": "#a1a1aa" }, "top": "bottom" },
    "series": [{
      "type": "graph",
      "layout": "force",
      "roam": true,
      "draggable": true,
      "label": { "show": true, "color": "#e4e4e7", "fontSize": 12 },
      "edgeLabel": { "show": true, "formatter": "{c}", "fontSize": 10, "color": "#a1a1aa" },
      "force": { "repulsion": 300, "gravity": 0.1, "edgeLength": [100, 200] },
      "categories": [
        { "name": "类别1", "itemStyle": { "color": "#6366f1" } },
        { "name": "类别2", "itemStyle": { "color": "#22c55e" } }
      ],
      "data": [
        { "name": "节点A", "category": 0, "symbolSize": 60, "value": "描述信息" },
        { "name": "节点B", "category": 1, "symbolSize": 40, "value": "描述信息" }
      ],
      "links": [
        { "source": "节点A", "target": "节点B", "value": "投资", "lineStyle": { "width": 2 } }
      ]
    }]
  }
}
```

**关键约束：**

- `data[].name` 必须唯一，`links[].source` 和 `links[].target` 必须对应已有节点的 `name`
- `category` 为整数索引，对应 `categories` 数组下标
- 颜色使用暗色主题配色（背景 #18181b），文字用浅色
- 节点数量建议 5-50 个，超过 50 个时精简为核心节点 + 聚合节点

## 多轮对话支持

本技能支持增量式交互，用户可在图谱生成后追加指令：

| 用户指令示例 | 系统响应 |
|-------------|---------|
| "展开节点 X 的下级关系" | 查询 X 的关联实体，新增节点和边，重新输出 option |
| "把布局改成环形" | 将 layout 改为 circular，调整相关参数后重新输出 |
| "高亮所有投资关系的边" | 为投资类型的 links 加粗并着色后重新输出 |
| "去掉市场规模小于 10 亿的节点" | 按条件过滤节点和关联边后重新输出 |
| "加上各节点的市场规模标注" | 在 label.formatter 中拼接规模信息后重新输出 |
| "导出数据为表格" | 将节点和边数据转为 table artifact 输出 |
| "换一套配色" | 从 graph-config.json 选择另一套配色方案，重新输出 |

每轮对话精准承接上下文，无需重复输入历史指令。

## 重要注意事项

1. **输出格式严格**：必须使用 `_artifact` 信封格式，`artifact_type` 为 `echarts`，否则前端无法渲染
2. **暗色主题适配**：前端背景为 `#18181b`，所有文字、边框、标签颜色必须使用浅色系（zinc-200/300/400）
3. **节点数量控制**：单图建议 5-50 个节点。超过 50 个时应聚合低权重节点为"其他"类
4. **节点名称唯一**：`data[].name` 不允许重复，否则边连接会错乱
5. **边引用校验**：`links[].source` 和 `links[].target` 的值必须在 `data[].name` 中存在
6. **height 参数**：关系图建议 height 为 500-600，节点多时可增至 700
7. **不使用 Python 脚本**：本技能纯 JSON 输出，不调用任何脚本
