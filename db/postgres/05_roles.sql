-- 05_roles.sql: least-privilege role for the app (ARCHITECTURE §9). Safe to re-run.
-- yoga_app cannot log in and cannot run DDL. A login user is made a member of it
-- (see db/postgres/README.md), so its password never appears in this file.

DO $$ BEGIN
    CREATE ROLE yoga_app NOLOGIN;
EXCEPTION WHEN duplicate_object THEN NULL; END $$;

GRANT USAGE ON SCHEMA public TO yoga_app;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO yoga_app;
GRANT USAGE ON ALL SEQUENCES IN SCHEMA public TO yoga_app;

-- Admin CRUD (US9). Practices get INSERT and UPDATE but never DELETE (H8).
GRANT INSERT, UPDATE ON practice TO yoga_app;
GRANT INSERT, UPDATE, DELETE ON alias, practice_category, condition, source, contra, category_contra TO yoga_app;

-- The user's own data.
GRANT INSERT, UPDATE, DELETE ON user_condition, favourite TO yoga_app;
