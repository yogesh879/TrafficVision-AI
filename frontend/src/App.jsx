import React, { useState } from 'react';
import LoginPage from './pages/LoginPage';
import DashboardLayout from './layouts/DashboardLayout';
import DashboardApp from './pages/DashboardApp';

export default function App() {
  const [user, setUser] = useState(() => {
    const saved = localStorage.getItem('tv_user');
    return saved ? JSON.parse(saved) : null;
  });
  const [activeTab, setActiveTab] = useState('overview');

  const handleLogout = () => {
    localStorage.removeItem('tv_token');
    localStorage.removeItem('tv_user');
    setUser(null);
  };

  if (!user) {
    return <LoginPage onLogin={(u) => setUser(u)} />;
  }

  return (
    <DashboardLayout
      user={user}
      activeTab={activeTab}
      setActiveTab={setActiveTab}
      onLogout={handleLogout}
    >
      <DashboardApp user={user} activeTab={activeTab} onNavigate={setActiveTab} />
    </DashboardLayout>
  );
}
