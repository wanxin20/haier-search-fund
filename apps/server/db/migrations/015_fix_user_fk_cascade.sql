-- 015: 修正所有引用 users.id 的外键约束，使其与 ORM 模型定义一致
-- 解决删除用户时因外键约束不匹配导致的 IntegrityError

-- ── audit_logs.user_id: SET NULL ──
ALTER TABLE audit_logs
    DROP CONSTRAINT IF EXISTS audit_logs_user_id_fkey,
    ADD CONSTRAINT audit_logs_user_id_fkey
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL;

-- ── announcements.author_id: CASCADE ──
ALTER TABLE announcements
    DROP CONSTRAINT IF EXISTS announcements_author_id_fkey,
    ADD CONSTRAINT announcements_author_id_fkey
        FOREIGN KEY (author_id) REFERENCES users(id) ON DELETE CASCADE;

-- ── project_members.user_id: CASCADE ──
ALTER TABLE project_members
    DROP CONSTRAINT IF EXISTS project_members_user_id_fkey,
    ADD CONSTRAINT project_members_user_id_fkey
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

-- ── projects.owner_id: SET NULL ──
ALTER TABLE projects
    DROP CONSTRAINT IF EXISTS projects_owner_id_fkey,
    ADD CONSTRAINT projects_owner_id_fkey
        FOREIGN KEY (owner_id) REFERENCES users(id) ON DELETE SET NULL;

-- ── project_tasks.assigned_to: SET NULL ──
ALTER TABLE IF EXISTS project_tasks
    DROP CONSTRAINT IF EXISTS project_tasks_assigned_to_fkey;
ALTER TABLE IF EXISTS project_tasks
    ADD CONSTRAINT project_tasks_assigned_to_fkey
        FOREIGN KEY (assigned_to) REFERENCES users(id) ON DELETE SET NULL;

-- ── files.uploaded_by: SET NULL ──
ALTER TABLE IF EXISTS files
    DROP CONSTRAINT IF EXISTS files_uploaded_by_fkey;
ALTER TABLE IF EXISTS files
    ADD CONSTRAINT files_uploaded_by_fkey
        FOREIGN KEY (uploaded_by) REFERENCES users(id) ON DELETE SET NULL;

-- ── memories.user_id: CASCADE ──
ALTER TABLE IF EXISTS memories
    DROP CONSTRAINT IF EXISTS memories_user_id_fkey;
ALTER TABLE IF EXISTS memories
    ADD CONSTRAINT memories_user_id_fkey
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

-- ── token_blacklist.user_id: CASCADE ──
ALTER TABLE IF EXISTS token_blacklist
    DROP CONSTRAINT IF EXISTS token_blacklist_user_id_fkey;
ALTER TABLE IF EXISTS token_blacklist
    ADD CONSTRAINT token_blacklist_user_id_fkey
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE;

-- ── skills.created_by: CASCADE ──
ALTER TABLE IF EXISTS skills
    DROP CONSTRAINT IF EXISTS skills_created_by_fkey;
ALTER TABLE IF EXISTS skills
    ADD CONSTRAINT skills_created_by_fkey
        FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE CASCADE;

-- ── skill_versions.created_by: CASCADE ──
ALTER TABLE IF EXISTS skill_versions
    DROP CONSTRAINT IF EXISTS skill_versions_created_by_fkey;
ALTER TABLE IF EXISTS skill_versions
    ADD CONSTRAINT skill_versions_created_by_fkey
        FOREIGN KEY (created_by) REFERENCES users(id) ON DELETE CASCADE;

-- ── skill_ratings.user_id: SET NULL ──
ALTER TABLE IF EXISTS skill_ratings
    DROP CONSTRAINT IF EXISTS skill_ratings_user_id_fkey;
ALTER TABLE IF EXISTS skill_ratings
    ADD CONSTRAINT skill_ratings_user_id_fkey
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL;

-- ── 验证 ──
-- SELECT conname, confdeltype FROM pg_constraint WHERE conrelid = 'audit_logs'::regclass AND contype = 'f';
-- confdeltype: a=NO ACTION, r=RESTRICT, c=CASCADE, n=SET NULL
