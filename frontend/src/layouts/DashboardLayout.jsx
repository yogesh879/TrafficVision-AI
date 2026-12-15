import React, { useState } from 'react';
import {
  Activity,
  BarChart3,
  Camera,
  CheckSquare,
  Cpu,
  FileSpreadsheet,
  Gauge,
  LogOut,
  Menu,
  Scale,
  Settings,
  TrendingUp,
  Users,
  Video,
  X,
} from 'lucide-react';

const NAV_ITEMS = [
  { id: 'overview', label: 'Overview', icon: Activity, roles: ['admin', 'operator', 'analyst'] },
  { id: 'live', label: 'Live Monitoring', icon: Video, roles: ['admin', 'operator'] },
  { id: 'events', label: 'Event Review', icon: CheckSquare, roles: ['admin', 'operator'] },
  { id: 'analytics', label: 'Traffic Analytics', icon: BarChart3, roles: ['admin', 'analyst'] },
  { id: 'prediction', label: 'Traffic Prediction', icon: TrendingUp, roles: ['admin', 'analyst'] },
  { id: 'reports', label: 'Reports', icon: FileSpreadsheet, roles: ['admin', 'analyst'] },
  { id: 'cameras', label: 'Camera Management', icon: Camera, roles: ['admin'] },
  { id: 'sensors', label: 'Sensor Management', icon: Scale, roles: ['admin'] },
  { id: 'models', label: 'Model Management', icon: Cpu, roles: ['admin'] },
  { id: 'users', label: 'User Management', icon: Users, roles: ['admin'] },
  { id: 'settings', label: 'Settings', icon: Settings, roles: ['admin', 'operator', 'analyst'] },
];

export default function DashboardLayout({ user, activeTab, setActiveTab, onLogout, children }) {
  const [mobileOpen, setMobileOpen] = useState(false);
  const visibleItems = NAV_ITEMS.filter((item) => item.roles.includes(user.role));

  const SidebarContent = () => (
    <div className="flex flex-col h-full bg-slate-950 text-slate-200 w-64">
      <div className="px-5 py-5 border-b border-slate-800 flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="p-2 bg-cyan-500/15 rounded-lg text-cyan-400">
            <Gauge className="w-5 h-5" />
          </div>
          <div>
            <div className="font-bold text-white text-sm tracking-tight">TrafficVision AI</div>
            <div className="text-[11px] text-cyan-400 uppercase font-medium">{user.role}</div>
          </div>
        </div>
        <button onClick={() => setMobileOpen(false)} className="lg:hidden text-slate-400">
          <X className="w-5 h-5" />
        </button>
      </div>

      <nav className="flex-1 overflow-y-auto px-3 py-4 space-y-1">
        {visibleItems.map((item) => {
          const Icon = item.icon;
          const active = activeTab === item.id;
          return (
            <button
              key={item.id}
              onClick={() => {
                setActiveTab(item.id);
                setMobileOpen(false);
              }}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-lg text-sm font-medium transition cursor-pointer ${
                active
                  ? 'bg-blue-600 text-white shadow-sm'
                  : 'text-slate-300 hover:bg-slate-900 hover:text-white'
              }`}
            >
              <Icon className="w-4 h-4 shrink-0" />
              <span>{item.label}</span>
            </button>
          );
        })}
      </nav>

      <div className="p-4 border-t border-slate-800">
        <div className="text-xs text-slate-400 truncate mb-2">{user.email}</div>
        <button
          onClick={onLogout}
          className="w-full flex items-center justify-center gap-2 px-3 py-2 rounded-lg bg-slate-900 hover:bg-red-600/20 hover:text-red-300 text-slate-300 text-sm font-medium transition cursor-pointer"
        >
          <LogOut className="w-4 h-4" />
          <span>Logout</span>
        </button>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-slate-50">
      <div className="hidden lg:block shrink-0">
        <SidebarContent />
      </div>

      {mobileOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div className="fixed inset-0 bg-black/50" onClick={() => setMobileOpen(false)} />
          <div className="relative z-10">
            <SidebarContent />
          </div>
        </div>
      )}

      <div className="flex-1 flex flex-col min-w-0">
        <header className="bg-white border-b border-slate-200 px-6 py-3.5 flex items-center justify-between">
          <div className="flex items-center gap-3">
            <button
              onClick={() => setMobileOpen(true)}
              className="lg:hidden p-1.5 rounded-lg text-slate-600 hover:bg-slate-100"
            >
              <Menu className="w-5 h-5" />
            </button>
            <h2 className="text-lg font-semibold text-slate-800 capitalize">
              {visibleItems.find((i) => i.id === activeTab)?.label || 'Overview'}
            </h2>
          </div>
          <div className="text-xs text-slate-500">
            Signed in as <span className="font-medium text-slate-700">{user.name}</span>
          </div>
        </header>

        <main className="flex-1 p-6 overflow-y-auto">{children}</main>
      </div>
    </div>
  );
}
