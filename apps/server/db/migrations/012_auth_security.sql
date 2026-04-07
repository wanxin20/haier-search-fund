-- 012_auth_security.sql
-- 认证安全增强：账户锁定、Token 黑名单
-- ============================================================

-- ── 1. User 表新增账户锁定字段 ──────────────────────────────

ALTER TABLE users
    ADD COLUMN IF NOT EXISTS failed_login_attempts INTEGER NOT NULL DEFAULT 0,
    ADD COLUMN IF NOT EXISTS locked_until TIMESTAMPTZ;

COMMENT ON COLUMN users.failed_login_attempts IS '连续登录失败次数，成功登录后重置为 0';
COMMENT ON COLUMN users.locked_until IS '账户锁定截止时间，超过 10 次失败后锁定 1 小时';

-- ── 2. Token 黑名单表 ──────────────────────────────────────

CREATE TABLE IF NOT EXISTS token_blacklist (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    jti         VARCHAR(64)  NOT NULL UNIQUE,
    token_type  VARCHAR(16)  NOT NULL,          -- access / refresh
    user_id     UUID         REFERENCES users(id) ON DELETE CASCADE,
    expires_at  TIMESTAMPTZ  NOT NULL,          -- Token 原始过期时间，用于自动清理
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- 验证 Token 时按 jti 查询，需要唯一索引（已由 UNIQUE 约束提供）
-- 定期清理过期记录的索引
CREATE INDEX IF NOT EXISTS idx_token_blacklist_expires_at
    ON token_blacklist (expires_at);

COMMENT ON TABLE  token_blacklist IS 'JWT 黑名单 — 登出和 Refresh Token 轮换时写入，用于服务端 Token 撤销';
COMMENT ON COLUMN token_blacklist.jti IS 'JWT ID，全局唯一标识一个 Token';
COMMENT ON COLUMN token_blacklist.token_type IS 'Token 类型：access 或 refresh';
COMMENT ON COLUMN token_blacklist.expires_at IS 'Token 原始过期时间，过期后可安全删除该记录';

-- ── 验证 ───────────────────────────────────────────────────
-- SELECT column_name, data_type FROM information_schema.columns
--   WHERE table_name = 'users' AND column_name IN ('failed_login_attempts', 'locked_until');
-- SELECT count(*) FROM information_schema.tables WHERE table_name = 'token_blacklist';
