-- Runs once, when the local Postgres container is first created.
-- A separate database for pytest, so tests never touch development data.
CREATE DATABASE yoga_test;
