import json
import sys
import io
import argparse
from datetime import datetime
from urllib.parse import quote

from playwright.sync_api import sync_playwright

# 修复 Windows 终端编码问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")


def parse_args():
    parser = argparse.ArgumentParser(
        description="小红书搜索爬虫（支持页面原生筛选）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  python scraper.py 留学 -n 300                         # 爬300条
  python scraper.py 留学 --sort 最多点赞                  # 按点赞排序
  python scraper.py 留学 --sort 最多评论 --type 图文       # 评论最多的图文
  python scraper.py 留学 --sort 最新 --time 一周内         # 最近一周最新
  python scraper.py 留学 --sort 最多收藏 --time 半年内     # 半年内收藏最多
  python scraper.py 留学 --min-likes 500 --sort-by likes  # 点赞≥500并排序
        """,
    )
    parser.add_argument("keyword", nargs="?", default="留学", help="搜索关键词（默认: 留学）")
    parser.add_argument("-n", "--count", type=int, default=300, help="抓取数量（默认: 300）")
    parser.add_argument("-o", "--output", default=None, help="输出文件名（默认: {keyword}_results.json）")

    # ===== 小红书页面原生筛选（点击筛选面板） =====
    native = parser.add_argument_group("页面筛选（小红书原生）")
    native.add_argument("--sort", default="综合",
                        choices=["综合", "最新", "最多点赞", "最多评论", "最多收藏"],
                        help="排序依据（默认: 综合）")
    native.add_argument("--type", default="不限",
                        choices=["不限", "视频", "图文"],
                        help="笔记类型（默认: 不限）")
    native.add_argument("--time", default="不限",
                        choices=["不限", "一天内", "一周内", "半年内"],
                        help="发布时间（默认: 不限）")

    # ===== 本地二次筛选 =====
    local = parser.add_argument_group("本地二次筛选（爬取后过滤）")
    local.add_argument("--min-likes", type=int, default=0, help="最低点赞数")
    local.add_argument("--min-comments", type=int, default=0, help="最低评论数")
    local.add_argument("--min-collected", type=int, default=0, help="最低收藏数")
    local.add_argument("--filter-keyword", default=None, help="标题/正文必须包含该关键词")
    local.add_argument("--after", default=None, help="只保留该日期之后（格式: 2024-01-01）")
    local.add_argument("--before", default=None, help="只保留该日期之前（格式: 2025-12-31）")
    local.add_argument("--sort-by", default=None,
                        choices=["likes", "comments", "collected", "time"],
                        help="结果二次排序: likes/comments/collected/time")

    # ===== 其他 =====
    parser.add_argument("--no-detail", action="store_true", help="跳过详情获取（更快）")
    return parser.parse_args()


args = parse_args()
KEYWORD = args.keyword
MAX_NOTES = args.count
OUTPUT_FILE = args.output or f"{KEYWORD}_results.json"
SEARCH_URL = f"https://www.xiaohongshu.com/search_result?keyword={quote(KEYWORD)}&source=web_search_result_notes"

# 登录 cookies
COOKIES = [
    {
        "name": "web_session",
        "value": "040069b90b0bf229f609805be73b4b98a77fdd",
        "domain": ".xiaohongshu.com",
        "path": "/",
        "httpOnly": True,
        "secure": True,
    },
    {
        "name": "id_token",
        "value": "VjEAAPdKNsKK8nFdpfr2v5uzpx8nO4VVRbl2Le++IIFfX0PjEIlSz1g3K2YwQExEr28zz0WCynJV1IxmMZGhZZtfg3S69ZENzqnnglRHvXHnCqCKPn/RupfT0RQWEuvEs8GgGCYp",
        "domain": ".xiaohongshu.com",
        "path": "/",
        "httpOnly": True,
        "secure": True,
    },
]


def parse_note(item: dict) -> dict | None:
    """从搜索 API 响应中解析单条笔记基础信息。"""
    try:
        note = item.get("note_card") or item
        note_id = item.get("id", "") or note.get("note_id", "") or note.get("id", "")
        if not note_id:
            return None

        user = note.get("user", {})
        interact_info = note.get("interact_info", {})
        cover = ""
        if isinstance(note.get("cover"), dict):
            cover = note["cover"].get("url_default", "") or note["cover"].get("url", "")

        # xsec_token: 小红书反盗链参数，没有它裸链接打不开
        xsec_token = item.get("xsec_token", "")

        note_url = f"https://www.xiaohongshu.com/explore/{note_id}"
        if xsec_token:
            note_url += f"?xsec_token={quote(xsec_token)}&xsec_source=pc_search"

        # 从 note_id 提取发布时间（前8位十六进制 = Unix 时间戳）
        publish_time = ""
        try:
            ts = int(note_id[:8], 16)
            publish_time = datetime.fromtimestamp(ts).strftime("%Y-%m-%d %H:%M:%S")
        except (ValueError, OSError):
            pass

        return {
            "note_id": note_id,
            "title": note.get("display_title", "") or note.get("title", ""),
            "type": note.get("type", ""),
            "author": user.get("nickname", ""),
            "author_id": user.get("user_id", "") or user.get("userid", ""),
            "avatar": user.get("avatar", ""),
            "liked_count": str(interact_info.get("liked_count", "0")),
            "comment_count": str(interact_info.get("comment_count", "0")),
            "collected_count": str(interact_info.get("collected_count", "0")),
            "share_count": str(interact_info.get("share_count", "0")),
            "publish_time": publish_time,
            "cover": cover,
            "note_url": note_url,
            # 详情页补充
            "content": "",
            "video_url": "",
        }
    except Exception:
        return None


def fetch_note_detail(page, note: dict) -> dict:
    """访问笔记详情页，获取正文内容或视频 URL。"""
    note_url = note["note_url"]
    note_type = note["type"]
    print(f"    获取详情: {note['title'][:30]}... ({note_type})")

    detail_data = {}

    def handle_detail_response(response):
        url = response.url
        if "/api/sns/web/v1/feed" not in url and "/api/sns/web/v2/note" not in url:
            return
        try:
            if response.status != 200:
                return
            body = response.json()
            if isinstance(body, dict):
                detail_data["body"] = body
        except Exception:
            pass

    page.on("response", handle_detail_response)

    try:
        page.goto(note_url, wait_until="domcontentloaded", timeout=30000)
        page.wait_for_timeout(3000)

        # 优先从 SSR __INITIAL_STATE__ 提取（数据最完整，视频有真实 URL）
        _parse_from_ssr(page, note)

        # 补充：从拦截的 API 中提取
        if (not note["content"] or (note_type == "video" and not note["video_url"])):
            if detail_data.get("body"):
                _parse_detail_api(detail_data["body"], note)

        # 最后兜底：从 DOM 提取正文（不取视频，DOM 只能拿到 blob URL）
        if not note["content"]:
            _parse_detail_dom(page, note)

    except Exception as e:
        print(f"      获取详情失败: {e}")
    finally:
        page.remove_listener("response", handle_detail_response)

    return note


def _parse_from_ssr(page, note: dict):
    """从 __INITIAL_STATE__ 提取笔记详情（最完整的数据源）。"""
    result = page.evaluate("""() => {
        const data = { content: '', video_url: '' };
        try {
            const state = window.__INITIAL_STATE__;
            if (!state) return data;

            // 笔记详情在 note.noteDetailMap 中
            const noteMap = state.note && state.note.noteDetailMap;
            if (!noteMap) return data;

            for (const [key, val] of Object.entries(noteMap)) {
                const n = val.note || val;

                // 正文
                if (n.desc && !data.content) {
                    data.content = n.desc;
                }

                // 视频真实 URL
                if (n.video) {
                    const v = n.video;
                    const consumer = v.consumer || {};
                    const originVideoKey = consumer.originVideoKey || v.consumer?.originVideoKey || '';

                    // 方式1: media.stream
                    const media = v.media || {};
                    const stream = media.stream || {};
                    const codecs = stream.h264 || stream.h265 || stream.av1 || [];
                    for (const codec of codecs) {
                        const url = codec.masterUrl || codec.master_url || '';
                        if (url && !url.startsWith('blob:')) {
                            data.video_url = url;
                            break;
                        }
                        const backups = codec.backupUrls || codec.backup_urls || [];
                        for (const bu of backups) {
                            if (bu && !bu.startsWith('blob:')) {
                                data.video_url = bu;
                                break;
                            }
                        }
                        if (data.video_url) break;
                    }

                    // 方式2: 直接属性
                    if (!data.video_url) {
                        const candidates = [
                            v.url, v.h264Url, v.h264_url,
                            v.originVideoUrl, v.origin_video_url,
                        ];
                        for (const c of candidates) {
                            if (c && typeof c === 'string' && !c.startsWith('blob:')) {
                                data.video_url = c;
                                break;
                            }
                        }
                    }

                    // 方式3: 用 originVideoKey 构造 URL
                    if (!data.video_url && originVideoKey) {
                        data.video_url = 'https://sns-video-bd.xhscdn.com/' + originVideoKey;
                    }
                }
            }
        } catch(e) {}
        return data;
    }""")

    if result.get("content"):
        note["content"] = result["content"]
    if result.get("video_url"):
        note["video_url"] = result["video_url"]


def _parse_detail_api(body: dict, note: dict):
    """从详情 API 响应中提取内容。"""
    # 尝试多种路径找到笔记详情
    items = (
        body.get("data", {}).get("items", [])
        or body.get("data", {}).get("notes", [])
        or []
    )
    if not items:
        # 尝试 feed 接口的结构
        item = body.get("data", {}).get("note", {})
        if item:
            items = [item]

    for item in items:
        detail = item.get("note_card") or item
        note_id = item.get("id", "") or detail.get("note_id", "")

        # 正文内容
        desc = detail.get("desc", "")
        if desc:
            note["content"] = desc

        # 视频 URL
        video = detail.get("video", {})
        if isinstance(video, dict):
            # 多种视频 URL 路径
            media = video.get("media", {})
            stream = media.get("stream", {}) if isinstance(media, dict) else {}
            # h264 流
            h264 = stream.get("h264", []) or stream.get("h265", [])
            if h264 and isinstance(h264, list):
                for s in h264:
                    url_list = s.get("master_url") or s.get("backup_urls", [""])[0]
                    if url_list:
                        note["video_url"] = url_list if isinstance(url_list, str) else url_list[0]
                        break
            # 直接 URL
            if not note["video_url"]:
                note["video_url"] = (
                    video.get("url", "")
                    or video.get("h264_url", "")
                    or video.get("play_addr", {}).get("url", "")
                    if isinstance(video.get("play_addr"), dict) else ""
                )


def _parse_detail_dom(page, note: dict):
    """从页面 DOM 提取内容和视频。"""
    result = page.evaluate("""() => {
        const data = { content: '', video_url: '' };

        // 提取正文 - 尝试多种选择器
        const descSelectors = [
            '#detail-desc',
            '[class*="note-text"]',
            '[class*="content"] [class*="desc"]',
            '[id="detail-desc"]',
            'article',
            '[class*="note-content"]',
        ];
        for (const sel of descSelectors) {
            const el = document.querySelector(sel);
            if (el && el.textContent.trim()) {
                data.content = el.textContent.trim();
                break;
            }
        }

        // 不从 DOM video 标签提取（只能拿到 blob: URL）

        // 也从 SSR 数据中提取
        if (!data.content || !data.video_url) {
            try {
                const state = window.__INITIAL_STATE__;
                if (state) {
                    const noteData = state.note || {};
                    const noteDetail = noteData.noteDetailMap || noteData.note || {};
                    // 遍历找到笔记详情
                    for (const [key, val] of Object.entries(noteDetail)) {
                        const n = val.note || val;
                        if (n.desc && !data.content) data.content = n.desc;
                        if (n.video && !data.video_url) {
                            const v = n.video;
                            const media = v.media || {};
                            const stream = media.stream || {};
                            const h264 = stream.h264 || stream.h265 || [];
                            if (h264.length > 0) {
                                data.video_url = h264[0].master_url || (h264[0].backup_urls || [''])[0] || '';
                            }
                            if (!data.video_url) {
                                data.video_url = v.url || v.h264_url || '';
                            }
                        }
                    }
                }
            } catch(e) {}
        }

        return data;
    }""")

    if result.get("content") and not note["content"]:
        note["content"] = result["content"]
    if result.get("video_url") and not note["video_url"]:
        note["video_url"] = result["video_url"]


def _parse_count(val) -> int:
    """安全解析数字字段（可能是 str 或 int）。"""
    try:
        return int(val)
    except (ValueError, TypeError):
        return 0


def apply_filters(note: dict) -> bool:
    """根据命令行筛选条件判断笔记是否保留。"""
    # 点赞数筛选
    if args.min_likes > 0 and _parse_count(note.get("liked_count", "0")) < args.min_likes:
        return False

    # 评论数筛选
    if args.min_comments > 0 and _parse_count(note.get("comment_count", "0")) < args.min_comments:
        return False

    # 收藏数筛选
    if args.min_collected > 0 and _parse_count(note.get("collected_count", "0")) < args.min_collected:
        return False

    # 标题关键词筛选
    if args.filter_keyword:
        title = note.get("title", "")
        content = note.get("content", "")
        if args.filter_keyword not in title and args.filter_keyword not in content:
            return False

    # 时间筛选
    publish_time = note.get("publish_time", "")
    if publish_time:
        if args.after and publish_time[:10] < args.after:
            return False
        if args.before and publish_time[:10] > args.before:
            return False

    return True


def _try_click(page, text, timeout=5000):
    """尝试多种方式点击包含指定文字的元素。"""
    # 策略1: get_by_text 精确匹配
    try:
        el = page.get_by_text(text, exact=True).first
        if el.is_visible(timeout=timeout):
            el.click()
            return True
    except Exception:
        pass
    # 策略2: JS 点击 — 精确匹配 textContent.trim()
    try:
        clicked = page.evaluate(f"""() => {{
            const els = [...document.querySelectorAll('span, div, button, a, li, label, p')];
            const target = els.find(e => e.textContent.trim() === '{text}' && e.offsetParent !== null);
            if (target) {{ target.click(); return true; }}
            return false;
        }}""")
        if clicked:
            return True
    except Exception:
        pass
    # 策略3: JS 点击 — innerText 包含匹配（处理子元素拆分文字的情况）
    try:
        clicked = page.evaluate(f"""() => {{
            const els = [...document.querySelectorAll('span, div, button, a, li, label, p')];
            // 找最小的包含目标文字的叶子元素
            const candidates = els.filter(e =>
                e.innerText && e.innerText.trim() === '{text}'
                && e.offsetParent !== null
                && e.children.length === 0
            );
            if (candidates.length > 0) {{
                candidates[0].click();
                return true;
            }}
            // 再试包含匹配
            const fallback = els.find(e =>
                e.innerText && e.innerText.includes('{text}')
                && e.offsetParent !== null
                && e.getBoundingClientRect().width < 200
            );
            if (fallback) {{ fallback.click(); return true; }}
            return false;
        }}""")
        if clicked:
            return True
    except Exception:
        pass
    return False


def _debug_filter_panel(page):
    """调试：打印筛选面板中所有可见的文本选项。"""
    texts = page.evaluate("""() => {
        const els = [...document.querySelectorAll('span, div, button, a, li, label')];
        const keywords = ['综合', '最新', '点赞', '评论', '收藏', '视频', '图文',
                          '不限', '一天', '一周', '半年', '筛选', '排序'];
        const results = [];
        for (const el of els) {
            const t = (el.innerText || el.textContent || '').trim();
            if (t && t.length < 20 && keywords.some(k => t.includes(k)) && el.offsetParent !== null) {
                const tag = el.tagName.toLowerCase();
                const cls = (el.className || '').toString().slice(0, 40);
                results.push(`<${tag} class="${cls}"> ${t}`);
            }
        }
        return [...new Set(results)].slice(0, 30);
    }""")
    if texts:
        print("    [调试] 筛选面板可见元素:")
        for t in texts:
            print(f"      {t}")
    return texts


def _open_filter_panel(page):
    """打开筛选面板（不会触发搜索 API）。"""
    print(f"  应用页面筛选: 排序={args.sort}, 类型={args.type}, 时间={args.time}")
    try:
        page.evaluate("""() => {
            const filterEl = document.querySelector('.filter, [class*="filter-icon"], [class*="search-filter"]');
            if (filterEl) { filterEl.click(); return; }
            const spans = [...document.querySelectorAll('span, div')];
            const btn = spans.find(e => e.textContent.trim() === '筛选' && e.offsetParent !== null);
            if (btn) btn.click();
        }""")
    except Exception:
        pass
    page.wait_for_timeout(2000)

    panel_ok = page.evaluate("""() => {
        const all = document.body.innerText;
        return all.includes('排序依据') || all.includes('最多点赞') || all.includes('笔记类型');
    }""")
    if panel_ok:
        print("    ✓ 筛选面板已打开")
    else:
        print("    筛选面板未展开，再试一次...")
        page.evaluate("""() => {
            const el = document.querySelector('.filter, [class*="filter"]');
            if (el) el.click();
        }""")
        page.wait_for_timeout(2000)


def _apply_filter_options(page):
    """点击筛选选项（每次点击会触发搜索 API 请求）。"""
    if args.sort != "综合":
        if _try_click(page, args.sort):
            page.wait_for_timeout(3000)  # 等 API 返回
            print(f"    ✓ 排序: {args.sort}")
        else:
            print(f"    ✗ 排序「{args.sort}」未找到")
            _debug_filter_panel(page)

    if args.type != "不限":
        if _try_click(page, args.type):
            page.wait_for_timeout(3000)
            print(f"    ✓ 类型: {args.type}")
        else:
            print(f"    ✗ 类型「{args.type}」未找到")

    if args.time != "不限":
        if _try_click(page, args.time):
            page.wait_for_timeout(3000)
            print(f"    ✓ 时间: {args.time}")
        else:
            print(f"    ✗ 时间「{args.time}」未找到")


def _close_filter_panel(page):
    """关闭筛选面板。"""
    if _try_click(page, "收起", timeout=2000):
        pass
    else:
        try:
            page.evaluate("""() => {
                const el = document.querySelector('.filter, [class*="filter"]');
                if (el) el.click();
            }""")
        except Exception:
            pass
    page.wait_for_timeout(1000)
    print("  面板已关闭，开始爬取...")


def scrape():
    collected = {}
    filtered_out = 0

    def handle_response(response):
        nonlocal filtered_out
        url = response.url
        if "/search/" not in url:
            return
        try:
            if response.status != 200:
                return
            content_type = response.headers.get("content-type", "")
            if "json" not in content_type:
                return
            body = response.json()
            data = body.get("data") if isinstance(body, dict) else None
            if not isinstance(data, dict):
                return
            items = data.get("items", []) or data.get("notes", [])
            if not items:
                return
            count = 0
            for item in items:
                if len(collected) >= MAX_NOTES:
                    break
                parsed = parse_note(item)
                if parsed and parsed["note_id"] not in collected:
                    if apply_filters(parsed):
                        collected[parsed["note_id"]] = parsed
                        count += 1
                    else:
                        filtered_out += 1
            if count > 0:
                print(f"  拦截到 {count} 条新笔记 (总计: {len(collected)}/{MAX_NOTES}, 已过滤: {filtered_out})")
        except Exception:
            pass

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(
            user_agent=(
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/120.0.0.0 Safari/537.36"
            ),
            locale="zh-CN",
            viewport={"width": 1440, "height": 900},
        )
        context.add_cookies(COOKIES)
        page = context.new_page()
        # 注意：不在这里挂监听器，等筛选完成后再挂，避免拿到未筛选的数据

        # 1. 搜索 + 应用筛选 + 持续滚动
        # 展示配置摘要
        native_desc = []
        if args.sort != "综合":
            native_desc.append(f"排序={args.sort}")
        if args.type != "不限":
            native_desc.append(f"类型={args.type}")
        if args.time != "不限":
            native_desc.append(f"时间={args.time}")

        local_desc = []
        if args.min_likes > 0:
            local_desc.append(f"点赞≥{args.min_likes}")
        if args.min_comments > 0:
            local_desc.append(f"评论≥{args.min_comments}")
        if args.min_collected > 0:
            local_desc.append(f"收藏≥{args.min_collected}")
        if args.filter_keyword:
            local_desc.append(f"含「{args.filter_keyword}」")
        if args.after:
            local_desc.append(f">{args.after}")
        if args.before:
            local_desc.append(f"<{args.before}")
        if args.sort_by:
            local_desc.append(f"按{args.sort_by}排序")

        desc_parts = []
        if native_desc:
            desc_parts.append(f"页面筛选: {', '.join(native_desc)}")
        if local_desc:
            desc_parts.append(f"本地筛选: {', '.join(local_desc)}")
        filter_str = f" [{'; '.join(desc_parts)}]" if desc_parts else ""

        need_native = (args.sort != "综合" or args.type != "不限" or args.time != "不限")

        print(f"正在搜索小红书: \"{KEYWORD}\" (目标 {MAX_NOTES} 条){filter_str}...")

        if need_native:
            # 有筛选：先加载页面（不监听），打开筛选面板，
            # 然后挂监听器，再点筛选选项（此时会触发筛选后的 API 请求被监听到）
            page.goto(SEARCH_URL, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(6000)

            # 打开筛选面板（这一步不会触发搜索 API）
            _open_filter_panel(page)

            # 挂上监听器，准备捕获筛选触发的 API 请求
            page.on("response", handle_response)

            # 点击筛选选项（每次点击会触发新的搜索 API → 被监听器捕获）
            _apply_filter_options(page)

            # 关闭面板
            _close_filter_panel(page)
            page.wait_for_timeout(2000)
        else:
            # 无筛选：挂监听器后直接加载
            page.on("response", handle_response)
            page.goto(SEARCH_URL, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(6000)

        print(f"  已收集 {len(collected)} 条笔记")

        # 持续滚动直到收集够或无法加载更多
        no_new_count = 0  # 连续无新数据的滚动次数
        max_stale_scrolls = 10  # 连续10次滚动无新数据则停止
        scroll_round = 0

        while len(collected) < MAX_NOTES and no_new_count < max_stale_scrolls:
            prev_count = len(collected)
            scroll_round += 1

            # 滚动页面
            page.mouse.wheel(0, 1500)
            page.wait_for_timeout(2000 + (scroll_round % 5) * 500)  # 间隔略有变化，模拟人类

            current_count = len(collected)
            if current_count > prev_count:
                no_new_count = 0
                if scroll_round % 5 == 0:
                    print(f"  [滚动 {scroll_round}] 已收集 {current_count}/{MAX_NOTES} (过滤: {filtered_out})")
            else:
                no_new_count += 1
                if no_new_count >= 3:
                    # 尝试更大幅度滚动
                    page.mouse.wheel(0, 3000)
                    page.wait_for_timeout(3000)

        if no_new_count >= max_stale_scrolls:
            print(f"  连续 {max_stale_scrolls} 次滚动无新数据，搜索结果可能已到底。")

        print(f"  搜索阶段完成: 收集 {len(collected)} 条, 过滤掉 {filtered_out} 条, 共滚动 {scroll_round} 次")

        # 移除搜索监听，准备逐条获取详情
        page.remove_listener("response", handle_response)

        # 2. 逐条获取详情
        notes = [
            n for n in list(collected.values())[:MAX_NOTES]
            if n.get("title") and n.get("author")
        ]

        if not args.no_detail:
            print(f"\n开始获取 {len(notes)} 条笔记的详情...")
            for i, note in enumerate(notes):
                print(f"  [{i + 1}/{len(notes)}]", end="")
                fetch_note_detail(page, note)
                # 清理 blob URL
                if note["video_url"].startswith("blob:"):
                    note["video_url"] = ""
                has_content = "有正文" if note["content"] else "无正文"
                has_video = "有视频" if note["video_url"] else "无视频"
                print(f"      -> {has_content}, {has_video}")

                # 详情获取后再做一次关键词筛选（因为现在有正文了）
                if args.filter_keyword and not apply_filters(note):
                    note["_filtered"] = True
                    print(f"        (正文不含「{args.filter_keyword}」, 已标记过滤)")

                page.wait_for_timeout(1500)

            # 移除被正文筛选掉的
            if args.filter_keyword:
                before = len(notes)
                notes = [n for n in notes if not n.get("_filtered")]
                for n in notes:
                    n.pop("_filtered", None)
                if before > len(notes):
                    print(f"  详情筛选后剩余 {len(notes)} 条 (移除 {before - len(notes)} 条)")
        else:
            print(f"\n跳过详情获取（--no-detail）")

        browser.close()

    if notes:
        # 二次排序
        if args.sort_by:
            sort_key_map = {
                "likes": lambda n: _parse_count(n.get("liked_count", "0")),
                "comments": lambda n: _parse_count(n.get("comment_count", "0")),
                "collected": lambda n: _parse_count(n.get("collected_count", "0")),
                "time": lambda n: n.get("publish_time", ""),
            }
            sort_fn = sort_key_map[args.sort_by]
            notes.sort(key=sort_fn, reverse=True)
            print(f"  已按 {args.sort_by} 降序排列")

        result = {
            "scraped_at": datetime.now().isoformat(),
            "keyword": KEYWORD,
            "total": len(notes),
            "filters": {
                "native": {
                    "sort": args.sort,
                    "type": args.type,
                    "time": args.time,
                },
                "local": {
                    "min_likes": args.min_likes,
                    "min_comments": args.min_comments,
                    "min_collected": args.min_collected,
                    "filter_keyword": args.filter_keyword,
                    "after": args.after,
                    "before": args.before,
                    "sort_by": args.sort_by,
                },
            },
            "notes": notes,
        }
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        detail_str = "含详情" if not args.no_detail else "仅列表"
        print(f"\n完成！共抓取 {len(notes)} 条笔记（{detail_str}），已保存到 {OUTPUT_FILE}")
    else:
        print("\n未能抓取到数据。Cookie 可能已过期。")


if __name__ == "__main__":
    scrape()
