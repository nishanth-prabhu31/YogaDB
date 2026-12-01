"""Run db/postgres/*.sql in numbered order.

Usage:
    python scripts/apply_schema.py                 # development database (PG_DSN)
    python scripts/apply_schema.py TEST_PG_DSN     # test database
    python scripts/apply_schema.py PG_DSN --reset  # drop everything first (development only)
"""

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
SQL_DIR = ROOT / "db" / "postgres"


def reset_schema(dsn: str) -> None:
    """Drop and recreate the public schema. Only the database owner can do this."""
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute("DROP SCHEMA IF EXISTS public CASCADE")
        conn.execute("CREATE SCHEMA public")
        print("schema reset")


def apply_schema(dsn: str) -> None:
    files = sorted(SQL_DIR.glob("[0-9][0-9]_*.sql"))
    with psycopg.connect(dsn, autocommit=True) as conn:
        for path in files:
            # A file holds several statements and no user input, so it is sent as one script.
            conn.execute(path.read_text(encoding="utf-8"))
            print(f"applied {path.name}")


def main() -> int:
    load_dotenv(ROOT / ".env")
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    env_var = args[0] if args else "PG_DSN"
    dsn = os.getenv(env_var)
    if not dsn:
        print(f"{env_var} is not set in .env")
        return 1
    if "--reset" in sys.argv:
        reset_schema(dsn)
    apply_schema(dsn)
    return 0


if __name__ == "__main__":
    sys.exit(main())
