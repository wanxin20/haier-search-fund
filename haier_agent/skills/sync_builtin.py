"""内置技能同步 — 首次启动时把 skills/builtin/ 下的技能拷贝到 ~/.newclaw/engine/skills/。

策略：
- 只在 engine/skills/ 下没有 .builtin-synced 标记时执行一次全量同步
- 单个技能若目标已存在则跳过（不覆盖用户自定义）
- 同步完成后写入标记；之后用户即使删除某内置技能也不会被自动恢复
- 支持打包模式（PyInstaller sys._MEIPASS）和开发模式（包内相对路径）
"""

from __future__ import annotations

import shutil
import sys
from pathlib import Path

from ..config import get_engine_dir
from ..utils.logger import get_logger

logger = get_logger(__name__)

# 同步完成标记：存在则跳过整个同步流程，避免用户删除过的技能被反复还原
_SYNC_MARKER_NAME = ".builtin-synced"


def _get_builtin_source_dir() -> Path | None:
    """定位 builtin 目录源路径。

    打包模式（sys.frozen）：PyInstaller 把 datas 内容放到 _MEIPASS/ 下，
      spec 里声明的相对目标是 'haier_agent/skills/builtin'
    开发模式：直接使用本文件同级的 builtin/ 目录
    """
    if getattr(sys, "frozen", False):
        meipass = Path(getattr(sys, "_MEIPASS", ""))
        candidate = meipass / "haier_agent" / "skills" / "builtin"
        if candidate.is_dir():
            return candidate

    fallback = Path(__file__).parent / "builtin"
    if fallback.is_dir():
        return fallback

    return None


def sync_builtin_skills(*, force: bool = False) -> tuple[int, int]:
    """把 builtin/ 下的有效技能（带 SKILL.md）拷贝到 engine/skills/。

    参数:
        force: True 时忽略 .builtin-synced 标记强制执行一次扫描（仍不覆盖已存在技能）。

    返回:
        (copied, skipped) — 本次复制数、因目标已存在而跳过的数。
    """
    src = _get_builtin_source_dir()
    if src is None:
        logger.info("sync_builtin_skipped_no_source")
        return (0, 0)

    target_root = get_engine_dir() / "skills"
    target_root.mkdir(parents=True, exist_ok=True)
    marker = target_root / _SYNC_MARKER_NAME

    if marker.exists() and not force:
        return (0, 0)

    copied = 0
    skipped = 0
    for skill_dir in sorted(src.iterdir()):
        if not skill_dir.is_dir():
            continue
        # 只把符合 haier_agent loader 规范（含 SKILL.md）的目录当作技能
        if not (skill_dir / "SKILL.md").is_file():
            continue

        dst = target_root / skill_dir.name
        if dst.exists():
            skipped += 1
            continue
        try:
            shutil.copytree(skill_dir, dst)
            copied += 1
        except OSError as exc:
            logger.warning(
                "sync_builtin_copy_failed",
                slug=skill_dir.name,
                error=str(exc),
            )

    # 即便本次没复制任何技能（比如 builtin 为空或全部已存在），
    # 也要写标记避免后续每次启动都扫描
    try:
        marker.touch()
    except OSError as exc:
        logger.warning("sync_builtin_marker_write_failed", error=str(exc))

    logger.info(
        "sync_builtin_done",
        copied=copied,
        skipped=skipped,
        src=str(src),
    )
    return (copied, skipped)
