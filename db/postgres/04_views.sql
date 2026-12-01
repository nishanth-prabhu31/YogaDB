-- 04_views.sql: views and one function that hold the business rules. Safe to re-run.
-- Dropped first (in reverse dependency order) so a changed column list never blocks a re-run.
DROP FUNCTION IF EXISTS condition_check(integer[]);
DROP VIEW IF EXISTS v_practice_image;
DROP VIEW IF EXISTS v_missing_subtype;
DROP VIEW IF EXISTS v_sequence_summary;
DROP VIEW IF EXISTS v_practice_summary;
DROP VIEW IF EXISTS v_practice_count;
DROP VIEW IF EXISTS v_effective_contra;
DROP VIEW IF EXISTS v_practice_lineage;

-- Every practice with each of its ancestors and how far up the "variation of" tree that ancestor is.
-- Recursive CTE: start from each child's parent (depth 1), then keep stepping up.
-- The depth limit of 10 stops an accidental loop (A -> B -> A) from running forever.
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

-- ADR-012: one effective rule per (practice, condition).
--   1. The practice's own rule wins (it may relax a stricter rule on purpose).
--      If several sources give one, the worst of them counts.
--   2. Otherwise take the WORST of: the nearest ancestor's own rule, and every category rule
--      for the categories of the practice or of any of its ancestors.
-- rule_level says where the rule came from ('own', 'ancestor' or 'category');
-- from_practice_id / from_category_id say which ancestor or category it came from.
CREATE VIEW v_effective_contra AS
WITH
own_rule AS (
    SELECT DISTINCT ON (practice_id, condition_id)
           practice_id, condition_id, severity, note, source_id, locator
    FROM contraindication
    ORDER BY practice_id, condition_id, severity DESC, source_id
),
practice_and_ancestors AS (
    SELECT id AS practice_id, id AS related_id FROM practice
    UNION
    SELECT practice_id, ancestor_id FROM v_practice_lineage
),
nearest_ancestor_rule AS (
    SELECT DISTINCT ON (l.practice_id, o.condition_id)
           l.practice_id, o.condition_id, o.severity, o.note, o.source_id, o.locator,
           'ancestor' AS rule_level, l.ancestor_id AS from_practice_id,
           NULL::integer AS from_category_id, 1 AS preference
    FROM v_practice_lineage AS l
    JOIN own_rule AS o ON o.practice_id = l.ancestor_id
    ORDER BY l.practice_id, o.condition_id, l.depth
),
category_rule AS (
    SELECT DISTINCT pa.practice_id, cc.condition_id, cc.severity, cc.note, cc.source_id, cc.locator,
           'category' AS rule_level, NULL::integer AS from_practice_id,
           cc.category_id AS from_category_id, 2 AS preference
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
    SELECT DISTINCT ON (i.practice_id, i.condition_id) i.*
    FROM inherited_rule AS i
    WHERE NOT EXISTS (
        SELECT 1 FROM own_rule AS o
        WHERE o.practice_id = i.practice_id
          AND o.condition_id = i.condition_id
    )
    ORDER BY i.practice_id, i.condition_id, i.severity DESC, i.preference, i.source_id
)
SELECT practice_id, condition_id, severity, note, source_id, locator,
       'own' AS rule_level, NULL::integer AS from_practice_id, NULL::integer AS from_category_id
FROM own_rule
UNION ALL
SELECT practice_id, condition_id, severity, note, source_id, locator,
       rule_level, from_practice_id, from_category_id
FROM worst_inherited_rule;

-- Condition checker: given the conditions a person picks, one label per practice.
-- The worst effective rule across those conditions wins. With no rule the label is
-- 'no known rule', which does NOT mean safe (ADR-013).
CREATE FUNCTION condition_check(condition_ids integer[])
RETURNS TABLE (practice_id integer, label text, condition_id integer, severity severity,
               note text, source_id integer, locator text, rule_level text,
               from_practice_id integer, from_category_id integer)
