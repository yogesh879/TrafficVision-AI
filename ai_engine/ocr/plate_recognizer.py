"""Controlled number plate OCR with Indian & BH-series validation and masking."""
from __future__ import annotations

import re
from collections import Counter, defaultdict
from typing import Dict, Optional, Tuple

import cv2
import numpy as np

# Conventional Indian plate: e.g., MH12AB1234 or DL1CAB1234
INDIAN_PLATE_RE = re.compile(r"^[A-Z]{2}[0-9]{1,2}[A-Z]{1,3}[0-9]{4}$")
# BH-series plate: e.g., 22BH1234AA
BH_SERIES_RE = re.compile(r"^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$")


def normalize_plate_text(raw: str) -> str:
    """Normalize uppercase alphanumeric characters without forcing ambiguous chars."""
    return re.sub(r"[^A-Z0-9]", "", raw.upper())


def is_valid_indian_plate(text: str) -> bool:
    return bool(INDIAN_PLATE_RE.match(text) or BH_SERIES_RE.match(text))


def mask_plate_text(text: str) -> str:
    """Mask middle characters for privacy-preserving display."""
    if text == "unknown" or len(text) < 4:
        return "unknown"
    return f"{text[:2]}{'*' * (len(text) - 4)}{text[-2:]}"


class ControlledPlateRecognizer:
    """Runs EasyOCR on pre-cropped plate images with per-track consensus."""

    def __init__(self, use_gpu: bool = False, min_ocr_conf: float = 0.45) -> None:
        self.min_ocr_conf = min_ocr_conf
        self._reader = None
        self._use_gpu = use_gpu
        self.track_candidates: Dict[int, Counter] = defaultdict(Counter)

    def _get_reader(self):
        if self._reader is None:
            import easyocr

            self._reader = easyocr.Reader(["en"], gpu=self._use_gpu, verbose=False)
        return self._reader

    def recognize_crop(
        self, plate_crop: np.ndarray, track_id: Optional[int] = None, mask: bool = True
    ) -> Dict[str, object]:
        """Recognize text from a pre-cropped plate image."""
        if plate_crop is None or plate_crop.size == 0:
            return {"plate": "unknown", "raw_valid": False, "ocr_confidence": 0.0}

        gray = cv2.cvtColor(plate_crop, cv2.COLOR_BGR2GRAY) if len(plate_crop.shape) == 3 else plate_crop
        norm = cv2.normalize(gray, None, 0, 255, cv2.NORM_MINMAX)

        reader = self._get_reader()
        results = reader.readtext(norm, detail=1)
        if not results:
            return {"plate": "unknown", "raw_valid": False, "ocr_confidence": 0.0}

        best_text, best_conf = "", 0.0
        for _, txt, conf in results:
            cleaned = normalize_plate_text(txt)
            if conf > best_conf and cleaned:
                best_text, best_conf = cleaned, float(conf)

        if best_conf < self.min_ocr_conf or not is_valid_indian_plate(best_text):
            return {
                "plate": "unknown",
                "raw_valid": False,
                "ocr_confidence": round(best_conf, 4),
            }

        if track_id is not None:
            self.track_candidates[track_id][best_text] += 1
            best_text = self.track_candidates[track_id].most_common(1)[0][0]

        return {
            "plate": mask_plate_text(best_text) if mask else best_text,
            "raw_valid": True,
            "ocr_confidence": round(best_conf, 4),
        }
