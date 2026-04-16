-- 018_skill_sort_order.sql
-- 为 skills 表增加 sort_order 字段（管理员手动调整排序，列表按此升序）
-- 默认规则：
--   - 新建技能若该分类下已有技能 → MAX(sort_order) + 1
--   - 否则 → skill_categories.sort_order * 10000 + 1

-- ── 1. 新增字段 ───────────────────────────────────────────────
ALTER TABLE skills
    ADD COLUMN IF NOT EXISTS sort_order INTEGER NOT NULL DEFAULT 0;

CREATE INDEX IF NOT EXISTS idx_skills_sort_order ON skills(sort_order);

-- ── 2. 回填存量数据 ──────────────────────────────────────────
-- 按 category 分组，每条 = 分类 sort_order * 10000 + 组内按 created_at 升序序号
-- 分类缺失时基数 99，与服务层 DEFAULT_CATEGORY_SORT_BASE 对齐
WITH ranked AS (
    SELECT
        s.id,
        COALESCE(c.sort_order, 99) * 10000
            + ROW_NUMBER() OVER (
                PARTITION BY s.category
                ORDER BY s.created_at ASC, s.id ASC
            ) AS new_sort
    FROM skills s
    LEFT JOIN skill_categories c ON c.code = s.category
)
UPDATE skills s
SET sort_order = r.new_sort
FROM ranked r
WHERE s.id = r.id
  AND (s.sort_order IS NULL OR s.sort_order = 0);

-- ── 3. 验证 ──────────────────────────────────────────────────
-- SELECT category, sort_order, name FROM skills ORDER BY sort_order ASC LIMIT 20;
