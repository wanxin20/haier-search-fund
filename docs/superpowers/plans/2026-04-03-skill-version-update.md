# 技能版本更新功能 实现计划

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 通过上传压缩包（zip/rar）提交技能新版本，经管理员审核通过后才替换线上版本，保留完整历史版本快照（含附件），锁定不可变字段，审核通过后自动重新生成时间线。

**Architecture:** 新增 `skill_versions` + `skill_version_files` 两张表。上传压缩包创建 PENDING 版本记录（不影响线上），管理员审核通过后执行版本切换（快照旧版本 → 覆盖主记录）。前端在技能详情页增加「上传新版本」入口、「版本历史」Tab、版本审核面板。

**Tech Stack:** Python 3.11+ / FastAPI / SQLAlchemy 2.0 / PostgreSQL / React 18 / TypeScript / Ant Design 5

---

## 版本更新流程

```
作者上传压缩包 → 解析校验 → 创建 PENDING 版本（线上不变）
                                    │
                    ┌───────────────┼───────────────┐
                    │               │               │
               管理员通过       管理员驳回       作者撤回
                    │               │               │
           快照旧版(ARCHIVED)   标记 REJECTED    删除记录
           覆盖主表字段
           替换附件
           重新生成时间线
           PENDING→ARCHIVED
```

## 字段规则

| 类别 | 字段 | 说明 |
|------|------|------|
| **不可变** | `slug`, `name`, `author_id`, `status`, `downloads`, `is_public` | 忽略压缩包值，保留原值 |
| **存入 PENDING 版本** | `content`, `description`, `version`, `license`, `compatibility`, `allowed_tools`, `category`, `tags` | 审核通过后才覆盖主表 |
| **审核通过后重新生成** | `workflow_timeline` | 后台异步任务 |
| **审核通过后全量替换** | `skill_files` | 旧附件复制到 `skill_version_files`，新附件从 PENDING 版本附件移入 |

## 约束规则

| 规则 | 说明 |
|------|------|
| 同一技能最多 1 条 PENDING 版本 | 已有 PENDING 时须先撤回或等待审核 |
| 仅 PUBLISHED 技能可上传新版本 | DRAFT/SUBMITTED/ARCHIVED 走原有流程 |
| 版本号必须递增 | 新版本号须大于当前 skills 主表版本号 |
| slug 不可变 | 压缩包 frontmatter.name 必须与当前 slug 一致 |

## 文件结构

| 操作 | 文件路径 | 职责 |
|------|---------|------|
| Create | `apps/server/db/migrations/010_skill_versions.sql` | 建表迁移脚本 |
| Modify | `apps/server/models/enums.py` | 新增 `SkillVersionStatus` 枚举 |
| Modify | `apps/server/models/skill.py` | 新增 `SkillVersion` + `SkillVersionFile` ORM 模型 |
| Modify | `apps/server/models/__init__.py` | 导出新模型和枚举 |
| Modify | `apps/server/schemas/skill.py` | 新增版本相关请求/响应 Schema |
| Modify | `apps/server/services/skill_service.py` | 新增 `upload_new_version` / `approve_version` / `reject_version` / `withdraw_version` / `list_versions` / `get_version` 方法，提取 `_extract_archive` / `_find_skill_md` / `_import_files` 公共方法 |
| Modify | `apps/server/routers/skills.py` | 新增 6 个端点 |
| Modify | `apps/admin/src/types/skill.ts` | 新增版本相关 TypeScript 类型 |
| Modify | `apps/admin/src/services/skills.ts` | 新增 6 个 API 调用函数 |
| Modify | `apps/admin/src/pages/SkillDetail.tsx` | 新增「上传新版本」按钮 + 「版本历史」Tab + 版本审核面板 |

---

### Task 1: 数据库迁移脚本

**Files:**
- Create: `apps/server/db/migrations/010_skill_versions.sql`

- [ ] **Step 1: 编写迁移脚本**

```sql
-- 010_skill_versions.sql
-- 技能版本历史 — 支持版本审核流程和历史快照

-- 1. 版本表（PENDING=待审核新版本，ARCHIVED=历史快照，REJECTED=已驳回）
CREATE TABLE IF NOT EXISTS skill_versions (
    id              UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    skill_id        UUID NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    version         VARCHAR(32) NOT NULL,
    content         TEXT NOT NULL DEFAULT '',
    description     TEXT NOT NULL DEFAULT '',
    license         VARCHAR(64),
    compatibility   VARCHAR(500),
    allowed_tools   TEXT,
    category        VARCHAR(64),
    tags            JSONB,
    workflow_timeline JSONB,
    status          VARCHAR(16) NOT NULL DEFAULT 'pending',   -- pending / archived / rejected
    reviewer_id     UUID REFERENCES users(id) ON DELETE SET NULL,
    review_comment  TEXT,
    reviewed_at     TIMESTAMPTZ,
    published_at    TIMESTAMPTZ,  -- 历史版本: 该版本原始发布时间; PENDING: NULL
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(skill_id, version)
);

CREATE INDEX IF NOT EXISTS idx_skill_versions_skill
    ON skill_versions(skill_id, created_at DESC);

-- 同一技能最多 1 条 PENDING 版本（部分唯一索引）
CREATE UNIQUE INDEX IF NOT EXISTS idx_skill_versions_pending
    ON skill_versions(skill_id) WHERE status = 'pending';

-- 2. 版本附件表（结构与 skill_files 一致，skill_id 换为 version_id）
CREATE TABLE IF NOT EXISTS skill_version_files (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    version_id  UUID NOT NULL REFERENCES skill_versions(id) ON DELETE CASCADE,
    file_type   VARCHAR(16) NOT NULL DEFAULT 'reference',
    file_path   VARCHAR(512) NOT NULL,
    file_name   VARCHAR(255) NOT NULL,
    content     TEXT,
    storage_key TEXT,
    mime_type   VARCHAR(128),
    size        BIGINT DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_skill_version_files_version
    ON skill_version_files(version_id);

-- ── 验证 ──
-- SELECT table_name FROM information_schema.tables
--   WHERE table_name IN ('skill_versions', 'skill_version_files');
-- SELECT indexname FROM pg_indexes
--   WHERE tablename = 'skill_versions' AND indexname = 'idx_skill_versions_pending';
```

- [ ] **Step 2: 执行迁移**

Run: `psql -h HOST -U USER -d DB -f apps/server/db/migrations/010_skill_versions.sql`
Expected: 两张表、三个索引创建成功，无报错。

- [ ] **Step 3: Commit**

```bash
git add apps/server/db/migrations/010_skill_versions.sql
git commit -m "feat(db): 新增 skill_versions 和 skill_version_files 表，支持版本审核和历史快照"
```

---

### Task 2: 枚举 + ORM 模型

**Files:**
- Modify: `apps/server/models/enums.py` — 新增 `SkillVersionStatus`
- Modify: `apps/server/models/skill.py` — 新增 `SkillVersion` + `SkillVersionFile` 类，给 `Skill` 添加 `versions` relationship
- Modify: `apps/server/models/__init__.py` — 导出新模型和枚举

- [ ] **Step 1: 在 `apps/server/models/enums.py` 的 `SkillFileType` 之前新增枚举**

