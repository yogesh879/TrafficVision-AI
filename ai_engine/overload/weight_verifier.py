"""Calibrated weight sensor verification for cargo overloading."""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, Optional


def verify_weight_reading(
    reading: Optional[Dict[str, Any]],
    expected_lane: str,
    event_time: datetime,
    permitted_kg: Optional[float],
    max_staleness_sec: float = 10.0,
) -> Dict[str, Any]:
    """Compare measured sensor weight against permitted limit and uncertainty."""
    if not reading or permitted_kg is None:
        return {"status": "unknown", "reason": "missing_sensor_or_limit"}

    if reading.get("lane") != expected_lane:
        return {"status": "unknown", "reason": "ambiguous_lane_mismatch"}

    if reading.get("quality") in {"stale", "fault", "uncalibrated"}:
        return {"status": "unknown", "reason": f"sensor_quality_{reading.get('quality')}"}

    ts = reading.get("timestamp")
    if isinstance(ts, str):
        ts = datetime.fromisoformat(ts.replace("Z", "+00:00"))
    if ts is None:
        return {"status": "unknown", "reason": "missing_timestamp"}
    if ts.tzinfo is None:
        ts = ts.replace(tzinfo=timezone.utc)
    if event_time.tzinfo is None:
        event_time = event_time.replace(tzinfo=timezone.utc)

    if abs((event_time - ts).total_seconds()) > max_staleness_sec:
        return {"status": "unknown", "reason": "stale_sensor_reading"}

    measured = float(reading.get("weight_kg", 0.0))
    uncertainty = float(reading.get("uncertainty_kg", 0.0))
    excess = measured - permitted_kg
    is_simulated = bool(reading.get("simulated", False))

    if excess > uncertainty:
        return {
            "status": "candidate",
            "measured_kg": measured,
            "permitted_kg": permitted_kg,
            "uncertainty_kg": uncertainty,
            "excess_kg": round(excess, 2),
            "simulated": is_simulated,
            "requires_human_review": True,
        }
    return {
        "status": "compliant",
        "measured_kg": measured,
        "permitted_kg": permitted_kg,
        "uncertainty_kg": uncertainty,
        "excess_kg": round(max(0.0, excess), 2),
        "simulated": is_simulated,
    }
