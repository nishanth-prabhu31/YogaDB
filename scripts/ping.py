"""Connect to PostgreSQL and MongoDB and print their versions (Step 0 check)."""

import os
import sys

import psycopg
from dotenv import load_dotenv
from pymongo import MongoClient
from pymongo.errors import PyMongoError

REQUIRED_SETTINGS = ("PG_DSN", "MONGO_URI")
TIMEOUT_SECONDS = 10


def postgres_version(dsn: str) -> str:
    with psycopg.connect(dsn, connect_timeout=TIMEOUT_SECONDS) as conn:
        return conn.execute("SELECT version()").fetchone()[0]


def mongo_version(uri: str) -> str:
    with MongoClient(uri, serverSelectionTimeoutMS=TIMEOUT_SECONDS * 1000) as client:
        return client.server_info()["version"]


def main() -> int:
    load_dotenv()
    missing = [name for name in REQUIRED_SETTINGS if not os.getenv(name)]
    if missing:
        print(f"Missing in .env: {', '.join(missing)}. Copy .env.example to .env and fill it in.")
        return 1

    failed = False
    try:
        print(f"PostgreSQL: {postgres_version(os.environ['PG_DSN'])}")
    except psycopg.Error as error:
        print(f"PostgreSQL connection failed: {type(error).__name__}")
        failed = True

    try:
        print(f"MongoDB: {mongo_version(os.environ['MONGO_URI'])}")
    except PyMongoError as error:
        print(f"MongoDB connection failed: {type(error).__name__}")
        failed = True

    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