```python
class SkillVersionStatus(StrEnum):
    """技能版本状态"""
    PENDING = "pending"    # 待审核（新上传，未生效）
    ARCHIVED = "archived"  # 历史版本（已被新版本替代）
    REJECTED = "rejected"  # 已驳回
```

- [ ] **Step 2: 在 `apps/server/models/skill.py` 顶部追加 import**

在现有 sqlalchemy import 行中追加 `DateTime` 和 `func`：

```python
from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, String, Text, Boolean, func
```

新增标准库 import：

```python
from datetime import datetime, timezone
```

新增枚举 import：

```python
from .enums import SkillStatus, SkillVersionStatus, ReviewStatus
```

- [ ] **Step 3: 在 `apps/server/models/skill.py` 末尾新增两个模型类**

在 `SkillInstallation` 类之后添加（注意 `SkillVersionFile` 必须在 `SkillVersion` 之前定义，因为 `SkillVersion.files` 引用它）：

```python
class SkillVersionFile(UUIDMixin, TimestampMixin, Base):
    """技能版本附件 — 存储 PENDING 版本的新附件和 ARCHIVED 版本的历史附件。"""
    __tablename__ = "skill_version_files"

    version_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skill_versions.id", ondelete="CASCADE"),
        nullable=False,
    )
    file_type: Mapped[str] = mapped_column(
        String(16), nullable=False, default="reference",
    )
    file_path: Mapped[str] = mapped_column(String(512), nullable=False)
    file_name: Mapped[str] = mapped_column(String(255), nullable=False)
    content: Mapped[str | None] = mapped_column(Text, nullable=True)
    storage_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    mime_type: Mapped[str | None] = mapped_column(String(128), nullable=True)
    size: Mapped[int] = mapped_column(BigInteger, default=0)

    version: Mapped["SkillVersion"] = relationship("SkillVersion", back_populates="files")


class SkillVersion(UUIDMixin, TimestampMixin, Base):
    """技能版本记录 — PENDING(待审核) / ARCHIVED(历史快照) / REJECTED(已驳回)。"""
    __tablename__ = "skill_versions"

    skill_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("skills.id", ondelete="CASCADE"),
        nullable=False,
    )
    version: Mapped[str] = mapped_column(String(32), nullable=False)
    content: Mapped[str] = mapped_column(Text, nullable=False, default="")
    description: Mapped[str] = mapped_column(Text, nullable=False, default="")
    license: Mapped[str | None] = mapped_column(String(64), nullable=True)
    compatibility: Mapped[str | None] = mapped_column(String(500), nullable=True)
    allowed_tools: Mapped[str | None] = mapped_column(Text, nullable=True)
    category: Mapped[str | None] = mapped_column(String(64), nullable=True)
    tags: Mapped[list[str] | None] = mapped_column(JSONB, default=list)
    workflow_timeline: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB, default=list,
    )

    # ── 审核字段 ──
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default=SkillVersionStatus.PENDING,
    )
    reviewer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    review_comment: Mapped[str | None] = mapped_column(Text, nullable=True)
    reviewed_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )

    # ── 时间字段 ──
    published_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True), nullable=True,
    )  # ARCHIVED: 该版本原始发布时间; PENDING: NULL

    # ── 关联 ──
    skill: Mapped["Skill"] = relationship("Skill", back_populates="versions")
    files: Mapped[list["SkillVersionFile"]] = relationship(
        "SkillVersionFile", back_populates="version",
        lazy="selectin", cascade="all, delete-orphan",
    )
```

- [ ] **Step 4: 给 `Skill` 类添加 `versions` relationship**

在 `Skill` 类的 `installations` relationship 下方添加：

```python
    versions: Mapped[list["SkillVersion"]] = relationship(
        "SkillVersion", back_populates="skill",
        lazy="noload", cascade="all, delete-orphan",
    )
```

使用 `lazy="noload"` 避免常规查询自动加载版本历史（按需查询）。

- [ ] **Step 5: 更新 `apps/server/models/__init__.py`**

import 行改为：

```python
from .enums import (
    UserRole, UserStatus, ProjectStage, SkillStatus, ReviewStatus,
    WorkflowStatus, TriggerType, MemoryCategory, AnnouncementCategory,
    ConfigCategory, ContentType, IndexStatus, SkillFileType,
    ProjectMemberRole, FileVisibility, AsyncTaskStatus, AsyncTaskType,
    SkillVersionStatus,
)
from .skill import SkillCategory, Skill, SkillFile, SkillReview, SkillInstallation, SkillVersion, SkillVersionFile
```

在 `__all__` 中 `"SkillInstallation"` 之后追加：

```python
    "SkillVersion",
    "SkillVersionFile",
    "SkillVersionStatus",
```

- [ ] **Step 6: 验证 import**

Run: `cd apps/server && .venv/Scripts/python.exe -c "from apps.server.models import SkillVersion, SkillVersionFile, SkillVersionStatus; print('OK')"`
Expected: `OK`

- [ ] **Step 7: Commit**

```bash
git add apps/server/models/enums.py apps/server/models/skill.py apps/server/models/__init__.py
git commit -m "feat(models): 新增 SkillVersionStatus 枚举和 SkillVersion/SkillVersionFile ORM 模型"
```

---

### Task 3: Schema 层 — 版本相关类型

**Files:**
- Modify: `apps/server/schemas/skill.py` — 新增版本请求/响应 Schema

- [ ] **Step 1: 在 `apps/server/schemas/skill.py` 的 `SkillPreviewResponse` 之后添加**

```python
# ── 版本历史 ─────────────────────────────────────────────────


class VersionReviewRequest(BaseModel):
    """版本审核请求"""
    comment: str | None = None


class SkillVersionFileItem(BaseModel):
    """版本附件"""
    id: str
    file_type: str
    file_path: str
    file_name: str
    content: str | None = None
    mime_type: str | None = None
    size: int = 0


class SkillVersionItem(BaseModel):
    """版本列表项"""
    id: str
    version: str
    description: str | None = None
    status: str                        # pending / archived / rejected
    file_count: int = 0
    reviewer_id: str | None = None
    review_comment: str | None = None
    reviewed_at: str | None = None
    published_at: str | None = None
    created_at: str | None = None


class SkillVersionDetailResponse(BaseModel):
    """版本详情（含完整内容和附件）"""
    id: str
    skill_id: str
    version: str
    content: str
    description: str | None = None
    license: str | None = None
    compatibility: str | None = None
    allowed_tools: str | None = None
    category: str | None = None
    tags: list[str] | None = None
    workflow_timeline: list[WorkflowTimelineStep] = []
    status: str
    files: list[SkillVersionFileItem] = []
    reviewer_id: str | None = None
    review_comment: str | None = None
    reviewed_at: str | None = None
    published_at: str | None = None
    created_at: str | None = None


class SkillVersionListResponse(BaseModel):
    """版本历史列表响应"""
    items: list[SkillVersionItem]
    current_version: str
```

- [ ] **Step 2: Commit**

```bash
git add apps/server/schemas/skill.py
git commit -m "feat(schemas): 新增技能版本审核请求和版本历史响应 Schema"
```

---

### Task 4: Service 层 — 提取公共方法 + 重构 import_from_archive

