-- 014_iama_sso.sql — 海尔 IAMA 统一身份认证接入
-- 用户表增加 IAMA 关联字段，支持 SSO 登录

-- ── 新增字段 ──────────────────────────────────────────────────

ALTER TABLE users ADD COLUMN IF NOT EXISTS iama_user_id VARCHAR(128) UNIQUE;
ALTER TABLE users ADD COLUMN IF NOT EXISTS iama_username VARCHAR(128);
ALTER TABLE users ADD COLUMN IF NOT EXISTS auth_source VARCHAR(32) DEFAULT 'local' NOT NULL;
ALTER TABLE users ADD COLUMN IF NOT EXISTS iama_access_token TEXT;

-- ── 索引 ──────────────────────────────────────────────────────

CREATE INDEX IF NOT EXISTS idx_users_iama_user_id
    ON users(iama_user_id) WHERE iama_user_id IS NOT NULL;

CREATE INDEX IF NOT EXISTS idx_users_auth_source
    ON users(auth_source);

-- ── 验证 ──────────────────────────────────────────────────────
-- SELECT column_name, data_type, is_nullable
-- FROM information_schema.columns
-- WHERE table_name = 'users'
--   AND column_name IN ('iama_user_id', 'iama_username', 'auth_source', 'iama_access_token');
