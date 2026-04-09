-- 013: 项目名称唯一约束
-- 保证并发安全的项目名称唯一性校验

CREATE UNIQUE INDEX IF NOT EXISTS uq_projects_name ON projects (name);

-- 验证
-- SELECT indexname FROM pg_indexes WHERE tablename = 'projects' AND indexname = 'uq_projects_name';
