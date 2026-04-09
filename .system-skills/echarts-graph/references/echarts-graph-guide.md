# ECharts Graph 完整语法参考

本文档为 `echarts-graph` Skill 的核心参考资料，涵盖 ECharts graph 系列的全部关键属性、
三种布局的详细参数说明、常见陷阱以及完整的 option 示例。

---

## 1. series[type=graph] 核心属性

### 1.1 顶层属性

| 属性 | 类型 | 默认值 | 说明 |
|------|------|--------|------|
| `type` | `"graph"` | — | 固定值 |
| `layout` | `"none" \| "force" \| "circular"` | `"none"` | 布局算法 |
| `roam` | `boolean \| "scale" \| "move"` | `false` | 缩放漫游，关系图建议 `true` |
| `draggable` | `boolean` | `false` | 节点是否可拖拽，force 布局建议 `true` |
| `focusNodeAdjacency` | `boolean` | `false` | 悬停高亮相邻节点和边（ECharts 5+ 用 `emphasis.focus: 'adjacency'` 替代） |
| `zoom` | `number` | `1` | 初始缩放比例 |
| `center` | `[x, y]` | — | 初始中心点坐标（像素或百分比） |
| `symbolSize` | `number \| Function` | `10` | 全局节点大小，可被 data 项覆盖 |
| `symbol` | `string` | `"circle"` | 节点形状，可选 `"rect"` `"roundRect"` `"triangle"` `"diamond"` `"pin"` `"arrow"` |

### 1.2 categories（节点分类）

```json
"categories": [
  { "name": "核心企业", "itemStyle": { "color": "#6366f1" }, "symbol": "circle" },
  { "name": "投资机构", "itemStyle": { "color": "#22c55e" }, "symbol": "diamond" },
  { "name": "供应商",   "itemStyle": { "color": "#f59e0b" }, "symbol": "rect" }
]
```

- 每个 category 对应一种节点类型
- `data[].category` 引用 categories **数组下标**（整数），不是 name 字符串
- category 的 `itemStyle.color` 会应用到该类别所有节点

### 1.3 data（节点列表）

```json
"data": [
  {
    "name": "海尔集团",
    "category": 0,
    "symbolSize": 70,
    "value": "全球营收 3700 亿+",
    "itemStyle": { "color": "#818cf8", "borderColor": "#c7d2fe", "borderWidth": 2 },
    "label": { "fontSize": 14, "fontWeight": "bold" },
    "x": 300, "y": 200
  }
]
```

**关键属性：**

| 属性 | 类型 | 说明 |
|------|------|------|
| `name` | `string` | **唯一标识**，links 通过 name 引用节点 |
| `category` | `number` | categories 数组下标 |
| `symbolSize` | `number` | 节点大小，覆盖全局设置 |
| `value` | `string \| number` | tooltip 展示的内容 |
| `x`, `y` | `number` | layout=none 时必填；force/circular 时可选（初始位置） |
| `fixed` | `boolean` | force 布局中固定节点位置不参与力计算 |
| `itemStyle` | `object` | 覆盖 category 的颜色设置 |

### 1.4 links / edges（边列表）

```json
"links": [
  {
    "source": "海尔集团",
    "target": "海尔智家",
    "value": "控股 54.2%",
    "lineStyle": { "width": 3, "curveness": 0.1, "color": "#6366f1" },
    "label": { "show": true, "formatter": "控股 54.2%" }
  }
]
```

**关键属性：**

| 属性 | 类型 | 说明 |
|------|------|------|
| `source` | `string \| number` | 起始节点 name 或 data 数组下标 |
| `target` | `string \| number` | 目标节点 name 或 data 数组下标 |
| `value` | `string \| number` | 关系描述或权重值 |
| `lineStyle.width` | `number` | 边粗细，范围建议 1-5 |
| `lineStyle.curveness` | `number` | 弯曲度，0=直线，0.1-0.3=微弯，两节点间有多边时用不同值区分 |
| `lineStyle.color` | `string` | 边颜色 |
| `lineStyle.type` | `"solid" \| "dashed" \| "dotted"` | 边线型 |
| `symbol` | `[string, string]` | `["none", "arrow"]` 表示箭头方向 |
| `symbolSize` | `[number, number]` | 箭头大小 `[0, 10]` |