**Files:**
- Modify: `apps/server/services/skill_service.py` — 提取 `_extract_archive` / `_find_skill_md` / `_import_files` 公共方法，重构 `import_from_archive` 复用

- [ ] **Step 1: 在文件顶部追加 import**

```python
from apps.server.models.enums import ReviewStatus, SkillFileType, SkillStatus, SkillVersionStatus, UserRole
from apps.server.models.skill import Skill, SkillFile, SkillInstallation, SkillReview, SkillVersion, SkillVersionFile
```

在模块级辅助函数区域（`_check_owner_or_admin` 之后）添加版本号校验：

```python
def _parse_version_tuple(ver: str) -> tuple[int, ...]:
    """将语义化版本号字符串解析为可比较的整数元组。

    支持 x.y.z 格式，非数字部分忽略。
    例如: "1.2.3" → (1, 2, 3), "0.1.0" → (0, 1, 0)
    """
    parts: list[int] = []
    for seg in ver.split("."):
        digits: str = ""
        for ch in seg:
            if ch.isdigit():
                digits += ch
            else:
                break
        parts.append(int(digits) if digits else 0)
    return tuple(parts)


def _validate_version_upgrade(current: str, new: str) -> None:
    """校验新版本号严格大于当前版本号。"""
    try:
        cur_tuple: tuple[int, ...] = _parse_version_tuple(current)
        new_tuple: tuple[int, ...] = _parse_version_tuple(new)
    except (ValueError, TypeError):
        raise BusinessError(message=f"版本号格式不合法: {new}，请使用语义化版本如 1.0.0")
    if new_tuple <= cur_tuple:
        raise BusinessError(
            message=f"新版本号 {new} 须大于当前版本 {current}",
        )
```

- [ ] **Step 2: 在 `SkillService` 中 `import_from_archive` 之前新增 3 个公共方法**

```python
    @staticmethod
    def _extract_archive(file_bytes: bytes, filename: str) -> dict[str, bytes]:
        """从 zip/rar 压缩包提取所有文件，返回 {相对路径: 文件内容}。"""
        lower_name: str = filename.lower()
        is_rar: bool = lower_name.endswith(".rar")
        is_zip: bool = lower_name.endswith(".zip")
        if not is_rar and not is_zip:
            raise BusinessError(message="仅支持 .zip 或 .rar 格式的压缩包")

        extracted: dict[str, bytes] = {}

        if is_zip:
            try:
                with zipfile.ZipFile(io.BytesIO(file_bytes), "r") as zf:
                    for info in zf.infolist():
                        if info.is_dir():
                            continue
                        extracted[info.filename] = zf.read(info.filename)
            except zipfile.BadZipFile:
                raise BusinessError(message="无效的 zip 文件，无法解压")
        else:
            tmp_path: str = ""
            try:
                with tempfile.NamedTemporaryFile(
                    suffix=".rar", delete=False,
                ) as tmp:
                    tmp.write(file_bytes)
                    tmp_path = tmp.name
                rf = RarFile(tmp_path)
                for info in rf.infolist():
                    if info.is_dir():
                        continue
                    extracted[info.filename] = rf.read(info.filename)
            except BadRarFile:
                raise BusinessError(message="无效的 rar 文件，无法解压")
            finally:
                if tmp_path and os.path.exists(tmp_path):
                    os.remove(tmp_path)

        if not extracted:
            raise BusinessError(message="压缩包为空，未找到任何文件")
        return extracted

    @staticmethod
    def _find_skill_md(extracted: dict[str, bytes]) -> tuple[str, str]:
        """在解压结果中查找 SKILL.md，返回 (skill_md_path, root_prefix)。"""
        for path in extracted:
            normalized: str = path.replace("\\", "/")
            parts: list[str] = normalized.split("/")
            if parts[-1].lower() == "skill.md":
                root_prefix: str = ""
                if len(parts) > 1:
                    root_prefix = "/".join(parts[:-1]) + "/"
                return path, root_prefix
        raise BusinessError(
            message="压缩包中未找到 SKILL.md 文件（需放在根目录或一级子目录下）",
        )

    @staticmethod
    def _import_files_to_skill(
        db: AsyncSession,
        skill_id: UUID,
        extracted: dict[str, bytes],
        skill_md_path: str,
        root_prefix: str,
    ) -> int:
        """从解压结果中导入附件到 skill_files 表，返回导入数量。"""
        file_count: int = 0
        for raw_path, content_bytes in extracted.items():
            normalized_path: str = raw_path.replace("\\", "/")
            if normalized_path == skill_md_path.replace("\\", "/"):
                continue
            rel_path: str = normalized_path
            if root_prefix and normalized_path.startswith(root_prefix):
                rel_path = normalized_path[len(root_prefix):]
            if not rel_path:
                continue
            if not any(rel_path.startswith(p) for p in _ALLOWED_PATH_PREFIXES):
                logger.debug("跳过不在允许目录下的文件: %s", rel_path)
                continue
            if file_count >= MAX_FILES_PER_SKILL:
                logger.warning("附件数量超过限制 %d，跳过剩余文件", MAX_FILES_PER_SKILL)
                break
            file_name: str = rel_path.split("/")[-1]
            file_type: str = SkillService._detect_file_type(rel_path)
            mime, _ = mimetypes.guess_type(file_name)
            text_content: str | None = None
            try:
                decoded: str = content_bytes.decode("utf-8")
                if len(decoded) <= MAX_TEXT_FILE_SIZE:
                    text_content = decoded
            except UnicodeDecodeError:
                pass
            sf: SkillFile = SkillFile(
                skill_id=skill_id,
                file_type=file_type,
                file_path=rel_path,
                file_name=file_name,
                content=text_content,
                mime_type=mime,
                size=len(content_bytes),
            )
            db.add(sf)
            file_count += 1
        return file_count

    @staticmethod
    def _import_files_to_version(
        db: AsyncSession,
        version_id: UUID,
        extracted: dict[str, bytes],
        skill_md_path: str,
        root_prefix: str,
    ) -> int:
        """从解压结果中导入附件到 skill_version_files 表，返回导入数量。"""
        file_count: int = 0
        for raw_path, content_bytes in extracted.items():
            normalized_path: str = raw_path.replace("\\", "/")
            if normalized_path == skill_md_path.replace("\\", "/"):
                continue
            rel_path: str = normalized_path
            if root_prefix and normalized_path.startswith(root_prefix):
                rel_path = normalized_path[len(root_prefix):]
            if not rel_path:
                continue
            if not any(rel_path.startswith(p) for p in _ALLOWED_PATH_PREFIXES):
                continue
            if file_count >= MAX_FILES_PER_SKILL:
                break
            file_name: str = rel_path.split("/")[-1]
            file_type: str = SkillService._detect_file_type(rel_path)
            mime, _ = mimetypes.guess_type(file_name)
            text_content: str | None = None
            try:
                decoded: str = content_bytes.decode("utf-8")
                if len(decoded) <= MAX_TEXT_FILE_SIZE:
                    text_content = decoded
            except UnicodeDecodeError:
                pass
            vf: SkillVersionFile = SkillVersionFile(
                version_id=version_id,
                file_type=file_type,
                file_path=rel_path,
                file_name=file_name,
                content=text_content,
                mime_type=mime,
                size=len(content_bytes),
            )
            db.add(vf)
            file_count += 1
        return file_count
```

