"""Visible passenger overloading screening for motorcycles using overlap & pose."""
from __future__ import annotations

from typing import Any, Dict, List


def _iou(box_a: List[float], box_b: List[float]) -> float:
    ax1, ay1, ax2, ay2 = box_a
    bx1, by1, bx2, by2 = box_b
    ix1, iy1 = max(ax1, bx1), max(ay1, by1)
    ix2, iy2 = min(ax2, bx2), min(ay2, by2)
    inter = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
    if inter <= 0:
        return 0.0
    area_a = max(1.0, (ax2 - ax1) * (ay2 - ay1))
    area_b = max(1.0, (bx2 - bx1) * (by2 - by1))
    return inter / (area_a + area_b - inter)


class PassengerScreener:
    """Associates visible person detections with motorcycles while rejecting pedestrians."""

    def __init__(self, min_overlap: float = 0.08, max_motorcycle_occupants: int = 2) -> None:
        self.min_overlap = min_overlap
        self.max_motorcycle_occupants = max_motorcycle_occupants

    def screen_frame(
        self, tracks: List[Dict[str, Any]], occluded: bool = False
    ) -> List[Dict[str, Any]]:
        """Return overloading candidate assessments for motorcycle tracks."""
        if occluded:
            return [{"status": "unknown", "reason": "occlusion"}]

        motorcycles = [t for t in tracks if t.get("class_name") == "motorcycle"]
        persons = [t for t in tracks if t.get("class_name") == "person"]

        candidates: List[Dict[str, Any]] = []
        for moto in motorcycles:
            mx1, my1, mx2, my2 = moto["bbox"]
            # Expand motorcycle box slightly upward to capture seated riders
            rider_zone = [mx1 - 10, max(0.0, my1 - 40), mx2 + 10, my2]
            associated_riders = []
            for p in persons:
                px1, py1, px2, py2 = p["bbox"]
                # Reject pedestrians whose feet are far below the motorcycle base
                if py2 > my2 + 25:
                    continue
                if _iou(rider_zone, p["bbox"]) >= self.min_overlap:
                    associated_riders.append(p)

            count = len(associated_riders)
            if count > self.max_motorcycle_occupants:
                candidates.append(
                    {
                        "track_id": moto.get("track_id"),
                        "vehicle_class": "motorcycle",
                        "associated_riders": count,
                        "status": "candidate",
                        "requires_human_review": True,
                        "reason": f"{count} visible riders associated (limit {self.max_motorcycle_occupants})",
                    }
                )
        return candidates