### 1.5 label（节点标签）

```json
"label": {
  "show": true,
  "position": "right",
  "color": "#e4e4e7",
  "fontSize": 12,
  "fontWeight": "normal",
  "formatter": "{b}"
}
```

- `{b}` = name, `{c}` = value
- 大节点建议 `position: "inside"`，小节点用 `"right"` 或 `"bottom"`

### 1.6 edgeLabel（边标签）

```json
"edgeLabel": {
  "show": true,
  "fontSize": 10,
  "color": "#a1a1aa",
  "formatter": "{c}",
  "backgroundColor": "rgba(24,24,27,0.8)",
  "padding": [2, 4],
  "borderRadius": 2
}
```

- `{c}` = link 的 value 字段
- 边标签加半透明背景避免与边线重叠

### 1.7 emphasis（高亮交互）

```json
"emphasis": {
  "focus": "adjacency",
  "itemStyle": { "borderColor": "#fff", "borderWidth": 3 },
  "lineStyle": { "width": 4 },
  "label": { "fontSize": 14, "fontWeight": "bold" }
}
```

- `focus: "adjacency"` 是 ECharts 5 推荐的相邻高亮方式
- 替代已废弃的 `focusNodeAdjacency`

---

## 2. 布局详解

### 2.1 force（力导向布局）

适用场景：通用关系网络、股权关系、投资链路、人物关系

```json
"layout": "force",
"force": {
  "repulsion": 300,
  "gravity": 0.1,
  "edgeLength": [100, 200],
  "friction": 0.6,
  "layoutAnimation": true
}
```

| 参数 | 类型 | 推荐值 | 说明 |
|------|------|--------|------|
| `repulsion` | `number \| [min, max]` | 200-500 | 节点斥力。节点多时增大（如 500），少时可减小（如 200） |
| `gravity` | `number` | 0.05-0.15 | 向中心的引力。值越大节点越聚拢 |
| `edgeLength` | `number \| [min, max]` | [80, 200] | 边的理想长度。区间形式 [短边, 长边] 适应不同权重 |
| `friction` | `number` | 0.5-0.7 | 摩擦系数，越大收敛越快但震荡越大 |
| `layoutAnimation` | `boolean` | `true` | 是否开启动画，关闭可加速静态渲染 |

**调参经验：**
- 10-20 节点：`repulsion: 200-300`，`edgeLength: [80, 150]`
- 20-40 节点：`repulsion: 300-500`，`edgeLength: [100, 200]`
- 40+ 节点：`repulsion: 500-800`，`edgeLength: [120, 250]`，可降 `gravity` 到 0.05

### 2.2 circular（环形布局）

适用场景：对等节点对比、竞争格局、同行分析

```json
"layout": "circular",
"circular": {
  "rotateLabel": true
}
```

| 参数 | 类型 | 说明 |
|------|------|------|
| `rotateLabel` | `boolean` | 标签是否沿径向旋转，节点多时建议 `true` 以避免重叠 |

- 环形布局节点按 categories 或 data 顺序排列在圆环上
- 边以弧线连接，`curveness` 自动处理
- 节点数 < 8 时效果较好，> 20 个节点时会比较密集

### 2.3 none（自定义坐标布局）

适用场景：产业链上下游、组织架构、树形层级（手动分层）

```json
"layout": "none"
```

- 每个 data 项必须手动指定 `x` 和 `y` 坐标
- 适合需要精确控制位置的层级图
- 建议用 canvas 宽高百分比规划分层位置

**层级坐标规划示例（3 层上下游）：**

```
Layer 0 (上游原材料):   y=100,  x 均匀分布
Layer 1 (中游制造):     y=300,  x 均匀分布
Layer 2 (下游应用):     y=500,  x 均匀分布
```

