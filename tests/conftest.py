"""Test fixtures. Tests run against the separate yoga_test database (TEST_PG_DSN), never yoga_kb.
The schema is rebuilt from db/postgres once per run, and every test's changes are rolled back."""

import os
import sys
from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT))
from apply_schema import apply_schema, reset_schema  # noqa: E402

load_dotenv(ROOT / ".env")


@pytest.fixture(scope="session")
def test_dsn() -> str:
    dsn = os.getenv("TEST_PG_DSN")
    if not dsn:
        pytest.skip("TEST_PG_DSN is not set in .env")
    if "yoga_test" not in dsn:
        pytest.exit("TEST_PG_DSN must point at the yoga_test database", returncode=2)
    reset_schema(dsn)
    apply_schema(dsn)
    return dsn


@pytest.fixture
def db(test_dsn):
    """A connection whose changes are rolled back after each test."""
    with psycopg.connect(test_dsn) as conn:
        yield conn
        conn.rollback()


# Small builders shared by the test files ----------------------------------------------

def one(db, sql, params=()):
    return db.execute(sql, params).fetchone()[0]


def add_practice(db, slug, parent_id=None, kind="asana"):
    pid = one(db, "INSERT INTO practice (slug, name_en, type, parent_id, difficulty, description) "
                  "VALUES (%s, %s, %s, %s, 2, 'test') RETURNING id", (slug, slug, kind, parent_id))
    if kind == "asana":
        db.execute("INSERT INTO asana (practice_id, position) VALUES (%s, 'standing')", (pid,))
    return pid


def add_source(db):
    return one(db, "INSERT INTO source (title, src_type, url) VALUES ('Test source', 'government', 'https://example.org') RETURNING id")


def add_condition(db, name="test condition"):
    return one(db, "INSERT INTO condition (name, cond_type, body_system, description) VALUES (%s, 'chronic', 'nervous', 'test condition') RETURNING id", (name,))


def add_category(db, name="test category"):
    return one(db, "INSERT INTO category (name, cat_group) VALUES (%s, 'position') RETURNING id", (name,))


def add_rule(db, practice, condition, source, severity):
    db.execute("INSERT INTO contraindication (practice_id, condition_id, source_id, severity, note, evidence) "
               "VALUES (%s, %s, %s, %s, 'test note', 'guideline')", (practice, condition, source, severity))


def add_category_rule(db, category, condition, source, severity):
    db.execute("INSERT INTO category_contra (category_id, condition_id, source_id, severity, note, evidence) "
               "VALUES (%s, %s, %s, %s, 'test note', 'guideline')", (category, condition, source, severity))


def tag(db, practice, category):
    db.execute("INSERT INTO practice_category (practice_id, category_id) VALUES (%s, %s)", (practice, category))


def label(db, practice, conditions):
    return one(db, "SELECT label FROM condition_check(%s::integer[]) WHERE practice_id = %s", (conditions, practice))
