"""Critical tests (T01-T12) and FastAPI integration tests for TrafficVision AI."""
from datetime import datetime, timedelta, timezone

import numpy as np
from fastapi.testclient import TestClient

from ai_engine.counting.line_counter import DirectionalLineCounter
from ai_engine.ocr.plate_recognizer import ControlledPlateRecognizer, is_valid_indian_plate, mask_plate_text
from ai_engine.overload.passenger_screener import PassengerScreener
from ai_engine.overload.weight_verifier import verify_weight_reading
from backend.app.main import app


def test_t01_t02_t03_directional_counting_hysteresis_and_reset():
    counter = DirectionalLineCounter(line_y=300.0, hysteresis_px=10.0, min_track_age=2)
    # T02: jitter around line should not count
    for y in [295.0, 305.0, 298.0]:
        res = counter.update([{"track_id": 1, "class_name": "car", "bottom_center": [100.0, y]}])
        assert res["new_crossings"] == []

    # T01: clean crossing above -> below counted once
    counter.update([{"track_id": 2, "class_name": "car", "bottom_center": [100.0, 250.0]}])
    res = counter.update([{"track_id": 2, "class_name": "car", "bottom_center": [100.0, 350.0]}])
    assert len(res["new_crossings"]) == 1
    assert res["counts"]["incoming"] == 1

    # Duplicate crossing in same direction ignored
    res2 = counter.update([{"track_id": 2, "class_name": "car", "bottom_center": [100.0, 360.0]}])
    assert res2["new_crossings"] == []

    # T03: reconnect resets tracks
    counter.reset()
    assert counter.counts == {"incoming": 0, "outgoing": 0}


def test_t04_ocr_validation_and_masking():
    assert is_valid_indian_plate("MH12AB1234") is True
    assert is_valid_indian_plate("22BH1234AA") is True
    assert is_valid_indian_plate("INVALID") is False
    assert mask_plate_text("MH12AB1234") == "MH******34"

    rec = ControlledPlateRecognizer()
    out = rec.recognize_crop(np.zeros((0, 0, 3), dtype=np.uint8))
    assert out["plate"] == "unknown"


def test_t05_t06_passenger_screening():
    screener = PassengerScreener(min_overlap=0.05, max_motorcycle_occupants=2)
    tracks = [
        {"track_id": 10, "class_name": "motorcycle", "bbox": [100, 200, 200, 300]},
        {"track_id": 11, "class_name": "person", "bbox": [110, 170, 145, 280]},
        {"track_id": 12, "class_name": "person", "bbox": [135, 170, 170, 280]},
        {"track_id": 13, "class_name": "person", "bbox": [160, 170, 195, 280]},
        # T06: nearby pedestrian far below motorcycle base
        {"track_id": 14, "class_name": "person", "bbox": [120, 220, 160, 360]},
    ]
    cands = screener.screen_frame(tracks)
    assert len(cands) == 1
    assert cands[0]["associated_riders"] == 3
    assert cands[0]["requires_human_review"] is True


def test_t07_t08_t09_weight_verification():
    now = datetime.now(timezone.utc)
    # T07: missing sensor
    assert verify_weight_reading(None, "lane-1", now, 16000.0)["status"] == "unknown"

    # T08: valid excess candidate (18,000 kg vs 16,000 kg +/- 200 kg)
    reading = {
        "lane": "lane-1",
        "weight_kg": 18000.0,
        "uncertainty_kg": 200.0,
        "quality": "good",
        "simulated": True,
        "timestamp": now,
    }
    res = verify_weight_reading(reading, "lane-1", now, 16000.0)
    assert res["status"] == "candidate"
    assert res["excess_kg"] == 2000.0
    assert res["simulated"] is True

    # T09: ambiguous lane mismatch
    assert verify_weight_reading(reading, "lane-2", now, 16000.0)["status"] == "unknown"


def test_t10_api_auth_rbac_and_endpoints():
    with TestClient(app) as client:
        # Health
        assert client.get("/health").status_code == 200

        # T10: unauthorized access denied
        assert client.get("/users").status_code == 401

        # Login as analyst -> forbidden on /users
        analyst_login = client.post(
            "/auth/login",
            json={"email": "analyst@trafficvision.local", "password": "Analyst@TV2026!"},
        )
        assert analyst_login.status_code == 200
        analyst_token = analyst_login.json()["access_token"]
        assert (
            client.get("/users", headers={"Authorization": f"Bearer {analyst_token}"}).status_code
            == 403
        )

        # Login as admin -> allowed on /users, /analytics, /models
        admin_login = client.post(
            "/auth/login",
            json={"email": "admin@trafficvision.local", "password": "Admin@TV2026!"},
        )
        assert admin_login.status_code == 200
        admin_token = admin_login.json()["access_token"]
        headers = {"Authorization": f"Bearer {admin_token}"}
        assert client.get("/users", headers=headers).status_code == 200
        assert client.get("/analytics", headers=headers).status_code == 200
        assert client.get("/models", headers=headers).status_code == 200