```json
"data": [
  { "name": "芯片", "x": 100, "y": 100, "category": 0 },
  { "name": "传感器", "x": 300, "y": 100, "category": 0 },
  { "name": "伺服电机", "x": 200, "y": 300, "category": 1 },
  { "name": "工业机器人", "x": 100, "y": 500, "category": 2 },
  { "name": "服务机器人", "x": 300, "y": 500, "category": 2 }
]
```

---

## 3. 常用配套组件

### 3.1 tooltip

```json
"tooltip": {
  "trigger": "item",
  "backgroundColor": "rgba(24,24,27,0.95)",
  "borderColor": "#3f3f46",
  "textStyle": { "color": "#e4e4e7" },
  "formatter": function (params) {
    // 节点: params.dataType === 'node'
    // 边: params.dataType === 'edge'
  }
}
```

> **注意：** JSON 中不能使用 function，tooltip.formatter 只能用模板字符串。
> 节点：`"{b}<br/>{c}"` (name + value)
> 边：`"{b} → {c}"` (source→target + value)

### 3.2 legend

```json
"legend": {
  "data": ["核心企业", "投资机构", "供应商"],
  "textStyle": { "color": "#a1a1aa" },
  "top": "bottom",
  "icon": "circle"
}
```

- `data` 值必须与 `categories[].name` 完全一致
- 暗色主题用 `textStyle.color: "#a1a1aa"`

### 3.3 title

```json
"title": {
  "text": "具身智能产业链图谱",
  "subtext": "数据来源：公开信息整理 · 2025年",
  "left": "center",
  "textStyle": { "color": "#e4e4e7", "fontSize": 16 },
  "subtextStyle": { "color": "#71717a", "fontSize": 12 }
}
```

---

## 4. 常见陷阱与注意事项

### 4.1 category 必须用整数索引

```json
// ✅ 正确
"data": [{ "name": "A", "category": 0 }]
"categories": [{ "name": "类型一" }]

// ❌ 错误 — category 用了字符串
"data": [{ "name": "A", "category": "类型一" }]
```

### 4.2 links 引用必须匹配 data[].name

```json
// ✅ 正确
"data": [{ "name": "海尔集团" }, { "name": "海尔智家" }]
"links": [{ "source": "海尔集团", "target": "海尔智家" }]

// ❌ 错误 — name 不匹配（多了空格、大小写不一致等）
"links": [{ "source": "海尔 集团", "target": "海尔智家" }]
```

### 4.3 layout=none 时必须提供 x/y

```json
// ✅ 正确
"layout": "none",
"data": [{ "name": "A", "x": 100, "y": 200 }]

// ❌ 错误 — 没有坐标，节点会堆叠在原点
"layout": "none",
"data": [{ "name": "A" }]
```

### 4.4 双向关系的边需要不同的 curveness

```json
// 两节点间有双向边时，用不同 curveness 避免重叠
{ "source": "A", "target": "B", "lineStyle": { "curveness": 0.2 } },
{ "source": "B", "target": "A", "lineStyle": { "curveness": -0.2 } }
```

### 4.5 tooltip.formatter 不能用 function

JSON 中不支持 JavaScript 函数。使用模板字符串：
- 节点 tooltip：`"{b}<br/>{c}"`
- 边 tooltip：配置 `edgeLabel` 显示，或使用默认 `"{b}"`

### 4.6 ECharts 5 emphasis 替代旧 API

```json
// ✅ ECharts 5+
"emphasis": { "focus": "adjacency" }

// ❌ 已废弃
"focusNodeAdjacency": true
```

### 4.7 暗色主题颜色参考

| 用途 | 推荐色值 |
|------|----------|
| 标题/节点标签 | `#e4e4e7` (zinc-200) |
| 副标题/边标签 | `#a1a1aa` (zinc-400) |
| 暗文字/辅助信息 | `#71717a` (zinc-500) |
| tooltip 背景 | `rgba(24,24,27,0.95)` |
| tooltip 边框 | `#3f3f46` (zinc-700) |
| 分割线/辅助边 | `#27272a` (zinc-800) |

