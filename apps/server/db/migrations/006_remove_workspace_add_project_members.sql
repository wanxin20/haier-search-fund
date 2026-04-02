-- 006_remove_workspace_add_project_members.sql
-- 移除工作空间，项目直接绑定成员；文件增加个人/项目可见性与共享机制。
-- 幂等设计：可重复执行。

BEGIN;

-- ══════════════════════════════════════════════════════════════
-- 1. 创建 project_members 表
-- ══════════════════════════════════════════════════════════════

CREATE TABLE IF NOT EXISTS project_members (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    project_id  UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    user_id     UUID NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    role        VARCHAR(16) NOT NULL DEFAULT 'member',   -- 'owner' | 'member'
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE (project_id, user_id)
);

CREATE INDEX IF NOT EXISTS idx_proj_members_project ON project_members(project_id);
CREATE INDEX IF NOT EXISTS idx_proj_members_user    ON project_members(user_id);

-- ══════════════════════════════════════════════════════════════
-- 2. 数据迁移：workspace_members → project_members
--    每个工作空间成员迁移到该空间下所有项目
-- ══════════════════════════════════════════════════════════════

-- 额外 JOIN users 确保引用的 project 和 user 都真实存在，避免脏数据导致外键冲突
INSERT INTO project_members (id, project_id, user_id, role, created_at)
SELECT gen_random_uuid(), p.id, wm.user_id, wm.role, wm.created_at
FROM workspace_members wm
JOIN projects p ON p.workspace_id = wm.workspace_id
JOIN users u ON u.id = wm.user_id
ON CONFLICT (project_id, user_id) DO NOTHING;

-- ══════════════════════════════════════════════════════════════
-- 3. files 表新增列：owner_id, visibility, shared_from_id, shared_file_id
-- ══════════════════════════════════════════════════════════════

ALTER TABLE files ADD COLUMN IF NOT EXISTS owner_id        UUID REFERENCES users(id) ON DELETE SET NULL;
ALTER TABLE files ADD COLUMN IF NOT EXISTS visibility      VARCHAR(16) NOT NULL DEFAULT 'project';
ALTER TABLE files ADD COLUMN IF NOT EXISTS shared_from_id  UUID REFERENCES files(id) ON DELETE SET NULL;
ALTER TABLE files ADD COLUMN IF NOT EXISTS shared_file_id  UUID REFERENCES files(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_files_owner      ON files(owner_id);
CREATE INDEX IF NOT EXISTS idx_files_visibility ON files(visibility);

-- 现有文件全部标记为项目文件
UPDATE files SET visibility = 'project' WHERE visibility IS NULL OR visibility = '';

-- ══════════════════════════════════════════════════════════════
-- 4. 删除 projects.workspace_id 外键和列
-- ══════════════════════════════════════════════════════════════

-- 先删外键约束（名称可能因数据库不同而异，用通用方式）
DO $$
BEGIN
    -- 查找并删除 projects 表上引用 workspaces 的外键
    PERFORM 1 FROM information_schema.columns
    WHERE table_name = 'projects' AND column_name = 'workspace_id';
    IF FOUND THEN
        ALTER TABLE projects DROP COLUMN workspace_id;
    END IF;
END $$;

-- ══════════════════════════════════════════════════════════════
-- 5. 删除旧表
-- ══════════════════════════════════════════════════════════════

DROP TABLE IF EXISTS workspace_members;
DROP TABLE IF EXISTS workspaces;

COMMIT;

-- ══════════════════════════════════════════════════════════════
-- 验证
-- ══════════════════════════════════════════════════════════════
-- SELECT count(*) AS project_members_count FROM project_members;
-- SELECT column_name FROM information_schema.columns WHERE table_name = 'files' AND column_name IN ('owner_id','visibility','shared_from_id','shared_file_id');
-- SELECT NOT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'workspaces') AS workspaces_dropped;
-- SELECT NOT EXISTS (SELECT 1 FROM information_schema.columns WHERE table_name = 'projects' AND column_name = 'workspace_id') AS workspace_id_dropped;
