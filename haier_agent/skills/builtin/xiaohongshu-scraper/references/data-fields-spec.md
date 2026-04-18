# 小红书笔记数据字段规范

## ���、概述

本文档定义小红书笔记搜索采集工具输出的数据字段结构，包含搜索阶段和详情阶段的字段。

## 二、笔记数据字段

| 字段名 | 类型 | 来源阶段 | 说明 | 示例值 |
|---|---|---|---|---|
| note_id | string | 搜索 | 笔记唯一ID | "69be4fe1000000001d01d890" |
| title | string | 搜索 | 笔记标题 | "普通家庭年收入40w，不配去美国留学吗？" |
| type | string | 搜索 | 笔记类型 | "normal"（图文）/ "video"（视频） |
| author | string | 搜索 | 作者昵称 | "暴走八爪鱼" |
| author_id | string | 搜索 | 作者ID | "69ba20670000000032024a70" |
| avatar | string | 搜索 | 作者头像 URL | "https://sns-avatar-qc.xhscdn.com/..." |
| liked_count | string | 搜索 | 点赞数 | "151" |
| cover | string | 搜索 | 封面图 URL | "http://sns-webpic-qc.xhscdn.com/..." |
| note_url | string | 搜索 | 笔记页面链接 | "https://www.xiaohongshu.com/explore/69be..." |
| content | string | 详情 | 笔记正文内容 | "作为一个普通家庭的孩子..." |
| video_url | string | 详情 | 视频真实下载 URL | "http://sns-video-hs.xhscdn.com/stream/..." |

## 三、输出 JSON 结构

```json
{
  "scraped_at": "2024-03-23T16:03:39.066059",
  "keyword": "留学",
  "total": 7,
  "notes": [
    {
      "note_id": "69be4fe1000000001d01d890",
      "title": "...",
      "type": "normal",
      "author": "...",
      "author_id": "...",
      "avatar": "https://...",
      "liked_count": "151",
      "cover": "http://...",
      "note_url": "https://www.xiaohongshu.com/explore/...",
      "content": "笔记正文...",
      "video_url": ""
    }
  ]
}
```

## 四、数据提取优先级

### 搜索阶段
- **API 响应拦截** — 监听 `/search/` 端点，从 `data.items` 或 `data.notes` 提取

### 详情阶段

| 优先级 | 数据源 | 提取内容 | 说明 |
|---|---|---|---|
| 1 | SSR `__INITIAL_STATE__` | 正文 + 视频真实 URL | 最完整，视频 URL 可直接下载 |
| 2 | API 响应 `/api/sns/web/v1/feed` | 正文 + 视频 URL | 补充 SSR 遗漏 |
| 3 | DOM 解析 | 仅正文 | 兜底方案，不提取视频（仅有 blob URL） |

## 五、视频 URL 提取路径

小红书视频 URL 隐藏在 SSR 数据的多层嵌套中，以下为全部尝试路径：

```
__INITIAL_STATE__.note.noteDetailMap[*].note.video
├── media.stream.h264[].masterUrl        ← 首选
├── media.stream.h264[].master_url       ← 变体命名
├── media.stream.h264[].backupUrls[0]    ← 备用
├── media.stream.h264[].backup_urls[0]   ← 变体命名
├── media.stream.h265[].masterUrl        ← H265 编码
├── video.url                            ← 直接属性
├── video.h264Url                        ← 直���属性
├── video.originVideoUrl                 ← 直接属性
└── consumer.originVideoKey → 构造       ← 最后兜底
    https://sns-video-bd.xhscdn.com/{originVideoKey}
```

**重要**：过滤所有 `blob:` 开头的 URL，这些是浏览器生成的临时地址，无法在外部使用。

## 六、Cookie 说明

| Cookie 名 | 用途 | 过期特征 |
|---|---|---|
| web_session | 会话认证 | 采集返回空数据或被重定向到登录页 |
| id_token | 身份令牌 | 同上 |

获取方式：在浏览器中登录小红书后，从开发者工具 → Application → Cookies 中复制。