---

## 5. 完整 Option 示例

### 5.1 力导向布局 — 股权关系图

```json
{
  "_artifact": "echarts",
  "height": 550,
  "option": {
    "title": {
      "text": "海尔集团股权结构",
      "subtext": "核心控股关系",
      "left": "center",
      "textStyle": { "color": "#e4e4e7", "fontSize": 16 },
      "subtextStyle": { "color": "#71717a" }
    },
    "tooltip": {
      "trigger": "item",
      "backgroundColor": "rgba(24,24,27,0.95)",
      "borderColor": "#3f3f46",
      "textStyle": { "color": "#e4e4e7" }
    },
    "legend": {
      "data": ["集团", "上市公司", "子公司"],
      "textStyle": { "color": "#a1a1aa" },
      "top": "bottom",
      "icon": "circle"
    },
    "series": [{
      "type": "graph",
      "layout": "force",
      "roam": true,
      "draggable": true,
      "label": {
        "show": true,
        "color": "#e4e4e7",
        "fontSize": 12
      },
      "edgeLabel": {
        "show": true,
        "fontSize": 10,
        "color": "#a1a1aa",
        "formatter": "{c}",
        "backgroundColor": "rgba(24,24,27,0.8)",
        "padding": [2, 4],
        "borderRadius": 2
      },
      "emphasis": {
        "focus": "adjacency",
        "itemStyle": { "borderColor": "#fff", "borderWidth": 3 },
        "lineStyle": { "width": 4 }
      },
      "force": {
        "repulsion": 350,
        "gravity": 0.08,
        "edgeLength": [100, 180],
        "friction": 0.6
      },
      "categories": [
        { "name": "集团", "itemStyle": { "color": "#6366f1" } },
        { "name": "上市公司", "itemStyle": { "color": "#22c55e" } },
        { "name": "子公司", "itemStyle": { "color": "#f59e0b" } }
      ],
      "data": [
        { "name": "海尔集团", "category": 0, "symbolSize": 70, "value": "全球营收 3700 亿+" },
        { "name": "海尔智家", "category": 1, "symbolSize": 55, "value": "A+H 双上市 · 智慧家庭" },
        { "name": "盈康生命", "category": 1, "symbolSize": 45, "value": "大健康产业平台" },
        { "name": "海尔生物", "category": 1, "symbolSize": 45, "value": "生物安全 · 低温存储" },
        { "name": "雷神科技", "category": 1, "symbolSize": 40, "value": "游戏本 · 电竞生态" },
        { "name": "卡奥斯", "category": 2, "symbolSize": 50, "value": "工业互联网平台" },
        { "name": "海尔金控", "category": 2, "symbolSize": 40, "value": "产业金融" },
        { "name": "日日顺", "category": 2, "symbolSize": 45, "value": "供应链物流" }
      ],
      "links": [
        { "source": "海尔集团", "target": "海尔智家", "value": "控股 54.2%", "lineStyle": { "width": 4 } },
        { "source": "海尔集团", "target": "盈康生命", "value": "控股 29.8%", "lineStyle": { "width": 3 } },
        { "source": "海尔集团", "target": "海尔生物", "value": "控股 42.3%", "lineStyle": { "width": 3 } },
        { "source": "海尔集团", "target": "雷神科技", "value": "控股 46.1%", "lineStyle": { "width": 2 } },
        { "source": "海尔集团", "target": "卡奥斯", "value": "全资子公司", "lineStyle": { "width": 4 } },
        { "source": "海尔集团", "target": "海尔金控", "value": "全资子公司", "lineStyle": { "width": 3 } },
        { "source": "海尔集团", "target": "日日顺", "value": "控股 56.4%", "lineStyle": { "width": 3 } }
      ]
    }]
  }
}
```

### 5.2 环形布局 — 竞争格局分析

