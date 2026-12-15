import React, { useState } from 'react';
import { ShieldCheck, Video, Lock, Mail, AlertCircle } from 'lucide-react';
import api from '../api/client';

export default function LoginPage({ onLogin }) {
  const [email, setEmail] = useState('admin@trafficvision.local');
  const [password, setPassword] = useState('Admin@TV2026!');
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setLoading(true);
    try {
      const { data } = await api.post('/auth/login', { email, password });
      localStorage.setItem('tv_token', data.access_token);
      localStorage.setItem('tv_user', JSON.stringify(data.user));
      onLogin(data.user);
    } catch (err) {
      setError(err.response?.data?.detail || 'Login failed. Check credentials and backend.');
    } finally {
      setLoading(false);
    }
  };

  const fillDemo = (role) => {
    if (role === 'admin') {
      setEmail('admin@trafficvision.local');
      setPassword('Admin@TV2026!');
    } else if (role === 'operator') {
      setEmail('operator@trafficvision.local');
      setPassword('Operator@TV2026!');
    } else {
      setEmail('analyst@trafficvision.local');
      setPassword('Analyst@TV2026!');
    }
  };

  return (
    <div className="min-h-screen bg-slate-900 flex items-center justify-center p-4">
      <div className="max-w-md w-full bg-white rounded-2xl shadow-2xl overflow-hidden">
        <div className="bg-slate-950 px-8 py-6 text-white flex items-center gap-3 border-b border-slate-800">
          <div className="p-2.5 bg-cyan-500/20 rounded-xl text-cyan-400">
            <Video className="w-7 h-7" />
          </div>
          <div>
            <h1 className="text-xl font-bold tracking-tight">TrafficVision AI</h1>
            <p className="text-xs text-slate-400">Intelligent Traffic Command Center</p>
          </div>
        </div>

        <form onSubmit={handleSubmit} className="p-8 space-y-5">
          {error && (
            <div className="flex items-center gap-2 p-3 text-sm text-red-700 bg-red-50 border border-red-200 rounded-lg">
              <AlertCircle className="w-4 h-4 shrink-0" />
              <span>{error}</span>
            </div>
          )}

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1.5">Email</label>
            <div className="relative">
              <Mail className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="email"
                required
                value={email}
                onChange={(e) => setEmail(e.target.value)}
                className="w-full pl-10 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-cyan-500"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-slate-700 mb-1.5">Password</label>
            <div className="relative">
              <Lock className="w-4 h-4 text-slate-400 absolute left-3 top-3" />
              <input
                type="password"
                required
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                className="w-full pl-10 pr-3 py-2 border border-slate-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-cyan-500"
              />
            </div>
          </div>

          <button
            type="submit"
            disabled={loading}
            className="w-full py-2.5 px-4 bg-blue-600 hover:bg-blue-700 disabled:opacity-60 text-white font-medium rounded-lg text-sm transition cursor-pointer"
          >
            {loading ? 'Signing in...' : 'Sign In'}
          </button>

          <div className="pt-4 border-t border-slate-100">
            <p className="text-xs text-slate-500 mb-2 flex items-center gap-1">
              <ShieldCheck className="w-3.5 h-3.5 text-cyan-600" />
              Local Development Quick-Fill:
            </p>
            <div className="grid grid-cols-3 gap-2">
              {['admin', 'operator', 'analyst'].map((r) => (
                <button
                  key={r}
                  type="button"
                  onClick={() => fillDemo(r)}
                  className="py-1.5 px-2 text-xs font-medium capitalize bg-slate-100 hover:bg-slate-200 text-slate-700 rounded-md transition cursor-pointer"
                >
                  {r}
                </button>
              ))}
            </div>
          </div>
        </form>
      </div>
    </div>
  );
}
