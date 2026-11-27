-- 03_indexes.sql: indexes. Safe to re-run.
-- A primary key or UNIQUE constraint already creates an index whose first column can be searched,
-- so only foreign keys that are NOT the first column of such an index need one here.

CREATE INDEX IF NOT EXISTS practice_parent_id_idx           ON practice (parent_id);
CREATE INDEX IF NOT EXISTS alias_norm_key_idx               ON alias (norm_key);
CREATE INDEX IF NOT EXISTS practice_category_category_idx   ON practice_category (category_id);
CREATE INDEX IF NOT EXISTS practice_body_part_body_part_idx ON practice_body_part (body_part_id);
CREATE INDEX IF NOT EXISTS practice_benefit_benefit_idx     ON practice_benefit (benefit_id);
CREATE INDEX IF NOT EXISTS contra_condition_idx             ON contra (condition_id);
CREATE INDEX IF NOT EXISTS contra_source_idx                ON contra (source_id);
CREATE INDEX IF NOT EXISTS category_contra_condition_idx    ON category_contra (condition_id);
CREATE INDEX IF NOT EXISTS category_contra_source_idx       ON category_contra (source_id);
CREATE INDEX IF NOT EXISTS media_practice_idx               ON media (practice_id);
CREATE INDEX IF NOT EXISTS user_condition_condition_idx     ON user_condition (condition_id);
CREATE INDEX IF NOT EXISTS favourite_practice_idx           ON favourite (practice_id);

-- Partial unique index: at most one primary image per practice (BR6).
CREATE UNIQUE INDEX IF NOT EXISTS media_one_primary_per_practice
    ON media (practice_id) WHERE is_primary;
