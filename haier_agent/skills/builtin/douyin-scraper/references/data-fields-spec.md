# 抖音视频数据字段规范

## 一、概述

本文档定义抖音视频搜索采集工具输出的数据字段结构，包含字段名、类型、来源和示例值。

## 二、视频数据字段

| 字段名 | 类型 | 说明 | 示例值 |
|---|---|---|---|
| aweme_id | string | 视频唯一ID | "7386112300378033422" |
| desc | string | 视频描述文案 | "三分钟学会做红烧肉 #美食" |
| author_nickname | string | 作者昵称 | "美食达人小王" |
| author_uid | string | 作者 UID | "12345678" |
| author_sec_uid | string | 作者加密 UID | "MS4wLjABAAAA..." |
| author_signature | string | 作者个性签名 | "专注美食分享" |
| create_time | string | 发布时间 | "2024-03-20 15:30:00" |
| duration_seconds | int | 视频时长（秒） | 180 |
| play_count | int | 播放量 | 1520000 |
| digg_count | int | 点赞数 | 85000 |
| comment_count | int | 评论数 | 3200 |
| share_count | int | 分享数 | 1500 |
| collect_count | int | 收藏数 | 12000 |
| music_title | string | 背景音乐标题 | "原声 - 美食达人小王" |
| hashtags | string[] | 话题标签列表 | ["美食", "红烧肉", "家常菜"] |
| cover_url | string | 封面图片 URL | "https://p3-sign.douyinpic.com/..." |
| video_url | string | 视频播放直链 | "https://www.douyin.com/aweme/v1/play/..." |
| page_url | string | 视频页面链接 | "https://www.douyin.com/video/7386112300378033422" |

## 三、输出 JSON 结构

```json
{
  "scraped_at": "2024-03-20T15:30:00.000000",
  "keyword": "搜索关键词",
  "config": {
    "sort_type": 0,
    "publish_time": 0,
    "duration": 0
  },
  "total": 20,
  "videos": [
    {
      "aweme_id": "...",
      "desc": "...",
      "...": "..."
    }
  ]
}
```

## 四、飞书表格字段映射

| 视频字段 | 飞书字段名 | 飞书类型 | 格式转换 |
|---|---|---|---|
| desc | 视频描述 | 文本(1) | 主键字段 |
| author_nickname | 作者 | 文本(1) | 直接映射 |
| aweme_id | 视频ID | 文本(1) | 直接映射 |
| create_time | 发布时间 | 日期(5) | 字符串 → 毫秒时间戳 |
| duration_seconds | 时长(秒) | 数字(2) | 直接映射 |
| play_count | 播放量 | 数字(2) | 直接映射 |
| digg_count | 点赞数 | 数字(2) | 直接映射 |
| comment_count | 评论数 | 数字(2) | 直接映射 |
| share_count | 分享数 | 数字(2) | 直接映射 |
| collect_count | 收藏数 | 数字(2) | 直接映射 |
| hashtags | 话题标签 | 多选(4) | 数组直接传入 |
| page_url | 视频链接 | 链接(15) | `{"link": url, "text": "抖音视频"}` |
| video_url | 视频直链 | 链接(15) | `{"link": url, "text": "播放"}` |
| cover_url | 封面 | 链接(15) | `{"link": url, "text": "封面"}` |

## 五、数据提取优先级

1. **API 响应拦截**（最优）— 从 `/aweme/v1/web/search/item/` 端点拦截，数据最完整
2. **SSR 数据提取**（次优）— 从页面 `RENDER_DATA` 或 `__INITIAL_STATE__` 解析
3. **DOM 解析**（兜底）— 从页面 DOM 元素提取，数据可能不完整（缺少互动数据）
