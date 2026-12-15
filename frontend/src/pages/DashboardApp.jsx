import React, { useEffect, useState } from 'react';
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from 'recharts';
import {
  Upload,
  Play,
  Square,
  CheckCircle,
  XCircle,
  HelpCircle,
  Download,
  RefreshCw,
} from 'lucide-react';
import api from '../api/client';
import LiveMonitoringView from '../components/LiveMonitoringView';
import OverviewDashboard from '../components/OverviewDashboard';

function StatCard({ title, value, subtitle }) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
      <div className="text-xs font-medium text-slate-500 uppercase tracking-wider">{title}</div>
      <div className="mt-2 text-2xl font-bold text-slate-900">{value}</div>
      {subtitle && <div className="mt-1 text-xs text-slate-500">{subtitle}</div>}
    </div>
  );
}

export default function DashboardApp({ user, activeTab, onNavigate }) {
  const [analytics, setAnalytics] = useState(null);
  const [events, setEvents] = useState([]);
  const [cameras, setCameras] = useState([]);
  const [models, setModels] = useState([]);
  const [sensors, setSensors] = useState(null);
  const [usersList, setUsersList] = useState([]);
  const [prediction, setPrediction] = useState(null);
  const [health, setHealth] = useState(null);
  const [uploadResult, setUploadResult] = useState(null);
  const [uploading, setUploading] = useState(false);
  const [loading, setLoading] = useState(false);

  const loadData = async () => {
    setLoading(true);
    try {
      const [anRes, evRes, camRes, modRes, senRes, predRes, healthRes] = await Promise.all([
        api.get('/analytics'),
        api.get('/events'),
        api.get('/cameras'),
        api.get('/models'),
        api.get('/sensors/status'),
        api.get('/predictions/traffic'),
        api.get('/health'),
      ]);
      setAnalytics(anRes.data);
      setEvents(evRes.data);
      setCameras(camRes.data);
      setModels(modRes.data);
      setSensors(senRes.data);
      setPrediction(predRes.data);
      setHealth(healthRes.data);
      if (user.role === 'admin') {
        const uRes = await api.get('/users');
        setUsersList(uRes.data);
      }
    } catch (err) {
      console.error('Failed to load dashboard data', err);
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    loadData();
  }, [activeTab]);

  const handleVideoUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploading(true);
    setUploadResult(null);
    const form = new FormData();
    form.append('file', file);
    try {
      const { data } = await api.post('/videos/upload', form, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      setUploadResult(data);
      loadData();
    } catch (err) {
      setUploadResult({ error: err.response?.data?.detail || 'Upload failed' });
    } finally {
      setUploading(false);
    }
  };

  const handleCameraToggle = async (camId, action) => {
    await api.post(`/cameras/${camId}/${action}`);
    loadData();
  };

  const handleReview = async (eventId, decision) => {
    await api.patch(`/events/${eventId}/review`, {
      decision,
      reason: `Reviewed by ${user.email}`,
    });
    loadData();
  };

  const handleExportCsv = async () => {
    const res = await api.get('/reports/export', { responseType: 'blob' });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const a = document.createElement('a');
    a.href = url;
    a.download = 'trafficvision_aggregates.csv';
    a.click();
  };

  if (loading && !analytics) {
    return <div className="text-sm text-slate-500">Loading TrafficVision AI data...</div>;
  }

  const classChartData = Object.entries(analytics?.class_distribution || {}).map(([name, count]) => ({
    name,
    count,
  }));

  if (activeTab === 'overview') {
    return (
      <OverviewDashboard
        user={user}
        analytics={analytics}
        events={events}
        cameras={cameras}
        models={models}
        sensors={sensors}
        health={health}
        onRefresh={loadData}
        onNavigate={onNavigate}
      />
    );
  }

  if (activeTab === 'analytics') {
    return (
      <div className="space-y-6">
        <div className="flex justify-end">
          <button
            onClick={loadData}
            className="flex items-center gap-1.5 px-3 py-1.5 text-xs font-medium bg-white border border-slate-200 rounded-lg hover:bg-slate-50 cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          <StatCard title="Total Vehicles" value={analytics?.total_vehicles ?? 0} subtitle="Counted across sessions" />
          <StatCard title="Active Cameras" value={analytics?.active_cameras ?? 0} subtitle={`${cameras.length} configured`} />
          <StatCard title="Pending Reviews" value={analytics?.pending_events ?? 0} subtitle="Require human review" />
          <StatCard
            title="AI Processing FPS"
            value={analytics?.avg_fps ?? 0}
            subtitle={`Congestion: ${analytics?.congestion_index ?? 0}`}
          />
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <h3 className="text-sm font-semibold text-slate-800 mb-4">Vehicle Class Distribution</h3>
            {classChartData.length === 0 ? (
              <div className="h-56 flex items-center justify-center text-sm text-slate-400">
                No vehicle counts recorded yet. Upload a video in Live Monitoring.
              </div>
            ) : (
              <div className="h-56">
                <ResponsiveContainer width="100%" height="100%">
                  <BarChart data={classChartData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                    <XAxis dataKey="name" tick={{ fontSize: 12 }} />
                    <YAxis tick={{ fontSize: 12 }} />
                    <Tooltip />
                    <Bar dataKey="count" fill="#2563eb" radius={[6, 6, 0, 0]} />
                  </BarChart>
                </ResponsiveContainer>
              </div>
            )}
          </div>

          <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
            <h3 className="text-sm font-semibold text-slate-800 mb-4">Model & Sensor Health</h3>
            <div className="space-y-2.5">
              {models.map((m) => (
                <div key={m.model_id} className="flex items-center justify-between text-sm py-1.5 border-b border-slate-100 last:border-0">
                  <span className="font-medium text-slate-700">{m.model_id}</span>
                  <span
                    className={`px-2 py-0.5 rounded-full text-xs font-medium ${
                      m.loading_status === 'loaded'
                        ? 'bg-emerald-100 text-emerald-700'
                        : 'bg-amber-100 text-amber-700'
                    }`}
                  >
                    {m.loading_status}
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      </div>
    );
  }

  if (activeTab === 'live') {
    return <LiveMonitoringView cameras={cameras} onRefresh={loadData} />;
  }

  if (activeTab === 'events') {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-800 mb-4">Safety Event Review Queue</h3>
        {events.length === 0 ? (
          <div className="text-sm text-slate-500">No events in queue.</div>
        ) : (
          <div className="space-y-3">
            {events.map((ev) => (
              <div key={ev.event_id} className="p-4 border border-slate-200 rounded-lg flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                <div>
                  <div className="font-semibold text-sm text-slate-800">
                    {ev.type} <span className="text-xs font-normal text-slate-500">({ev.event_id})</span>
                  </div>
                  <div className="text-xs text-slate-600 mt-0.5">{ev.reason}</div>
                  <div className="text-xs text-slate-400 mt-1">Status: {ev.status}</div>
                </div>
                {ev.status === 'pending_review' && (
                  <div className="flex gap-2">
                    <button
                      onClick={() => handleReview(ev.event_id, 'confirmed')}
                      className="flex items-center gap-1 px-3 py-1.5 bg-emerald-600 text-white text-xs rounded-lg cursor-pointer"
                    >
                      <CheckCircle className="w-3.5 h-3.5" /> Confirm
                    </button>
                    <button
                      onClick={() => handleReview(ev.event_id, 'dismissed')}
                      className="flex items-center gap-1 px-3 py-1.5 bg-red-600 text-white text-xs rounded-lg cursor-pointer"
                    >
                      <XCircle className="w-3.5 h-3.5" /> Dismiss
                    </button>
                    <button
                      onClick={() => handleReview(ev.event_id, 'inconclusive')}
                      className="flex items-center gap-1 px-3 py-1.5 bg-amber-500 text-white text-xs rounded-lg cursor-pointer"
                    >
                      <HelpCircle className="w-3.5 h-3.5" /> Inconclusive
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    );
  }

  if (activeTab === 'prediction') {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm space-y-3">
        <h3 className="text-base font-semibold text-slate-800">15-Minute Traffic Forecast</h3>
        <div className="text-sm text-slate-600">Model: <span className="font-medium">{prediction?.model}</span></div>
        <div className="text-sm text-slate-600">
          Predicted next 3 windows (5-min): <span className="font-mono font-semibold">{JSON.stringify(prediction?.predictions || [])}</span>
        </div>
        <div className="text-sm text-slate-600">Anomalies detected: {prediction?.anomalies_detected ?? 0}</div>
        {prediction?.note && <div className="text-xs text-amber-600">{prediction.note}</div>}
      </div>
    );
  }

  if (activeTab === 'reports') {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-800 mb-2">Aggregate Traffic Reports</h3>
        <p className="text-xs text-slate-500 mb-4">Export anonymized 5-minute aggregate traffic windows as CSV.</p>
        <button
          onClick={handleExportCsv}
          className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-700 text-white text-sm font-medium rounded-lg cursor-pointer"
        >
          <Download className="w-4 h-4" /> Download Aggregate CSV
        </button>
      </div>
    );
  }

  if (activeTab === 'models') {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-800 mb-4">Pretrained Model Registry</h3>
        <div className="overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="text-xs text-slate-500 uppercase bg-slate-50">
              <tr>
                <th className="px-4 py-2">Model ID</th>
                <th className="px-4 py-2">Purpose</th>
                <th className="px-4 py-2">Status</th>
                <th className="px-4 py-2">Device</th>
                <th className="px-4 py-2">Latency</th>
              </tr>
            </thead>
            <tbody>
              {models.map((m) => (
                <tr key={m.model_id} className="border-t border-slate-100">
                  <td className="px-4 py-2.5 font-medium">{m.model_id}</td>
                  <td className="px-4 py-2.5 text-slate-600">{m.purpose}</td>
                  <td className="px-4 py-2.5">{m.loading_status}</td>
                  <td className="px-4 py-2.5">{m.device}</td>
                  <td className="px-4 py-2.5">{m.inference_latency_ms ? `${m.inference_latency_ms} ms` : 'N/A'}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>
    );
  }

  if (activeTab === 'users') {
    return (
      <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm">
        <h3 className="text-base font-semibold text-slate-800 mb-4">User Management</h3>
        <div className="space-y-2">
          {usersList.map((u) => (
            <div key={u.user_id} className="flex items-center justify-between p-3 border border-slate-200 rounded-lg text-sm">
              <div>
                <div className="font-medium text-slate-800">{u.name}</div>
                <div className="text-xs text-slate-500">{u.email}</div>
              </div>
              <span className="px-2.5 py-0.5 rounded-full text-xs font-medium bg-blue-100 text-blue-700 uppercase">
                {u.role}
              </span>
            </div>
          ))}
        </div>
      </div>
    );
  }

  return (
    <div className="bg-white rounded-xl border border-slate-200 p-6 shadow-sm text-sm text-slate-600">
      <div className="font-semibold text-slate-800 mb-1">System Configuration</div>
      <div>Simulated Sensor Enabled: {String(sensors?.simulated_enabled ?? true)}</div>
      <div>Cameras Configured: {cameras.length}</div>
    </div>
  );
}
