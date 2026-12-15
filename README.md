# TrafficVision AI — Pretrained AI-Powered Intelligent Traffic Monitoring System

**TrafficVision AI** is an end-to-end, India-oriented intelligent traffic monitoring and vehicle safety command center built with **pretrained AI models** (YOLO11, ByteTrack, EasyOCR), **FastAPI**, **MongoDB**, and **React + Vite + Tailwind CSS**.

---

## 1. Key Features


---

### Vehicle Detection, Tracking & Counting
- Real-time detection of **cars, motorcycles, buses, trucks, and persons** using `yolo11n.pt`.
- Multi-object tracking with **ByteTrack** (`bytetrack.yaml`) and session-local temporary tracking IDs (`V001`, `V002`, ...).
- Directional line-crossing counting (**incoming / outgoing**) with hysteresis, minimum track age, and per-session deduplication.

### Live Video Monitoring & Streaming
- Supports **uploaded videos** (`MP4`, `AVI`, `MOV`), **local webcam**, and **authorized RTSP/CCTV** feeds.
- Real-time MJPEG streaming (`/videos/stream/{session_id}`) with bounding boxes, tracking IDs, vehicle classes, confidence scores, and calibrated speed.
- Interactive player controls: **Play/Resume, Pause, Stop, Restart, Fullscreen**, progress bar, and live FPS badge.

### Calibrated Speed Estimation
- Calculates vehicle speed (`km/h`) using OpenCV/ByteTrack ground-point displacement, `pixels_per_meter` calibration, and frame timestamps.
- Highlights overspeeding candidates above a configurable speed limit; displays `Speed Unavailable` when calibration is missing.

### Controlled Number Plate Recognition (ANPR)
- Pretrained **EasyOCR** integration with Indian conventional (`MH12AB1234`) and **BH-series** (`22BH1234AA`) format validation.
- Multi-frame per-track consensus, privacy-preserving masking (`MH******34`), and `Unknown` fallback for unreadable/blurred plates.
- Specialized ANPR detector checkpoint is marked `unavailable` in `models/manifest.json` until a validated checkpoint is configured.

### Vehicle Overloading & Cargo Assessment
- **Motorcycle Passenger Screening**: Uses `yolo11n-pose.pt` / person-vehicle overlap to flag more than 2 reliably associated riders while rejecting nearby pedestrians.
- **Transport Vehicle Cargo Geometry**: Evaluates visible cargo height/protrusion for trucks and buses.
- **Calibrated Weight Verification**: Integrates load-cell / Weigh-in-Motion sensor readings (`POST /sensors/readings`) with measurement uncertainty and idempotency; clearly labels simulated readings and never fabricates weights from camera footage alone.

### Traffic Analytics, Forecasting & Reporting
- Real-time **Overview Command Center** with KPI cards, vehicle distribution doughnut chart, incoming/outgoing traffic flow line chart, transport & violation bar charts, recent safety alerts, and live AI/system health.
- 15-minute traffic forecasting (`RandomForestRegressor` / persistence baseline) and `IsolationForest` anomaly detection.
- Exportable **CSV aggregate reports** (`GET /reports/export`).

---

## 2. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **AI / ML** | Python 3.12, PyTorch, Ultralytics YOLO11 (`yolo11n.pt`, `yolo11n-pose.pt`, `yolo11n-seg.pt`), OpenCV, ByteTrack, EasyOCR, NumPy, Pandas, Scikit-learn, XGBoost |
| **Backend** | FastAPI, Uvicorn, Pydantic, PyJWT, Passlib (bcrypt), WebSockets |
| **Frontend** | React 18, Vite, Tailwind CSS v4, Recharts, Lucide React, Axios, React Router |
| **Database & DevOps** | MongoDB (PyMongo with `mongomock` local dev fallback), Docker, Docker Compose |

---

## 3. Pretrained Model Registry

Models are downloaded and verified into `models/` by `scripts/download_models.py` and tracked in `models/manifest.json`:

| Model ID | Purpose | Status |
| :--- | :--- | :--- |
| `yolo11n` | Vehicle & person detection | Downloaded & Verified |
| `yolo11n-pose` | Human pose estimation for passenger association | Downloaded & Verified |
| `yolo11n-seg` | Object segmentation for cargo geometry aid | Downloaded & Verified |
| `anpr-detector` | Number plate localization | Unavailable (unselected) |
| `helmet-detector` | Motorcycle helmet detection | Unavailable (unselected) |
| `autorickshaw-detector` | Indian auto-rickshaw detection | Unavailable (unselected) |

