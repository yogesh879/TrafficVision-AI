"""Live MJPEG streaming and real-time AI inference session manager."""
from __future__ import annotations

import math
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

import cv2
import numpy as np

from ai_engine.counting.line_counter import DirectionalLineCounter
from ai_engine.overload.passenger_screener import PassengerScreener
from backend.app.services.inference_service import get_detector


class LiveStreamSession:
    """Manages a single background OpenCV + YOLO11n + ByteTrack streaming session."""

    def __init__(
        self,
        session_id: str,
        source: str | int,
        source_type: str,
        pixels_per_meter: Optional[float] = 12.0,
        speed_limit_kmh: float = 60.0,
    ) -> None:
        self.session_id = session_id
        self.source = source
        self.source_type = source_type
        self.pixels_per_meter = pixels_per_meter
        self.speed_limit_kmh = speed_limit_kmh

        self.status = "running"  # running | paused | stopped | completed | error
        self.error: Optional[str] = None
        self.progress_pct = 0.0
        self.fps = 0.0
        self.frame_index = 0
        self.total_frames = 0

        self._lock = threading.Lock()
        self._latest_jpeg: Optional[bytes] = None
        self._stop_flag = False
        self._pause_flag = False
        self._restart_flag = False

        # Tracking state for speed & detection table
        self._prev_positions: Dict[int, tuple[float, float, float]] = {}
        self._track_speeds: Dict[int, float] = {}
        self._detections_map: Dict[int, Dict[str, Any]] = {}
        self._stats: Dict[str, Any] = {
            "total_vehicles": 0,
            "car": 0,
            "motorcycle": 0,
            "bus": 0,
            "truck": 0,
            "container_truck": 0,
            "overspeeding_candidates": 0,
            "overloading_candidates": 0,
            "recognized_plates": 0,
            "processing_fps": 0.0,
        }

        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    def control(self, action: str, pixels_per_meter: Optional[float] = None, speed_limit_kmh: Optional[float] = None) -> None:
        if action == "pause":
            self._pause_flag = True
            self.status = "paused"
        elif action == "resume":
            self._pause_flag = False
            if self.status == "paused":
                self.status = "running"
        elif action == "stop":
            self._stop_flag = True
            self.status = "stopped"
        elif action == "restart":
            self._restart_flag = True
            self._pause_flag = False
            self.status = "running"
        elif action == "calibrate":
            if pixels_per_meter is not None:
                self.pixels_per_meter = pixels_per_meter if pixels_per_meter > 0 else None
            if speed_limit_kmh is not None and speed_limit_kmh > 0:
                self.speed_limit_kmh = speed_limit_kmh

    def get_latest_jpeg(self) -> Optional[bytes]:
        with self._lock:
            return self._latest_jpeg

    def get_snapshot(self) -> Dict[str, Any]:
        with self._lock:
            rows = list(self._detections_map.values())[-25:]
            rows.reverse()
            return {
                "session_id": self.session_id,
                "source_type": self.source_type,
                "status": self.status,
                "error": self.error,
                "progress_pct": round(self.progress_pct, 1),
                "fps": self.fps,
                "pixels_per_meter": self.pixels_per_meter,
                "speed_limit_kmh": self.speed_limit_kmh,
                "stats": dict(self._stats),
                "detections": rows,
            }

    def _assess_cargo(self, track: Dict[str, Any]) -> tuple[str, str, str]:
        """Assess visible cargo geometry for trucks; weight requires calibrated sensor."""
        cls_name = track.get("class_name", "")
        if cls_name not in {"truck", "bus"}:
            return "N/A", "N/A", "N/A"
        x1, y1, x2, y2 = track["bbox"]
        w = max(1.0, x2 - x1)
        h = max(1.0, y2 - y1)
        aspect = h / w
        # Heuristic geometric check for tall/protruding cargo
        if aspect > 1.35:
            return "Excessive height/protrusion", "Sensor Required", "Suspected Unsafe Cargo"
        return "Within visual envelope", "Sensor Required", "Unknown / Sensor Required"

    def _run(self) -> None:
        detector = get_detector()
        counter = DirectionalLineCounter()
        screener = PassengerScreener()

        src = int(self.source) if isinstance(self.source, str) and self.source.isdigit() else self.source
        cap = cv2.VideoCapture(src)
        if not cap.isOpened():
            self.status = "error"
            self.error = f"Unable to open video source: {self.source}"
            return

        self.total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
        video_fps = float(cap.get(cv2.CAP_PROP_FPS) or 25.0)
        if video_fps <= 0 or video_fps > 120:
            video_fps = 25.0

        try:
            while not self._stop_flag:
                if self._restart_flag:
                    cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
                    self.frame_index = 0
                    self._prev_positions.clear()
                    self._track_speeds.clear()
                    self._detections_map.clear()
                    counter.reset()
                    self._restart_flag = False

                if self._pause_flag:
                    time.sleep(0.1)
                    continue

                ret, frame = cap.read()
                if not ret:
                    if self.source_type == "recorded":
                        self.status = "completed"
                        self.progress_pct = 100.0
                        break
                    time.sleep(0.05)
                    continue

                self.frame_index += 1
                if self.total_frames > 0:
                    self.progress_pct = min(100.0, (self.frame_index / self.total_frames) * 100.0)

                now_ts = time.time()
                res = detector.detect_and_track(frame, persist=True)
                self.fps = res["fps"]
                tracks = res["tracks"]
                counter.update(tracks)
                moto_candidates = screener.screen_frame(tracks)
                overloaded_motos = {c["track_id"]: c for c in moto_candidates if c.get("track_id") is not None}

                annotated = frame.copy()
                seen_classes_in_frame = {"car": 0, "motorcycle": 0, "bus": 0, "truck": 0, "container_truck": 0}
                overspeed_count = 0
                overload_count = 0

                for tr in tracks:
                    cls_name = tr["class_name"]
                    if cls_name == "person":
                        continue
                    tid = tr["track_id"]
                    x1, y1, x2, y2 = [int(v) for v in tr["bbox"]]
                    bx, by = tr["bottom_center"]

                    # Speed estimation
                    speed_str = "Speed Unavailable"
                    is_overspeed = False
                    if self.pixels_per_meter and tid >= 0:
                        if tid in self._prev_positions:
                            px, py, pts = self._prev_positions[tid]
                            dt = max(now_ts - pts, 1.0 / video_fps)
                            dist_m = math.hypot(bx - px, by - py) / self.pixels_per_meter
                            kmh = (dist_m / dt) * 3.6
                            # Smooth speed
                            prev_s = self._track_speeds.get(tid, kmh)
                            smoothed = round(0.7 * prev_s + 0.3 * min(kmh, 160.0), 1)
                            self._track_speeds[tid] = smoothed
                            speed_str = f"{smoothed} km/h"
                            if smoothed > self.speed_limit_kmh:
                                is_overspeed = True
                                overspeed_count += 1
                        self._prev_positions[tid] = (bx, by, now_ts)

                    cargo_note, weight_str, overload_status = self._assess_cargo(tr)
                    passenger_count = "N/A"
                    if cls_name == "motorcycle" and tid in overloaded_motos:
                        passenger_count = str(overloaded_motos[tid]["associated_riders"])
                        overload_status = "Suspected Unsafe Cargo"
                        overload_count += 1
                    elif overload_status == "Suspected Unsafe Cargo":
                        overload_count += 1

                    # Draw bounding box
                    color = (0, 0, 255) if is_overspeed else ((0, 165, 255) if "Suspected" in overload_status else (34, 197, 94))
                    cv2.rectangle(annotated, (x1, y1), (x2, y2), color, 2)
                    label = f"V{tid:03d} {cls_name} {tr['confidence']:.2f} | {speed_str}"
                    cv2.putText(annotated, label, (x1, max(20, y1 - 8)), cv2.FONT_HERSHEY_SIMPLEX, 0.5, color, 2)

                    if cls_name in seen_classes_in_frame:
                        seen_classes_in_frame[cls_name] += 1

                    if tid >= 0:
                        self._detections_map[tid] = {
                            "vehicle_id": f"V{tid:03d}",
                            "vehicle_type": cls_name.capitalize(),
                            "masked_plate": "Unknown",
                            "speed_kmh": speed_str,
                            "confidence": round(tr["confidence"], 2),
                            "passenger_count": passenger_count,
                            "cargo_assessment": cargo_note,
                            "measured_weight": weight_str,
                            "overloading_status": overload_status,
                            "detection_time": datetime.now(timezone.utc).strftime("%H:%M:%S"),
                        }

                ok, buf = cv2.imencode(".jpg", annotated, [cv2.IMWRITE_JPEG_QUALITY, 80])
                if ok:
                    with self._lock:
                        self._latest_jpeg = buf.tobytes()
                        self._stats = {
                            "total_vehicles": len(self._detections_map),
                            "car": seen_classes_in_frame["car"],
                            "motorcycle": seen_classes_in_frame["motorcycle"],
                            "bus": seen_classes_in_frame["bus"],
                            "truck": seen_classes_in_frame["truck"],
                            "container_truck": seen_classes_in_frame["container_truck"],
                            "overspeeding_candidates": overspeed_count,
                            "overloading_candidates": overload_count,
                            "recognized_plates": 0,
                            "processing_fps": self.fps,
                        }
        finally:
            cap.release()


_sessions: Dict[str, LiveStreamSession] = {}


def start_live_session(
    source: str | int,
    source_type: str,
    pixels_per_meter: Optional[float] = 12.0,
    speed_limit_kmh: float = 60.0,
) -> LiveStreamSession:
    sid = f"live-{uuid.uuid4().hex[:10]}"
    sess = LiveStreamSession(
        session_id=sid,
        source=source,
        source_type=source_type,
        pixels_per_meter=pixels_per_meter,
        speed_limit_kmh=speed_limit_kmh,
    )
    _sessions[sid] = sess
    return sess


def get_live_session(session_id: str) -> Optional[LiveStreamSession]:
    return _sessions.get(session_id)
