import React, { useEffect, useState } from 'react';
import {
  Activity,
  AlertTriangle,
  Bell,
  Camera,
  Car,
  CheckCircle2,
  Clock,
  Cpu,
  FileSpreadsheet,
  Gauge,
  RefreshCw,
  Scale,
  ShieldAlert,
  Truck,
  Upload,
  Video,
} from 'lucide-react';
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts';

const PIE_COLORS = ['#2563eb', '#06b6d4', '#10b981', '#f59e0b', '#6366f1', '#ec4899'];

function KpiCard({ title, value, icon: Icon, subtitle, accent = 'text-blue-600 bg-blue-50' }) {
  return (
    <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex items-start justify-between">
      <div>
        <div className="text-xs font-medium text-slate-500">{title}</div>
        <div className="mt-1.5 text-2xl font-bold text-slate-900">{value}</div>
        {subtitle && <div className="mt-1 text-[11px] text-slate-400">{subtitle}</div>}
      </div>
      <div className={`p-2.5 rounded-lg ${accent}`}>
        <Icon className="w-5 h-5" />
      </div>
    </div>
  );
}

function HealthBadge({ status }) {
  const s = (status || '').toLowerCase();
  const cls =
    s === 'active'
      ? 'bg-emerald-100 text-emerald-700'
      : s === 'simulated'
      ? 'bg-cyan-100 text-cyan-700'
      : s === 'unavailable'
      ? 'bg-amber-100 text-amber-700'
      : 'bg-slate-100 text-slate-600';
  return <span className={`px-2 py-0.5 rounded-full text-[11px] font-medium ${cls}`}>{status}</span>;
}

