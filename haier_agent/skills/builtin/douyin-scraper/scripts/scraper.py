import argparse
import json
import sys
import io
import re
from datetime import datetime
from urllib.parse import quote

from playwright.sync_api import sync_playwright

# 修复 Windows 终端编码问题
sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

OUTPUT_FILE = "search_results.json"
COOKIES_FILE = "cookies.json"


def load_cookies() -> list:
    """从 cookies.json 加载 cookie，兼容浏览器导出格式。"""
    import os
    if not os.path.exists(COOKIES_FILE):
        return []
    try:
        with open(COOKIES_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
    except Exception:
        return []

    cookies = []
    for c in raw:
        cookie = {
            "name": c["name"],
            "value": c["value"],
            "domain": c.get("domain", ".douyin.com"),
            "path": c.get("path", "/"),
        }
        if c.get("httpOnly") is not None:
            cookie["httpOnly"] = c["httpOnly"]
        if c.get("secure") is not None:
            cookie["secure"] = c["secure"]
        # Playwright sameSite 只接受 "Strict"/"Lax"/"None"
        ss = c.get("sameSite")
        if ss == "no_restriction":
            cookie["sameSite"] = "None"
        elif ss in ("lax", "strict"):
            cookie["sameSite"] = ss.capitalize()
        cookies.append(cookie)
    return cookies


def get_user_input() -> dict:
    """获取用户输入的关键词和筛选条件。"""
    print("=" * 50)
    print("  抖音视频搜索工具")
    print("=" * 50)

    keyword = input("\n请输入搜索关键词: ").strip()
    if not keyword:
        print("关键词不能为空！")
        sys.exit(1)

    print("\n--- 筛选条件（直接回车跳过使用默认值）---")

    # 排序方式
    print("\n排序方式:")
    print("  0 - 综合排序（默认）")
    print("  1 - 最多点赞")
    print("  2 - 最新发布")
    sort_input = input("请选择 [0/1/2]: ").strip()
    sort_type = int(sort_input) if sort_input in ("0", "1", "2") else 0

    # 发布时间
    print("\n发布时间:")
    print("  0 - 不限（默认）")
    print("  1 - 一天内")
    print("  7 - 一周内")
    print("  180 - 半年内")
    time_input = input("请选择 [0/1/7/180]: ").strip()
    publish_time = int(time_input) if time_input in ("0", "1", "7", "180") else 0

    # 视频时长
    print("\n视频时长:")
    print("  0 - 不限（默认）")
    print("  1 - 1分钟以下")
    print("  2 - 1-5分钟")
    print("  3 - 5分钟以上")
    duration_input = input("请选择 [0/1/2/3]: ").strip()
    duration = int(duration_input) if duration_input in ("0", "1", "2", "3") else 0

    # 抓取数量
    count_input = input("\n抓取数量（默认20）: ").strip()
    max_count = int(count_input) if count_input.isdigit() and int(count_input) > 0 else 20

    config = {
        "keyword": keyword,
        "sort_type": sort_type,
        "publish_time": publish_time,
        "duration": duration,
        "max_count": max_count,
    }

    sort_labels = {0: "综合排序", 1: "最多点赞", 2: "最新发布"}
    time_labels = {0: "不限", 1: "一天内", 7: "一周内", 180: "半年内"}
    dur_labels = {0: "不限", 1: "1分钟以下", 2: "1-5分钟", 3: "5分钟以上"}

    print(f"\n搜索配置:")
    print(f"  关键词: {keyword}")
    print(f"  排序: {sort_labels.get(sort_type, '综合排序')}")
    print(f"  时间: {time_labels.get(publish_time, '不限')}")
    print(f"  时长: {dur_labels.get(duration, '不限')}")
    print(f"  数量: {max_count}")
    print()

    return config


def build_search_url(config: dict) -> str:
    """构建抖音搜索 URL。"""
    keyword = config["keyword"]
    sort_type = config["sort_type"]
    publish_time = config["publish_time"]
    duration = config["duration"]

    url = f"https://www.douyin.com/search/{quote(keyword)}?type=video"

    if sort_type:
        url += f"&sort_type={sort_type}"
    if publish_time:
        url += f"&publish_time={publish_time}"
    if duration:
        url += f"&duration={duration}"

    return url


def parse_video_item(item: dict) -> dict | None:
    """从 API 响应中解析单个视频数据。"""
    try:
        aweme = item.get("aweme_info") or item

        aweme_id = str(aweme.get("aweme_id", "") or item.get("aweme_id", ""))
        if not aweme_id:
            return None

        # 作者信息
        author = aweme.get("author", {}) or {}
        author_uid = str(author.get("uid", "") or author.get("user_id", ""))
        author_nickname = author.get("nickname", "")
        author_sec_uid = author.get("sec_uid", "")
        author_signature = author.get("signature", "")

        # 互动数据
        statistics = aweme.get("statistics", {}) or {}
        digg_count = statistics.get("digg_count", 0)
        comment_count = statistics.get("comment_count", 0)
        share_count = statistics.get("share_count", 0)
        play_count = statistics.get("play_count", 0)
        collect_count = statistics.get("collect_count", 0)

        # 视频描述
        desc = aweme.get("desc", "")

        # 发布时间
        create_time_ts = aweme.get("create_time", 0)
        try:
            create_time = datetime.fromtimestamp(int(create_time_ts)).strftime("%Y-%m-%d %H:%M:%S") if create_time_ts else ""
        except (ValueError, OSError):
            create_time = ""

        # 视频时长（秒）
        video_info = aweme.get("video", {}) or {}
        duration = video_info.get("duration", 0)
        if isinstance(duration, int) and duration > 1000:
            duration = duration // 1000  # 毫秒转秒

        # 封面
        cover = ""
        cover_info = video_info.get("cover", {}) or video_info.get("origin_cover", {}) or {}
        url_list = cover_info.get("url_list", [])
        if url_list:
            cover = url_list[0]

        # 视频播放地址
        video_url = ""
        play_addr = video_info.get("play_addr", {}) or {}
        play_url_list = play_addr.get("url_list", [])
        if play_url_list:
            video_url = play_url_list[0]

        # 备选: bit_rate 中取更高清版本
        if not video_url:
            bit_rate_list = video_info.get("bit_rate", [])
            if bit_rate_list:
                # 取码率最高的
                best = max(bit_rate_list, key=lambda x: x.get("bit_rate", 0), default={})
                play_addr2 = best.get("play_addr", {}) or {}
                urls2 = play_addr2.get("url_list", [])
                if urls2:
                    video_url = urls2[0]

        # 音乐信息
        music = aweme.get("music", {}) or {}
        music_title = music.get("title", "")

        # 话题/标签
        text_extra = aweme.get("text_extra", []) or []
        hashtags = [t.get("hashtag_name", "") for t in text_extra if t.get("hashtag_name")]

        # 视频页面链接
        page_url = f"https://www.douyin.com/video/{aweme_id}"

        return {
            "aweme_id": aweme_id,
            "desc": desc,
            "author_nickname": author_nickname,
            "author_uid": author_uid,
            "author_sec_uid": author_sec_uid,
            "author_signature": author_signature,
            "create_time": create_time,
            "duration_seconds": duration,
            "play_count": play_count,
            "digg_count": digg_count,
            "comment_count": comment_count,
            "share_count": share_count,
            "collect_count": collect_count,
            "music_title": music_title,
            "hashtags": hashtags,
            "cover_url": cover,
            "video_url": video_url,
            "page_url": page_url,
        }
    except Exception as e:
        print(f"  解析视频数据失败: {e}")
        return None


def _wait_for_captcha(page, timeout_ms=60000):
    """检测验证码弹窗，等待用户手动完成验证。"""
    captcha_selectors = [
        'div[class*="captcha"]',
        'div[class*="verify"]',
        'div[class*="验证"]',
        'iframe[src*="captcha"]',
        '#captcha_container',
        'div.captcha_verify_container',
    ]
    for sel in captcha_selectors:
        try:
            el = page.query_selector(sel)
            if el and el.is_visible():
                print("\n⚠ 检测到验证码！请在浏览器中手动完成验证...")
                # 等待验证码消失
                try:
                    page.wait_for_selector(sel, state="hidden", timeout=timeout_ms)
                    print("  验证通过！继续抓取...")
                except Exception:
                    print("  验证超时，继续尝试...")
                page.wait_for_timeout(3000)
                return True
        except Exception:
            continue
    return False


def scrape(config: dict):
    """主抓取逻辑。"""
    keyword = config["keyword"]
    max_count = config["max_count"]
    search_url = build_search_url(config)

    collected = {}  # aweme_id -> video dict

    def handle_response(response):
        """拦截搜索 API 响应。"""
        url = response.url
        # 抖音搜索 API 端点
        if "/aweme/v1/web/search/item/" not in url and "/aweme/v1/web/general/search/" not in url:
            return
        try:
            if response.status != 200:
                return
            content_type = response.headers.get("content-type", "")
            if "json" not in content_type:
                return
            body = response.json()

            # 搜索结果在 data 中
            data = body.get("data", [])
            if not isinstance(data, list):
                data = body.get("aweme_list", []) or body.get("data", {}).get("data", []) if isinstance(body.get("data"), dict) else []

            count = 0
            for item in data:
                if len(collected) >= max_count:
                    break
                parsed = parse_video_item(item)
                if parsed and parsed["aweme_id"] not in collected:
                    collected[parsed["aweme_id"]] = parsed
                    count += 1
            if count > 0:
                print(f"  拦截到 {count} 条新视频 (总计: {len(collected)}/{max_count})")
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

        cookies = load_cookies()
        if cookies:
            context.add_cookies(cookies)
            print(f"  已加载 {len(cookies)} 条 Cookie")

        page = context.new_page()
        page.on("response", handle_response)

        print(f"正在搜索抖音: \"{keyword}\"...")
        print(f"  URL: {search_url}")

        page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
        page.wait_for_timeout(5000)

        # 检测验证码弹窗并等待手动处理
        _wait_for_captcha(page)

        # 如果没有 cookie，可能需要手动登录
        if not cookies:
            print("\n⚠ 未配置 Cookie，如果页面要求登录，请在浏览器中手动登录。")
            print("  等待 30 秒供手动操作（登录/验证）...")
            page.wait_for_timeout(30000)
            # 登录后重新访问搜索页
            current = page.url
            if "login" in current or "verify" in current or "passport" in current:
                print("  检测到登录/验证页面，再等待 30 秒...")
                page.wait_for_timeout(30000)
            page.goto(search_url, wait_until="domcontentloaded", timeout=60000)
            page.wait_for_timeout(5000)
            _wait_for_captcha(page)

        # 尝试从 SSR 数据中提取
        if len(collected) < max_count:
            _parse_ssr_data(page, collected, max_count)
            if collected:
                print(f"  从 SSR 数据提取到 {len(collected)} 条视频")

        # 滚动加载更多
        scroll_count = 0
        max_scrolls = max(max_count // 5, 10)  # 根据需要的数量决定滚动次数
        no_new_count = 0

        while len(collected) < max_count and scroll_count < max_scrolls:
            prev_count = len(collected)
            page.mouse.wheel(0, 3000)
            page.wait_for_timeout(2000 + (scroll_count % 3) * 500)
            scroll_count += 1

            # 滚动时也可能触发验证码
            _wait_for_captcha(page)

            if len(collected) == prev_count:
                no_new_count += 1
                if no_new_count >= 5:
                    print("  连续5次滚动无新数据，停止滚动")
                    break
            else:
                no_new_count = 0

            print(f"  滚动 {scroll_count}/{max_scrolls}, 已收集 {len(collected)}/{max_count}")

        # 如果 API 拦截没拿到数据，尝试从 DOM 解析
        if not collected:
            print("\n未拦截到 API 数据，尝试从页面 DOM 提取...")
            # 调试：截图和打印当前URL
            print(f"  当前URL: {page.url}")
            page.screenshot(path="debug_screenshot.png", full_page=False)
            print("  已保存截图到 debug_screenshot.png")
            _parse_from_dom(page, collected, max_count)

        page.remove_listener("response", handle_response)
        browser.close()

    # 保存结果
    videos = list(collected.values())[:max_count]
    if videos:
        result = {
            "scraped_at": datetime.now().isoformat(),
            "keyword": keyword,
            "config": {
                "sort_type": config["sort_type"],
                "publish_time": config["publish_time"],
                "duration": config["duration"],
            },
            "total": len(videos),
            "videos": videos,
        }
        with open(OUTPUT_FILE, "w", encoding="utf-8") as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"\n完成！共抓取 {len(videos)} 条视频，已保存到 {OUTPUT_FILE}")
        _print_summary(videos)
    else:
        print("\n未能抓取到数据。请检查:")
        print("  1. Cookie 是否已配置且有效")
        print("  2. 网络是否正常")
        print("  3. 是否需要手动验证（滑块等）")


def _parse_ssr_data(page, collected: dict, max_count: int):
    """从页面的 SSR __INITIAL_STATE__ 数据中提取视频。"""
    ssr_result = page.evaluate("""() => {
        try {
            // 抖音在 window.__INITIAL_STATE__ 或 self.__pace_f 中存储数据
            // 也可能在 RENDER_DATA 中
            const renderData = document.getElementById('RENDER_DATA');
            if (renderData) {
                try {
                    return { source: 'RENDER_DATA', data: JSON.parse(decodeURIComponent(renderData.textContent)) };
                } catch(e) {}
            }
            if (window.__INITIAL_STATE__) {
                return { source: '__INITIAL_STATE__', data: window.__INITIAL_STATE__ };
            }
            // 尝试从 script 标签中提取
            const scripts = document.querySelectorAll('script');
            for (const s of scripts) {
                const text = s.textContent || '';
                if (text.includes('aweme_list') || text.includes('aweme_info')) {
                    try {
                        const match = text.match(/self\\.__pace_f\\.push\\(\\[\\d+,"(.+?)"\\]\\)/);
                        if (match) return { source: 'pace', data: match[1] };
                    } catch(e) {}
                }
            }
            return null;
        } catch(e) {
            return null;
        }
    }""")

    if not ssr_result:
        return

    data = ssr_result.get("data", {})
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception:
            return

    # 递归搜索 aweme_list 或包含 aweme_info 的数组
    items = _deep_search_videos(data)
    for item in items:
        if len(collected) >= max_count:
            break
        parsed = parse_video_item(item)
        if parsed and parsed["aweme_id"] not in collected:
            collected[parsed["aweme_id"]] = parsed


def _deep_search_videos(obj, depth=0) -> list:
    """递归搜索包含视频数据的列表。"""
    if depth > 10:
        return []
    results = []
    if isinstance(obj, dict):
        # 直接匹配 aweme_list
        for key in ("aweme_list", "data", "videoList", "itemList"):
            val = obj.get(key)
            if isinstance(val, list):
                for item in val:
                    if isinstance(item, dict) and (item.get("aweme_id") or item.get("aweme_info")):
                        results.append(item)
        # 递归
        for v in obj.values():
            results.extend(_deep_search_videos(v, depth + 1))
    elif isinstance(obj, list):
        for item in obj:
            if isinstance(item, dict) and (item.get("aweme_id") or item.get("aweme_info")):
                results.append(item)
            else:
                results.extend(_deep_search_videos(item, depth + 1))
    return results


def _parse_from_dom(page, collected: dict, max_count: int):
    """从页面 DOM 中提取视频数据（兜底方案）。"""
    videos_from_dom = page.evaluate("""() => {
        const results = [];
        // 抖音搜索结果页的视频卡片
        const cards = document.querySelectorAll('[class*="search-result-card"]') ||
                      document.querySelectorAll('[class*="video-card"]') ||
                      document.querySelectorAll('li[class*="result"]');

        // 也搜索所有包含视频链接的 a 标签
        const links = document.querySelectorAll('a[href*="/video/"]');

        const seen = new Set();
        links.forEach(link => {
            const href = link.getAttribute('href') || '';
            const match = href.match(/\\/video\\/(\\d+)/);
            if (!match || seen.has(match[1])) return;
            seen.add(match[1]);

            // 尝试从父容器提取信息
            const container = link.closest('[class*="card"]') || link.closest('li') || link.parentElement;
            let desc = '';
            let author = '';

            if (container) {
                const descEl = container.querySelector('[class*="title"]') ||
                               container.querySelector('[class*="desc"]') ||
                               container.querySelector('p');
                if (descEl) desc = descEl.textContent.trim();

                const authorEl = container.querySelector('[class*="author"]') ||
                                 container.querySelector('[class*="nickname"]') ||
                                 container.querySelector('span[class*="name"]');
                if (authorEl) author = authorEl.textContent.trim();
            }

            if (!desc) desc = link.textContent.trim() || link.getAttribute('title') || '';

            results.push({
                aweme_id: match[1],
                desc: desc,
                author_nickname: author,
                page_url: href.startsWith('http') ? href : 'https://www.douyin.com' + href,
            });
        });

        return results;
    }""")

    for v in videos_from_dom:
        if len(collected) >= max_count:
            break
        aweme_id = v.get("aweme_id", "")
        if aweme_id and aweme_id not in collected:
            collected[aweme_id] = {
                "aweme_id": aweme_id,
                "desc": v.get("desc", ""),
                "author_nickname": v.get("author_nickname", ""),
                "author_uid": "",
                "author_sec_uid": "",
                "author_signature": "",
                "create_time": "",
                "duration_seconds": 0,
                "play_count": 0,
                "digg_count": 0,
                "comment_count": 0,
                "share_count": 0,
                "collect_count": 0,
                "music_title": "",
                "hashtags": [],
                "cover_url": "",
                "video_url": "",
                "page_url": v.get("page_url", f"https://www.douyin.com/video/{aweme_id}"),
            }

    if collected:
        print(f"  从 DOM 提取到 {len(collected)} 条视频")


def _print_summary(videos: list):
    """打印抓取结果摘要。"""
    print(f"\n{'=' * 60}")
    print(f"  抓取结果摘要 (共 {len(videos)} 条)")
    print(f"{'=' * 60}")
    for i, v in enumerate(videos[:10]):  # 只显示前10条
        desc = v["desc"][:40] + "..." if len(v["desc"]) > 40 else v["desc"]
        print(f"\n  [{i+1}] {desc}")
        print(f"      作者: {v['author_nickname']}")
        print(f"      点赞: {v['digg_count']}  评论: {v['comment_count']}  分享: {v['share_count']}")
        print(f"      链接: {v['page_url']}")
        if v["video_url"]:
            print(f"      视频: {v['video_url'][:80]}...")
    if len(videos) > 10:
        print(f"\n  ... 还有 {len(videos) - 10} 条，详见 {OUTPUT_FILE}")


def parse_args() -> dict | None:
    """解析命令行参数，如果没有传参则返回 None（走交互模式）。"""
    if len(sys.argv) <= 1:
        return None

    parser = argparse.ArgumentParser(description="抖音视频搜索工具")
    parser.add_argument("keyword", help="搜索关键词")
    parser.add_argument("-s", "--sort", type=int, default=0, choices=[0, 1, 2],
                        help="排序: 0=综合 1=最多点赞 2=最新发布")
    parser.add_argument("-t", "--time", type=int, default=0, choices=[0, 1, 7, 180],
                        help="发布时间: 0=不限 1=一天内 7=一周内 180=半年内")
    parser.add_argument("-d", "--duration", type=int, default=0, choices=[0, 1, 2, 3],
                        help="视频时长: 0=不限 1=<1min 2=1-5min 3=>5min")
    parser.add_argument("-n", "--count", type=int, default=20, help="抓取数量（默认20）")
    args = parser.parse_args()

    return {
        "keyword": args.keyword,
        "sort_type": args.sort,
        "publish_time": args.time,
        "duration": args.duration,
        "max_count": args.count,
    }


if __name__ == "__main__":
    config = parse_args()
    if config is None:
        config = get_user_input()
    else:
        sort_labels = {0: "综合排序", 1: "最多点赞", 2: "最新发布"}
        time_labels = {0: "不限", 1: "一天内", 7: "一周内", 180: "半年内"}
        dur_labels = {0: "不限", 1: "1分钟以下", 2: "1-5分钟", 3: "5分钟以上"}
        print(f"搜索配置: 关键词={config['keyword']} 排序={sort_labels[config['sort_type']]} "
              f"时间={time_labels[config['publish_time']]} 时长={dur_labels[config['duration']]} "
              f"数量={config['max_count']}")
    scrape(config)
