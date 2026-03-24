-- Haier Search Fund: Full PostgreSQL schema
-- Requires: PostgreSQL 15+ with pgvector extension

CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
CREATE EXTENSION IF NOT EXISTS "vector";

-- ============================================================
-- Users
-- ============================================================
CREATE TABLE users (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    username    VARCHAR(64)  NOT NULL UNIQUE,
    email       VARCHAR(255) NOT NULL UNIQUE,
    password_hash TEXT        NOT NULL,
    display_name VARCHAR(128),
    role        VARCHAR(32)  NOT NULL DEFAULT 'user',
    status      VARCHAR(32)  NOT NULL DEFAULT 'active',
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_users_role   ON users (role);
CREATE INDEX idx_users_status ON users (status);

-- ============================================================
-- Workspaces
-- ============================================================
CREATE TABLE workspaces (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name        VARCHAR(128) NOT NULL,
    description TEXT,
    owner_id    UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    settings    JSONB,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_workspaces_owner ON workspaces (owner_id);

-- ============================================================
-- Projects
-- ============================================================
CREATE TABLE projects (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name          VARCHAR(128) NOT NULL,
    description   TEXT,
    workspace_id  UUID         NOT NULL REFERENCES workspaces(id) ON DELETE CASCADE,
    owner_id      UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    stage         VARCHAR(32)  NOT NULL DEFAULT 'draft',
    settings      JSONB,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_projects_workspace ON projects (workspace_id);
CREATE INDEX idx_projects_owner     ON projects (owner_id);
CREATE INDEX idx_projects_stage     ON projects (stage);

-- ============================================================
-- Conversations
-- ============================================================
CREATE TABLE conversations (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id    UUID         NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    title         VARCHAR(256),
    messages      JSONB,
    message_count INTEGER      NOT NULL DEFAULT 0,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_conversations_project ON conversations (project_id);

-- ============================================================
-- Directories
-- ============================================================
CREATE TABLE directories (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id  UUID         NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    parent_id   UUID         REFERENCES directories(id) ON DELETE CASCADE,
    name        VARCHAR(255) NOT NULL,
    path        TEXT         NOT NULL,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_directories_project ON directories (project_id);
CREATE INDEX idx_directories_parent  ON directories (parent_id);

-- ============================================================
-- Files
-- ============================================================
CREATE TABLE files (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id    UUID         NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    directory_id  UUID         REFERENCES directories(id) ON DELETE SET NULL,
    name          VARCHAR(255) NOT NULL,
    path          TEXT         NOT NULL,
    mime_type     VARCHAR(128),
    size          BIGINT       NOT NULL DEFAULT 0,
    storage_key   TEXT         NOT NULL,
    checksum      VARCHAR(64),
    version       INTEGER      NOT NULL DEFAULT 1,
    metadata      JSONB,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_files_project   ON files (project_id);
CREATE INDEX idx_files_directory ON files (directory_id);
CREATE INDEX idx_files_path      ON files (path);

-- ============================================================
-- Skills
-- ============================================================
CREATE TABLE skills (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    name        VARCHAR(128) NOT NULL,
    slug        VARCHAR(128) NOT NULL UNIQUE,
    description TEXT,
    version     VARCHAR(32)  NOT NULL DEFAULT '0.1.0',
    author_id   UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status      VARCHAR(32)  NOT NULL DEFAULT 'draft',
    code        TEXT         NOT NULL DEFAULT '',
    manifest    JSONB,
    downloads   INTEGER      NOT NULL DEFAULT 0,
    is_public   BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_skills_author ON skills (author_id);
CREATE INDEX idx_skills_status ON skills (status);
CREATE INDEX idx_skills_slug   ON skills (slug);

-- ============================================================
-- Skill Reviews
-- ============================================================
CREATE TABLE skill_reviews (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    skill_id    UUID         NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    reviewer_id UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    status      VARCHAR(32)  NOT NULL DEFAULT 'pending',
    comment     TEXT,
    scan_result JSONB,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_skill_reviews_skill ON skill_reviews (skill_id);

-- ============================================================
-- Skill Installations
-- ============================================================
CREATE TABLE skill_installations (
    id                UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    skill_id          UUID        NOT NULL REFERENCES skills(id) ON DELETE CASCADE,
    project_id        UUID        NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    installed_version VARCHAR(32) NOT NULL,
    config            JSONB,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_skill_installations_project ON skill_installations (project_id);
CREATE UNIQUE INDEX uq_skill_installations ON skill_installations (skill_id, project_id);

-- ============================================================
-- Memories
-- ============================================================
CREATE TABLE memories (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id  UUID         NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    user_id     UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    category    VARCHAR(64)  NOT NULL DEFAULT 'general',
    key         VARCHAR(256) NOT NULL,
    content     TEXT         NOT NULL,
    metadata    JSONB,
    version     INTEGER      NOT NULL DEFAULT 1,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_memories_project  ON memories (project_id);
CREATE INDEX idx_memories_user     ON memories (user_id);
CREATE INDEX idx_memories_category ON memories (category);
CREATE UNIQUE INDEX uq_memories_key ON memories (project_id, user_id, key);

-- ============================================================
-- Knowledge Embeddings (pgvector)
-- ============================================================
CREATE TABLE knowledge_embeddings (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    memory_id   UUID         NOT NULL REFERENCES memories(id) ON DELETE CASCADE,
    chunk_index INTEGER      NOT NULL DEFAULT 0,
    chunk_text  TEXT         NOT NULL,
    embedding   vector(1024),
    metadata    JSONB,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_ke_memory ON knowledge_embeddings (memory_id);
-- IVFFlat index for ANN search (create after loading data for best results)
-- CREATE INDEX idx_ke_embedding ON knowledge_embeddings USING ivfflat (embedding vector_cosine_ops) WITH (lists = 100);

-- ============================================================
-- Workflows
-- ============================================================
CREATE TABLE workflows (
    id             UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    project_id     UUID         NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    name           VARCHAR(128) NOT NULL,
    description    TEXT,
    trigger_type   VARCHAR(32)  NOT NULL DEFAULT 'manual',
    trigger_config JSONB,
    steps          JSONB,
    status         VARCHAR(32)  NOT NULL DEFAULT 'draft',
    last_run_at    VARCHAR(64),
    run_count      INTEGER      NOT NULL DEFAULT 0,
    created_at     TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_workflows_project ON workflows (project_id);
CREATE INDEX idx_workflows_status  ON workflows (status);

-- ============================================================
-- System Config
-- ============================================================
CREATE TABLE system_config (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    key         VARCHAR(128) NOT NULL UNIQUE,
    value       JSONB,
    description TEXT,
    category    VARCHAR(64)  NOT NULL DEFAULT 'general',
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_system_config_category ON system_config (category);

-- ============================================================
-- Audit Logs
-- ============================================================
CREATE TABLE audit_logs (
    id            UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    user_id       UUID        REFERENCES users(id) ON DELETE SET NULL,
    action        VARCHAR(64) NOT NULL,
    resource_type VARCHAR(64) NOT NULL,
    resource_id   VARCHAR(64),
    detail        JSONB,
    ip_address    VARCHAR(45),
    user_agent    TEXT,
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX idx_audit_logs_user      ON audit_logs (user_id);
CREATE INDEX idx_audit_logs_action    ON audit_logs (action);
CREATE INDEX idx_audit_logs_resource  ON audit_logs (resource_type, resource_id);
CREATE INDEX idx_audit_logs_created   ON audit_logs (created_at);

-- ============================================================
-- Announcements
-- ============================================================
CREATE TABLE announcements (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    title       VARCHAR(256) NOT NULL,
    content     TEXT         NOT NULL,
    category    VARCHAR(32)  NOT NULL DEFAULT 'info',
    is_active   BOOLEAN      NOT NULL DEFAULT TRUE,
    author_id   UUID         NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

CREATE INDEX idx_announcements_active ON announcements (is_active);

-- ============================================================
-- Updated_at trigger function
-- ============================================================
CREATE OR REPLACE FUNCTION update_updated_at_column()
RETURNS TRIGGER AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

-- Apply trigger to all tables
DO $$
DECLARE
    t TEXT;
BEGIN
    FOR t IN
        SELECT unnest(ARRAY[
            'users','workspaces','projects','conversations','directories',
            'files','skills','skill_reviews','skill_installations',
            'memories','knowledge_embeddings','workflows','system_config',
            'audit_logs','announcements'
        ])
    LOOP
        EXECUTE format(
            'CREATE TRIGGER trg_%s_updated_at BEFORE UPDATE ON %I FOR EACH ROW EXECUTE FUNCTION update_updated_at_column();',
            t, t
        );
    END LOOP;
END;
$$;
