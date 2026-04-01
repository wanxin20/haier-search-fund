-- 004_skill_workflow_timeline.sql
-- 技能工作流时间线功能：为 skills 表添加 workflow_timeline 字段，
-- 为 system_config 添加 timeline_llm 配置项（阿里云百炼 DeepSeek V3.2）。
-- 幂等设计：可重复执行。

-- ── 1. skills 表新增 workflow_timeline 字段 ──────────────────────
ALTER TABLE skills ADD COLUMN IF NOT EXISTS workflow_timeline JSONB DEFAULT '[]'::jsonb;
COMMENT ON COLUMN skills.workflow_timeline IS '技能工作流时间线，由 AI 从 content 提取，格式: [{"step":1,"title":"..."},...]';

-- ── 2. system_config 新增 timeline_llm 配置项 ─────────────────────
INSERT INTO system_config (id, key, value, description, category)
VALUES (
  gen_random_uuid(),
  'timeline_llm',
  '{
    "provider": "dashscope",
    "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
    "api_key": "sk-96751260386443d881ff087341081e9c",
    "model": "deepseek-v3.2",
    "max_tokens": 2000,
    "temperature": 0.3
  }'::jsonb,
  '技能时间线提取 LLM 配置（阿里云百炼 DeepSeek V3.2，OpenAI 兼容协议）',
  'general'
)
ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value;

-- ── 验证 ─────────────────────────────────────────────────────────
-- SELECT column_name, data_type FROM information_schema.columns
--   WHERE table_name = 'skills' AND column_name = 'workflow_timeline';
-- SELECT key, value FROM system_config WHERE key = 'timeline_llm';
