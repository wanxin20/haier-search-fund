-- 008: 简化项目阶段 — 6 阶段合并为 4 阶段（投前/投中/投后/项目结束）
--
-- 映射规则：
--   research, screening, due_diligence → pre_investment（投前）
--   investment_review, signing         → in_investment（投中）
--   post_investment                    → post_investment（投后，不变）
--   新增                               → closed（项目结束）

-- ── 数据迁移（幂等） ─────────────────────────────────────────
UPDATE projects SET stage = 'pre_investment'
WHERE stage IN ('research', 'screening', 'due_diligence');

UPDATE projects SET stage = 'in_investment'
WHERE stage IN ('investment_review', 'signing');

-- post_investment 保持不变，无需处理

-- ── 修改默认值 ───────────────────────────────────────────────
ALTER TABLE projects ALTER COLUMN stage SET DEFAULT 'pre_investment';

-- ── 验证 ──────────────────────────────────────────────────────
-- SELECT stage, count(*) FROM projects GROUP BY stage ORDER BY stage;