```json
{
  "_artifact": "echarts",
  "height": 500,
  "option": {
    "title": {
      "text": "中国白电市场竞争格局",
      "left": "center",
      "textStyle": { "color": "#e4e4e7", "fontSize": 16 }
    },
    "tooltip": {
      "trigger": "item",
      "backgroundColor": "rgba(24,24,27,0.95)",
      "borderColor": "#3f3f46",
      "textStyle": { "color": "#e4e4e7" }
    },
    "legend": {
      "data": ["龙头", "挑战者", "细分强者"],
      "textStyle": { "color": "#a1a1aa" },
      "top": "bottom",
      "icon": "circle"
    },
    "series": [{
      "type": "graph",
      "layout": "circular",
      "roam": true,
      "circular": { "rotateLabel": true },
      "label": {
        "show": true,
        "color": "#e4e4e7",
        "fontSize": 12
      },
      "edgeLabel": {
        "show": true,
        "fontSize": 9,
        "color": "#71717a",
        "formatter": "{c}"
      },
      "emphasis": {
        "focus": "adjacency",
        "itemStyle": { "borderColor": "#fff", "borderWidth": 2 }
      },
      "categories": [
        { "name": "龙头", "itemStyle": { "color": "#6366f1" } },
        { "name": "挑战者", "itemStyle": { "color": "#22c55e" } },
        { "name": "细分强者", "itemStyle": { "color": "#f59e0b" } }
      ],
      "data": [
        { "name": "海尔智家", "category": 0, "symbolSize": 60, "value": "全品类龙头 · 市占率 25%" },
        { "name": "美的集团", "category": 0, "symbolSize": 58, "value": "综合家电 · 市占率 23%" },
        { "name": "格力电器", "category": 1, "symbolSize": 50, "value": "空调龙头 · 多元化转型" },
        { "name": "海信家电", "category": 1, "symbolSize": 40, "value": "冰箱空调 · 国际化" },
        { "name": "TCL 家电", "category": 2, "symbolSize": 35, "value": "洗衣机 · 新兴品类" },
        { "name": "奥克斯", "category": 2, "symbolSize": 30, "value": "空调 · 性价比路线" }
      ],
      "links": [
        { "source": "海尔智家", "target": "美的集团", "value": "全品类竞争", "lineStyle": { "width": 3 } },
        { "source": "海尔智家", "target": "格力电器", "value": "空调品类竞争", "lineStyle": { "width": 2 } },
        { "source": "美的集团", "target": "格力电器", "value": "空调品类竞争", "lineStyle": { "width": 3 } },
        { "source": "海尔智家", "target": "海信家电", "value": "冰箱品类竞争", "lineStyle": { "width": 2 } },
        { "source": "美的集团", "target": "TCL 家电", "value": "洗衣机品类竞争", "lineStyle": { "width": 1 } },
        { "source": "格力电器", "target": "奥克斯", "value": "空调价格战", "lineStyle": { "width": 2, "type": "dashed" } }
      ]
    }]
  }
}
```

### 5.3 自定义坐标布局 — 产业链上下游

