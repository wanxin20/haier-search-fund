-- ============================================================
-- 011_mcp_services.sql
-- MCP 服务管理 — 服务注册 + 工具发现
-- ============================================================

-- 1. MCP 服务主表
CREATE TABLE IF NOT EXISTS mcp_services (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    name        VARCHAR(128) NOT NULL,
    slug        VARCHAR(64)  NOT NULL UNIQUE,
    description TEXT,
    type        VARCHAR(20)  NOT NULL DEFAULT 'sse',
    url         TEXT,
    command     VARCHAR(256),
    args        JSONB,
    headers     JSONB,
    env         JSONB,
    is_enabled  BOOLEAN NOT NULL DEFAULT true,
    sort_order  INT     NOT NULL DEFAULT 0,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);

COMMENT ON TABLE mcp_services IS 'MCP 服务注册表 — 管理所有外部 MCP 服务的连接配置';
COMMENT ON COLUMN mcp_services.slug IS '唯一标识，直接用作 haier engine settings.json 中 mcpServers 的 key';
COMMENT ON COLUMN mcp_services.type IS '连接类型: sse（HTTP SSE）/ streamable_http（MCP 2025-03-26 Streamable HTTP）/ stdio（子进程标准输入输出）';

-- 2. MCP 服务工具表
CREATE TABLE IF NOT EXISTS mcp_service_tools (
    id           UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    service_id   UUID NOT NULL REFERENCES mcp_services(id) ON DELETE CASCADE,
    tool_name    VARCHAR(128) NOT NULL,
    description  TEXT,
    input_schema JSONB,
    created_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at   TIMESTAMPTZ NOT NULL DEFAULT now(),
    UNIQUE(service_id, tool_name)
);

CREATE INDEX IF NOT EXISTS idx_mcp_service_tools_service_id
    ON mcp_service_tools(service_id);

COMMENT ON TABLE mcp_service_tools IS 'MCP 服务工具表 — 通过 discover 发现并持久化的工具列表';

-- ============================================================
-- 验证
-- ============================================================
-- SELECT table_name FROM information_schema.tables
--   WHERE table_name IN ('mcp_services', 'mcp_service_tools');
