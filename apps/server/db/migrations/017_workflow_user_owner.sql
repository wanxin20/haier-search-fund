-- ============================================================
-- 017: workflows 增加 user_id 字段（创建者/拥有者）
-- ============================================================
-- 背景：工作流编辑权限收敛到创建者本人（admin 可绕过）。
-- 历史数据 user_id 允许为 NULL（旧工作流无归属，仅 admin 可编辑）。
-- ============================================================

ALTER TABLE workflows
    ADD COLUMN IF NOT EXISTS user_id UUID
    REFERENCES users(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_workflows_user ON workflows (user_id);

-- 验证：
-- \d workflows
