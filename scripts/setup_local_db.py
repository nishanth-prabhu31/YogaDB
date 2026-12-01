"""One-time local setup on the native PostgreSQL (localhost:5432).

Creates two login roles and two databases, then writes their connection strings into .env:
  yoga_owner  owns the databases and runs the schema and seed scripts (DDL rights)
  yoga_web    the app's login; it only inherits the read-only yoga_app role (05_roles.sql)
  yoga_kb     development database
  yoga_test   pytest database (tests roll back, so it stays empty)

Needs PG_SUPERUSER_PASSWORD in .env. Safe to re-run: existing roles keep their passwords
as long as .env still holds them.
Usage: python scripts/setup_local_db.py
"""

import os
import secrets
import sys
from pathlib import Path
from urllib.parse import quote

import psycopg
from dotenv import load_dotenv
from psycopg import sql

ROOT = Path(__file__).resolve().parent.parent
ENV_FILE = ROOT / ".env"
HOST, PORT = "localhost", 5432
DATABASES = ("yoga_kb", "yoga_test")


def dsn(user: str, password: str, dbname: str) -> str:
    # quote() keeps characters such as @ or : in a password from breaking the URL.
    return f"postgresql://{user}:{quote(password, safe='')}@{HOST}:{PORT}/{dbname}"


def set_env_value(name: str, value: str) -> None:
    """Add or replace one NAME=value line in .env."""
    lines = ENV_FILE.read_text(encoding="utf-8").splitlines() if ENV_FILE.exists() else []
    lines = [line for line in lines if not line.startswith(f"{name}=")]
    lines.append(f"{name}={value}")
    ENV_FILE.write_text("\n".join(lines) + "\n", encoding="utf-8")


def ensure_role(conn, name: str, password: str, extra: sql.Composable = sql.SQL("")) -> None:
    exists = conn.execute("SELECT 1 FROM pg_roles WHERE rolname = %s", (name,)).fetchone()
    verb = sql.SQL("ALTER") if exists else sql.SQL("CREATE")
    conn.execute(sql.SQL("{} ROLE {} LOGIN PASSWORD {}{}").format(
        verb, sql.Identifier(name), sql.Literal(password), extra))


def main() -> int:
    load_dotenv(ENV_FILE)
    su_password = os.getenv("PG_SUPERUSER_PASSWORD")
    if not su_password:
        print("PG_SUPERUSER_PASSWORD is not set in .env")
        return 1

    owner_pw = os.getenv("PG_OWNER_PASSWORD") or secrets.token_urlsafe(18)
    web_pw = os.getenv("PG_WEB_PASSWORD") or secrets.token_urlsafe(18)

    with psycopg.connect(dsn("postgres", su_password, "postgres"), autocommit=True) as conn:
        ensure_role(conn, "yoga_owner", owner_pw)
        # yoga_app is created here too so yoga_web can join it before the schema exists.
        conn.execute("DO $$ BEGIN CREATE ROLE yoga_app NOLOGIN; "
                     "EXCEPTION WHEN duplicate_object THEN NULL; END $$")
        ensure_role(conn, "yoga_web", web_pw)
        conn.execute("GRANT yoga_app TO yoga_web")
        for db in DATABASES:
            if not conn.execute("SELECT 1 FROM pg_database WHERE datname = %s", (db,)).fetchone():
                conn.execute(sql.SQL("CREATE DATABASE {} OWNER yoga_owner ENCODING 'UTF8' TEMPLATE template0")
                             .format(sql.Identifier(db)))
                print(f"created database {db}")
        # 05_roles.sql runs as yoga_owner, which may grant on its own tables but not create roles.
        conn.execute("GRANT yoga_app TO yoga_owner WITH ADMIN OPTION")

    set_env_value("PG_OWNER_PASSWORD", owner_pw)
    set_env_value("PG_WEB_PASSWORD", web_pw)
    set_env_value("PG_DSN", dsn("yoga_owner", owner_pw, "yoga_kb"))
    set_env_value("TEST_PG_DSN", dsn("yoga_owner", owner_pw, "yoga_test"))
    set_env_value("APP_PG_DSN", dsn("yoga_web", web_pw, "yoga_kb"))
    print("roles yoga_owner, yoga_web and yoga_app are ready; .env updated")
    return 0


if __name__ == "__main__":
    sys.exit(main())
