"""Download official pretrained YOLO11 models into models/ and verify inference."""
import hashlib
import json
import os
import time
from pathlib import Path

import numpy as np
import torch
from ultralytics import YOLO

MODEL_DIR = Path(os.getenv("MODEL_DIR", "./models"))
MODEL_DIR.mkdir(parents=True, exist_ok=True)

CORE_MODELS = [
    {
        "model_id": "yolo11n",
        "filename": "yolo11n.pt",
        "purpose": "Vehicle and person detection",
        "source_url": "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n.pt",
        "license": "AGPL-3.0 / Ultralytics Enterprise",
        "version": "11n",
        "supported_classes": ["person", "car", "motorcycle", "bus", "truck"],
    },
    {
        "model_id": "yolo11n-pose",
        "filename": "yolo11n-pose.pt",
        "purpose": "Human pose estimation for passenger association",
        "source_url": "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n-pose.pt",
        "license": "AGPL-3.0 / Ultralytics Enterprise",
        "version": "11n-pose",
        "supported_classes": ["person_keypoints"],
    },
    {
        "model_id": "yolo11n-seg",
        "filename": "yolo11n-seg.pt",
        "purpose": "Object segmentation for cargo geometry aid",
        "source_url": "https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n-seg.pt",
        "license": "AGPL-3.0 / Ultralytics Enterprise",
        "version": "11n-seg",
        "supported_classes": ["coco_masks"],
    },
]

SPECIALIZED_MODELS = [
    {
        "model_id": "anpr-detector",
        "filename": os.getenv("ANPR_MODEL_PATH", ""),
        "purpose": "Number plate localization",
        "source_url": "unselected",
        "license": "unverified",
        "version": "none",
        "supported_classes": ["license_plate"],
        "download_status": "unavailable",
        "loading_status": "unavailable",
        "validation_status": "unselected",
    },
    {
        "model_id": "helmet-detector",
        "filename": os.getenv("HELMET_MODEL_PATH", ""),
        "purpose": "Motorcycle helmet detection",
        "source_url": "unselected",
        "license": "unverified",
        "version": "none",
        "supported_classes": ["helmet", "no_helmet"],
        "download_status": "unavailable",
        "loading_status": "unavailable",
        "validation_status": "unselected",
    },
    {
        "model_id": "autorickshaw-detector",
        "filename": os.getenv("AUTORICKSHAW_MODEL_PATH", ""),
        "purpose": "Indian auto-rickshaw detection",
        "source_url": "unselected",
        "license": "unverified",
        "version": "none",
        "supported_classes": ["auto_rickshaw"],
        "download_status": "unavailable",
        "loading_status": "unavailable",
        "validation_status": "unselected",
    },
]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            h.update(chunk)
    return h.hexdigest()


def main() -> None:
    device = "cuda" if torch.cuda.is_available() else "cpu"
    print(f"Using device: {device}")
    dummy_img = np.zeros((640, 640, 3), dtype=np.uint8)
    manifest = []

    for spec in CORE_MODELS:
        target = MODEL_DIR / spec["filename"]
        print(f"Loading/downloading {spec['filename']} -> {target} ...")
        model = YOLO(str(target))
        t0 = time.perf_counter()
        _ = model.predict(dummy_img, imgsz=640, device=device, verbose=False)
        latency_ms = round((time.perf_counter() - t0) * 1000, 2)
        checksum = sha256_file(target) if target.exists() else "missing"
        entry = {
            **spec,
            "path": str(target),
            "sha256": checksum,
            "download_status": "downloaded" if target.exists() else "missing",
            "loading_status": "loaded",
            "device": device,
            "confidence_threshold": 0.5,
            "validation_status": "verified_smoke",
            "inference_latency_ms": latency_ms,
        }
        manifest.append(entry)
        print(f"  OK: {spec['filename']} | sha256={checksum[:12]}... | latency={latency_ms}ms")

    for spec in SPECIALIZED_MODELS:
        manifest.append({
            **spec,
            "path": spec["filename"] or None,
            "sha256": None,
            "device": device,
            "confidence_threshold": 0.5,
            "inference_latency_ms": None,
        })

    manifest_path = MODEL_DIR / "manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Saved model manifest to {manifest_path}")


if __name__ == "__main__":
    main()
