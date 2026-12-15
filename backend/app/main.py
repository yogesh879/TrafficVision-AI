"""TrafficVision AI FastAPI Backend."""
from __future__ import annotations

import asyncio
import csv
import io
import os
import shutil
import uuid
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from fastapi import (
    Depends,
    FastAPI,
    File,
    Header,
    HTTPException,
    Query,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import StreamingResponse
from pydantic import BaseModel

from ai_engine.forecasting.forecaster import detect_anomalies, forecast_traffic
from ai_engine.overload.weight_verifier import verify_weight_reading
from backend.app.auth.security import (
    create_access_token,
    decode_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)
from backend.app.db.database import get_db
from backend.app.services.inference_service import process_video_file
from backend.app.services.live_stream_service import get_live_session, start_live_session
from scripts.seed_users import seed_all

load_dotenv()

UPLOAD_DIR = Path("uploads")
UPLOAD_DIR.mkdir(parents=True, exist_ok=True)


@asynccontextmanager
async def lifespan(app: FastAPI):
    seed_all()
    yield


app = FastAPI(
    title="TrafficVision AI",
    description="Pretrained AI-Powered Intelligent Traffic Monitoring System",
    version="2.0.0",
    lifespan=lifespan,
)

origins = [o.strip() for o in os.getenv("CORS_ORIGINS", "http://localhost:5173").split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class LoginRequest(BaseModel):
    email: str
    password: str


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str


class CreateUserRequest(BaseModel):
    email: str
    name: str
    role: str
    password: str


class UpdateUserRequest(BaseModel):
    name: Optional[str] = None
    role: Optional[str] = None
    active: Optional[bool] = None


class CreateCameraRequest(BaseModel):
    label: str
    source: str
    source_type: str = "rtsp"
    lane: str = "lane-1"


class ReviewEventRequest(BaseModel):
    decision: str  # confirmed | dismissed | inconclusive
    reason: str = ""


class SensorReadingRequest(BaseModel):
    lane: str
    weight_kg: float
    uncertainty_kg: float = 200.0
    permitted_kg: float = 16000.0
    quality: str = "good"
    simulated: bool = False
    idempotency_key: Optional[str] = None


def _audit(db, actor: str, action: str, target: str) -> None:
    db.audit_logs.insert_one(
        {
            "actor": actor,
            "action": action,
            "target": target,
            "timestamp": datetime.now(timezone.utc),
        }
    )


@app.get("/health")
def health() -> Dict[str, Any]:
    db = get_db()
    return {
        "status": "ok",
        "database": "mongomock_dev" if getattr(db, "_is_mock", False) else "mongodb",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@app.post("/auth/login")
def login(body: LoginRequest) -> Dict[str, Any]:
    db = get_db()
    user = db.users.find_one({"email": body.email})
    if not user or not verify_password(body.password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid email or password")
    if not user.get("active", True):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Account is disabled")
    token = create_access_token({"sub": user["email"], "role": user["role"]})
    _audit(db, user["email"], "login", "auth")
    return {
        "access_token": token,
        "token_type": "bearer",
        "user": {
            "user_id": user["user_id"],
            "email": user["email"],
            "name": user["name"],
            "role": user["role"],
        },
    }


@app.get("/auth/me")
def me(current_user: dict = Depends(get_current_user)) -> dict:
    return current_user


@app.post("/auth/change-password")
def change_password(
    body: ChangePasswordRequest, current_user: dict = Depends(get_current_user)
) -> Dict[str, str]:
    db = get_db()
    user = db.users.find_one({"email": current_user["email"]})
    if not user or not verify_password(body.current_password, user["password_hash"]):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Current password incorrect")
    db.users.update_one(
        {"email": current_user["email"]},
        {"$set": {"password_hash": hash_password(body.new_password)}},
    )
    _audit(db, current_user["email"], "change_password", current_user["email"])
    return {"status": "password_updated"}


@app.get("/users")
def list_users(_: dict = Depends(require_roles(["admin"]))) -> List[dict]:
    db = get_db()
    return list(db.users.find({}, {"_id": 0, "password_hash": 0}))


@app.post("/users", status_code=status.HTTP_201_CREATED)
def create_user(
    body: CreateUserRequest, admin: dict = Depends(require_roles(["admin"]))
) -> dict:
    db = get_db()
    if db.users.find_one({"email": body.email}):
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Email already exists")
    doc = {
        "user_id": f"usr-{uuid.uuid4().hex[:8]}",
        "email": body.email,
        "name": body.name,
        "role": body.role,
        "password_hash": hash_password(body.password),
        "active": True,
        "created_at": datetime.now(timezone.utc),
    }
    db.users.insert_one(doc)
    _audit(db, admin["email"], "create_user", body.email)
    doc.pop("password_hash", None)
    doc.pop("_id", None)
    return doc


@app.patch("/users/{user_id}")
def update_user(
    user_id: str, body: UpdateUserRequest, admin: dict = Depends(require_roles(["admin"]))
) -> dict:
    db = get_db()
    updates = {k: v for k, v in body.model_dump().items() if v is not None}
    if not updates:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="No fields to update")
    res = db.users.update_one({"user_id": user_id}, {"$set": updates})
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    _audit(db, admin["email"], "update_user", user_id)
    return db.users.find_one({"user_id": user_id}, {"_id": 0, "password_hash": 0})


@app.delete("/users/{user_id}")
def delete_user(user_id: str, admin: dict = Depends(require_roles(["admin"]))) -> Dict[str, str]:
    db = get_db()
    res = db.users.delete_one({"user_id": user_id})
    if res.deleted_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    _audit(db, admin["email"], "delete_user", user_id)
    return {"status": "deleted"}


@app.get("/cameras")
def list_cameras(_: dict = Depends(get_current_user)) -> List[dict]:
    db = get_db()
    return list(db.cameras.find({}, {"_id": 0}))


@app.post("/cameras", status_code=status.HTTP_201_CREATED)
def create_camera(
    body: CreateCameraRequest, admin: dict = Depends(require_roles(["admin"]))
) -> dict:
    db = get_db()
    doc = {
        "camera_id": f"cam-{uuid.uuid4().hex[:8]}",
        "label": body.label,
        "source": body.source,
        "source_type": body.source_type,
        "status": "idle",
        "lane": body.lane,
        "calibration": {"line_y": 360, "pixels_per_meter": 12.0},
        "created_at": datetime.now(timezone.utc),
    }
    db.cameras.insert_one(doc)
    _audit(db, admin["email"], "create_camera", doc["camera_id"])
    doc.pop("_id", None)
    return doc


@app.post("/cameras/{camera_id}/start")
def start_camera(
    camera_id: str, user: dict = Depends(require_roles(["admin", "operator"]))
) -> dict:
    db = get_db()
    cam = db.cameras.find_one({"camera_id": camera_id})
    if not cam:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Camera not found")
    db.cameras.update_one({"camera_id": camera_id}, {"$set": {"status": "active"}})
    _audit(db, user["email"], "start_camera", camera_id)
    cal = cam.get("calibration", {})
    sess = start_live_session(
        source=cam.get("source", "0"),
        source_type=cam.get("source_type", "webcam"),
        pixels_per_meter=cal.get("pixels_per_meter", 12.0),
    )
    return {
        "camera_id": camera_id,
        "status": "active",
        "session_id": sess.session_id,
        "stream_url": f"/videos/stream/{sess.session_id}",
    }


@app.post("/cameras/{camera_id}/stop")
def stop_camera(
    camera_id: str, user: dict = Depends(require_roles(["admin", "operator"]))
) -> dict:
    db = get_db()
    res = db.cameras.update_one({"camera_id": camera_id}, {"$set": {"status": "idle"}})
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Camera not found")
    _audit(db, user["email"], "stop_camera", camera_id)
    return {"camera_id": camera_id, "status": "idle"}


@app.post("/videos/upload")
def upload_video(
    file: UploadFile = File(...),
    user: dict = Depends(require_roles(["admin", "operator"])),
) -> dict:
    ext = Path(file.filename or "video.mp4").suffix.lower()
    if ext not in {".mp4", ".avi", ".mov"}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Unsupported video format")
    dest = UPLOAD_DIR / f"{uuid.uuid4().hex[:10]}{ext}"
    with dest.open("wb") as buf:
        shutil.copyfileobj(file.file, buf)
    _audit(get_db(), user["email"], "upload_video", dest.name)
    sess = start_live_session(source=str(dest), source_type="recorded")
    return {
        "session_id": sess.session_id,
        "status": "running",
        "stream_url": f"/videos/stream/{sess.session_id}",
        "filename": file.filename,
    }


class SessionControlRequest(BaseModel):
    action: str  # pause | resume | stop | restart | calibrate
    pixels_per_meter: Optional[float] = None
    speed_limit_kmh: Optional[float] = None


@app.post("/videos/session/{session_id}/control")
def control_video_session(
    session_id: str,
    body: SessionControlRequest,
    _: dict = Depends(require_roles(["admin", "operator"])),
) -> dict:
    sess = get_live_session(session_id)
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live session not found")
    sess.control(body.action, body.pixels_per_meter, body.speed_limit_kmh)
    return sess.get_snapshot()


@app.get("/videos/session/{session_id}/status")
def video_session_status(
    session_id: str,
    _: dict = Depends(get_current_user),
) -> dict:
    sess = get_live_session(session_id)
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live session not found")
    return sess.get_snapshot()


@app.get("/videos/stream/{session_id}")
def stream_video_session(session_id: str, token: Optional[str] = Query(None)):
    if not token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Missing token")
    decode_token(token)
    sess = get_live_session(session_id)
    if not sess:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Live session not found")

    def _mjpeg_generator():
        import time as _time
        while sess.status not in {"stopped", "error"}:
            frame_bytes = sess.get_latest_jpeg()
            if frame_bytes:
                yield (
                    b"--frame\r\n"
                    b"Content-Type: image/jpeg\r\n\r\n" + frame_bytes + b"\r\n"
                )
            _time.sleep(0.04)

    return StreamingResponse(
        _mjpeg_generator(),
        media_type="multipart/x-mixed-replace; boundary=frame",
    )


@app.get("/analytics")
def get_analytics(_: dict = Depends(get_current_user)) -> Dict[str, Any]:
    db = get_db()
    aggs = list(db.aggregates.find({}, {"_id": 0}).sort("window_start", -1).limit(50))
    total_vehicles = sum(a.get("total_vehicles", 0) for a in aggs)
    avg_fps = round(sum(a.get("avg_fps", 0.0) for a in aggs) / max(len(aggs), 1), 2)
    avg_occ = round(sum(a.get("occupancy", 0.0) for a in aggs) / max(len(aggs), 1), 2)
    class_dist: Dict[str, int] = {}
    for a in aggs:
        for k, v in a.get("class_counts", {}).items():
            class_dist[k] = class_dist.get(k, 0) + v
    pending_events = db.events.count_documents({"status": "pending_review"})
    active_cameras = db.cameras.count_documents({"status": "active"})
    return {
        "total_vehicles": total_vehicles,
        "active_cameras": active_cameras,
        "pending_events": pending_events,
        "avg_fps": avg_fps,
        "congestion_index": avg_occ,
        "class_distribution": class_dist,
        "recent_windows": aggs[:12],
    }


@app.get("/analytics/vehicle-count")
def vehicle_count(_: dict = Depends(get_current_user)) -> Dict[str, Any]:
    db = get_db()
    aggs = list(db.aggregates.find({}, {"_id": 0}).sort("window_start", -1).limit(24))
    return {"windows": aggs}


@app.get("/analytics/congestion")
def congestion(_: dict = Depends(get_current_user)) -> Dict[str, Any]:
    db = get_db()
    aggs = list(db.aggregates.find({}, {"_id": 0}).sort("window_start", -1).limit(24))
    occ = round(sum(a.get("occupancy", 0.0) for a in aggs) / max(len(aggs), 1), 2)
    level = "low" if occ < 0.35 else ("moderate" if occ < 0.7 else "high")
    return {"occupancy": occ, "level": level, "windows": len(aggs)}


@app.get("/events")
def list_events(
    status_filter: Optional[str] = Query(None, alias="status"),
    limit: int = Query(50, ge=1, le=200),
    _: dict = Depends(get_current_user),
) -> List[dict]:
    db = get_db()
    query = {"status": status_filter} if status_filter else {}
    return list(db.events.find(query, {"_id": 0}).sort("created_at", -1).limit(limit))


@app.get("/events/{event_id}")
def get_event(event_id: str, _: dict = Depends(get_current_user)) -> dict:
    db = get_db()
    ev = db.events.find_one({"event_id": event_id}, {"_id": 0})
    if not ev:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
    return ev


@app.patch("/events/{event_id}/review")
def review_event(
    event_id: str,
    body: ReviewEventRequest,
    user: dict = Depends(require_roles(["admin", "operator"])),
) -> dict:
    if body.decision not in {"confirmed", "dismissed", "inconclusive"}:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail="Invalid decision")
    db = get_db()
    res = db.events.update_one(
        {"event_id": event_id},
        {
            "$set": {
                "status": body.decision,
                "reviewer": user["email"],
                "reviewer_reason": body.reason,
                "reviewed_at": datetime.now(timezone.utc),
            }
        },
    )
    if res.matched_count == 0:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Event not found")
    _audit(db, user["email"], f"review_event_{body.decision}", event_id)
    return db.events.find_one({"event_id": event_id}, {"_id": 0})


@app.get("/models")
@app.get("/models/status")
def list_models(_: dict = Depends(get_current_user)) -> List[dict]:
    db = get_db()
    return list(db.model_registry.find({}, {"_id": 0}))


@app.post("/sensors/readings")
def ingest_sensor_reading(
    body: SensorReadingRequest,
    x_sensor_key: Optional[str] = Header(None),
) -> dict:
    expected_key = os.getenv("SENSOR_API_KEY", "")
    if expected_key and x_sensor_key != expected_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid sensor API key")
    db = get_db()
    now = datetime.now(timezone.utc)
    idem = body.idempotency_key or f"{body.lane}-{now.isoformat()}"
    doc = {
        "lane": body.lane,
        "weight_kg": body.weight_kg,
        "uncertainty_kg": body.uncertainty_kg,
        "permitted_kg": body.permitted_kg,
        "quality": body.quality,
        "simulated": body.simulated,
        "idempotency_key": idem,
        "timestamp": now,
    }
    if db.sensor_readings.find_one({"idempotency_key": idem}):
        return {"status": "duplicate_ignored", "idempotency_key": idem}
    db.sensor_readings.insert_one(doc)
    verification = verify_weight_reading(doc, body.lane, now, body.permitted_kg)
    if verification.get("status") == "candidate":
        db.events.insert_one(
            {
                "event_id": f"evt-{uuid.uuid4().hex[:10]}",
                "session_id": "sensor-gateway",
                "camera_id": body.lane,
                "type": "weight_exceedance",
                "confidence": 0.9,
                "status": "pending_review",
                "simulated": body.simulated,
                "reason": f"Measured {body.weight_kg} kg vs permitted {body.permitted_kg} kg",
                "created_at": now,
            }
        )
    return {"status": "accepted", "verification": verification}


@app.get("/sensors/status")
def sensor_status(_: dict = Depends(get_current_user)) -> Dict[str, Any]:
    db = get_db()
    latest = list(db.sensor_readings.find({}, {"_id": 0}).sort("timestamp", -1).limit(5))
    return {
        "simulated_enabled": os.getenv("ENABLE_SIMULATED_SENSOR", "true").lower() == "true",
        "recent_readings": latest,
    }


@app.get("/predictions/traffic")
def traffic_predictions(_: dict = Depends(get_current_user)) -> Dict[str, Any]:
    db = get_db()
    aggs = list(db.aggregates.find({}, {"_id": 0}).sort("window_start", 1).limit(48))
    counts = [float(a.get("total_vehicles", 0)) for a in aggs]
    fc = forecast_traffic(counts)
    features = [[float(a.get("total_vehicles", 0)), float(a.get("occupancy", 0.0))] for a in aggs]
    anomalies = detect_anomalies(features)
    return {**fc, "anomalies_detected": sum(1 for x in anomalies if x)}


@app.get("/reports/export")
def export_reports(_: dict = Depends(require_roles(["admin", "analyst"]))) -> StreamingResponse:
    db = get_db()
    aggs = list(db.aggregates.find({}, {"_id": 0}).sort("window_start", -1).limit(200))
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(["camera_id", "session_id", "window_start", "total_vehicles", "avg_fps", "occupancy"])
    for a in aggs:
        writer.writerow(
            [
                a.get("camera_id"),
                a.get("session_id"),
                a.get("window_start"),
                a.get("total_vehicles", 0),
                a.get("avg_fps", 0.0),
                a.get("occupancy", 0.0),
            ]
        )
    buf.seek(0)
    return StreamingResponse(
        iter([buf.getvalue()]),
        media_type="text/csv",
        headers={"Content-Disposition": "attachment; filename=trafficvision_aggregates.csv"},
    )


@app.websocket("/ws/traffic")
async def traffic_ws(websocket: WebSocket, token: Optional[str] = Query(None)):
    if not token:
        await websocket.close(code=1008)
        return
    try:
        decode_token(token)
    except HTTPException:
        await websocket.close(code=1008)
        return
    await websocket.accept()
    try:
        while True:
            db = get_db()
            pending = db.events.count_documents({"status": "pending_review"})
            active_cams = db.cameras.count_documents({"status": "active"})
            await websocket.send_json(
                {
                    "timestamp": datetime.now(timezone.utc).isoformat(),
                    "pending_events": pending,
                    "active_cameras": active_cameras if (active_cameras := active_cams) else 0,
                }
            )
            await asyncio.sleep(3)
    except WebSocketDisconnect:
        return
