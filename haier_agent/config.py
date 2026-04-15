"""应用配置 — 统一目录管理。

所有产物统一存储在 ~/.gos-agent/ 下（可通过 GOS_DATA_DIR 或兼容的 HAIER_DATA_DIR 覆盖）：
  .gos-agent/
  ├── .env                          # 用户持久化配置
  ├── local.db                      # SQLite（会话映射 + usage）
  ├── engine/                       # SDK 内部文件（CLAUDE_CONFIG_DIR 指向此处）
  │   ├── projects/                 # SDK session .jsonl 文件
  │   └── skills/                   # 技能文件
  └── projects/                     # 按项目隔离（以项目名称命名）
      ├── .index.json               # project_id → 目录名 映射
      └── 新能源汽车/
          └── ...                   # Agent 产物（cwd 指向此处）

兼容性：老版本使用 ~/.haier-agent/，首次启动时自动迁移到 ~/.gos-agent/。
  迁移优先 rename（原子快速），Windows 下若文件被占用会降级为 copytree（慢但
  能绕开读锁）；copy 成功后老目录保留不删，用户可在确认新目录正常后手动清理。
"""

import json
import logging
import os
import re
import shutil
from pathlib import Path
from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings

_log = logging.getLogger("haier_agent.config")


# ── 路径工具 ──────────────────────────────────────────────────────

_base_dir_cache: Path | None = None


def _migrate_legacy_dir(old_dir: Path, new_dir: Path) -> Path:
    """迁移老目录到新目录，返回实际应使用的目录。

    策略：
    1. 优先 `rename`（原子、瞬时）——适用于没有进程占用的正常场景
    2. rename 失败（典型：Windows WinError 5，文件被其他进程读锁）时降级到
       `shutil.copytree`——能绕开共享读锁，代价是慢且非原子
    3. copy 成功后老目录**保留不删**，留给用户确认新目录正常后手动清理
    4. copy 失败时清理部分拷贝的新目录并回退到老目录，保证程序仍能启动
    """
    # 快速路径：原子 rename
    try:
        old_dir.rename(new_dir)
        _log.info("migrated legacy data dir (rename): %s -> %s", old_dir, new_dir)
        return new_dir
    except OSError as rename_exc:
        _log.warning(
            "rename failed, falling back to copy: %s -> %s (%s)",
            old_dir, new_dir, rename_exc,
        )

    # 降级路径：整目录 copy
    try:
        shutil.copytree(old_dir, new_dir)
        _log.info(
            "migrated legacy data dir (copy): %s -> %s; 旧目录保留，确认无误后可手动删除",
            old_dir, new_dir,
        )
        return new_dir
    except Exception as copy_exc:
        _log.warning(
            "copy also failed, continuing on legacy dir: %s (%s)",
            old_dir, copy_exc,
        )
        # 清理部分拷贝，避免下次启动误判为"新目录已存在"导致跳过迁移
        if new_dir.exists():
            shutil.rmtree(new_dir, ignore_errors=True)
        return old_dir


def get_base_dir() -> Path:
    """获取数据根目录：~/.gos-agent（可通过 GOS_DATA_DIR 或旧版 HAIER_DATA_DIR 覆盖）。

    自动迁移：若环境变量未设置，且 ~/.gos-agent 不存在但 ~/.haier-agent 存在，
    则先尝试 rename，失败降级到 copytree（见 `_migrate_legacy_dir`）。
    运行期间不变，结果缓存。
    """
    global _base_dir_cache
    if _base_dir_cache is None:
        # 新旧环境变量兼容：GOS_DATA_DIR 优先，HAIER_DATA_DIR 作为 fallback
        override = os.environ.get("GOS_DATA_DIR") or os.environ.get("HAIER_DATA_DIR")
        if override:
            _base_dir_cache = Path(override)
        else:
            new_dir = Path.home() / ".gos-agent"
            old_dir = Path.home() / ".haier-agent"
            if not new_dir.exists() and old_dir.exists():
                _base_dir_cache = _migrate_legacy_dir(old_dir, new_dir)
            else:
                _base_dir_cache = new_dir
    return _base_dir_cache


