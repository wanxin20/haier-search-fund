-- =============================================================================
-- 迁移脚本 003: 多模态知识库搜索 + 模型配置
-- 依赖: 002_align_protocol.sql
-- 执行前请备份数据库！
-- =============================================================================

-- ── 1. knowledge_embeddings 表扩展 ──────────────────────────────

-- 内容类型标识: text | image | video_frame | video | audio_transcript
ALTER TABLE knowledge_embeddings
    ADD COLUMN IF NOT EXISTS content_type VARCHAR(16) DEFAULT 'text';

-- 缩略图/原图存储路径（图片和视频帧）
ALTER TABLE knowledge_embeddings
    ADD COLUMN IF NOT EXISTS thumbnail_key TEXT;

-- 关联源文件 ID
ALTER TABLE knowledge_embeddings
    ADD COLUMN IF NOT EXISTS file_id UUID REFERENCES files(id) ON DELETE CASCADE;

-- 来源文件名（冗余字段，方便查询展示）
ALTER TABLE knowledge_embeddings
    ADD COLUMN IF NOT EXISTS source_name VARCHAR(255);

-- ── 2. 全文检索支持 ─────────────────────────────────────────────

ALTER TABLE knowledge_embeddings
    ADD COLUMN IF NOT EXISTS tsv tsvector;

-- 自动维护 tsvector（使用 simple 分词器，中文可后续切换 zhparser/pg_jieba）
CREATE OR REPLACE FUNCTION update_knowledge_tsv() RETURNS trigger AS $$
BEGIN
    NEW.tsv := to_tsvector('simple', COALESCE(NEW.chunk_text, ''));
    RETURN NEW;
END
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_knowledge_tsv ON knowledge_embeddings;
CREATE TRIGGER trg_knowledge_tsv
    BEFORE INSERT OR UPDATE OF chunk_text
    ON knowledge_embeddings
    FOR EACH ROW EXECUTE FUNCTION update_knowledge_tsv();

-- 回填已有数据
UPDATE knowledge_embeddings
    SET tsv = to_tsvector('simple', COALESCE(chunk_text, ''))
    WHERE tsv IS NULL;

-- GIN 全文检索索引
CREATE INDEX IF NOT EXISTS idx_knowledge_tsv
    ON knowledge_embeddings USING gin(tsv);

-- 辅助索引
CREATE INDEX IF NOT EXISTS idx_knowledge_content_type
    ON knowledge_embeddings(content_type);
CREATE INDEX IF NOT EXISTS idx_knowledge_file_id
    ON knowledge_embeddings(file_id);

-- ── 3. 文件索引状态表 ───────────────────────────────────────────

CREATE TABLE IF NOT EXISTS file_index_status (
    id          UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    file_id     UUID NOT NULL REFERENCES files(id) ON DELETE CASCADE,
    project_id  UUID NOT NULL REFERENCES projects(id) ON DELETE CASCADE,
    status      VARCHAR(16) NOT NULL DEFAULT 'pending',
                -- pending | processing | completed | failed
    content_type VARCHAR(16) NOT NULL DEFAULT 'text',
                -- text | image | video | audio
    chunk_count INTEGER DEFAULT 0,
    error_message TEXT,
    created_at  TIMESTAMPTZ DEFAULT now(),
    updated_at  TIMESTAMPTZ DEFAULT now(),
    UNIQUE(file_id)
);

CREATE INDEX IF NOT EXISTS idx_file_index_status_project
    ON file_index_status(project_id, status);

-- ── 4. 向量模型配置写入 system_config ───────────────────────────

INSERT INTO system_config (id, key, value, description, category)
VALUES (
    gen_random_uuid(),
    'embedding_model',
    '{
        "provider": "dashscope",
        "api_url": "https://dashscope.aliyuncs.com/api/v1/services/embeddings/multimodal-embedding/multimodal-embedding",
        "api_key": "sk-96751260386443d881ff087341081e9c",
        "model": "qwen3-vl-embedding",
        "dimension": 1024,
        "max_text_tokens": 32000,
        "max_image_size_mb": 5,
        "max_video_size_mb": 50,
        "max_images_per_request": 5,
        "max_video_frames": 8,
        "video_fps": 0.5,
        "enable_fusion": false
    }'::jsonb,
    '多模态向量模型配置（qwen3-vl-embedding）：文本/图片/视频统一向量化，1024维，阿里云DashScope',
    'general'
)
ON CONFLICT (key) DO UPDATE
    SET value = EXCLUDED.value, description = EXCLUDED.description, updated_at = now();

INSERT INTO system_config (id, key, value, description, category)
VALUES (
    gen_random_uuid(),
    'knowledge_index',
    '{
        "chunk_size": 512,
        "chunk_overlap": 64,
        "index_on_upload": true,
        "search_pool_multiplier": 5,
        "rrf_k": 60
    }'::jsonb,
    '知识库索引与搜索参数：分块大小、重叠、RRF排序参数',
    'general'
)
ON CONFLICT (key) DO UPDATE
    SET value = EXCLUDED.value, description = EXCLUDED.description, updated_at = now();

-- =============================================================================
-- 验证:
--   SELECT key, value FROM system_config WHERE key IN ('embedding_model', 'knowledge_index');
--   \d knowledge_embeddings  -- 应包含 content_type, tsv, file_id, thumbnail_key, source_name
--   \d file_index_status     -- 新表
-- =============================================================================
