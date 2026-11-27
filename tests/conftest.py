import os
import sys
from pathlib import Path

import psycopg
import pytest
from dotenv import load_dotenv

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from apply_schema import apply_schema  # noqa: E402

load_dotenv()


@pytest.fixture(scope="session")
def test_dsn() -> str:
    dsn = os.getenv("TEST_PG_DSN")
    if not dsn:
        pytest.skip("TEST_PG_DSN is not set in .env")
    apply_schema(dsn)
    return dsn


@pytest.fixture
def db(test_dsn):
    """A connection whose changes are rolled back after each test."""
    with psycopg.connect(test_dsn) as conn:
        yield conn
        conn.rollback()
