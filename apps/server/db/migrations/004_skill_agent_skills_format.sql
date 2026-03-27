-- =============================================================================
-- 迁移脚本 004: 技能系统改造为 Agent Skills 标准格式
-- 参考规范: https://agentskills.io/specification
-- 依赖: 001_init.sql (skills 表已存在)
-- 执行前请备份数据库！
-- =============================================================================

-- ── 1. skills 表新增字段 ────────────────────────────────────────

-- SKILL.md body（Markdown 提示词指令内容）
ALTER TABLE skills ADD COLUMN IF NOT EXISTS content TEXT NOT NULL DEFAULT '';

-- frontmatter 可选字段
ALTER TABLE skills ADD COLUMN IF NOT EXISTS category VARCHAR(64);
ALTER TABLE skills ADD COLUMN IF NOT EXISTS tags JSONB DEFAULT '[]'::jsonb;
ALTER TABLE skills ADD COLUMN IF NOT EXISTS license VARCHAR(64);
ALTER TABLE skills ADD COLUMN IF NOT EXISTS compatibility VARCHAR(500);
ALTER TABLE skills ADD COLUMN IF NOT EXISTS allowed_tools TEXT;

-- 索引
CREATE INDEX IF NOT EXISTS idx_skills_category ON skills(category);
CREATE INDEX IF NOT EXISTS idx_skills_status ON skills(status);
CREATE INDEX IF NOT EXISTS idx_skills_author ON skills(author_id);

-- ── 2. 旧数据迁移（code/manifest → content/category/tags）─────

-- 将旧 Python 代码技能标记为需手动改造，状态回退为 draft
UPDATE skills
SET content = '> ⚠️ 此技能使用旧格式（Python 代码），需要手动改造为 Markdown 提示词模板。'
              || E'\n\n' || '原始代码已备份在 code 字段中。',
    status = 'draft'
WHERE code IS NOT NULL AND code != '' AND content = '';

-- 提取旧 manifest 中的 category/tags 到独立字段
UPDATE skills
SET category = manifest->>'category',
    tags = COALESCE(manifest->'tags', '[]'::jsonb)
WHERE manifest IS NOT NULL AND category IS NULL;

-- ── 3. 技能附件表（scripts/references/assets）──────────────────

CREATE TABLE IF NOT EXISTS skill_files (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    skill_id    UUID NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    file_type   VARCHAR(16) NOT NULL DEFAULT 'reference',
                -- script | reference | asset
    file_path   VARCHAR(512) NOT NULL,
                -- 相对路径，如 "scripts/run.py", "references/api.md"
    file_name   VARCHAR(255) NOT NULL,
    content     TEXT,
                -- 文本文件内容直接存储
    storage_key TEXT,
                -- 二进制文件存储路径（使用 FileStorage）
    mime_type   VARCHAR(128),
    size        BIGINT DEFAULT 0,
    created_at  TIMESTAMPTZ DEFAULT now(),
    updated_at  TIMESTAMPTZ DEFAULT now(),
    UNIQUE(skill_id, file_path)
);

CREATE INDEX IF NOT EXISTS idx_skill_files_skill ON skill_files(skill_id);

-- =============================================================================
-- 验证:
--   SELECT id, name, slug, LEFT(content, 50) AS content_preview, category FROM skills LIMIT 5;
--   \d skill_files
-- =============================================================================
