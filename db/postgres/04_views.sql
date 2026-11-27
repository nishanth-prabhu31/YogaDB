-- 04_views.sql: the views that hold the business rules. Safe to re-run.
-- Dropped first (in reverse dependency order) so a changed column list never blocks a re-run.
DROP VIEW IF EXISTS v_practice_count;
DROP VIEW IF EXISTS v_user_practice_safety;
DROP VIEW IF EXISTS v_user_active_condition;
DROP VIEW IF EXISTS v_effective_contra;
DROP VIEW IF EXISTS v_practice_lineage;

-- Every practice with each of its ancestors and how far up the tree that ancestor is.
-- Recursive CTE: start from each child's parent (depth 1), then keep stepping up.
-- The depth limit of 10 stops an accidental loop (A -> B -> A) from running forever (BR8).
CREATE VIEW v_practice_lineage AS
WITH RECURSIVE lineage (practice_id, ancestor_id, depth) AS (
    SELECT id, parent_id, 1
    FROM practice
    WHERE parent_id IS NOT NULL

    UNION ALL

    SELECT l.practice_id, p.parent_id, l.depth + 1
    FROM lineage AS l
    JOIN practice AS p ON p.id = l.ancestor_id
    WHERE p.parent_id IS NOT NULL
      AND l.depth < 10
)
SELECT practice_id, ancestor_id, depth
FROM lineage;

-- FR5 / ADR-012: one effective rule per (practice, condition).
--   1. The practice's own rule wins (it may relax a stricter rule on purpose).
--   2. Otherwise take the WORST of: the nearest ancestor's own rule, and every category rule
--      for the categories of the practice or of any of its ancestors.
-- rule_level says where the rule came from: 'own', 'ancestor' or 'category'.
CREATE VIEW v_effective_contra AS
WITH
practice_and_ancestors AS (
    SELECT id AS practice_id, id AS related_id FROM practice
    UNION
    SELECT practice_id, ancestor_id FROM v_practice_lineage
),
nearest_ancestor_rule AS (
    SELECT DISTINCT ON (l.practice_id, c.condition_id)
           l.practice_id, c.condition_id, c.severity, c.note, c.source_id,
           'ancestor' AS rule_level, 1 AS preference
    FROM v_practice_lineage AS l
    JOIN contra AS c ON c.practice_id = l.ancestor_id
    ORDER BY l.practice_id, c.condition_id, l.depth
),
category_rule AS (
    SELECT DISTINCT pa.practice_id, cc.condition_id, cc.severity, cc.note, cc.source_id,
           'category' AS rule_level, 2 AS preference
    FROM practice_and_ancestors AS pa
    JOIN practice_category AS pc ON pc.practice_id = pa.related_id
    JOIN category_contra AS cc ON cc.category_id = pc.category_id
),
inherited_rule AS (
    SELECT * FROM nearest_ancestor_rule
    UNION ALL
    SELECT * FROM category_rule
),
worst_inherited_rule AS (
    SELECT DISTINCT ON (i.practice_id, i.condition_id)
           i.practice_id, i.condition_id, i.severity, i.note, i.source_id, i.rule_level
    FROM inherited_rule AS i
    WHERE NOT EXISTS (
        SELECT 1 FROM contra AS own
        WHERE own.practice_id = i.practice_id
          AND own.condition_id = i.condition_id
    )
    ORDER BY i.practice_id, i.condition_id, i.severity DESC, i.preference, i.source_id
)
SELECT practice_id, condition_id, severity, note, source_id, 'own' AS rule_level
FROM contra
UNION ALL
SELECT practice_id, condition_id, severity, note, source_id, rule_level
FROM worst_inherited_rule;

-- FR6: a condition counts today if it has started and has not ended.
CREATE VIEW v_user_active_condition AS
SELECT user_id, condition_id, start_date, end_date
FROM user_condition
WHERE start_date <= CURRENT_DATE
  AND (end_date IS NULL OR end_date >= CURRENT_DATE);

-- One label per (user, practice): the worst effective rule across the user's active conditions,
-- or 'no known rule' when none applies. That label does NOT mean safe (ADR-013).
-- The condition, note and source of the deciding rule come with it.
CREATE VIEW v_user_practice_safety AS
SELECT DISTINCT ON (u.id, p.id)
       u.id AS user_id,
       p.id AS practice_id,
       COALESCE(ec.severity::text, 'no known rule') AS label,
       ec.condition_id,
       ec.note,
       ec.source_id,
       ec.rule_level
FROM app_user AS u
CROSS JOIN practice AS p
LEFT JOIN v_user_active_condition AS ac ON ac.user_id = u.id
LEFT JOIN v_effective_contra AS ec
       ON ec.practice_id = p.id
      AND ec.condition_id = ac.condition_id
ORDER BY u.id, p.id, ec.severity DESC NULLS LAST, ec.condition_id;

-- Counts by type, base practices and variations separately, plus a grand total row (US10).
-- ROLLUP adds the extra total row, where type is NULL.
CREATE VIEW v_practice_count AS
SELECT COALESCE(type::text, 'TOTAL') AS practice_type,
       COUNT(*) FILTER (WHERE parent_id IS NULL)     AS base_count,
       COUNT(*) FILTER (WHERE parent_id IS NOT NULL) AS variation_count,
       COUNT(*)                                      AS total
FROM practice
GROUP BY ROLLUP (type);
