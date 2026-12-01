-- 03_indexes.sql: indexes. Safe to re-run.
-- A primary key or UNIQUE constraint already creates an index that its first column can use,
-- so only foreign keys that are NOT the first column of such an index need one here.

CREATE INDEX IF NOT EXISTS practice_parent_idx               ON practice (parent_id);
CREATE INDEX IF NOT EXISTS practice_limb_idx                 ON practice (limb_id);
CREATE INDEX IF NOT EXISTS practice_tradition_idx            ON practice (tradition_id);
CREATE INDEX IF NOT EXISTS practice_type_idx                 ON practice (type);
CREATE INDEX IF NOT EXISTS alias_norm_key_idx                ON alias (norm_key);
CREATE INDEX IF NOT EXISTS sequence_item_practice_idx        ON sequence_item (practice_id);
CREATE INDEX IF NOT EXISTS sequence_source_idx               ON sequence (source_id);
CREATE INDEX IF NOT EXISTS practice_link_to_idx              ON practice_link (to_practice_id);
CREATE INDEX IF NOT EXISTS practice_category_category_idx    ON practice_category (category_id);
CREATE INDEX IF NOT EXISTS practice_body_part_body_part_idx  ON practice_body_part (body_part_id);
CREATE INDEX IF NOT EXISTS practice_chakra_chakra_idx        ON practice_chakra (chakra_id);
CREATE INDEX IF NOT EXISTS practice_benefit_benefit_idx      ON practice_benefit (benefit_id);
CREATE INDEX IF NOT EXISTS practice_benefit_source_idx       ON practice_benefit (source_id);
CREATE INDEX IF NOT EXISTS practice_prop_prop_idx            ON practice_prop (prop_id);
CREATE INDEX IF NOT EXISTS practice_text_text_idx            ON practice_text (source_text_id);
CREATE INDEX IF NOT EXISTS contraindication_condition_idx    ON contraindication (condition_id);
CREATE INDEX IF NOT EXISTS contraindication_source_idx       ON contraindication (source_id);
CREATE INDEX IF NOT EXISTS category_contra_condition_idx     ON category_contra (condition_id);
CREATE INDEX IF NOT EXISTS category_contra_source_idx        ON category_contra (source_id);
CREATE INDEX IF NOT EXISTS media_practice_idx                ON media (practice_id);

-- Partial unique index: at most one primary image per practice.
CREATE UNIQUE INDEX IF NOT EXISTS media_one_primary_per_practice
    ON media (practice_id) WHERE is_primary;
