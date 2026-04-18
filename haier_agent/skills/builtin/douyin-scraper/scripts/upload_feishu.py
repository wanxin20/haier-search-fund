"""将抖音搜索结果上传到飞书多维表格。"""

import json
import sys
import io
from datetime import datetime

sys.path.insert(0, "../feishu")
from feishu_api import FeishuBitableAPI

sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8", errors="replace")
sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8", errors="replace")

# 飞书表格信息
APP_TOKEN = "BahEwCcuoi8FWtk7NgvcZoXLn3f"
TABLE_ID = "tbll8CvazwZDvW1J"

# 数据文件
DATA_FILE = "search_results.json"

# 表格字段定义（首次运行自动创建）
TABLE_FIELDS = [
    {"field_name": "作者", "type": 1},
    {"field_name": "视频ID", "type": 1},
    {"field_name": "发布时间", "type": 5, "property": {"date_formatter": "yyyy/MM/dd HH:mm"}},
    {"field_name": "时长(秒)", "type": 2, "property": {"formatter": "0"}},
    {"field_name": "播放量", "type": 2, "property": {"formatter": "0"}},
    {"field_name": "点赞数", "type": 2, "property": {"formatter": "0"}},
    {"field_name": "评论数", "type": 2, "property": {"formatter": "0"}},
    {"field_name": "分享数", "type": 2, "property": {"formatter": "0"}},
    {"field_name": "收藏数", "type": 2, "property": {"formatter": "0"}},
    {"field_name": "话题标签", "type": 4},
    {"field_name": "视频链接", "type": 15},
    {"field_name": "视频直链", "type": 15},
    {"field_name": "封面", "type": 15},
    {"field_name": "搜索关键词", "type": 1},
]


def video_to_record(video: dict, keyword: str) -> dict:
    """将一条视频数据转换为飞书表格记录。"""
    fields = {
        "视频描述": video.get("desc", ""),
        "作者": video.get("author_nickname", ""),
        "视频ID": video.get("aweme_id", ""),
        "时长(秒)": video.get("duration_seconds", 0),
        "播放量": video.get("play_count", 0),
        "点赞数": video.get("digg_count", 0),
        "评论数": video.get("comment_count", 0),
        "分享数": video.get("share_count", 0),
        "收藏数": video.get("collect_count", 0),
        "搜索关键词": keyword,
    }

    # 发布时间 -> 毫秒时间戳
    ct = video.get("create_time", "")
    if ct:
        try:
            fields["发布时间"] = int(datetime.strptime(ct, "%Y-%m-%d %H:%M:%S").timestamp() * 1000)
        except ValueError:
            pass

    # 话题标签 -> 多选数组
    hashtags = video.get("hashtags", [])
    if hashtags:
        fields["话题标签"] = hashtags

    # URL 字段 -> {link, text} 格式
    if video.get("page_url"):
        fields["视频链接"] = {"link": video["page_url"], "text": "抖音视频"}
    if video.get("video_url"):
        fields["视频直链"] = {"link": video["video_url"], "text": "播放"}
    if video.get("cover_url"):
        fields["封面"] = {"link": video["cover_url"], "text": "封面"}

    return {"fields": fields}


def main():
    # 1. 读取数据
    print(f"读取数据文件: {DATA_FILE}")
    with open(DATA_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    videos = data.get("videos", [])
    keyword = data.get("keyword", "")
    if not videos:
        print("没有视频数据可上传")
        return

    print(f"共 {len(videos)} 条视频，关键词: {keyword}")

    # 2. 初始化 API
    api = FeishuBitableAPI()

    # 3. 确保字段存在
    print("检查表格字段...")
    api.setup_fields(APP_TOKEN, TABLE_ID, TABLE_FIELDS, rename_primary="视频描述")

    # 4. 转换并上传
    records = [video_to_record(v, keyword) for v in videos]
    print(f"开始上传 {len(records)} 条记录...")
    success = api.batch_create_records(APP_TOKEN, TABLE_ID, records)
    print(f"\n完成！成功上传 {success}/{len(records)} 条记录到飞书表格")


if __name__ == "__main__":
    main()
