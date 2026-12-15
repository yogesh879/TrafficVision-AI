"""Video inference service managing YOLO11 detector, ByteTrack, counting, and screening."""
from __future__ import annotations

import threading
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, Dict, Optional

import cv2

from ai_engine.counting.line_counter import DirectionalLineCounter
from ai_engine.detection.detector import TrafficDetector
from ai_engine.overload.passenger_screener import PassengerScreener
from backend.app.db.database import get_db

_detector_lock = threading.Lock()
_detector_instance: Optional[TrafficDetector] = None
_active_sessions: Dict[str, Dict[str, Any]] = {}


def get_detector() -> TrafficDetector:
    global _detector_instance
    with _detector_lock:
        if _detector_instance is None:
            _detector_instance = TrafficDetector()
        return _detector_instance


def process_video_file(video_path: Path, camera_id: str = "upload-01", max_frames: int = 120) -> Dict[str, Any]:
    """Process an uploaded video file with YOLO11n + ByteTrack + counting + passenger screening."""
    db = get_db()
    detector = get_detector()
    counter = DirectionalLineCounter()
    screener = PassengerScreener()

    session_id = f"sess-{uuid.uuid4().hex[:10]}"
    now = datetime.now(timezone.utc)
    db.sessions.insert_one(
        {
            "session_id": session_id,
            "camera_id": camera_id,
            "source_type": "recorded",
            "source_path": str(video_path),
            "status": "running",
            "started_at": now,
        }
    )

    cap = cv2.VideoCapture(str(video_path))
    if not cap.isOpened():
        db.sessions.update_one({"session_id": session_id}, {"$set": {"status": "failed"}})
        return {"session_id": session_id, "status": "failed", "error": "Unable to open video"}

    frame_count = 0
    fps_samples = []
    class_totals: Dict[str, int] = {}
    events_created = 0

    try:
        while frame_count < max_frames:
            ret, frame = cap.read()
            if not ret:
                break
            frame_count += 1
            res = detector.detect_and_track(frame, persist=True)
            fps_samples.append(res["fps"])
            count_res = counter.update(res["tracks"])
            for c in count_res["new_crossings"]:
                cls_name = c["class_name"]
                class_totals[cls_name] = class_totals.get(cls_name, 0) + 1

            candidates = screener.screen_frame(res["tracks"])
            for cand in candidates:
                if cand.get("status") == "candidate":
                    ev_id = f"evt-{uuid.uuid4().hex[:10]}"
                    db.events.insert_one(
                        {
                            "event_id": ev_id,
                            "session_id": session_id,
                            "camera_id": camera_id,
                            "temporary_track_id": cand.get("track_id"),
                            "type": "passenger_overloading",
                            "confidence": 0.75,
                            "status": "pending_review",
                            "reason": cand.get("reason"),
                            "model_version": "yolo11n",
                            "created_at": datetime.now(timezone.utc),
                            "evidence_expires_at": datetime.now(timezone.utc) + timedelta(hours=24),
                        }
                    )
                    events_created += 1
    finally:
        cap.release()

    avg_fps = round(sum(fps_samples) / max(len(fps_samples), 1), 2)
    total_vehicles = sum(v for k, v in class_totals.items() if k != "person")

    db.aggregates.insert_one(
        {
            "camera_id": camera_id,
            "session_id": session_id,
            "window_start": now,
            "window_end": datetime.now(timezone.utc),
            "counts": counter.counts,
            "class_counts": class_totals,
            "total_vehicles": total_vehicles,
            "avg_fps": avg_fps,
            "occupancy": min(1.0, round(total_vehicles / 30.0, 2)),
            "mean_speed_kmh": 0.0,
        }
    )
    db.sessions.update_one(
        {"session_id": session_id},
        {"$set": {"status": "completed", "ended_at": datetime.now(timezone.utc), "frames_processed": frame_count}},
    )

    return {
        "session_id": session_id,
        "status": "completed",
        "frames_processed": frame_count,
        "avg_fps": avg_fps,
        "directional_counts": counter.counts,
        "class_totals": class_totals,
        "events_created": events_created,
    }
