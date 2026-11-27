"""Step 5 checks: the validators reject bad documents and accept good ones."""

import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import pytest
from pymongo import MongoClient
from pymongo.errors import DuplicateKeyError, WriteError

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "db" / "mongo"))
from setup import setup as setup_collections  # noqa: E402

NOW = datetime.now(timezone.utc)


@pytest.fixture(scope="module")
def mdb():
    uri, name = os.getenv("MONGO_URI"), os.getenv("TEST_MONGO_DB")
    if not uri or not name:
        pytest.skip("MONGO_URI and TEST_MONGO_DB are not set in .env")
    client = MongoClient(uri, serverSelectionTimeoutMS=10_000)
    client.drop_database(name)
    database = client[name]
    setup_collections(database)
    yield database
    client.drop_database(name)
    client.close()


def content(**changes):
    doc = {"practice_id": 42, "lang": "en", "steps": ["Sit tall."], "updated_at": NOW}
    doc.update(changes)
    return doc


def log(**item_changes):
    item = {"practice_id": 42, "hold_s": 30, "felt": 4, "pain": False}
    item.update(item_changes)
    return {"user_id": 1, "date": NOW, "items": [item]}


def test_valid_documents_are_accepted(mdb):
    mdb.practice_content.insert_one(content())
    mdb.practice_log.insert_one(log())


@pytest.mark.parametrize("bad", [
    content(steps=[]),            # no steps
    content(lang="fr"),           # language not allowed
    content(practice_id="42"),    # id must be an int, matching Postgres
    content(extra="x"),           # unknown field
])
def test_bad_content_is_rejected(mdb, bad):
    with pytest.raises(WriteError):
        mdb.practice_content.insert_one(bad)


@pytest.mark.parametrize("bad", [log(felt=9), log(felt=0), log(pain="no"), log(hold_s=-5)])
def test_bad_log_is_rejected(mdb, bad):
    with pytest.raises(WriteError):
        mdb.practice_log.insert_one(bad)


def test_one_content_document_per_practice_and_language(mdb):
    mdb.practice_content.insert_one(content(practice_id=7))
    with pytest.raises(DuplicateKeyError):
        mdb.practice_content.insert_one(content(practice_id=7))
