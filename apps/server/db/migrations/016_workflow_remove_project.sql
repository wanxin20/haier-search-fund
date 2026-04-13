-- ============================================================
-- 016: 工作流与项目解耦 —— 删除 workflows.project_id 字段
-- ============================================================
-- 背景：工作流不再归属于具体项目，所有登录用户可见。
-- 保留 workflows 表原有记录，仅删除关联列与索引。
-- ============================================================

DROP INDEX IF EXISTS idx_workflows_project;

ALTER TABLE workflows DROP COLUMN IF EXISTS project_id;

-- 验证：
-- \d workflows
-- SELECT column_name FROM information_schema.columns WHERE table_name = 'workflows';
