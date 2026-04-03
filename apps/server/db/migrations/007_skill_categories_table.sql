-- 007: 技能分类独立表 — 将硬编码分类迁移至数据库动态管理
-- 支持后台增删改分类，前端不再硬编码

-- ── 确保 uuid 扩展可用 ────────────────────────────────────────
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";
DROP TABLE IF EXISTS skill_categories;
-- ── 创建 skill_categories 表 ──────────────────────────────────
CREATE TABLE IF NOT EXISTS skill_categories (
    id          UUID PRIMARY KEY DEFAULT uuid_generate_v4(),
    code        VARCHAR(64)  NOT NULL UNIQUE,   -- 分类标识（英文，如 analysis）
    label       VARCHAR(128) NOT NULL,          -- 分类显示名（中文，如 数据分析）
    sort_order  INTEGER      NOT NULL DEFAULT 0,-- 排序权重，越小越靠前
    is_active   BOOLEAN      NOT NULL DEFAULT TRUE, -- 是否启用
    created_at  TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ  NOT NULL DEFAULT now()
);

-- ── 插入初始分类数据（幂等） ─────────────────────────────────
INSERT INTO skill_categories (code, label, sort_order, is_active) VALUES
    ('analysis',      '数据分析', 10, TRUE),
    ('research',      '行业研究', 20, TRUE),
    ('document',      '文档处理', 30, TRUE),
    ('visualization', '可视化',   40, TRUE),
    ('workflow',      '工作流',   50, TRUE),
    ('coding',        '编程开发', 60, TRUE),
    ('other',         '其他',     99, TRUE)
ON CONFLICT (code) DO UPDATE SET
    label      = EXCLUDED.label,
    sort_order = EXCLUDED.sort_order;

-- ── 验证 ──────────────────────────────────────────────────────
-- SELECT code, label, sort_order, is_active FROM skill_categories ORDER BY sort_order;
