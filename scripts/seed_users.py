"""Seed development users, default camera, and model registry into MongoDB."""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.auth.security import hash_password
from backend.app.db.database import get_db

load_dotenv(ROOT / ".env")


def seed_all() -> None:
    db = get_db()
    now = datetime.now(timezone.utc)

    if os.getenv("SEED_DEMO_USERS", "false").lower() == "true":
        demo_users = [
            {
                "user_id": "usr-admin-01",
                "email": os.getenv("ADMIN_EMAIL", "admin@trafficvision.local"),
                "name": "System Administrator",
                "role": "admin",
                "password_hash": hash_password(os.getenv("ADMIN_PASSWORD", "Admin@TV2026!")),
                "active": True,
                "created_at": now,
            },
            {
                "user_id": "usr-operator-01",
                "email": os.getenv("OPERATOR_EMAIL", "operator@trafficvision.local"),
                "name": "Traffic Operator",
                "role": "operator",
                "password_hash": hash_password(os.getenv("OPERATOR_PASSWORD", "Operator@TV2026!")),
                "active": True,
                "created_at": now,
            },
            {
                "user_id": "usr-analyst-01",
                "email": os.getenv("ANALYST_EMAIL", "analyst@trafficvision.local"),
                "name": "Traffic Analyst",
                "role": "analyst",
                "password_hash": hash_password(os.getenv("ANALYST_PASSWORD", "Analyst@TV2026!")),
                "active": True,
                "created_at": now,
            },
        ]
        for u in demo_users:
            db.users.update_one({"email": u["email"]}, {"$setOnInsert": u}, upsert=True)

    # Default authorized camera (webcam 0)
    db.cameras.update_one(
        {"camera_id": "cam-local-01"},
        {
            "$setOnInsert": {
                "camera_id": "cam-local-01",
                "label": "Local Webcam / Demo Feed",
                "source": os.getenv("CAMERA_SOURCE", "0"),
                "source_type": "webcam",
                "status": "idle",
                "lane": "lane-1",
                "calibration": {"line_y": 360, "pixels_per_meter": 12.0},
                "created_at": now,
            }
        },
        upsert=True,
    )

    # Load model manifest if present
    manifest_path = Path(os.getenv("MODEL_DIR", "./models")) / "manifest.json"
    if manifest_path.exists():
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        for m in manifest:
            db.model_registry.update_one(
                {"model_id": m["model_id"]},
                {"$set": {**m, "updated_at": now}},
                upsert=True,
            )

    db.configurations.update_one(
        {"key": "retention"},
        {
            "$setOnInsert": {
                "key": "retention",
                "evidence_retention_hours": int(os.getenv("EVIDENCE_RETENTION_HOURS", "24")),
                "mask_number_plates": os.getenv("MASK_NUMBER_PLATES", "true").lower() == "true",
                "mask_faces": os.getenv("MASK_FACES", "true").lower() == "true",
                "enable_simulated_sensor": os.getenv("ENABLE_SIMULATED_SENSOR", "true").lower() == "true",
            }
        },
        upsert=True,
    )
    print("Seeded users, default camera, model registry, and configurations.")


if __name__ == "__main__":
    seed_all()
