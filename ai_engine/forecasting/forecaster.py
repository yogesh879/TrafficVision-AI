"""Traffic forecasting (RandomForest / persistence) and IsolationForest anomaly detection."""
from __future__ import annotations

from typing import Any, Dict, List

import numpy as np
from sklearn.ensemble import IsolationForest, RandomForestRegressor


def forecast_traffic(history_counts: List[float], horizon_steps: int = 3) -> Dict[str, Any]:
    """Forecast next 15-minute traffic (3 x 5-min steps) from historical aggregate counts."""
    if len(history_counts) < 6:
        last_val = float(history_counts[-1]) if history_counts else 0.0
        return {
            "model": "persistence_baseline",
            "predictions": [round(last_val, 1)] * horizon_steps,
            "note": "Insufficient historical windows (<6); using persistence baseline.",
        }

    arr = np.asarray(history_counts, dtype=float)
    X, y = [], []
    for i in range(3, len(arr)):
        X.append(arr[i - 3 : i])
        y.append(arr[i])
    X_arr, y_arr = np.array(X), np.array(y)

    model = RandomForestRegressor(n_estimators=50, random_state=42)
    model.fit(X_arr, y_arr)

    window = list(arr[-3:])
    preds: List[float] = []
    for _ in range(horizon_steps):
        nxt = float(model.predict([window[-3:]])[0])
        preds.append(round(max(0.0, nxt), 1))
        window.append(nxt)

    return {
        "model": "RandomForestRegressor",
        "predictions": preds,
        "horizon_minutes": horizon_steps * 5,
    }


def detect_anomalies(feature_rows: List[List[float]]) -> List[bool]:
    """Flag unusual aggregate traffic patterns using IsolationForest."""
    if len(feature_rows) < 5:
        return [False] * len(feature_rows)
    iso = IsolationForest(contamination=0.1, random_state=42)
    preds = iso.fit_predict(np.asarray(feature_rows, dtype=float))
    return [bool(p == -1) for p in preds]
