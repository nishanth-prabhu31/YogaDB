-- 05_roles.sql: least-privilege role for the app. Safe to re-run.
-- yoga_app cannot log in. The login user yoga_web is a member of it
-- (scripts/setup_local_db.py), so no password ever appears in a SQL file.
-- The app only reads: the knowledge base is changed by the seed scripts, run as the owner.

-- The role is normally made by setup_local_db.py (the owner has no CREATEROLE right),
-- so it is only created here when it is missing.
DO $$ BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'yoga_app') THEN
        CREATE ROLE yoga_app NOLOGIN;
    END IF;
END $$;

GRANT USAGE ON SCHEMA public TO yoga_app;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO yoga_app;   -- views count as tables here
GRANT EXECUTE ON FUNCTION condition_check(integer[]) TO yoga_app;