def get_engine_dir() -> Path:
    """获取 SDK 内部文件目录：~/.gos-agent/engine/。

    CLAUDE_CONFIG_DIR 环境变量指向此处，确保 SDK 子进程的
    session 文件、skills 等全部在 .gos-agent 内部，
    用户磁盘上不会出现独立的 ~/.claude/ 目录。
    """
    return get_base_dir() / "engine"


# ── 项目目录映射 ──────────────────────────────────────────────────
# 用户看到的项目目录以项目名称命名（如"新能源汽车"），而非 UUID。
# 通过 .index.json 维护 project_id → 目录名 的映射。

# Windows NTFS / macOS APFS / Linux ext4 通用的非法字符
_FS_UNSAFE = re.compile(r'[<>:"/\\|?*\x00-\x1f]')

_WINDOWS_RESERVED = {
    "CON", "PRN", "AUX", "NUL",
    *(f"COM{i}" for i in range(1, 10)),
    *(f"LPT{i}" for i in range(1, 10)),
}

_ensured_project_dirs: set[str] = set()
_index_cache: dict[str, str] | None = None


def _index_path() -> Path:
    return get_base_dir() / "projects" / ".index.json"


def _load_index() -> dict[str, str]:
    """加载 project_id → 目录名 映射。"""
    global _index_cache
    if _index_cache is not None:
        return _index_cache
    idx = _index_path()
    if idx.is_file():
        try:
            data = json.loads(idx.read_text(encoding="utf-8"))
            if isinstance(data, dict):
                _index_cache = data
                return _index_cache
        except (json.JSONDecodeError, OSError):
            pass
    _index_cache = {}
    return _index_cache


def _save_index(index: dict[str, str]) -> None:
    """持久化映射到 .index.json。写入成功后才更新内存缓存。"""
    global _index_cache
    idx = _index_path()
    idx.parent.mkdir(parents=True, exist_ok=True)
    idx.write_text(json.dumps(index, ensure_ascii=False, indent=2), encoding="utf-8")
    _index_cache = index  # 写入成功后才更新缓存


_MAX_DIRNAME_LEN = 200  # NTFS 限制 255，留余量给后缀


def _safe_dirname(name: str) -> str:
    """将项目名称清洗为安全的文件系统目录名（保留中文等 Unicode 字符）。"""
    cleaned = _FS_UNSAFE.sub("_", name).strip().strip(".")
    if cleaned.upper() in _WINDOWS_RESERVED:
        cleaned = f"_{cleaned}"
    if len(cleaned) > _MAX_DIRNAME_LEN:
        cleaned = cleaned[:_MAX_DIRNAME_LEN]
    return cleaned or "unnamed"


def register_project_name(project_id: str, name: str) -> None:
    """注册/更新项目名称映射。如果项目名称变化，同步重命名目录。"""
    if not project_id or not name:
        return
    index = _load_index()
    dirname = _safe_dirname(name)

    # 避免与其他项目目录重名：追加短 ID 后缀
    final_dirname = dirname
    used_names = {d for pid, d in index.items() if pid != project_id}
    if final_dirname in used_names:
        short_id = project_id[:8] if len(project_id) >= 8 else project_id
        final_dirname = f"{dirname}_{short_id}"
    # 极端情况：带后缀的名称仍冲突，追加更长 ID
    if final_dirname in used_names:
        final_dirname = f"{dirname}_{project_id}"

    old_dirname = index.get(project_id)
    if old_dirname == final_dirname:
        return  # 名称未变，跳过磁盘 I/O

    # 如果旧目录存在且名称变了，尝试重命名
    projects_root = get_base_dir() / "projects"
    if old_dirname and old_dirname != final_dirname:
        old_path = projects_root / old_dirname
        new_path = projects_root / final_dirname
        if old_path.is_dir() and not new_path.exists():
            try:
                old_path.rename(new_path)
            except OSError as exc:
                _log.warning("项目目录重命名失败: %s → %s: %s", old_path, new_path, exc)
        _ensured_project_dirs.discard(project_id)

    # 写前复制，避免写入失败时缓存与磁盘不一致
    new_index = {**index, project_id: final_dirname}
    _save_index(new_index)


