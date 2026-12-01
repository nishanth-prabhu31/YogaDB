-- 01_types.sql: ENUM types. Safe to re-run.
-- CREATE TYPE has no IF NOT EXISTS, so each one ignores the "already exists" error.

-- The ISA discriminator: every practice is exactly one of these (disjoint specialization).
DO $$ BEGIN
    CREATE TYPE practice_type AS ENUM ('asana', 'pranayama', 'mudra', 'bandha', 'kriya', 'meditation');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- Base position of an asana (an ASANA subtype attribute).
DO $$ BEGIN
    CREATE TYPE asana_position AS ENUM ('standing', 'sitting', 'kneeling', 'squatting', 'prone', 'supine',
                                        'side-lying', 'balancing', 'inverted');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE cat_group AS ENUM ('position', 'action', 'effect', 'style');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE body_action AS ENUM ('stretch', 'strengthen', 'relax');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE cond_type AS ENUM ('chronic', 'injury', 'temporary');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- Declared from mildest to worst: Postgres orders ENUM values this way, so MAX() and ORDER BY ... DESC give the worst.
DO $$ BEGIN
    CREATE TYPE severity AS ENUM ('caution', 'modify', 'avoid');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE evidence AS ENUM ('study', 'guideline', 'expert', 'traditional');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE source_type AS ENUM ('journal', 'government', 'book', 'website', 'dataset');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    -- Licences that allow reuse with credit. 'Flaticon' = Flaticon's free licence (credit required).
    CREATE TYPE media_licence AS ENUM ('CC0', 'Public domain', 'CC-BY', 'CC-BY-SA', 'Flaticon');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

-- The two recursive M:N relationships between practices ("variation of" is the 1:N parent_id).
DO $$ BEGIN
    CREATE TYPE link_type AS ENUM ('counter_pose', 'preparatory');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE chakra_role AS ENUM ('primary', 'secondary');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