- [ ] **Step 3: 重构 `import_from_archive` 复用公共方法**

将 `import_from_archive` 方法体中：
1. 解压逻辑（约第 473-512 行，从 `lower_name = filename.lower()` 到 `if not extracted:`）替换为：
```python
        extracted = SkillService._extract_archive(file_bytes, filename)
```
2. SKILL.md 查找逻辑（约第 514-530 行）替换为：
```python
        skill_md_path, root_prefix = SkillService._find_skill_md(extracted)
```
3. 附件导入循环（约第 586-636 行，从 `file_count: int = 0` 到 `file_count += 1`）替换为：
```python
        file_count = SkillService._import_files_to_skill(db, skill.id, extracted, skill_md_path, root_prefix)
```

其余逻辑（解析 frontmatter、slug 校验、创建 Skill 记录）保持不变。

- [ ] **Step 4: 验证语法**

Run: `cd apps/server && .venv/Scripts/python.exe -c "from apps.server.services.skill_service import SkillService; print('OK')"`
Expected: `OK`

- [ ] **Step 5: Commit**

```bash
git add apps/server/services/skill_service.py
git commit -m "refactor(service): 提取 _extract_archive/_find_skill_md/_import_files 公共方法，重构 import_from_archive"
```

---

### Task 5: Service 层 — 版本更新核心逻辑

**Files:**
- Modify: `apps/server/services/skill_service.py` — 新增 `upload_new_version` / `approve_version` / `reject_version` / `withdraw_version` / `list_versions` / `get_version`

- [ ] **Step 1: 在 `SkillService` 类末尾（`build_skill_zip` 之后）新增版本管理方法**

```python
    # ── 版本更新（带审核） ───────────────────────────────────────

    @staticmethod
    async def upload_new_version(
        db: AsyncSession,
        skill_id: UUID,
        current_user: User,
        file_bytes: bytes,
        filename: str,
    ) -> SkillVersion:
        """上传新版本压缩包，创建 PENDING 版本记录。不修改 skills 主表。

        校验：
        - 技能状态为 PUBLISHED
        - 无其他 PENDING 版本
        - slug 一致
        - 版本号递增
        """
        skill: Skill = await SkillService.get_skill(db, skill_id)
        _check_owner_or_admin(skill, current_user)

        if skill.status != SkillStatus.PUBLISHED:
            raise BusinessError(message="只有已发布状态的技能可以上传新版本")

        # 检查是否已有 PENDING 版本
        existing_pending = await db.execute(
            select(SkillVersion).where(
                SkillVersion.skill_id == skill_id,
                SkillVersion.status == SkillVersionStatus.PENDING,
            ),
        )
        if existing_pending.scalar_one_or_none():
            raise ConflictError(message="该技能已有待审核的新版本，请先撤回或等待审核完成")

        # 解压并解析
        extracted: dict[str, bytes] = SkillService._extract_archive(file_bytes, filename)
        skill_md_path, root_prefix = SkillService._find_skill_md(extracted)

        try:
            skill_md_text: str = extracted[skill_md_path].decode("utf-8")
        except UnicodeDecodeError:
            raise BusinessError(message="SKILL.md 文件编码错误，请使用 UTF-8 编码")

        fm, body = SkillService._parse_frontmatter(skill_md_text)

        # 校验 slug 一致
        slug: str = fm.get("name", "").strip()
        if not slug:
            raise BusinessError(message="SKILL.md frontmatter 缺少 name 字段（技能标识）")
        if slug != skill.slug:
            raise BusinessError(
                message=f"技能标识不匹配: 压缩包中为 {slug}，当前技能为 {skill.slug}，标识不允许修改",
            )

        # 解析 metadata
        meta: dict[str, str] = fm.get("metadata", {})
        new_version: str = meta.get("version", "").strip().strip('"').strip("'")
        if not new_version:
            raise BusinessError(message="SKILL.md frontmatter metadata 缺少 version 字段")

        # 校验版本号递增
        _validate_version_upgrade(skill.version, new_version)

        if len(body) > MAX_CONTENT_LENGTH:
            raise BusinessError(message=f"技能内容超过最大长度 {MAX_CONTENT_LENGTH} 字符")

        # 创建 PENDING 版本记录
        tags_str: str = meta.get("tags", "")
        sv: SkillVersion = SkillVersion(
            skill_id=skill.id,
            version=new_version,
            content=body,
            description=fm.get("description", ""),
            license=fm.get("license") or None,
            compatibility=fm.get("compatibility") or None,
            allowed_tools=fm.get("allowed-tools") or None,
            category=meta.get("category") or None,
            tags=[t.strip() for t in tags_str.split(",") if t.strip()] if tags_str else [],
            status=SkillVersionStatus.PENDING,
        )
        db.add(sv)
        await db.flush()

        # 导入附件到 skill_version_files
        file_count: int = SkillService._import_files_to_version(
            db, sv.id, extracted, skill_md_path, root_prefix,
        )
        await db.flush()

        logger.info(
            "新版本已提交审核: slug=%s, version=%s, 附件数=%d",
            skill.slug, new_version, file_count,
        )
        return sv

    @staticmethod
    async def approve_version(
        db: AsyncSession,
        skill_id: UUID,
        version_id: UUID,
        reviewer_id: UUID,
        comment: str | None = None,
    ) -> Skill:
        """审核通过待审核版本，执行版本切换。

        1. 快照当前版本为 ARCHIVED（含附件复制到 skill_version_files）
        2. 用 PENDING 版本数据覆盖 skills 主表
        3. 用 PENDING 版本附件替换 skill_files
        4. 将 PENDING 记录标记为 ARCHIVED
        5. 清空时间线，标记重新生成
        """
        skill: Skill = await SkillService.get_skill(db, skill_id)
        result = await db.execute(
            select(SkillVersion).where(
                SkillVersion.id == version_id,
                SkillVersion.skill_id == skill_id,
                SkillVersion.status == SkillVersionStatus.PENDING,
            ),
        )
        pending: SkillVersion | None = result.scalar_one_or_none()
        if not pending:
            raise NotFoundError("待审核版本不存在")

        from datetime import datetime, timezone

        # ── 1. 快照当前版本 ──
        archived: SkillVersion = SkillVersion(
            skill_id=skill.id,
            version=skill.version,
            content=skill.content,
            description=skill.description,
            license=skill.license,
            compatibility=skill.compatibility,
            allowed_tools=skill.allowed_tools,
            category=skill.category,
            tags=skill.tags,
            workflow_timeline=skill.workflow_timeline,
            status=SkillVersionStatus.ARCHIVED,
            published_at=skill.updated_at,
        )
        db.add(archived)
        await db.flush()

        # 复制当前附件到快照
        for f in skill.files:
            vf: SkillVersionFile = SkillVersionFile(
                version_id=archived.id,
                file_type=f.file_type,
                file_path=f.file_path,
                file_name=f.file_name,
                content=f.content,
                storage_key=f.storage_key,
                mime_type=f.mime_type,
                size=f.size,
            )
            db.add(vf)

        # ── 2. 覆盖 skills 主表 ──
        skill.version = pending.version
        skill.content = pending.content
        skill.description = pending.description
        skill.license = pending.license
        skill.compatibility = pending.compatibility
        skill.allowed_tools = pending.allowed_tools
        skill.category = pending.category or skill.category
        skill.tags = pending.tags or skill.tags
        skill.workflow_timeline = []  # 清空，后台重新生成

        # ── 3. 替换 skill_files ──
        # 删除当前附件
        for f in list(skill.files):
            await db.delete(f)

        # PENDING 版本附件移入 skill_files
        for vf in pending.files:
            sf: SkillFile = SkillFile(
                skill_id=skill.id,
                file_type=vf.file_type,
                file_path=vf.file_path,
                file_name=vf.file_name,
                content=vf.content,
                storage_key=vf.storage_key,
                mime_type=vf.mime_type,
                size=vf.size,
            )
            db.add(sf)

        # ── 4. 将 PENDING 记录标记为 ARCHIVED ──
        pending.status = SkillVersionStatus.ARCHIVED
        pending.reviewer_id = reviewer_id
        pending.review_comment = comment
        pending.reviewed_at = datetime.now(timezone.utc)
        pending.published_at = datetime.now(timezone.utc)

        # 注意：不删除 PENDING 版本的附件，保留在 skill_version_files 中
        # 作为 ARCHIVED 历史版本的附件记录，确保版本历史中附件数据完整

        await db.flush()
        await db.refresh(skill, ["files"])

        logger.info(
            "版本审核通过: slug=%s, %s → %s",
            skill.slug, archived.version, pending.version,
        )
        skill._need_timeline = bool(skill.content and skill.content.strip())  # type: ignore[attr-defined]
        return skill

    @staticmethod
    async def reject_version(
        db: AsyncSession,
        skill_id: UUID,
        version_id: UUID,
        reviewer_id: UUID,
        comment: str | None = None,
    ) -> SkillVersion:
        """驳回待审核版本。保留记录供作者查看。"""
        result = await db.execute(
            select(SkillVersion).where(
                SkillVersion.id == version_id,
                SkillVersion.skill_id == skill_id,
                SkillVersion.status == SkillVersionStatus.PENDING,
            ),
        )
        pending: SkillVersion | None = result.scalar_one_or_none()
        if not pending:
            raise NotFoundError("待审核版本不存在")

        from datetime import datetime, timezone

        pending.status = SkillVersionStatus.REJECTED
        pending.reviewer_id = reviewer_id
        pending.review_comment = comment
        pending.reviewed_at = datetime.now(timezone.utc)
        await db.flush()
        logger.info("版本已驳回: skill_id=%s, version=%s", skill_id, pending.version)
        return pending

    @staticmethod
    async def withdraw_version(
        db: AsyncSession,
        skill_id: UUID,
        version_id: UUID,
        current_user: User,
    ) -> None:
        """作者撤回待审核版本，删除 PENDING 记录及其附件。"""
        skill: Skill = await SkillService.get_skill(db, skill_id)
        _check_owner_or_admin(skill, current_user)

        result = await db.execute(
            select(SkillVersion).where(
                SkillVersion.id == version_id,
                SkillVersion.skill_id == skill_id,
                SkillVersion.status == SkillVersionStatus.PENDING,
            ),
        )
        pending: SkillVersion | None = result.scalar_one_or_none()
        if not pending:
            raise NotFoundError("待审核版本不存在")

        await db.delete(pending)  # CASCADE 删除关联的 skill_version_files
        await db.flush()
        logger.info("版本已撤回: skill_id=%s, version=%s", skill_id, pending.version)

    # ── 版本历史查询 ─────────────────────────────────────────

    @staticmethod
    async def list_versions(
        db: AsyncSession, skill_id: UUID,
    ) -> list[SkillVersion]:
        """查询技能版本列表（按 created_at 降序，包含所有状态）。"""
        await SkillService.get_skill(db, skill_id)
        result = await db.execute(
            select(SkillVersion)
            .where(SkillVersion.skill_id == skill_id)
            .order_by(SkillVersion.created_at.desc()),
        )
        return list(result.scalars().all())

    @staticmethod
    async def get_version(
        db: AsyncSession, skill_id: UUID, version_id: UUID,
    ) -> SkillVersion:
        """获取指定版本详情（含附件）。"""
        result = await db.execute(
            select(SkillVersion).where(
                SkillVersion.id == version_id,
                SkillVersion.skill_id == skill_id,
            ),
        )
        sv: SkillVersion | None = result.scalar_one_or_none()
        if not sv:
            raise NotFoundError("版本不存在")
        return sv
```