---

## 4. Role-Based Access Control & Development Credentials

All passwords are hashed with **bcrypt** (`passlib`). Development accounts are seeded automatically by `scripts/seed_users.py` when `SEED_DEMO_USERS=true`:

| Role | Email | Initial Password | Permissions |
| :--- | :--- | :--- | :--- |
| **Administrator** | `admin@trafficvision.local` | `Admin@TV2026!` | Full system, users, cameras, models, sensors, events, analytics, reports |
| **Operator** | `operator@trafficvision.local` | `Operator@TV2026!` | Live monitoring, video upload, camera start/stop, event review |
| **Analyst** | `analyst@trafficvision.local` | `Analyst@TV2026!` | Traffic analytics, forecasting predictions, CSV report export |

> **Security Notice**: Change all default passwords, `JWT_SECRET`, and `SENSOR_API_KEY`, and set `SEED_DEMO_USERS=false` before production deployment.

---

## 5. Project Folder Structure

```text
TrafficVision/
├── ai_engine/
│   ├── counting/line_counter.py        # Directional line-crossing counter
│   ├── detection/detector.py           # YOLO11n + ByteTrack wrapper
│   ├── forecasting/forecaster.py       # RandomForest & IsolationForest
│   ├── ocr/plate_recognizer.py         # EasyOCR + Indian/BH-series validation
│   └── overload/
│       ├── passenger_screener.py       # Motorcycle rider association
│       └── weight_verifier.py          # Calibrated sensor weight verification
├── backend/
│   ├── app/
│   │   ├── auth/security.py            # JWT & bcrypt RBAC
│   │   ├── db/database.py              # MongoDB + indexes + dev fallback
│   │   ├── services/
│   │   │   ├── inference_service.py    # Batch video processing
│   │   │   └── live_stream_service.py  # Live MJPEG & speed/cargo pipeline
│   │   └── main.py                     # FastAPI REST, WebSocket & streaming
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── api/client.js               # Axios + JWT interceptor
│   │   ├── components/
│   │   │   ├── LiveMonitoringView.jsx  # Live player, controls, stats & table
│   │   │   └── OverviewDashboard.jsx   # Smart-city command center overview
│   │   ├── layouts/DashboardLayout.jsx # Navy sidebar & role-based nav
│   │   └── pages/
│   │       ├── DashboardApp.jsx        # Multi-tab dashboard router
│   │       └── LoginPage.jsx           # Authentication UI
│   └── package.json
├── models/                             # Cached YOLO11 weights & manifest.json
├── scripts/
│   ├── download_models.py              # Model downloader & smoke verifier
│   ├── seed_users.py                   # Development DB seeder
│   └── setup.ps1                       # One-command Windows setup
├── tests/
│   └── test_trafficvision.py           # Critical tests (T01-T10) & API RBAC
├── .env.example
├── docker-compose.yml
└── IMPLEMENTATION_STATUS.md
```

---

## 6. Installation & Startup (Windows)

### Option A: One-Command Setup
```powershell
.\scripts\setup.ps1
```

### Option B: Manual Startup

1. **Start Backend (FastAPI + Uvicorn)**:
   ```powershell
   .\.venv\Scripts\uvicorn.exe backend.app.main:app --host 127.0.0.1 --port 8000
   ```
   - API Docs (Swagger): `http://127.0.0.1:8000/docs`
   - Health Check: `http://127.0.0.1:8000/health`

2. **Start Frontend (React + Vite)**:
   ```powershell
   cd frontend
   npm.cmd run dev -- --port 5173
   ```
   - Dashboard: `http://localhost:5173`

---

## 7. Core API Endpoints

- **Auth**: `POST /auth/login`, `GET /auth/me`, `POST /auth/change-password`
- **Users (Admin)**: `GET /users`, `POST /users`, `PATCH /users/{id}`, `DELETE /users/{id}`
- **Cameras**: `GET /cameras`, `POST /cameras`, `POST /cameras/{id}/start`, `POST /cameras/{id}/stop`
- **Live Video & Streaming**: `POST /videos/upload`, `GET /videos/stream/{session_id}`, `POST /videos/session/{session_id}/control`, `GET /videos/session/{session_id}/status`
- **Analytics & Predictions**: `GET /analytics`, `GET /analytics/vehicle-count`, `GET /analytics/congestion`, `GET /predictions/traffic`
- **Events & Review**: `GET /events`, `GET /events/{id}`, `PATCH /events/{id}/review`
- **Models & Sensors**: `GET /models`, `GET /models/status`, `POST /sensors/readings`, `GET /sensors/status`
- **Reports & Health**: `GET /reports/export`, `GET /health`, `WS /ws/traffic`

