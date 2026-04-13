-- 016_workflow_source_tracking.sql
-- 工作流来源追踪：记录工作流从哪次会话和哪个项目提炼而来
-- 用于跨项目运行告警和可追溯性

ALTER TABLE workflows
    ADD COLUMN IF NOT EXISTS source_session_id VARCHAR(128),
    ADD COLUMN IF NOT EXISTS source_project_id UUID REFERENCES projects(id) ON DELETE SET NULL;

CREATE INDEX IF NOT EXISTS idx_workflows_source_session_id ON workflows(source_session_id);
CREATE INDEX IF NOT EXISTS idx_workflows_source_project_id ON workflows(source_project_id);

-- 验证：
-- SELECT column_name, data_type FROM information_schema.columns
--   WHERE table_name = 'workflows' AND column_name LIKE 'source_%';
