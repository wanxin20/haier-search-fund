-- 019_skill_versions_dedup.sql
-- 修复 skill_versions 表中可能存在的重复 (skill_id, version) 数据 + 补加 UNIQUE 约束
--
-- 背景：approve_version 的快照逻辑在第二次及以后执行时，会以"当前 skills.version"为 version
--       插入新 ARCHIVED 行。若该版本号此前已作为 pending→archived 存在，且 010 迁移的
--       UNIQUE(skill_id, version) 约束因 CREATE TABLE IF NOT EXISTS 跳过而未落地，就会
--       沉淀重复数据，进而让 restore_version 的 scalar_one_or_none 抛 MultipleResultsFound。

-- ── 1. 去重：每组 (skill_id, version) 保留 created_at 最新的一条 ──
-- skill_version_files.version_id 的 ON DELETE CASCADE 会级联清理附件快照
WITH ranked AS (
    SELECT
        id,
        ROW_NUMBER() OVER (
            PARTITION BY skill_id, version
            ORDER BY created_at DESC, id DESC
        ) AS rn
    FROM skill_versions
)
DELETE FROM skill_versions
WHERE id IN (SELECT id FROM ranked WHERE rn > 1);

-- ── 2. 补加 UNIQUE 约束（幂等） ──
-- 若 010 已建立，此处 duplicate_object 异常被静默吞掉；未建立则本次补上
DO $$
BEGIN
    ALTER TABLE skill_versions
        ADD CONSTRAINT uq_skill_versions_skill_version
        UNIQUE (skill_id, version);
EXCEPTION
    WHEN duplicate_object THEN NULL;
    WHEN duplicate_table THEN NULL;
END $$;

-- ── 3. 验证 ──
-- SELECT skill_id, version, COUNT(*) FROM skill_versions
--   GROUP BY skill_id, version HAVING COUNT(*) > 1;   -- 期望 0 行
-- SELECT conname FROM pg_constraint
--   WHERE conrelid = 'skill_versions'::regclass AND contype = 'u';