def get_project_data_dir(project_id: str, *, create: bool = False) -> Path:
    """获取项目数据目录路径。

    优先使用项目名称作为目录名（通过 register_project_name 注册），
    若未注册则回退到 sanitized project_id。

    默认只返回路径不创建目录。传 create=True 时才创建（仅 Agent 运行时需要）。
    """
    index = _load_index()
    dirname = index.get(project_id)
    if not dirname:
        dirname = _safe_dirname(project_id)

    d = get_base_dir() / "projects" / dirname
    if create and project_id not in _ensured_project_dirs:
        d.mkdir(parents=True, exist_ok=True)
        _ensured_project_dirs.add(project_id)
    return d


def _get_env_file() -> str:
    """获取用户级持久化配置文件路径：~/.gos-agent/.env。"""
    return str(get_base_dir() / ".env")


# ── 首次启动时写入的默认配置模板 ─────────────────────────────────
_DEFAULT_ENV_TEMPLATE = """\
# GOS Agent 配置文件 — 首次启动自动生成
# 修改后重启生效，也可通过 Web 界面的"设置"页面修改（即时生效）
# 取消注释并修改值即可覆盖内置默认值

# Anthropic API Key（必填）
HAIER_ANTHROPIC_API_KEY=

# API 代理地址（可选，留空使用官方地址）
# HAIER_ANTHROPIC_BASE_URL=

# 默认模型（默认: claude-sonnet-4-20250514）
# HAIER_DEFAULT_MODEL=claude-sonnet-4-20250514

# 后端服务地址（默认: http://139.217.226.70:5100）
# HAIER_SERVER_URL=http://139.217.226.70:5100

# 本地服务端口（默认: 8765）
# HAIER_PORT=8765

# SDK 最大对话轮数（默认: 50）
# HAIER_SDK_MAX_TURNS=50

# SDK 主模型不可用时的降级模型（留空禁用，需与 API 端点兼容）
# HAIER_SDK_FALLBACK_MODEL=

# 单次会话成本上限（美元，0 = 不限制，默认: 5.0）
# HAIER_SDK_MAX_BUDGET_USD=5.0

# 扩展思维模式（adaptive/enabled/disabled，留空不传以兼容非 Claude API）
# HAIER_SDK_THINKING=

# 单文件大小上限 MB（默认: 100）
# HAIER_MAX_FILE_SIZE_MB=100

# 日志级别: DEBUG / INFO / WARNING / ERROR（默认: INFO）
# HAIER_LOG_LEVEL=INFO
"""


# ── Settings ──────────────────────────────────────────────────────

class AppSettings(BaseSettings):
    """Application-wide settings loaded from env / .env file."""

    db_path: str = ""
    port: int = Field(default=8765, ge=1024, le=65535)
    server_url: str = "http://139.217.226.70:5100"
    default_model: str = "claude-sonnet-4-20250514"
    anthropic_api_key: str = ""
    anthropic_base_url: str = ""
    log_level: str = "INFO"
    dev: bool = False
    max_file_size_mb: int = 100
    # SDK 配置
    sdk_max_turns: int = 50
    sdk_permission_mode: str = "bypassPermissions"
    sdk_cli_path: str = ""
    sdk_fallback_model: str = ""  # 留空禁用；需与 API 兼容（如 DashScope 填 qwen 系列）
    sdk_max_budget_usd: float = Field(default=5.0, ge=0)  # 0 = 不限制
    sdk_thinking: str = ""  # adaptive / enabled / disabled / 留空不传（兼容非 Claude API）

    class Config:
        env_prefix = "HAIER_"
        env_file = _get_env_file()
        extra = "ignore"

    def model_post_init(self, __context):  # type: ignore[override]
        base_dir = get_base_dir()
        base_dir.mkdir(parents=True, exist_ok=True)

        # 首次启动：生成默认配置文件
        env_file = base_dir / ".env"
        if not env_file.exists():
            env_file.write_text(_DEFAULT_ENV_TEMPLATE, encoding="utf-8")

        # ── 设置 CLAUDE_CONFIG_DIR（进程级） ──
        engine_dir = get_engine_dir()
        engine_dir.mkdir(parents=True, exist_ok=True)
        os.environ.setdefault("CLAUDE_CONFIG_DIR", str(engine_dir))

        # ── 确保 projects/ 基目录存在 ──
        (base_dir / "projects").mkdir(exist_ok=True)

        if not self.db_path:
            self.db_path = str(base_dir / "local.db")


@lru_cache
def get_settings() -> AppSettings:
    return AppSettings()