- [ ] **Step 2: 验证语法**

Run: `cd apps/server && .venv/Scripts/python.exe -c "from apps.server.services.skill_service import SkillService; print('OK')"`
Expected: `OK`

- [ ] **Step 3: Commit**

```bash
git add apps/server/services/skill_service.py
git commit -m "feat(service): 新增技能版本上传/审核通过/驳回/撤回/历史查询逻辑"
```

---

### Task 6: Router 层 — 新增 6 个端点

**Files:**
- Modify: `apps/server/routers/skills.py`

- [ ] **Step 1: 追加 import**

在 router 文件顶部 model import 中追加：

```python
from apps.server.models.skill import Skill, SkillCategory, SkillFile, SkillVersion
```

在 schema import 中追加：

```python
from apps.server.schemas.skill import (
    # ... 现有 import ...
    VersionReviewRequest,
    SkillVersionDetailResponse,
    SkillVersionFileItem,
    SkillVersionItem,
    SkillVersionListResponse,
)
```

- [ ] **Step 2: 在 `upload_skill_archive` 端点之后新增「上传新版本」端点**

```python
@router.post("/{skill_id}/versions/upload")
async def upload_new_version(
    skill_id: UUID,
    file: UploadFile = FastAPIFile(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillVersionDetailResponse:
    """上传压缩包提交新版本审核。

    解析 SKILL.md，校验 slug 一致和版本号递增，
    创建 PENDING 版本记录（不影响线上版本），等待管理员审核。
    """
    content_bytes: bytes = await file.read()
    filename: str = file.filename or "unknown.zip"
    sv: SkillVersion = await SkillService.upload_new_version(
        db, skill_id, current_user, content_bytes, filename,
    )
    return _to_version_detail(sv)
```

- [ ] **Step 3: 在 `regenerate_timeline` 端点之后新增版本审核和历史端点**

