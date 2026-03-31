# 产业链可视化配置规范

## 一、树状图配置

```json
{
  "chart_type": "tree",
  "layout": "top-to-bottom",
  "node_size_field": "market_size",
  "node_color_field": "health_score",
  "color_range": ["#ff4d4f", "#faad14", "#52c41a"],
  "max_depth": 3,
  "default_expand_level": 2,
  "show_labels": true,
  "label_fields": ["name", "market_size"]
}
```

| 参数 | 说明 | 可选值 |
|------|------|--------|
| layout | 布局方向 | top-to-bottom / left-to-right / radial |
| node_size_field | 节点大小映射字段 | market_size / company_count / deal_count |
| node_color_field | 节点颜色映射字段 | health_score / growth_rate |
| color_range | 颜色渐变范围 | [低值色, 中值色, 高值色] |
| max_depth | 最大展示层级 | 1-3 |
| default_expand_level | 默认展开层级 | 1-3 |

## 二、产业链条图配置

```json
{
  "chart_type": "chain",
  "chain_name": "光伏产业链",
  "stages": [
    {
      "position": "upstream",
      "label": "上游",
      "segments": [
        {
          "name": "硅料",
          "market_size": "2800亿",
          "gross_margin": "45%",
          "concentration_cr5": "87%",
          "key_players": ["通威股份", "协鑫科技", "大全能源"],
          "domestic_rate": "95%"
        }
      ]
    },
    {
      "position": "midstream",
      "label": "中游",
      "segments": []
    },
    {
      "position": "downstream",
      "label": "下游",
      "segments": []
    }
  ],
  "flows": [
    {
      "from": "硅料",
      "to": "硅片",
      "strength": 0.95,
      "description": "多晶硅→拉棒→切片"
    }
  ]
}
```

| 环节属性 | 说明 |
|----------|------|
| market_size | 市场规模 |
| gross_margin | 毛利率 |
| concentration_cr5 | CR5集中度 |
| key_players | 代表企业（3-5家） |
| domestic_rate | 国产替代率 |

## 三、热力图配置

```json
{
  "chart_type": "heatmap",
  "metric": "deal_count",
  "metric_label": "融资笔数",
  "rows": [
    {"code": "NE.01", "name": "光伏"},
    {"code": "NE.02", "name": "储能"}
  ],
  "columns": ["2024Q1", "2024Q2", "2024Q3", "2024Q4", "2025Q1"],
  "values": [
    [45, 52, 38, 61, 55],
    [23, 31, 42, 55, 68]
  ]
}
```

| 参数 | 说明 | 可选值 |
|------|------|--------|
| metric | 度量指标 | deal_count / deal_amount / growth_rate |
| rows | 行标签（产业列表） | 产业编码+名称 |
| columns | 列标签（时间维度） | 年/季度/月 |

## 四、地图配置

```json
{
  "chart_type": "geo_map",
  "map_level": "china",
  "province_code": null,
  "layers": [
    {
      "type": "choropleth",
      "field": "company_count",
      "label": "企业数量",
      "data": [
        {"region_code": "330000", "region_name": "浙江", "value": 1250}
      ]
    },
    {
      "type": "bubble",
      "label": "产业园区",
      "data": [
        {
          "name": "嘉兴光伏产业园",
          "lng": 120.76,
          "lat": 30.77,
          "size": 85,
          "category": "光伏"
        }
      ]
    }
  ]
}
```

| 图层类型 | 说明 |
|----------|------|
| choropleth | 省级区域填色（按指标值渐变着色） |
| bubble | 气泡标注（大小映射数值，颜色区分类别） |

## 五、组合仪表盘配置

```json
{
  "dashboard_name": "新能源产业全景分析",
  "layout": "2x2",
  "panels": [
    {"position": "top-left", "chart_type": "tree", "title": "产业层级结构"},
    {"position": "top-right", "chart_type": "chain", "title": "产业链全景"},
    {"position": "bottom-left", "chart_type": "heatmap", "title": "投资热度"},
    {"position": "bottom-right", "chart_type": "geo_map", "title": "产业集群分布"}
  ],
  "filters": {
    "industry_level1": "新能源",
    "time_range": "2024Q1-2025Q1"
  }
}
```

## 六、交互规范

- **下钻**: 点击节点展开下一层级
- **联动**: 选中某产业时其他图表自动过滤
- **时间切换**: 热力图和地图支持时间维度切换
- **导出**: 支持 PNG / SVG / PDF
