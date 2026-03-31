# 产业图谱三级架构规范

## 一、层级定义

| 层级 | 说明 | 编码格式 | 示例 |
|------|------|----------|------|
| 一级产业 | 宏观产业大类 | 2位大写字母 | `NE`(新能源) |
| 二级产业 | 细分行业领域 | 一级编码.2位序号 | `NE.01`(光伏) |
| 三级产业 | 具体环节/赛道 | 二级编码.3位序号 | `NE.01.001`(硅料) |

## 二、节点属性

每个节点必须包含以下字段：

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| code | string | 是 | 全局唯一编码 |
| name | string | 是 | 节点名称（2-50字符） |
| description | string | 否 | 节点描述 |
| sort_order | integer | 否 | 排序权重，默认0 |
| status | string | 否 | active/inactive，默认active |
| parent_codes | list[string] | 否 | 父级编码列表（三级允许多父级） |

## 三、层级关系规则

1. **一对多**: 一个一级产业可包含多个二级产业，一个二级产业可包含多个三级产业
2. **跨级挂载**: 三级产业允许关联到多个二级产业（如"BMS"同时属于"动力电池"和"储能"）
3. **禁止跳级**: 不允许一级直接关联三级
4. **孤立检测**: 所有三级节点必须挂载到至少一个二级

## 四、标准产业分类参考

构建图谱时可参考以下标准分类体系：

- 国民经济行业分类 (GB/T 4754-2017)
- 申万行业分类（三级，共 31 个一级行业）
- 中信行业分类（四级）
- 鲸准/烯牛投资赛道分类

## 五、示例图谱

```json
{
  "graph_name": "新能源产业图谱",
  "version": "1.0",
  "created_at": "2026-03-31",
  "levels": [
    {
      "code": "NE",
      "name": "新能源",
      "description": "清洁能源与新型能源技术产业",
      "sort_order": 1,
      "status": "active",
      "children": [
        {
          "code": "NE.01",
          "name": "光伏",
          "description": "太阳能光伏发电全产业链",
          "sort_order": 1,
          "status": "active",
          "children": [
            {
              "code": "NE.01.001",
              "name": "硅料/多晶硅",
              "description": "光伏级多晶硅材料生产",
              "sort_order": 1,
              "status": "active"
            },
            {
              "code": "NE.01.002",
              "name": "硅片",
              "description": "单晶/多晶硅片切割加工",
              "sort_order": 2,
              "status": "active"
            },
            {
              "code": "NE.01.003",
              "name": "电池片",
              "description": "PERC/TOPCon/HJT/BC等技术路线",
              "sort_order": 3,
              "status": "active"
            },
            {
              "code": "NE.01.004",
              "name": "组件",
              "description": "光伏组件封装与集成",
              "sort_order": 4,
              "status": "active"
            },
            {
              "code": "NE.01.005",
              "name": "逆变器",
              "description": "直流→交流电力转换设备",
              "sort_order": 5,
              "status": "active"
            }
          ]
        },
        {
          "code": "NE.02",
          "name": "储能",
          "description": "电化学储能、物理储能等",
          "sort_order": 2,
          "status": "active",
          "children": [
            {
              "code": "NE.02.001",
              "name": "锂电池储能",
              "description": "磷酸铁锂/三元锂储能系统",
              "sort_order": 1,
              "status": "active"
            },
            {
              "code": "NE.02.002",
              "name": "钠离子电池",
              "description": "钠离子电池技术及应用",
              "sort_order": 2,
              "status": "active"
            },
            {
              "code": "NE.02.003",
              "name": "固态电池",
              "description": "全固态/半固态电池技术",
              "sort_order": 3,
              "status": "active"
            }
          ]
        }
      ]
    }
  ]
}
```

## 六、导入合并规则

当已有图谱需要合并新数据时：

1. **编码匹配**: 按编码精确匹配已有节点
2. **名称模糊匹配**: 对无编码的数据按名称相似度匹配（阈值>0.8）
3. **冲突处理**: 同编码不同名称/描述 → 标记冲突，由用户决定
4. **新增节点**: 自动分配下一个可用序号
5. **变更日志**: 记录所有新增、修改、删除操作