```json
{
  "_artifact": "echarts",
  "height": 600,
  "option": {
    "title": {
      "text": "具身智能产业链图谱",
      "subtext": "上游核心部件 → 中游集成制造 → 下游应用场景",
      "left": "center",
      "textStyle": { "color": "#e4e4e7", "fontSize": 16 },
      "subtextStyle": { "color": "#71717a" }
    },
    "tooltip": {
      "trigger": "item",
      "backgroundColor": "rgba(24,24,27,0.95)",
      "borderColor": "#3f3f46",
      "textStyle": { "color": "#e4e4e7" }
    },
    "legend": {
      "data": ["上游部件", "中游集成", "下游应用"],
      "textStyle": { "color": "#a1a1aa" },
      "top": "bottom",
      "icon": "circle"
    },
    "series": [{
      "type": "graph",
      "layout": "none",
      "roam": true,
      "label": {
        "show": true,
        "color": "#e4e4e7",
        "fontSize": 11,
        "position": "bottom"
      },
      "edgeLabel": {
        "show": false
      },
      "emphasis": {
        "focus": "adjacency",
        "itemStyle": { "borderColor": "#fff", "borderWidth": 2 }
      },
      "lineStyle": {
        "color": "#52525b",
        "width": 1.5,
        "curveness": 0
      },
      "categories": [
        { "name": "上游部件", "itemStyle": { "color": "#818cf8" } },
        { "name": "中游集成", "itemStyle": { "color": "#34d399" } },
        { "name": "下游应用", "itemStyle": { "color": "#fbbf24" } }
      ],
      "data": [
        { "name": "AI 芯片", "category": 0, "symbolSize": 45, "x": 80,  "y": 80,  "value": "英伟达/地平线/寒武纪" },
        { "name": "伺服电机", "category": 0, "symbolSize": 40, "x": 250, "y": 80,  "value": "汇川/禾川/绿的谐波" },
        { "name": "传感器", "category": 0, "symbolSize": 40, "x": 420, "y": 80,  "value": "力觉/视觉/触觉" },
        { "name": "减速器", "category": 0, "symbolSize": 38, "x": 590, "y": 80,  "value": "绿的谐波/中大力德" },
        { "name": "人形机器人", "category": 1, "symbolSize": 55, "x": 170, "y": 280, "value": "特斯拉Optimus/Figure/优必选" },
        { "name": "工业机器人", "category": 1, "symbolSize": 50, "x": 420, "y": 280, "value": "埃斯顿/汇川/新松" },
        { "name": "协作机器人", "category": 1, "symbolSize": 42, "x": 590, "y": 280, "value": "节卡/遨博/大族" },
        { "name": "智能制造", "category": 2, "symbolSize": 45, "x": 80,  "y": 470, "value": "汽车/3C/新能源" },
        { "name": "家庭服务", "category": 2, "symbolSize": 42, "x": 250, "y": 470, "value": "家务/护理/教育" },
        { "name": "物流仓储", "category": 2, "symbolSize": 40, "x": 420, "y": 470, "value": "搬运/分拣/配送" },
        { "name": "医疗康复", "category": 2, "symbolSize": 38, "x": 590, "y": 470, "value": "手术/康复/护理" }
      ],
      "links": [
        { "source": "AI 芯片", "target": "人形机器人" },
        { "source": "AI 芯片", "target": "工业机器人" },
        { "source": "伺服电机", "target": "人形机器人" },
        { "source": "伺服电机", "target": "工业机器人" },
        { "source": "伺服电机", "target": "协作机器人" },
        { "source": "传感器", "target": "人形机器人" },
        { "source": "传感器", "target": "协作机器人" },
        { "source": "减速器", "target": "工业机器人" },
        { "source": "减速器", "target": "协作机器人" },
        { "source": "人形机器人", "target": "家庭服务" },
        { "source": "人形机器人", "target": "医疗康复" },
        { "source": "工业机器人", "target": "智能制造" },
        { "source": "工业机器人", "target": "物流仓储" },
        { "source": "协作机器人", "target": "智能制造" },
        { "source": "协作机器人", "target": "物流仓储" },
        { "source": "协作机器人", "target": "医疗康复" }
      ]
    }]
  }
}
```

---

## 6. symbolSize 映射经验值

| 节点角色 | 推荐 symbolSize |
|----------|----------------|
| 核心主体（集团/行业中心） | 60-80 |
| 重要实体（上市公司/大型企业） | 45-60 |
| 一般实体（子公司/中小企业） | 30-45 |
| 辅助节点（聚合类/其他） | 20-30 |

映射公式参考（value 归一化后）：

```
symbolSize = minSize + (maxSize - minSize) * normalized_value
```

建议范围：`minSize=30`, `maxSize=80`

---

## 7. 箭头（有向图）配置

```json
"links": [
  {
    "source": "A",
    "target": "B",
    "symbol": ["none", "arrow"],
    "symbolSize": [0, 10]
  }
]
```

- `symbol[0]` 是起点，`symbol[1]` 是终点
- `["none", "arrow"]` 表示 A→B 箭头
- 如果要全局设置，放在 `series[0]` 层级：`"edgeSymbol": ["none", "arrow"], "edgeSymbolSize": 10`