```python
# ── 版本审核 ──────────────────────────────────────────────────


@router.post("/{skill_id}/versions/{version_id}/approve")
async def approve_version(
    skill_id: UUID,
    version_id: UUID,
    body: VersionReviewRequest,
    reviewer: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillDetailResponse:
    """审核通过新版本 — 执行版本切换，后台重新生成时间线。仅管理员。"""
    s: Skill = await SkillService.approve_version(
        db, skill_id, version_id, reviewer.id, body.comment,
    )
    await _enqueue_timeline_if_needed(s, db)
    return _to_detail_response(s)


@router.post("/{skill_id}/versions/{version_id}/reject")
async def reject_version(
    skill_id: UUID,
    version_id: UUID,
    body: VersionReviewRequest,
    reviewer: User = Depends(require_role(UserRole.ADMIN, UserRole.SUPER_ADMIN)),
    db: AsyncSession = Depends(get_db),
) -> SkillVersionDetailResponse:
    """驳回新版本 — 保留记录供作者查看驳回原因。仅管理员。"""
    sv: SkillVersion = await SkillService.reject_version(
        db, skill_id, version_id, reviewer.id, body.comment,
    )
    return _to_version_detail(sv)


@router.delete("/{skill_id}/versions/{version_id}")
async def withdraw_version(
    skill_id: UUID,
    version_id: UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> MessageResponse:
    """撤回待审核版本（作者或管理员可操作）。"""
    await SkillService.withdraw_version(db, skill_id, version_id, current_user)
    return MessageResponse(detail="待审核版本已撤回")


# ── 版本历史 ──────────────────────────────────────────────────


@router.get("/{skill_id}/versions")
async def list_skill_versions(
    skill_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillVersionListResponse:
    """查询技能版本历史（含 PENDING / ARCHIVED / REJECTED）"""
    skill: Skill = await SkillService.get_skill(db, skill_id)
    versions: list[SkillVersion] = await SkillService.list_versions(db, skill_id)
    return SkillVersionListResponse(
        items=[_to_version_item(v) for v in versions],
        current_version=skill.version,
    )


@router.get("/{skill_id}/versions/{version_id}")
async def get_skill_version(
    skill_id: UUID,
    version_id: UUID,
    _user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> SkillVersionDetailResponse:
    """查看版本详情（含完整内容和附件列表）"""
    sv: SkillVersion = await SkillService.get_version(db, skill_id, version_id)
    return _to_version_detail(sv)
```

- [ ] **Step 4: 新增版本响应转换辅助函数**

在 `_to_detail_response` 之后添加：

```python
def _to_version_item(v: SkillVersion) -> SkillVersionItem:
    """将 SkillVersion ORM 对象转换为列表项响应。"""
    return SkillVersionItem(
        id=str(v.id),
        version=v.version,
        description=v.description,
        status=v.status,
        file_count=len(v.files),
        reviewer_id=str(v.reviewer_id) if v.reviewer_id else None,
        review_comment=v.review_comment,
        reviewed_at=v.reviewed_at.isoformat() if v.reviewed_at else None,
        published_at=v.published_at.isoformat() if v.published_at else None,
        created_at=v.created_at.isoformat() if v.created_at else None,
    )


def _to_version_detail(sv: SkillVersion) -> SkillVersionDetailResponse:
    """将 SkillVersion ORM 对象转换为详情响应。"""
    return SkillVersionDetailResponse(
        id=str(sv.id),
        skill_id=str(sv.skill_id),
        version=sv.version,
        content=sv.content,
        description=sv.description,
        license=sv.license,
        compatibility=sv.compatibility,
        allowed_tools=sv.allowed_tools,
        category=sv.category,
        tags=sv.tags,
        workflow_timeline=sv.workflow_timeline or [],
        status=sv.status,
        files=[
            SkillVersionFileItem(
                id=str(f.id),
                file_type=f.file_type,
                file_path=f.file_path,
                file_name=f.file_name,
                content=f.content,
                mime_type=f.mime_type,
                size=f.size,
            )
            for f in sv.files
        ],
        reviewer_id=str(sv.reviewer_id) if sv.reviewer_id else None,
        review_comment=sv.review_comment,
        reviewed_at=sv.reviewed_at.isoformat() if sv.reviewed_at else None,
        published_at=sv.published_at.isoformat() if sv.published_at else None,
        created_at=sv.created_at.isoformat() if sv.created_at else None,
    )
```

- [ ] **Step 5: 验证路由注册**

Run: `cd apps/server && .venv/Scripts/python.exe -c "from apps.server.routers.skills import router; print([r.path for r in router.routes])"`
Expected: 输出包含 `/{skill_id}/versions/upload`、`/{skill_id}/versions/{version_id}/approve`、`/{skill_id}/versions/{version_id}/reject`、`/{skill_id}/versions/{version_id}`、`/{skill_id}/versions`

- [ ] **Step 6: Commit**

```bash
git add apps/server/routers/skills.py
git commit -m "feat(api): 新增技能版本上传/审核/驳回/撤回/版本历史端点"
```

---

### Task 7: 前端类型和 API 服务

**Files:**
- Modify: `apps/admin/src/types/skill.ts`
- Modify: `apps/admin/src/services/skills.ts`

- [ ] **Step 1: 在 `apps/admin/src/types/skill.ts` 末尾新增类型**

```typescript
/** 版本附件 */
export interface SkillVersionFileRecord {
  id: string;
  file_type: string;
  file_path: string;
  file_name: string;
  content: string | null;
  mime_type: string | null;
  size: number;
}

/** 版本列表项 */
export interface SkillVersionRecord {
  id: string;
  version: string;
  description: string | null;
  status: string;
  file_count: number;
  reviewer_id: string | null;
  review_comment: string | null;
  reviewed_at: string | null;
  published_at: string | null;
  created_at: string | null;
}

/** 版本详情 */
export interface SkillVersionDetailRecord {
  id: string;
  skill_id: string;
  version: string;
  content: string;
  description: string | null;
  license: string | null;
  compatibility: string | null;
  allowed_tools: string | null;
  category: string | null;
  tags: string[] | null;
  workflow_timeline: WorkflowTimelineStep[];
  status: string;
  files: SkillVersionFileRecord[];
  reviewer_id: string | null;
  review_comment: string | null;
  reviewed_at: string | null;
  published_at: string | null;
  created_at: string | null;
}
```

- [ ] **Step 2: 在 `apps/admin/src/services/skills.ts` 末尾新增 API 函数**

先在顶部 import 中追加类型：

```typescript
import type {
  // ... 现有 import ...
  SkillVersionRecord,
  SkillVersionDetailRecord,
} from "../types/skill";
```

然后在文件末尾添加：

```typescript
/** 上传压缩包提交新版本审核 */
export function uploadNewVersion(
  skillId: string,
  file: File
): Promise<AxiosResponse<SkillVersionDetailRecord>> {
  const form = new FormData();
  form.append("file", file);
  return api.post(`/skills/${skillId}/versions/upload`, form, {
    headers: { "Content-Type": "multipart/form-data" },
  });
}

/** 审核通过新版本 */
export function approveVersion(
  skillId: string,
  versionId: string,
  comment?: string
): Promise<AxiosResponse<SkillDetailRecord>> {
  return api.post(`/skills/${skillId}/versions/${versionId}/approve`, { comment });
}

/** 驳回新版本 */
export function rejectVersion(
  skillId: string,
  versionId: string,
  comment?: string
): Promise<AxiosResponse<SkillVersionDetailRecord>> {
  return api.post(`/skills/${skillId}/versions/${versionId}/reject`, { comment });
}

/** 撤回待审核版本 */
export function withdrawVersion(
  skillId: string,
  versionId: string
): Promise<AxiosResponse<MessageResponse>> {
  return api.delete(`/skills/${skillId}/versions/${versionId}`);
}

/** 技能版本历史列表 */
export function listSkillVersions(
  skillId: string
): Promise<AxiosResponse<{ items: SkillVersionRecord[]; current_version: string }>> {
  return api.get(`/skills/${skillId}/versions`);
}

/** 查看版本详情 */
export function getSkillVersion(
  skillId: string,
  versionId: string
): Promise<AxiosResponse<SkillVersionDetailRecord>> {
  return api.get(`/skills/${skillId}/versions/${versionId}`);
}
```

