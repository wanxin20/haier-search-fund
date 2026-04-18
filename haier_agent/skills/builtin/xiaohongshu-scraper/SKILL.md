---
name: xiaohongshu-scraper
description: >-
  小红书笔记搜索与数据采集工具。支持按关键词搜索小红书笔记，提取笔记ID、
  标题、类型（图文/视频）、作者信息、点赞数、封面、正文内容、视频真实URL等
  完整数据。采用搜索API拦截获取列表，再逐条访问详情页提取正文和视频链接。
  三层数据提取：SSR __INITIAL_STATE__ → API 响应 → DOM 解析。
license: Apache-2.0
compatibility: Python 3.11+ (playwright)
allowed-tools: Bash(python:*) Read Write Glob Grep
metadata:
  category: scraping
  tags: 小红书, Xiaohongshu, 笔记搜索, 数据采集, 爬虫, 内容分析, 视频提取
---

# 小红书笔记搜索采集工具

## 概述

本技能通过 Playwright 浏览器自动化采集小红书笔记数据。先从搜索结果页拦截 API 获取笔记列表，再逐条访问详情页提取正文内容和视频真实 URL，解决小红书视频 blob URL 无法直接使用的问题。

**核心能力：**

1. **关键词搜索** — 搜索小红书笔记，拦截搜索 API 获取基础信息
2. **详情提取** — 逐条访问笔记详情页，提取正文内容和视频真实 URL
3. **视频 URL 解析** — 从 SSR 数据中提取视频真实下载地址（非 blob URL），支持多种 URL 路径

**适用场景：**
- 内容营销研究 — 分析特定关键词下的热门笔记内容
- 竞品分析 — 采集竞品相关笔记的互动数据
- 素材采集 — 批量获取笔记正文和视频链接

## 工作流

### ���骤 1：需求解析与确认

解析用户自然语言输入，识别以下关键要素：

- **搜索关键词**：必填
- **采集数量**：默认 10 条（MAX_NOTES）
- **是否需要详情**：默认是（含正文和视频 URL）

若用户指令模糊，主动确认：

> "请确认：
>
> 1. 搜索关键词：{keyword}
> 2. 采集数量：多少条？（默认10）
> 3. 是否需要获取笔记正文和视频链接？（默认是）"

### 步骤 2：环境与 Cookie 检查

**执行流程���**

1. 检查 Playwright 是否安装
2. 检查脚本中的 Cookie 配置是否有效（web_session 和 id_token）
3. Cookie 过期会导致采集失败，需用户提供新 Cookie

```bash
cd .system-skills/xiaohongshu-scraper/scripts
python -c "from playwright.sync_api import sync_playwright; print('Playwright 就绪')"
```

> **注意**：小红书要求登录态 Cookie。如采集失败请更新脚本中的 `web_session` 和 `id_token` 值。

**输出示例：**

> "环境检查通过。请确保 Cookie 有效（web_session / id_token）。"

### 步骤 3：搜索采集

参考 `references/data-fields-spec.md` 中的字段说明。

**执行流���：**

1. 启动浏览器，注入登录 Cookie
2. 访问搜索结果页 `https://www.xiaohongshu.com/search_result?keyword={keyword}`
3. 注册 API 响应拦截器（监听 `/search/` 端点）
4. 等待页面加载（6 秒），如不够则滚动一次加载更多
5. 从拦截到的 API 响应中解析笔记基础信息
6. 按 note_id 去重

```bash
cd .system-skills/xiaohongshu-scraper/scripts
python scraper.py
```

**输出示例：**

> "搜索阶段完成：拦截到 {N} 条笔记。"

### 步�� 4：逐条获取详情

**执行流程：**

1. 过滤无效笔记（无标题或无作者的广告/插入内容）
2. 逐条导航到笔记详情页 `https://www.xiaohongshu.com/explore/{note_id}`
3. 三层数据提取：
   - **SSR __INITIAL_STATE__**（最优）— 从 `window.__INITIAL_STATE__.note.noteDetailMap` 提取正文和视频真实 URL
   - **API 响应拦截**（次优）— 从 `/api/sns/web/v1/feed` 或 `/api/sns/web/v2/note` 提取
   - **DOM 解析**（兜底）— 从 `#detail-desc` 等选择器提取正文（不提取视频，DOM 只有 blob URL）
4. 清理 blob: 开头的无效视频 URL
5. 每条间隔 1.5 秒，避免频率限制

**视频 URL 提取路径（按优先级）：**
1. `media.stream.h264[].masterUrl`
2. `media.stream.h264[].backupUrls[0]`
3. 直接属性：`video.url`、`video.h264Url`、`video.originVideoUrl`
4. 构造：`https://sns-video-bd.xhscdn.com/{originVideoKey}`

**输出示例：**

> "详情获取完成：{N} 条有正文，{M} 条有视频链接。"

### 步骤 5：结果保存与汇总

**执行流程：**

1. 汇总所有笔记数据
2. 保存到 search_results.json
3. 展示采集摘要

**输出示例：**

> "采集完成：
> - 关键词：{keyword}
> - 总计：{N} 条笔记
> - 图文笔记：{X} 条
> - 视频笔记：{Y} 条（{Z} 条成功提取视频 URL）
> - 数据文件：search_results.json"

## 多轮对话支持

本技能支持增量式交互，用户可在任意步骤后追加指令：

| 用户指令示例 | 系统���应 |
|---|---|
| "换个关键词搜索" | 修改 KEYWORD 重新执行搜索 |
| "多抓一些，要30条" | 修改 MAX_NOTES 重新搜索 |
| "看看抓到的内容" | 读取 JSON 并展示笔记标题和正文摘要 |
| "只要视频笔记" | 从结果中筛选 type="video" |
| "导出成 CSV" | 将 JSON 转换为 CSV |
| "Cookie 过期了，用新的" | 更新脚本中的 Cookie 值 |
| "把结果上传到飞书" | 编写上传脚本，调用 feishu_api 上传 |

每轮对话精准承接上下文，无需重复输入历史指令。

## 重要注意事��

1. **Cookie 必须有效**：小红书要求登录态，Cookie 过期会导致采集失败。需定期更新 `web_session` 和 `id_token`
2. **Cookie 为敏感信息**：不应在日志或输出中暴露完整 Cookie 值
3. **视频 URL 特殊处理**：小红书视频在浏览器中显示为 blob: URL，必须从 SSR 数据或 API 响应中提取真实 URL
4. **请求频率控制**：详情页访问间隔 1.5 秒��避免触发反爬
5. **编码处理**：脚本已内置 Windows UTF-8 编码修复
6. **浏览器窗口**：headless=False，采集过程中浏览器可见
7. **搜索关键词当前硬编码**：KEYWORD 变量在脚本顶部定义，修改关键词需编辑此变量
8. **广告过滤**：自动过滤无标题或无作者的广告/插入笔记
