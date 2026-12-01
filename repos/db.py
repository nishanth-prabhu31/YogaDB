"""Database access for the app: one read-only connection and small query helpers.

Every query in repos/ uses %s placeholders, so user input is sent separately from the SQL
text and can never change the query (H6). Nothing here builds SQL from user text.
"""

import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv
from psycopg.rows import dict_row

ROOT = Path(__file__).resolve().parent.parent


def connect(dsn: str | None = None) -> psycopg.Connection:
    """Open a connection as the read-only app login (APP_PG_DSN) unless a DSN is given."""
    load_dotenv(ROOT / ".env")
    dsn = dsn or os.getenv("APP_PG_DSN")
    if not dsn:
        raise RuntimeError("APP_PG_DSN is not set in .env. Run scripts/setup_local_db.py first.")
    # autocommit: every query is its own short read, so no transaction is left open between clicks.
    # prepare_threshold=None: no server-side prepared statements. A prepared plan remembers the
    # internal ids of types and views, so it breaks when the schema is rebuilt while the app runs.
    return psycopg.connect(dsn, autocommit=True, row_factory=dict_row, prepare_threshold=None)


def fetch_all(conn: psycopg.Connection, sql: str, params: tuple | dict = ()) -> list[dict]:
    return conn.execute(sql, params).fetchall()


def fetch_one(conn: psycopg.Connection, sql: str, params: tuple | dict = ()) -> dict | None:
    return conn.execute(sql, params).fetchone()