- [ ] **Step 3: 验证编译**

Run: `cd apps/admin && npx tsc --noEmit`
Expected: 无类型错误

- [ ] **Step 4: Commit**

```bash
git add apps/admin/src/types/skill.ts apps/admin/src/services/skills.ts
git commit -m "feat(admin): 新增技能版本审核前端类型和 API 服务"
```

---

### Task 8: 前端 UI — 技能详情页版本功能

**Files:**
- Modify: `apps/admin/src/pages/SkillDetail.tsx`

- [ ] **Step 1: 新增 import**

在 antd import 中追加 `Table`：

```typescript
import {
  Button, Card, Collapse, Descriptions, Empty, Form, Input, List, Modal, Popconfirm, Space,
  Tabs, Tag, Timeline, Upload, Select, Table, message,
} from "antd";
```

在 icons import 中追加 `HistoryOutlined`：

```typescript
import {
  ArrowLeftOutlined, CodeOutlined, DeleteOutlined, DownloadOutlined,
  EditOutlined, FileTextOutlined, HistoryOutlined, PaperClipOutlined, ReloadOutlined,
  UploadOutlined,
} from "@ant-design/icons";
```

在 types 引用中追加（直接从 skill.ts 导入）：

```typescript
import type { SkillVersionRecord, SkillVersionDetailRecord } from "../types/skill";
```

在 services import 中追加：

```typescript
import {
  // ... 现有 import ...
  uploadNewVersion,
  approveVersion,
  rejectVersion,
  withdrawVersion,
  listSkillVersions,
  getSkillVersion,
} from "../services/skills";
```

- [ ] **Step 2: 新增 state 变量**

在组件内现有 state 声明之后添加：

```typescript
  const [versions, setVersions] = useState<SkillVersionRecord[]>([]);
  const [versionsLoading, setVersionsLoading] = useState(false);
  const [versionDetail, setVersionDetail] = useState<SkillVersionDetailRecord | null>(null);
  const [versionDetailOpen, setVersionDetailOpen] = useState(false);
  const [uploading, setUploading] = useState(false);
  const [reviewComment, setReviewComment] = useState("");
```

在 `STATUS_LABELS` 下方添加版本状态映射：

```typescript
const VERSION_STATUS_COLORS: Record<string, string> = {
  pending: "orange",
  archived: "blue",
  rejected: "red",
};
const VERSION_STATUS_LABELS: Record<string, string> = {
  pending: "待审核",
  archived: "历史版本",
  rejected: "已驳回",
};
```

- [ ] **Step 3: 新增函数**

在 `handleLoadPreview` 之后添加：

```typescript
  /** 加载版本历史 */
  const fetchVersions = async () => {
    if (!id) return;
    setVersionsLoading(true);
    try {
      const res = await listSkillVersions(id);
      setVersions(res.data.items);
    } finally {
      setVersionsLoading(false);
    }
  };

  /** 查看版本详情 */
  const handleViewVersion = async (versionId: string) => {
    if (!id) return;
    try {
      const res = await getSkillVersion(id, versionId);
      setVersionDetail(res.data);
      setVersionDetailOpen(true);
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "加载失败",
      );
    }
  };

  /** 上传新版本 */
  const handleUploadNewVersion = async (file: File) => {
    if (!id) return;
    setUploading(true);
    try {
      await uploadNewVersion(id, file);
      message.success("新版本已提交，等待管理员审核");
      fetchVersions();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "上传失败",
      );
    } finally {
      setUploading(false);
    }
  };

  /** 审核通过版本 */
  const handleApproveVersion = async (versionId: string) => {
    if (!id) return;
    try {
      await approveVersion(id, versionId, reviewComment);
      message.success("版本审核通过，已发布新版本");
      setReviewComment("");
      setVersionDetailOpen(false);
      fetchSkill();
      fetchVersions();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败",
      );
    }
  };

  /** 驳回版本 */
  const handleRejectVersion = async (versionId: string) => {
    if (!id) return;
    try {
      await rejectVersion(id, versionId, reviewComment);
      message.success("版本已驳回");
      setReviewComment("");
      setVersionDetailOpen(false);
      fetchVersions();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "操作失败",
      );
    }
  };

  /** 撤回版本 */
  const handleWithdrawVersion = async (versionId: string) => {
    if (!id) return;
    try {
      await withdrawVersion(id, versionId);
      message.success("已撤回");
      fetchVersions();
    } catch (err) {
      message.error(
        (err as AxiosError<ApiErrorResponse>).response?.data?.message || "撤回失败",
      );
    }
  };
```

- [ ] **Step 4: 在顶部操作栏添加「上传新版本」按钮**

在「下载 .zip」按钮之后、下架按钮之前添加（仅 PUBLISHED 状态显示）：

```tsx
          {canEdit && skill.status === "published" && (
            <Upload
              showUploadList={false}
              accept=".zip,.rar"
              beforeUpload={(file) => {
                Modal.confirm({
                  title: "提交新版本",
                  content: "上传的新版本将进入审核流程，审核通过后才会替换当前版本。请确保版本号大于当前版本。",
                  onOk: () => handleUploadNewVersion(file),
                });
                return false;
              }}
            >
              <Button icon={<UploadOutlined />} loading={uploading}>
                上传新版本
              </Button>
            </Upload>
          )}
```

- [ ] **Step 5: 在 Tabs 中新增「版本历史」Tab**

在 `reviews` Tab 之后添加新 Tab item，并在 `onChange` 中增加加载触发：

```tsx
        onChange={(k) => {
          if (k === "preview") handleLoadPreview();
          if (k === "versions") fetchVersions();
        }}
```

Tab 内容：

```tsx
          {
            key: "versions",
            label: "版本历史",
            children: (
              <Card>
                <Table
                  loading={versionsLoading}
                  dataSource={versions}
                  rowKey="id"
                  pagination={false}
                  locale={{ emptyText: "暂无版本记录" }}
                  columns={[
                    {
                      title: "版本号",
                      dataIndex: "version",
                      width: 120,
                      render: (v: string) => <Tag>v{v}</Tag>,
                    },
                    {
                      title: "状态",
                      dataIndex: "status",
                      width: 100,
                      render: (s: string) => (
                        <Tag color={VERSION_STATUS_COLORS[s]}>
                          {VERSION_STATUS_LABELS[s] || s}
                        </Tag>
                      ),
                    },
                    {
                      title: "描述",
                      dataIndex: "description",
                      ellipsis: true,
                    },
                    {
                      title: "附件数",
                      dataIndex: "file_count",
                      width: 80,
                    },
                    {
                      title: "时间",
                      dataIndex: "created_at",
                      width: 200,
                      render: (t: string) => t || "—",
                    },
                    {
                      title: "操作",
                      width: 160,
                      render: (_: unknown, record: SkillVersionRecord) => (
                        <Space>
                          <Button
                            type="link"
                            size="small"
                            onClick={() => handleViewVersion(record.id)}
                          >
                            查看
                          </Button>
                          {record.status === "pending" && canEdit && (
                            <Popconfirm title="确认撤回？" onConfirm={() => handleWithdrawVersion(record.id)}>
                              <Button type="link" size="small" danger>
                                撤回
                              </Button>
                            </Popconfirm>
                          )}
                        </Space>
                      ),
                    },
                  ]}
                />
              </Card>
            ),
          },
```

