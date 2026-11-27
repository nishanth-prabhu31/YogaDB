"""Create the MongoDB collections with $jsonSchema validators and indexes. Safe to re-run.
Usage: python db/mongo/setup.py [DB_NAME_ENV_VAR]   (default MONGO_DB)"""

import os
import sys

from dotenv import load_dotenv
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.database import Database

INT = ["int", "long"]

PRACTICE_CONTENT_SCHEMA = {
    "bsonType": "object",
    "required": ["practice_id", "lang", "steps", "updated_at"],
    "additionalProperties": False,
    "properties": {
        "_id": {},
        "practice_id": {"bsonType": INT, "minimum": 1},
        "lang": {"enum": ["en", "kn"]},
        "steps": {"bsonType": "array", "minItems": 1, "items": {"bsonType": "string"}},
        "tips": {"bsonType": "array", "items": {"bsonType": "string"}},
        "mistakes": {"bsonType": "array", "items": {"bsonType": "string"}},
        "breathing": {"bsonType": "string"},
        "updated_at": {"bsonType": "date"},
    },
}

PRACTICE_LOG_SCHEMA = {
    "bsonType": "object",
    "required": ["user_id", "date", "items"],
    "additionalProperties": False,
    "properties": {
        "_id": {},
        "user_id": {"bsonType": INT, "minimum": 1},
        "date": {"bsonType": "date"},
        "notes": {"bsonType": "string"},
        "items": {
            "bsonType": "array",
            "minItems": 1,
            "items": {
                "bsonType": "object",
                "required": ["practice_id", "felt", "pain"],
                "additionalProperties": False,
                "properties": {
                    "practice_id": {"bsonType": INT, "minimum": 1},
                    "hold_s": {"bsonType": INT, "minimum": 0},
                    "felt": {"bsonType": INT, "minimum": 1, "maximum": 5},
                    "pain": {"bsonType": "bool"},
                },
            },
        },
    },
}


def ensure_collection(db: Database, name: str, schema: dict) -> None:
    """Create the collection with its validator, or update the validator if it already exists."""
    validator = {"$jsonSchema": schema}
    if name in db.list_collection_names():
        db.command("collMod", name, validator=validator, validationLevel="strict")
    else:
        db.create_collection(name, validator=validator, validationLevel="strict")


def setup(db: Database) -> None:
    ensure_collection(db, "practice_content", PRACTICE_CONTENT_SCHEMA)
    db.practice_content.create_index([("practice_id", ASCENDING), ("lang", ASCENDING)], unique=True)

    ensure_collection(db, "practice_log", PRACTICE_LOG_SCHEMA)
    db.practice_log.create_index([("user_id", ASCENDING), ("date", DESCENDING)])


def main() -> int:
    load_dotenv()
    env_var = sys.argv[1] if len(sys.argv) > 1 else "MONGO_DB"
    uri, db_name = os.getenv("MONGO_URI"), os.getenv(env_var)
    if not uri or not db_name:
        print(f"MONGO_URI and {env_var} must be set in .env")
        return 1
    with MongoClient(uri, serverSelectionTimeoutMS=10_000) as client:
        setup(client[db_name])
    print(f"collections ready in {db_name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