---

## 8. Testing

Run the automated test suite covering directional counting, hysteresis, reconnect reset, OCR validation/masking, passenger screening, weight verification, and FastAPI RBAC:

```powershell
.\.venv\Scripts\python.exe -m pytest -v tests/test_trafficvision.py
```

Build the frontend production bundle:

```powershell
cd frontend
npm.cmd run build
```

---

## 9. System Architecture & Data Flow

```text
[Authorized Video / Webcam / RTSP]
        │
        ▼
[OpenCV Decoder] ──► [YOLO11n + ByteTrack] ──► [Directional Line Counter]
        │                     │
        │                     ├──► [Calibrated Speed Estimator (km/h)]
        │                     ├──► [Passenger Screener (YOLO11n-pose / Overlap)]
        │                     ├──► [Cargo Geometry Assessor (YOLO11n-seg)]
        │                     └──► [Controlled ANPR (EasyOCR + Indian/BH Regex)]
        │
        ▼
[FastAPI Backend + MJPEG Stream + WebSocket (/ws/traffic)]
        │
        ├──► [MongoDB (9 Collections + Indexes)]
        └──► [React + Vite + Tailwind CSS Command Center]
```

---

## 10. Database Collections & Indexes (`trafficvision_ai`)

| Collection | Purpose | Key Indexes |
| :--- | :--- | :--- |
| `users` | Role-based accounts (`admin`, `operator`, `analyst`) | `email` (unique) |
| `cameras` | Authorized camera/RTSP/webcam sources & calibration | `camera_id` (unique) |
| `sessions` | Video/camera processing sessions | `(camera_id, started_at)` |
| `aggregates` | 5-minute anonymized traffic counts & occupancy | `(camera_id, window_start)` |
| `events` | Safety candidates requiring human review | `(status, created_at)`, `evidence_expires_at` |
| `sensor_readings` | Calibrated load-cell / Weigh-in-Motion observations | `(lane, timestamp, idempotency_key)` (unique) |
| `audit_logs` | Immutable actor/action/target audit trail | `timestamp` |
| `model_registry` | Pretrained model metadata, SHA-256 & status | `model_id` (unique) |
| `configurations` | Retention, masking & sensor simulation settings | `key` |

---

## 11. Environment Variables Reference

| Variable | Description | Default (Local Dev) |
| :--- | :--- | :--- |
| `MONGO_URI` | MongoDB connection string | `mongodb://127.0.0.1:27017/` |
| `MONGO_DB_NAME` | Target database name | `trafficvision_ai` |
| `JWT_SECRET` | HS256 signing secret | Auto-generated in `.env` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | JWT token lifetime | `60` |
| `SEED_DEMO_USERS` | Auto-seed dev accounts on startup | `true` (set `false` in prod) |
| `DEVICE` | Inference device (`auto`, `cpu`, `cuda`) | `auto` |
| `CONFIDENCE_THRESHOLD` | YOLO11 detection threshold | `0.5` |
| `EVIDENCE_RETENTION_HOURS` | Evidence TTL in hours | `24` |
| `MASK_NUMBER_PLATES` | Mask middle characters of plates | `true` |
| `ENABLE_SIMULATED_SENSOR` | Enable labeled simulated weight sensor | `true` |

---

## 12. Docker Compose Deployment

To run the full stack (MongoDB, FastAPI backend, React frontend) with Docker:

```powershell
docker compose up --build -d
```

- Model checkpoints in `./models` are mounted read-only.
- MongoDB data is persisted in the `mongo_data` volume.

---

## 13. Security, Privacy & Limitations

- **No Automated Penalties**: All safety detections (overloading, overspeeding, unsafe cargo) are flagged as `pending_review` candidates and require human operator/admin review.
- **No Owner Lookup**: TrafficVision AI does not perform vehicle owner lookup or cross-camera identity tracking.
- **Physical Weight Sensors**: Visual appearance cannot establish gross vehicle weight. Actual weight exceedance requires calibrated load-cell or Weigh-in-Motion sensors; simulated readings are explicitly labeled.
- **Calibrated Speed**: Speed estimation requires camera calibration (`pixels_per_meter`); uncalibrated feeds display `Speed Unavailable`.