- [ ] **Step 6: 新增版本详情弹窗（含审核面板）**

在编辑基本信息的 `Modal` 之后添加：

```tsx
      {/* 版本详情弹窗 */}
      <Modal
        title={versionDetail ? `版本 v${versionDetail.version}` : "版本详情"}
        open={versionDetailOpen}
        onCancel={() => { setVersionDetailOpen(false); setReviewComment(""); }}
        footer={null}
        width={800}
      >
        {versionDetail && (
          <>
            {/* 审核面板 — 仅 PENDING + 管理员可见 */}
            {versionDetail.status === "pending" && hasPermission("skill:review") && (
              <Card
                title="版本审核"
                type="inner"
                style={{ marginBottom: 16, borderColor: "#faad14" }}
              >
                <Input.TextArea
                  rows={3}
                  placeholder="审核意见（可选）"
                  value={reviewComment}
                  onChange={(e) => setReviewComment(e.target.value)}
                  style={{ marginBottom: 12 }}
                />
                <Space>
                  <Button danger onClick={() => handleRejectVersion(versionDetail.id)}>
                    驳回
                  </Button>
                  <Button type="primary" onClick={() => handleApproveVersion(versionDetail.id)}>
                    通过并发布
                  </Button>
                </Space>
              </Card>
            )}

            {/* 驳回信息 */}
            {versionDetail.status === "rejected" && versionDetail.review_comment && (
              <Card type="inner" style={{ marginBottom: 16, borderColor: "#ff4d4f" }}>
                <div style={{ color: "#ff4d4f", fontWeight: 500 }}>驳回原因：{versionDetail.review_comment}</div>
                <div style={{ color: "#999", fontSize: 12, marginTop: 4 }}>
                  审核时间：{versionDetail.reviewed_at || "—"}
                </div>
              </Card>
            )}

            <Tabs
              items={[
                {
                  key: "info",
                  label: "基本信息",
                  children: (
                    <Descriptions column={2} size="small">
                      <Descriptions.Item label="版本">{versionDetail.version}</Descriptions.Item>
                      <Descriptions.Item label="状态">
                        <Tag color={VERSION_STATUS_COLORS[versionDetail.status]}>
                          {VERSION_STATUS_LABELS[versionDetail.status] || versionDetail.status}
                        </Tag>
                      </Descriptions.Item>
                      <Descriptions.Item label="描述" span={2}>{versionDetail.description || "—"}</Descriptions.Item>
                      <Descriptions.Item label="分类">{versionDetail.category || "—"}</Descriptions.Item>
                      <Descriptions.Item label="许可证">{versionDetail.license || "—"}</Descriptions.Item>
                      <Descriptions.Item label="环境要求">{versionDetail.compatibility || "—"}</Descriptions.Item>
                      <Descriptions.Item label="提交时间">{versionDetail.created_at || "—"}</Descriptions.Item>
                    </Descriptions>
                  ),
                },
                {
                  key: "content",
                  label: "技能内容",
                  children: (
                    <pre
                      style={{
                        background: "#f5f5f5", padding: 16, borderRadius: 4,
                        maxHeight: 500, overflow: "auto", whiteSpace: "pre-wrap",
                        fontFamily: "monospace", fontSize: 13,
                      }}
                    >
                      {versionDetail.content || "（无内容）"}
                    </pre>
                  ),
                },
                {
                  key: "files",
                  label: `附件 (${versionDetail.files.length})`,
                  children: versionDetail.files.length === 0 ? (
                    <Empty description="该版本无附件" />
                  ) : (
                    <Collapse
                      accordion
                      items={versionDetail.files.map((f) => ({
                        key: f.id,
                        label: (
                          <Space>
                            <span>{f.file_path}</span>
                            <Tag>{f.file_type}</Tag>
                            <span style={{ color: "#999", fontSize: 12 }}>{(f.size / 1024).toFixed(1)}KB</span>
                          </Space>
                        ),
                        children: f.content ? (
                          <pre style={{
                            background: "#f5f5f5", padding: 12, borderRadius: 4,
                            maxHeight: 400, overflow: "auto", whiteSpace: "pre-wrap",
                            fontFamily: "monospace", fontSize: 13, margin: 0,
                          }}>
                            {f.content}
                          </pre>
                        ) : (
                          <div style={{ color: "#999" }}>（二进制文件，无法预览）</div>
                        ),
                      }))}
                    />
                  ),
                },
              ]}
            />
          </>
        )}
      </Modal>
```

- [ ] **Step 7: 验证编译**

Run: `cd apps/admin && npx tsc --noEmit`
Expected: 无类型错误

- [ ] **Step 8: Commit**

```bash
git add apps/admin/src/pages/SkillDetail.tsx
git commit -m "feat(admin): 技能详情页新增版本上传、审核面板和版本历史功能"
```

---

### Task 9: 端到端验证

- [ ] **Step 1: 启动后端服务**

Run: `cd apps/server && .venv/Scripts/python.exe -m uvicorn apps.server.main:app --reload`
Expected: 服务正常启动，无 import 错误

- [ ] **Step 2: 验证 Swagger 端点**

访问 `http://localhost:8000/docs`，确认以下端点存在：
- `POST /api/skills/{skill_id}/versions/upload`
- `POST /api/skills/{skill_id}/versions/{version_id}/approve`
- `POST /api/skills/{skill_id}/versions/{version_id}/reject`
- `DELETE /api/skills/{skill_id}/versions/{version_id}`
- `GET /api/skills/{skill_id}/versions`
- `GET /api/skills/{skill_id}/versions/{version_id}`

- [ ] **Step 3: 启动前端**

Run: `cd apps/admin && npm run dev`
Expected: Vite 正常启动，无编译错误

- [ ] **Step 4: 功能测试 — 正常流程**

1. 打开一个 PUBLISHED 技能详情页，确认「上传新版本」按钮出现
2. 上传更高版本号的压缩包 → 提示"已提交待审核"
3. 切换到「版本历史」Tab → 看到 PENDING 状态的新版本
4. 点击「查看」→ 弹窗显示新版本内容和审核面板
5. 管理员点击「通过并发布」→ 主表版本更新，旧版本变为 ARCHIVED
6. 再次查看「版本历史」→ 两条 ARCHIVED 记录（旧版本 + 审核通过的新版本）

- [ ] **Step 5: 功能测试 — 异常场景**

1. 上传 slug 不一致的压缩包 → 报错"技能标识不匹配"
2. 上传版本号未递增的压缩包 → 报错"新版本号须大于当前版本"
3. 已有 PENDING 时再次上传 → 报错"已有待审核版本"
4. 非 PUBLISHED 技能上传新版本 → 报错"只有已发布状态的技能可以上传新版本"
5. 管理员驳回 → 版本标记为 REJECTED，显示驳回原因
6. 作者撤回 PENDING 版本 → 记录删除

- [ ] **Step 6: Final Commit**

```bash
git add -A
git commit -m "feat: 技能版本更新功能完成 — 压缩包上传 + 管理员审核 + 版本历史"
```
