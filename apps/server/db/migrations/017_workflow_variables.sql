-- 017_workflow_variables.sql
-- 工作流变量元信息：存储 {{key}} 占位符对应的问题文案、默认值等
-- 结构：list[{key: str, question: str, default: str | null, hint: str | null}]

ALTER TABLE workflows
    ADD COLUMN IF NOT EXISTS variables JSONB;

-- 验证：
-- SELECT column_name, data_type FROM information_schema.columns
--   WHERE table_name = 'workflows' AND column_name = 'variables';
