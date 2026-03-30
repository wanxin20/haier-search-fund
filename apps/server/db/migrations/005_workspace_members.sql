-- =============================================================================
-- 迁移脚本 005: 工作空间成员体系
-- 新增 GROUP_LEADER 角色支持和工作空间成员多对多关系表
-- 依赖: 001_init.sql (workspaces, users 表已存在)
-- 执行前请备份数据库！
-- =============================================================================

-- ── 1. 新增 workspace_members 表 ────────────────────────────

CREATE TABLE IF NOT EXISTS workspace_members (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    workspace_id UUID NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    user_id      UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    -- owner: 工作空间创建者（组长）；member: 被邀请的普通成员
    role         VARCHAR(16) NOT NULL DEFAULT 'member' CHECK (role IN ('owner', 'member')),
    created_at   TIMESTAMPTZ DEFAULT now(),
    -- 确保同一用户在同一工作空间下只有一条记录
    UNIQUE (workspace_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_ws_members_workspace ON workspace_members(workspace_id);
CREATE INDEX IF NOT EXISTS idx_ws_members_user      ON workspace_members(user_id);

-- ── 2. 将现有 workspaces 的 owner 迁移为 workspace_members 记录 ─
-- （仅在首次执行时插入，ON CONFLICT DO NOTHING 保证幂等）

INSERT INTO workspace_members (workspace_id, user_id, role)
SELECT id, owner_id, 'owner'
FROM   workspaces
ON CONFLICT (workspace_id, user_id) DO NOTHING;

-- =============================================================================
-- 验证:
--   SELECT count(*) FROM workspace_members;
--   SELECT w.name, u.username, wm.role
--   FROM workspace_members wm
--   JOIN workspaces w ON w.id = wm.workspace_id
--   JOIN users u ON u.id = wm.user_id
--   LIMIT 10;
-- =============================================================================
