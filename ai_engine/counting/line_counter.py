"""Directional line-crossing vehicle counter with hysteresis and deduplication."""
from __future__ import annotations

from collections import defaultdict
from typing import Any, Dict, List, Set, Tuple


class DirectionalLineCounter:
    """Counts unique tracks crossing a horizontal line with hysteresis."""

    def __init__(
        self,
        line_y: float = 360.0,
        hysteresis_px: float = 12.0,
        min_track_age: int = 3,
    ) -> None:
        self.line_y = line_y
        self.hysteresis_px = hysteresis_px
        self.min_track_age = min_track_age
        self.track_ages: Dict[int, int] = defaultdict(int)
        self.track_sides: Dict[int, str] = {}
        self.counted_keys: Set[Tuple[int, str]] = set()
        self.counts: Dict[str, int] = {"incoming": 0, "outgoing": 0}
        self.class_counts: Dict[str, Dict[str, int]] = defaultdict(
            lambda: {"incoming": 0, "outgoing": 0}
        )

    def reset(self) -> None:
        """Reset all session-local track states (e.g. on camera reconnect)."""
        self.track_ages.clear()
        self.track_sides.clear()
        self.counted_keys.clear()
        self.counts = {"incoming": 0, "outgoing": 0}
        self.class_counts.clear()

    def _side(self, y: float) -> str | None:
        if y < self.line_y - self.hysteresis_px:
            return "above"
        if y > self.line_y + self.hysteresis_px:
            return "below"
        return None

    def update(self, tracks: List[Dict[str, Any]]) -> Dict[str, Any]:
        """Update counter with current frame tracks and return newly crossed events."""
        new_crossings: List[Dict[str, Any]] = []
        for tr in tracks:
            tid = tr.get("track_id", -1)
            if tid < 0:
                continue
            self.track_ages[tid] += 1
            _, by = tr["bottom_center"]
            side = self._side(by)
            if side is None:
                continue
            prev_side = self.track_sides.get(tid)
            if prev_side is None:
                self.track_sides[tid] = side
                continue
            if prev_side != side and self.track_ages[tid] >= self.min_track_age:
                direction = "incoming" if (prev_side == "above" and side == "below") else "outgoing"
                key = (tid, direction)
                self.track_sides[tid] = side
                if key not in self.counted_keys:
                    self.counted_keys.add(key)
                    cls_name = tr.get("class_name", "unknown")
                    self.counts[direction] += 1
                    self.class_counts[cls_name][direction] += 1
                    new_crossings.append(
                        {"track_id": tid, "class_name": cls_name, "direction": direction}
                    )
        return {
            "counts": dict(self.counts),
            "class_counts": {k: dict(v) for k, v in self.class_counts.items()},
            "new_crossings": new_crossings,
        }