LANGUAGE sql STABLE
AS $$
    SELECT DISTINCT ON (p.id)
           p.id,
           COALESCE(ec.severity::text, 'no known rule'),
           ec.condition_id, ec.severity, ec.note, ec.source_id, ec.locator, ec.rule_level,
           ec.from_practice_id, ec.from_category_id
    FROM practice AS p
    LEFT JOIN v_effective_contra AS ec
           ON ec.practice_id = p.id
          AND ec.condition_id = ANY (condition_ids)
    ORDER BY p.id, ec.severity DESC NULLS LAST, ec.condition_id
$$;

-- Counts by type, base practices and variations separately, plus a grand total row.
-- ROLLUP adds the extra total row, where type is NULL.
CREATE VIEW v_practice_count AS
SELECT COALESCE(type::text, 'TOTAL') AS practice_type,
       COUNT(*) FILTER (WHERE parent_id IS NULL)     AS base_count,
       COUNT(*) FILTER (WHERE parent_id IS NOT NULL) AS variation_count,
       COUNT(*)                                      AS total
FROM practice
GROUP BY ROLLUP (type);

-- Derived attributes of PRACTICE: how many direct variations, names and own rules it has.
CREATE VIEW v_practice_summary AS
SELECT p.id AS practice_id,
       p.slug,
       (SELECT COUNT(*) FROM practice AS c WHERE c.parent_id = p.id)             AS variation_count,
       (SELECT COUNT(*) FROM alias AS a WHERE a.practice_id = p.id)              AS alias_count,
       (SELECT COUNT(*) FROM contraindication AS ci WHERE ci.practice_id = p.id) AS own_rule_count,
       EXISTS (SELECT 1 FROM media AS m WHERE m.practice_id = p.id)             AS has_image
FROM practice AS p;

-- Derived attributes of SEQUENCE: number of items and total duration in seconds.
CREATE VIEW v_sequence_summary AS
SELECT s.id AS sequence_id,
       s.slug,
       s.name,
       COUNT(si.position)                AS item_count,
       COALESCE(SUM(si.hold_seconds), 0) AS total_seconds
FROM sequence AS s
LEFT JOIN sequence_item AS si ON si.sequence_id = s.id
GROUP BY s.id, s.slug, s.name;

-- Total-participation check for the ISA: practices with no row in any subtype table.
-- It should always be empty; the seed check and the tests read it.
CREATE VIEW v_missing_subtype AS
SELECT p.id, p.slug, p.type
FROM practice AS p
WHERE NOT EXISTS (SELECT 1 FROM asana      AS s WHERE s.practice_id = p.id)
  AND NOT EXISTS (SELECT 1 FROM pranayama  AS s WHERE s.practice_id = p.id)
  AND NOT EXISTS (SELECT 1 FROM mudra      AS s WHERE s.practice_id = p.id)
  AND NOT EXISTS (SELECT 1 FROM bandha     AS s WHERE s.practice_id = p.id)
  AND NOT EXISTS (SELECT 1 FROM kriya      AS s WHERE s.practice_id = p.id)
  AND NOT EXISTS (SELECT 1 FROM meditation AS s WHERE s.practice_id = p.id);

-- One picture per practice: its own primary image, or else the primary image of its nearest
-- ancestor (a variation borrows the base pose's picture). inherited says which case it is.
-- DISTINCT ON keeps the row with the smallest depth for each practice.
CREATE VIEW v_practice_image AS
SELECT DISTINCT ON (owner.practice_id)
       owner.practice_id, m.url, m.alt_text, m.author, m.licence::text AS licence, m.source_url,
       owner.depth > 0 AS inherited, op.name_en AS image_of
FROM (
    SELECT id AS practice_id, id AS owner_id, 0 AS depth FROM practice
    UNION ALL
    SELECT practice_id, ancestor_id, depth FROM v_practice_lineage
) AS owner
JOIN media AS m ON m.practice_id = owner.owner_id AND m.is_primary
JOIN practice AS op ON op.id = owner.owner_id
ORDER BY owner.practice_id, owner.depth;