export default function OverviewDashboard({
  user,
  analytics,
  events,
  cameras,
  models,
  sensors,
  health,
  onRefresh,
  onNavigate,
}) {
  const [dateRange, setDateRange] = useState('today');
  const [nowStr, setNowStr] = useState(() => new Date().toLocaleString());

  useEffect(() => {
    const t = setInterval(() => setNowStr(new Date().toLocaleString()), 1000);
    return () => clearInterval(t);
  }, []);

  const classDist = analytics?.class_distribution || {};
  const pieData = Object.entries(classDist).map(([name, value]) => ({ name, value }));

  const recentWindows = (analytics?.recent_windows || []).slice().reverse();
  const flowData = recentWindows.map((w, idx) => ({
    window: w.window_start ? new Date(w.window_start).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }) : `W${idx + 1}`,
    incoming: w.counts?.incoming ?? 0,
    outgoing: w.counts?.outgoing ?? 0,
  }));

  const trucksCount = classDist.truck || 0;
  const containersCount = classDist.container_truck || 0;
  const unsafeCargoCount = events.filter((e) => e.type === 'unsafe_cargo' || e.type === 'passenger_overloading').length;
  const weightExceedCount = events.filter((e) => e.type === 'weight_exceedance').length;

  const transportBarData = [
    { name: 'Trucks', count: trucksCount },
    { name: 'Containers', count: containersCount },
    { name: 'Unsafe Cargo', count: unsafeCargoCount },
    { name: 'Weight Exceed', count: weightExceedCount },
  ];

  const violationTypes = [
    { name: 'Overspeed', count: events.filter((e) => e.type === 'overspeeding').length, color: '#ef4444' },
    { name: 'Passenger', count: events.filter((e) => e.type === 'passenger_overloading').length, color: '#f97316' },
    { name: 'Unsafe Cargo', count: events.filter((e) => e.type === 'unsafe_cargo').length, color: '#f59e0b' },
    { name: 'Weight', count: weightExceedCount, color: '#dc2626' },
    { name: 'Helmet', count: events.filter((e) => e.type === 'helmet').length, color: '#8b5cf6' },
    { name: 'Wrong-Way', count: events.filter((e) => e.type === 'wrong_way').length, color: '#ec4899' },
  ];

  const modelStatus = (id) => {
    const m = models.find((x) => x.model_id === id);
    if (!m) return 'Unavailable';
    return m.loading_status === 'loaded' ? 'Active' : 'Unavailable';
  };

  const systemHealthItems = [
    ['YOLO11 Vehicle Detection', modelStatus('yolo11n')],
    ['ByteTrack Tracking', modelStatus('yolo11n')],
    ['Number Plate Recognition', modelStatus('anpr-detector')],
    ['Speed Estimation', cameras.length > 0 ? 'Active' : 'Inactive'],
    ['Passenger Detection', modelStatus('yolo11n-pose')],
    ['Cargo Assessment', modelStatus('yolo11n-seg')],
    ['Weight Sensor', sensors?.simulated_enabled ? 'Simulated' : 'Inactive'],
    ['FastAPI Backend', health?.status === 'ok' ? 'Active' : 'Inactive'],
    ['MongoDB Database', health?.database ? 'Active' : 'Inactive'],
    ['WebSocket Connection', 'Active'],
  ];

  return (
    <div className="space-y-6">
      {/* 2. Dashboard Header */}
      <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col lg:flex-row lg:items-center justify-between gap-4">
        <div>
          <h1 className="text-xl font-bold text-slate-900">TrafficVision AI – Overview</h1>
          <p className="text-xs text-slate-500 mt-0.5">Intelligent Traffic Monitoring and Vehicle Safety System</p>
        </div>
        <div className="flex flex-wrap items-center gap-3 text-xs">
          <span className="flex items-center gap-1.5 text-slate-500">
            <Clock className="w-3.5 h-3.5" /> {nowStr}
          </span>
          <span
            className={`flex items-center gap-1 px-2.5 py-1 rounded-full font-medium ${
              health?.status === 'ok' ? 'bg-emerald-100 text-emerald-700' : 'bg-red-100 text-red-700'
            }`}
          >
            <CheckCircle2 className="w-3.5 h-3.5" />
            {health?.status === 'ok' ? 'System Online' : 'System Offline'}
          </span>
          <select
            value={dateRange}
            onChange={(e) => setDateRange(e.target.value)}
            className="px-2.5 py-1.5 border border-slate-200 rounded-lg bg-white text-slate-700"
          >
            <option value="today">Today</option>
            <option value="7d">Last 7 Days</option>
            <option value="30d">Last 30 Days</option>
            <option value="custom">Custom Range</option>
          </select>
          <button
            onClick={() => onNavigate('events')}
            className="relative p-2 rounded-lg border border-slate-200 hover:bg-slate-50 cursor-pointer"
            title="Pending Safety Alerts"
          >
            <Bell className="w-4 h-4 text-slate-600" />
            {(analytics?.pending_events ?? 0) > 0 && (
              <span className="absolute -top-1 -right-1 px-1.5 py-0.2 bg-red-600 text-white text-[10px] rounded-full">
                {analytics.pending_events}
              </span>
            )}
          </button>
          <button
            onClick={onRefresh}
            className="flex items-center gap-1.5 px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white font-medium rounded-lg cursor-pointer"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>
      </div>

      {/* 3. Key Statistics Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <KpiCard title="Total Vehicles Detected" value={analytics?.total_vehicles ?? 0} icon={Car} subtitle="Across recorded & live sessions" />
        <KpiCard title="Active Cameras" value={analytics?.active_cameras ?? 0} icon={Camera} subtitle={`${cameras.length} total configured`} accent="text-cyan-600 bg-cyan-50" />
        <KpiCard title="Average Vehicle Speed" value="Calibrated" icon={Gauge} subtitle="Requires active calibrated feed" accent="text-indigo-600 bg-indigo-50" />
        <KpiCard title="Number Plates Recognized" value={0} icon={Activity} subtitle="ANPR checkpoint unselected" accent="text-slate-600 bg-slate-100" />
        <KpiCard title="Total Transport Vehicles" value={trucksCount + containersCount} icon={Truck} subtitle="Trucks & containers" accent="text-amber-600 bg-amber-50" />
        <KpiCard title="Overloading Candidates" value={unsafeCargoCount + weightExceedCount} icon={Scale} subtitle="Pending human review" accent="text-orange-600 bg-orange-50" />
        <KpiCard title="Overspeeding Candidates" value={events.filter((e) => e.type === 'overspeeding').length} icon={AlertTriangle} subtitle="Above configured limit" accent="text-red-600 bg-red-50" />
        <KpiCard title="Pending Event Reviews" value={analytics?.pending_events ?? 0} icon={ShieldAlert} subtitle={`Reviewer: ${user.role}`} accent="text-rose-600 bg-rose-50" />
      </div>

      {/* 12. Quick Action Buttons */}
      <div className="bg-white rounded-xl border border-slate-200 p-4 shadow-sm flex flex-wrap gap-2.5">
        <button onClick={() => onNavigate('live')} className="flex items-center gap-2 px-3.5 py-2 bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium rounded-lg cursor-pointer">
          <Video className="w-4 h-4" /> Start Live Monitoring
        </button>
        <button onClick={() => onNavigate('live')} className="flex items-center gap-2 px-3.5 py-2 bg-slate-800 hover:bg-slate-900 text-white text-xs font-medium rounded-lg cursor-pointer">
          <Upload className="w-4 h-4" /> Upload Traffic Video
        </button>
        <button onClick={() => onNavigate('live')} className="flex items-center gap-2 px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-medium rounded-lg cursor-pointer">
          <Car className="w-4 h-4" /> View Vehicle Detections
        </button>
        <button onClick={() => onNavigate('events')} className="flex items-center gap-2 px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-medium rounded-lg cursor-pointer">
          <Scale className="w-4 h-4" /> Check Overloading
        </button>
        <button onClick={() => onNavigate('events')} className="flex items-center gap-2 px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-medium rounded-lg cursor-pointer">
          <ShieldAlert className="w-4 h-4" /> Review Safety Events
        </button>
        <button onClick={() => onNavigate('reports')} className="flex items-center gap-2 px-3.5 py-2 bg-slate-100 hover:bg-slate-200 text-slate-700 text-xs font-medium rounded-lg cursor-pointer">
          <FileSpreadsheet className="w-4 h-4" /> Generate Traffic Report
        </button>
      </div>

      {/* 4. Live Traffic Monitoring Preview + 5. Vehicle Distribution */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="lg:col-span-2 bg-white rounded-xl border border-slate-200 p-5 shadow-sm flex flex-col justify-between">
          <div className="flex items-center justify-between mb-3">
            <div>
              <h3 className="text-sm font-semibold text-slate-800">Live Traffic Monitoring Preview</h3>
              <p className="text-xs text-slate-500">YOLO11n + ByteTrack + Speed + Cargo Assessment</p>
            </div>
            <button
              onClick={() => onNavigate('live')}
              className="px-3 py-1.5 bg-blue-600 hover:bg-blue-700 text-white text-xs font-medium rounded-lg cursor-pointer"
            >
              View Live Monitoring
            </button>
          </div>
          <div className="aspect-video bg-slate-950 rounded-lg flex flex-col items-center justify-center text-slate-400 text-sm p-6 text-center">
            <Video className="w-10 h-10 text-cyan-500 mb-2 opacity-80" />
            <div>No active live stream in preview.</div>
            <div className="text-xs text-slate-500 mt-1">Click "View Live Monitoring" to upload a video or start an authorized camera.</div>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-800 mb-3">Vehicle Distribution</h3>
          {pieData.length === 0 ? (
            <div className="h-64 flex items-center justify-center text-xs text-slate-400">No vehicle counts recorded yet.</div>
          ) : (
            <div className="h-64">
              <ResponsiveContainer width="100%" height="100%">
                <PieChart>
                  <Pie data={pieData} dataKey="value" nameKey="name" innerRadius={50} outerRadius={80} paddingAngle={3}>
                    {pieData.map((_, idx) => (
                      <Cell key={idx} fill={PIE_COLORS[idx % PIE_COLORS.length]} />
                    ))}
                  </Pie>
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                </PieChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>
      </div>

      {/* 6. Traffic Flow Analytics + 7. Transport Vehicle & Overloading */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-800 mb-3">Traffic Flow Analytics (Incoming vs Outgoing)</h3>
          {flowData.length === 0 ? (
            <div className="h-60 flex items-center justify-center text-xs text-slate-400">No traffic flow windows recorded yet.</div>
          ) : (
            <div className="h-60">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={flowData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                  <XAxis dataKey="window" tick={{ fontSize: 11 }} />
                  <YAxis tick={{ fontSize: 11 }} />
                  <Tooltip />
                  <Legend wrapperStyle={{ fontSize: '12px' }} />
                  <Line type="monotone" dataKey="incoming" stroke="#2563eb" strokeWidth={2} />
                  <Line type="monotone" dataKey="outgoing" stroke="#06b6d4" strokeWidth={2} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-800">Transport Vehicle & Overloading Overview</h3>
            <button onClick={() => onNavigate('events')} className="text-xs text-blue-600 hover:underline cursor-pointer">
              View Overloading Details
            </button>
          </div>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={transportBarData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 11 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" fill="#2563eb" radius={[6, 6, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* 8. Traffic Violations + 10. Recent Safety Alerts + 11. AI Model & System Health */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-6">
        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-800 mb-3">Traffic Violations Overview</h3>
          <div className="h-60">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={violationTypes}>
                <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                <XAxis dataKey="name" tick={{ fontSize: 10 }} />
                <YAxis tick={{ fontSize: 11 }} />
                <Tooltip />
                <Bar dataKey="count" radius={[4, 4, 0, 0]}>
                  {violationTypes.map((v, i) => (
                    <Cell key={i} fill={v.color} />
                  ))}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <div className="flex items-center justify-between mb-3">
            <h3 className="text-sm font-semibold text-slate-800">Recent Safety Alerts</h3>
            <button onClick={() => onNavigate('events')} className="text-xs text-blue-600 hover:underline cursor-pointer">
              View Details
            </button>
          </div>
          {events.length === 0 ? (
            <div className="text-xs text-slate-400 py-10 text-center">No safety alerts recorded.</div>
          ) : (
            <div className="space-y-2.5 max-h-60 overflow-y-auto">
              {events.slice(0, 6).map((ev) => (
                <div key={ev.event_id} className="p-2.5 rounded-lg border border-slate-100 bg-slate-50 flex items-center justify-between gap-2">
                  <div>
                    <div className="text-xs font-semibold text-slate-800">{ev.type}</div>
                    <div className="text-[11px] text-slate-500">Track: {ev.temporary_track_id ?? 'N/A'} | Conf: {ev.confidence ?? 'N/A'}</div>
                  </div>
                  <span
                    className={`px-2 py-0.5 rounded-full text-[10px] font-medium ${
                      ev.type === 'weight_exceedance'
                        ? 'bg-red-100 text-red-700'
                        : ev.status === 'pending_review'
                        ? 'bg-amber-100 text-amber-700'
                        : 'bg-slate-200 text-slate-700'
                    }`}
                  >
                    {ev.status}
                  </span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white rounded-xl border border-slate-200 p-5 shadow-sm">
          <h3 className="text-sm font-semibold text-slate-800 mb-3 flex items-center gap-1.5">
            <Cpu className="w-4 h-4 text-blue-600" /> AI Model & System Health
          </h3>
          <div className="space-y-2 max-h-60 overflow-y-auto">
            {systemHealthItems.map(([name, st]) => (
              <div key={name} className="flex items-center justify-between text-xs py-1 border-b border-slate-100 last:border-0">
                <span className="text-slate-700">{name}</span>
                <HealthBadge status={st} />
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
