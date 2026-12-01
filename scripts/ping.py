"""Connect to PostgreSQL as each login and print the server version (Step 0 check)."""

import os
import sys
from pathlib import Path

import psycopg
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
SETTINGS = ("PG_DSN", "APP_PG_DSN", "TEST_PG_DSN")
TIMEOUT_SECONDS = 10


def main() -> int:
    load_dotenv(ROOT / ".env")
    missing = [name for name in SETTINGS if not os.getenv(name)]
    if missing:
        print(f"Missing in .env: {', '.join(missing)}. Run scripts/setup_local_db.py first.")
        return 1
    failed = False
    for name in SETTINGS:
        try:
            with psycopg.connect(os.environ[name], connect_timeout=TIMEOUT_SECONDS) as conn:
                user, version = conn.execute("SELECT current_user, version()").fetchone()
                print(f"{name}: connected as {user} to {version.split(',')[0]}")
        except psycopg.Error as error:
            print(f"{name}: connection failed ({type(error).__name__})")
            failed = True
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
