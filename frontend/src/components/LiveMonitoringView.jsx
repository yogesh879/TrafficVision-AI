import React, { useEffect, useRef, useState } from 'react';
import {
  Upload,
  Play,
  Pause,
  Square,
  RotateCcw,
  Maximize2,
  Sliders,
} from 'lucide-react';
import api from '../api/client';

const API_BASE_URL = import.meta.env.VITE_API_BASE_URL || 'http://localhost:8000';

function StatusBadge({ status }) {
  const s = (status || '').toLowerCase();
  if (s.includes('within')) {
    return <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-emerald-100 text-emerald-700">{status}</span>;
  }
  if (s.includes('suspected')) {
    return <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-amber-100 text-amber-700">{status}</span>;
  }
  if (s.includes('exceedance')) {
    return <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-red-100 text-red-700">{status}</span>;
  }
  return <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-slate-100 text-slate-600">{status || 'N/A'}</span>;
}

export default function LiveMonitoringView({ cameras, onRefresh }) {
  const [sessionId, setSessionId] = useState(null);
  const [snapshot, setSnapshot] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [error, setError] = useState('');
  const [pxPerMeter, setPxPerMeter] = useState(12);
  const [speedLimit, setSpeedLimit] = useState(60);
  const playerRef = useRef(null);

  const token = localStorage.getItem('tv_token') || '';

  useEffect(() => {
    if (!sessionId) return;
    const interval = setInterval(async () => {
      try {
        const { data } = await api.get(`/videos/session/${sessionId}/status`);
        setSnapshot(data);
      } catch (err) {
        console.error('Status poll failed', err);
      }
    }, 1000);
    return () => clearInterval(interval);
  }, [sessionId]);

  const handleVideoUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setError('');
    const form = new FormData();
    form.append('file', file);
    try {
      const { data } = await api.post('/videos/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setSessionId(data.session_id);
      onRefresh?.();
    } catch (err) {
      setError(err.response?.data?.detail || 'Video upload failed');
    } finally {
      setUploading(false);
    }
  };

  const handleStartCamera = async (camId) => {
    setError('');
    try {
      const { data } = await api.post(`/cameras/${camId}/start`);
      if (data.session_id) {
        setSessionId(data.session_id);
      }
      onRefresh?.();
    } catch (err) {
      setError(err.response?.data?.detail || 'Failed to start camera');
    }
  };

  const handleStopCamera = async (camId) => {
    await api.post(`/cameras/${camId}/stop`);
    if (sessionId) {
      await api.post(`/videos/session/${sessionId}/control`, { action: 'stop' });
    }
    onRefresh?.();
  };

  const sendControl = async (action) => {
    if (!sessionId) return;
    const { data } = await api.post(`/videos/session/${sessionId}/control`, {
      action,
      pixels_per_meter: Number(pxPerMeter),
      speed_limit_kmh: Number(speedLimit),
    });
    setSnapshot(data);
  };

  const toggleFullscreen = () => {
    if (playerRef.current && playerRef.current.requestFullscreen) {
      playerRef.current.requestFullscreen();
    }
  };

  const stats = snapshot?.stats || {};
  const detections = snapshot?.detections || [];

  return (
    <div className="space-y-6">
      {/* Top Controls: Upload & Camera Sources */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex items-center justify-between gap-4">
          <div>
            <h3 className="text-sm font-semibold text-slate-800">Upload Traffic Video</h3>
            <p className="text-xs text-slate-500">MP4, AVI, MOV — auto-starts AI detection & tracking</p>
          </div>
          <label className="inline-flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium rounded-lg cursor-pointer shrink-0">
            <Upload className="w-4 h-4" />
            <span>{uploading ? 'Starting...' : 'Upload & Play'}</span>
            <input type="file" accept=".mp4,.avi,.mov" className="hidden" onChange={handleVideoUpload} disabled={uploading} />
          </label>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-800 mb-2">Authorized Cameras</h3>
          <div className="space-y-2">
            {cameras.map((c) => (
              <div key={c.camera_id} className="flex items-center justify-between text-xs">
                <div>
                  <span className="font-medium text-slate-700">{c.label}</span>
                  <span className="ml-2 text-slate-400">({c.status})</span>
                </div>
                <div className="flex gap-2">
                  <button
                    onClick={() => handleStartCamera(c.camera_id)}
                    className="flex items-center gap-1 px-2.5 py-1 bg-emerald-600 text-white rounded-md hover:bg-emerald-700 cursor-pointer"
                  >
                    <Play className="w-3 h-3" /> Start
                  </button>
                  <button
                    onClick={() => handleStopCamera(c.camera_id)}
                    className="flex items-center gap-1 px-2.5 py-1 bg-slate-600 text-white rounded-md hover:bg-slate-700 cursor-pointer"
                  >
                    <Square className="w-3 h-3" /> Stop
                  </button>
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {error && (
        <div className="p-3 bg-red-50 border border-red-200 text-red-700 text-sm rounded-lg">{error}</div>
      )}

      {/* Main Live Player + Live Statistics */}
      <div className="grid grid-cols-1 xl:grid-cols-3 gap-6">
        <div className="xl:col-span-2 bg-white rounded-xl border border-slate-200 p-4 shadow-sm space-y-3">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <span className="text-sm font-semibold text-slate-800">Live AI Video Feed</span>
              {snapshot && (
                <span className="px-2 py-0.5 rounded-full text-xs font-medium bg-cyan-100 text-cyan-800">
                  {snapshot.status} | {snapshot.fps || 0} FPS
                </span>
              )}
            </div>
            <div className="flex items-center gap-1.5">
              <button onClick={() => sendControl('resume')} className="p-1.5 rounded-md bg-emerald-50 text-emerald-700 hover:bg-emerald-100 cursor-pointer" title="Play / Resume">
                <Play className="w-4 h-4" />
              </button>
              <button onClick={() => sendControl('pause')} className="p-1.5 rounded-md bg-amber-50 text-amber-700 hover:bg-amber-100 cursor-pointer" title="Pause">
                <Pause className="w-4 h-4" />
              </button>
              <button onClick={() => sendControl('stop')} className="p-1.5 rounded-md bg-red-50 text-red-700 hover:bg-red-100 cursor-pointer" title="Stop">
                <Square className="w-4 h-4" />
              </button>
              <button onClick={() => sendControl('restart')} className="p-1.5 rounded-md bg-slate-100 text-slate-700 hover:bg-slate-200 cursor-pointer" title="Restart">
                <RotateCcw className="w-4 h-4" />
              </button>
              <button onClick={toggleFullscreen} className="p-1.5 rounded-md bg-slate-100 text-slate-700 hover:bg-slate-200 cursor-pointer" title="Fullscreen">
                <Maximize2 className="w-4 h-4" />
              </button>
            </div>
          </div>

          <div ref={playerRef} className="w-full aspect-video bg-slate-950 rounded-lg overflow-hidden flex items-center justify-center">
            {sessionId ? (
              <img
                src={`${API_BASE_URL}/videos/stream/${sessionId}?token=${encodeURIComponent(token)}`}
                alt="Live AI Processed Stream"
                className="w-full h-full object-contain"
              />
            ) : (
              <div className="text-slate-400 text-sm">Upload a video or click Start on a camera to begin live AI processing.</div>
            )}
          </div>

          {snapshot && (
            <div className="w-full bg-slate-100 h-2 rounded-full overflow-hidden">
              <div className="bg-blue-600 h-2 transition-all" style={{ width: `${snapshot.progress_pct || 0}%` }} />
            </div>
          )}

          {/* Calibration Bar */}
          <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-100 text-xs">
            <span className="flex items-center gap-1 font-medium text-slate-700">
              <Sliders className="w-3.5 h-3.5" /> Calibration:
            </span>
            <label className="flex items-center gap-1 text-slate-600">
              Px/Meter:
              <input
                type="number"
                value={pxPerMeter}
                onChange={(e) => setPxPerMeter(e.target.value)}
                className="w-16 px-2 py-1 border border-slate-300 rounded"
              />
            </label>
            <label className="flex items-center gap-1 text-slate-600">
              Speed Limit (km/h):
              <input
                type="number"
                value={speedLimit}
                onChange={(e) => setSpeedLimit(e.target.value)}
                className="w-16 px-2 py-1 border border-slate-300 rounded"
              />
            </label>
            <button
              onClick={() => sendControl('calibrate')}
              className="px-3 py-1 bg-slate-800 text-white rounded hover:bg-slate-900 cursor-pointer"
            >
              Apply
            </button>
          </div>
        </div>

        {/* Live Statistics Panel */}
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-800 mb-4">Live Statistics</h3>
          <div className="grid grid-cols-2 gap-3 text-sm">
            {[
              ['Total Vehicles', stats.total_vehicles ?? 0],
              ['Processing FPS', stats.processing_fps ?? 0],
              ['Cars', stats.car ?? 0],
              ['Motorcycles', stats.motorcycle ?? 0],
              ['Buses', stats.bus ?? 0],
              ['Trucks', stats.truck ?? 0],
              ['Container Trucks', stats.container_truck ?? 0],
              ['Overspeeding', stats.overspeeding_candidates ?? 0],
              ['Overloading', stats.overloading_candidates ?? 0],
              ['Plates Recognized', stats.recognized_plates ?? 0],
            ].map(([label, val]) => (
              <div key={label} className="p-3 bg-slate-50 rounded-lg border border-slate-100">
                <div className="text-[11px] text-slate-500 uppercase">{label}</div>
                <div className="text-lg font-bold text-slate-900 mt-0.5">{val}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Live Detection Results Table */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
        <h3 className="text-sm font-semibold text-slate-800 mb-3">Live Detection Results</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 text-slate-500 uppercase">
              <tr>
                <th className="px-3 py-2">Vehicle ID</th>
                <th className="px-3 py-2">Type</th>
                <th className="px-3 py-2">Masked Plate</th>
                <th className="px-3 py-2">Speed</th>
                <th className="px-3 py-2">Confidence</th>
                <th className="px-3 py-2">Passengers</th>
                <th className="px-3 py-2">Cargo Assessment</th>
                <th className="px-3 py-2">Weight</th>
                <th className="px-3 py-2">Overloading Status</th>
                <th className="px-3 py-2">Time</th>
              </tr>
            </thead>
            <tbody>
              {detections.length === 0 ? (
                <tr>
                  <td colSpan={10} className="px-3 py-6 text-center text-slate-400">
                    Waiting for live detections...
                  </td>
                </tr>
              ) : (
                detections.map((d) => (
                  <tr key={d.vehicle_id} className="border-t border-slate-100">
                    <td className="px-3 py-2 font-mono font-semibold text-slate-800">{d.vehicle_id}</td>
                    <td className="px-3 py-2">{d.vehicle_type}</td>
                    <td className="px-3 py-2 font-mono">{d.masked_plate}</td>
                    <td className="px-3 py-2">{d.speed_kmh}</td>
                    <td className="px-3 py-2">{d.confidence}</td>
                    <td className="px-3 py-2">{d.passenger_count}</td>
                    <td className="px-3 py-2">{d.cargo_assessment}</td>
                    <td className="px-3 py-2">{d.measured_weight}</td>
                    <td className="px-3 py-2"><StatusBadge status={d.overloading_status} /></td>
                    <td className="px-3 py-2 text-slate-500">{d.detection_time}</td>
                  </tr>
                ))
              )}
            </tbody>
          </table>
        </div>
      </div>
    </div>
  );
}
