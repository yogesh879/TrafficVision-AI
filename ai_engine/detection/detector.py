"""Vehicle and person detection + ByteTrack tracking using pretrained YOLO11."""
from __future__ import annotations

import os
import time
from pathlib import Path
from typing import Any, Dict, List, Optional

import numpy as np
import torch
from ultralytics import YOLO

COCO_TRAFFIC_CLASSES = {
    0: "person",
    2: "car",
    3: "motorcycle",
    5: "bus",
    7: "truck",
}


class TrafficDetector:
    """Wraps pretrained YOLO11n + ByteTrack with automatic CPU/GPU selection."""

    def __init__(
        self,
        model_path: Optional[str] = None,
        tracker_config: str = "bytetrack.yaml",
        conf_threshold: float = 0.5,
        imgsz: int = 640,
        device: str = "auto",
    ) -> None:
        model_dir = Path(os.getenv("MODEL_DIR", "./models"))
        self.model_path = Path(model_path or (model_dir / os.getenv("VEHICLE_MODEL", "yolo11n.pt")))
        self.tracker_config = tracker_config
        self.conf_threshold = conf_threshold
        self.imgsz = imgsz
        self.device = ("cuda" if torch.cuda.is_available() else "cpu") if device == "auto" else device
        self.model = YOLO(str(self.model_path))

    def detect_and_track(
        self, frame: np.ndarray, persist: bool = True
    ) -> Dict[str, Any]:
        """Run YOLO11n + ByteTrack on a single BGR frame."""
        t0 = time.perf_counter()
        results = self.model.track(
            source=frame,
            persist=persist,
            tracker=self.tracker_config,
            classes=list(COCO_TRAFFIC_CLASSES.keys()),
            conf=self.conf_threshold,
            imgsz=self.imgsz,
            device=self.device,
            verbose=False,
        )
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        tracks: List[Dict[str, Any]] = []
        if results and results[0].boxes is not None:
            boxes = results[0].boxes
            xyxy = boxes.xyxy.cpu().numpy()
            confs = boxes.conf.cpu().numpy()
            clss = boxes.cls.cpu().numpy().astype(int)
            ids = (
                boxes.id.cpu().numpy().astype(int)
                if boxes.id is not None
                else [-1] * len(xyxy)
            )
            for box, conf, cls_id, track_id in zip(xyxy, confs, clss, ids):
                x1, y1, x2, y2 = [float(v) for v in box]
                tracks.append(
                    {
                        "track_id": int(track_id),
                        "class_id": int(cls_id),
                        "class_name": COCO_TRAFFIC_CLASSES.get(int(cls_id), "unknown"),
                        "confidence": round(float(conf), 4),
                        "bbox": [round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1)],
                        "bottom_center": [round((x1 + x2) / 2.0, 1), round(y2, 1)],
                    }
                )
        return {
            "tracks": tracks,
            "latency_ms": latency_ms,
            "fps": round(1000.0 / max(latency_ms, 1.0), 2),
            "device": self.device,
        }
