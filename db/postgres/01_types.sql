-- 01_types.sql: ENUM types (data-spec §1). Safe to re-run.
-- CREATE TYPE has no IF NOT EXISTS, so each one ignores the "already exists" error.

DO $$ BEGIN
    CREATE TYPE practice_type AS ENUM ('asana', 'pranayama', 'mudra', 'bandha', 'kriya', 'meditation');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE cat_group AS ENUM ('position', 'action', 'effect', 'style');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

DO $$ BEGIN
    CREATE TYPE body_action AS ENUM ('stretch', 'strengthen', 'stabilise');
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
    CREATE TYPE media_licence AS ENUM ('CC0', 'CC-BY', 'CC-BY-SA');
EXCEPTION WHEN duplicate_object THEN NULL; END $$;
