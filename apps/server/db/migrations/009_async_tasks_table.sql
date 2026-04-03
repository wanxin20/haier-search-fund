-- 009: 异步任务队列表 — 持久化后台任务，保证可靠执行与重试
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

CREATE TABLE IF NOT EXISTS async_tasks (
    id           UUID         PRIMARY KEY DEFAULT uuid_generate_v4(),
    task_type    VARCHAR(64)  NOT NULL,                    -- 任务类型标识
    payload      JSONB        NOT NULL DEFAULT '{}',       -- 任务参数
    status       VARCHAR(16)  NOT NULL DEFAULT 'pending',  -- pending/running/completed/failed/cancelled
    priority     INTEGER      NOT NULL DEFAULT 0,          -- 优先级，越大越优先
    retry_count  INTEGER      NOT NULL DEFAULT 0,          -- 已重试次数
    max_retries  INTEGER      NOT NULL DEFAULT 3,          -- 最大重试次数
    run_after    TIMESTAMPTZ  NOT NULL DEFAULT now(),      -- 最早可执行时间（延迟重试）
    locked_at    TIMESTAMPTZ,                              -- Worker 锁定时间
    locked_by    VARCHAR(64),                              -- Worker 标识
    result       JSONB,                                    -- 执行结果/错误信息
    error        TEXT,                                     -- 最近一次错误详情
    created_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ  NOT NULL DEFAULT now(),
    started_at   TIMESTAMPTZ,                              -- 首次开始执行时间
    completed_at TIMESTAMPTZ                               -- 完成时间
);

-- 查询索引：按状态 + 执行时间排序领取任务
CREATE INDEX IF NOT EXISTS idx_async_tasks_poll
    ON async_tasks (status, run_after, priority DESC)
    WHERE status = 'pending';

-- 按类型查询
CREATE INDEX IF NOT EXISTS idx_async_tasks_type ON async_tasks (task_type);

-- 按状态查询（管理后台筛选）
CREATE INDEX IF NOT EXISTS idx_async_tasks_status ON async_tasks (status);

-- 超时释放：查找 running 状态的过期任务
CREATE INDEX IF NOT EXISTS idx_async_tasks_locked
    ON async_tasks (locked_at)
    WHERE status = 'running';

-- ── 验证 ──────────────────────────────────────────────────────
-- SELECT count(*) FROM async_tasks;
