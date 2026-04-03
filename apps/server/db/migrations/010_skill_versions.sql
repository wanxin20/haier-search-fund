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
