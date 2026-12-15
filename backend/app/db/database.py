"""MongoDB connection, collection setup, and indexes with local mongomock fallback."""
from __future__ import annotations

import os
from functools import lru_cache

import mongomock
from dotenv import load_dotenv
from pymongo import ASCENDING, DESCENDING, MongoClient
from pymongo.errors import PyMongoError

load_dotenv()

COLLECTIONS = [
    "users",
    "cameras",
    "sessions",
    "aggregates",
    "events",
    "sensor_readings",
    "audit_logs",
    "model_registry",
    "configurations",
]


@lru_cache(maxsize=1)
def get_db():
    mongo_uri = os.getenv("MONGO_URI", "mongodb://127.0.0.1:27017/")
    db_name = os.getenv("MONGO_DB_NAME", "trafficvision_ai")
    app_env = os.getenv("APP_ENV", "development")

    try:
        client = MongoClient(mongo_uri, serverSelectionTimeoutMS=2000)
        client.admin.command("ping")
        db = client[db_name]
        db._is_mock = False
    except PyMongoError:
        if app_env != "development":
            raise
        client = mongomock.MongoClient()
        db = client[db_name]
        db._is_mock = True

    _ensure_indexes(db)
    return db


def _ensure_indexes(db) -> None:
    db.users.create_index([("email", ASCENDING)], unique=True)
    db.cameras.create_index([("camera_id", ASCENDING)], unique=True)
    db.sessions.create_index([("camera_id", ASCENDING), ("started_at", DESCENDING)])
    db.aggregates.create_index([("camera_id", ASCENDING), ("window_start", DESCENDING)])
    db.events.create_index([("status", ASCENDING), ("created_at", DESCENDING)])
    db.events.create_index([("evidence_expires_at", ASCENDING)])
    db.sensor_readings.create_index(
        [("lane", ASCENDING), ("timestamp", DESCENDING), ("idempotency_key", ASCENDING)],
        unique=True,
    )
    db.audit_logs.create_index([("timestamp", DESCENDING)])
    db.model_registry.create_index([("model_id", ASCENDING)], unique=True)
