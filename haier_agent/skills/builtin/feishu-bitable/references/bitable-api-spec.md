# 飞书多维表格 API 规范

## 一、概述

本文档定义飞书 Bitable API 的字段类型编码、数据格式规范和错误码，供工作流步骤引用。

## 二、字段类型编码

| type 编码 | 类型名称 | 说明 | property 示例 |
|---|---|---|---|
| 1 | 文本 (Text) | 纯文本字段 | 无 |
| 2 | 数字 (Number) | 数值字段 | `{"formatter": "0"}` 整数 / `{"formatter": "0.00"}` 两位小数 |
| 3 | 单选 (SingleSelect) | 单选下拉 | `{"options": [{"name": "选项A"}, {"name": "选项B"}]}` |
| 4 | 多选 (MultiSelect) | 多选下拉 | 同单选，值为字符串数组 |
| 5 | 日期 (DateTime) | 日期时间 | `{"date_formatter": "yyyy/MM/dd HH:mm"}` |
| 15 | 链接 (Url) | URL 链接 | 无 |

## 三、记录数据格式

### 3.1 基本格式

```json
{
  "fields": {
    "文本字段": "文本内容",
    "数字字段": 12345,
    "单选字段": "选项名称",
    "多选字段": ["标签1", "标签2"],
    "日期字段": 1711929600000,
    "链接字段": {"link": "https://example.com", "text": "显示文本"}
  }
}
```

### 3.2 日期字段

飞书日期字段接收 **毫秒时间戳**（Unix timestamp * 1000）：

```python
from datetime import datetime
ts_ms = int(datetime.strptime("2024-04-01 12:00:00", "%Y-%m-%d %H:%M:%S").timestamp() * 1000)
# 结果: 1711929600000
```

### 3.3 URL 字段

必须传对象，不能传纯字符串：

```python
{"link": "https://www.douyin.com/video/123", "text": "抖音视频"}
```

## 四、常见错误码

| 错误码 | 含义 | 处理方式 |
|---|---|---|
| 1254045 | FieldNameNotFound | 字段名不存在，检查拼写 |
| 1254014 | FieldNameDuplicated | 字段名重复，跳过创建 |
| 1254040 | RecordNotFound | 记录不存在 |
| 99991668 | token 过期 | 调用 refresh_token() 重新获取 |

## 五、API 端点

| 操作 | 方法 | 端点 |
|---|---|---|
| 获取 token | POST | `/open-apis/auth/v3/tenant_access_token/internal/` |
| 列出字段 | GET | `/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/fields` |
| 创建字段 | POST | `/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/fields` |
| 更新字段 | PUT | `/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/fields/{field_id}` |
| 删除字段 | DELETE | 同上 |
| 列出记录 | GET | `/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/records` |
| 批量创建记录 | POST | `/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_create` |
| 批量删除记录 | POST | `/open-apis/bitable/v1/apps/{app_token}/tables/{table_id}/records/batch_delete` |
| 列出数据表 | GET | `/open-apis/bitable/v1/apps/{app_token}/tables` |
