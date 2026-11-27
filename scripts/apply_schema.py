"""Run db/postgres/*.sql in numbered order. Usage: python scripts/apply_schema.py [ENV_VAR_WITH_DSN]"""

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

SQL_DIR = Path(__file__).resolve().parent.parent / "db" / "postgres"


def apply_schema(dsn: str) -> None:
    files = sorted(SQL_DIR.glob("[0-9][0-9]_*.sql"))
    with psycopg.connect(dsn, autocommit=True) as conn:
        for path in files:
            # A file holds several statements and no user input, so it is sent as one script.
            conn.execute(path.read_text(encoding="utf-8"))
            print(f"applied {path.name}")


def main() -> int:
    load_dotenv()
    env_var = sys.argv[1] if len(sys.argv) > 1 else "PG_DSN"
    dsn = os.getenv(env_var)
    if not dsn:
        print(f"{env_var} is not set in .env")
        return 1
    apply_schema(dsn)
    return 0


if __name__ == "__main__":
    sys.exit(main())
