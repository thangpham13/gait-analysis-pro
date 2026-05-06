import React from 'react';
import { useNavigate, useLocation } from 'react-router-dom';
import {
  LayoutDashboard, Users, UserCog, Activity, BarChart3,
  LogOut, ChevronLeft, ChevronRight, Footprints, Settings,
  FileText
} from 'lucide-react';
import { useStore } from '../../store/useStore';

interface NavItem {
  id: string;
  label: string;
  icon: React.ReactNode;
  path: string;
  roles?: ('admin' | 'doctor')[];
}

const navItems: NavItem[] = [
  { id: 'dashboard', label: 'Tổng quan', icon: <LayoutDashboard size={20} />, path: '/' },
  { id: 'patients', label: 'Bệnh nhân', icon: <Users size={20} />, path: '/patients' },
  { id: 'sessions', label: 'Phiên đo', icon: <Activity size={20} />, path: '/sessions' },
  { id: 'reports', label: 'Báo cáo', icon: <BarChart3 size={20} />, path: '/reports' },
  { id: 'doctors', label: 'Bác sĩ', icon: <UserCog size={20} />, path: '/doctors', roles: ['admin'] },
  { id: 'records', label: 'Hồ sơ', icon: <FileText size={20} />, path: '/records' },
];

export const Sidebar: React.FC = () => {
  const navigate = useNavigate();
  const location = useLocation();
  const { currentUser, logout, sidebarOpen, toggleSidebar } = useStore();

  const handleLogout = () => {
    logout();
    navigate('/login');
  };

  const filteredItems = navItems.filter(
    (item) => !item.roles || (currentUser && item.roles.includes(currentUser.role))
  );

  const isActive = (path: string) => {
    if (path === '/') return location.pathname === '/';
    return location.pathname.startsWith(path);
  };

  return (
    <div
      className={`fixed left-0 top-0 h-screen bg-slate-900 flex flex-col z-40 transition-all duration-300 ${
        sidebarOpen ? 'w-64' : 'w-[72px]'
      }`}
    >
      {/* Logo */}
      <div className="flex items-center gap-3 px-4 py-5 border-b border-slate-800">
        <div className="w-9 h-9 bg-gradient-to-br from-blue-500 to-cyan-400 rounded-xl flex items-center justify-center flex-shrink-0 shadow-lg shadow-blue-500/25">
          <Footprints size={18} className="text-white" />
        </div>
        {sidebarOpen && (
          <div className="overflow-hidden">
            <h1 className="text-white font-bold text-base leading-tight">GaitCare</h1>
            <p className="text-slate-400 text-[10px] leading-tight">Phân tích dáng đi</p>
          </div>
        )}
      </div>

      {/* Toggle button */}
      <button
        onClick={toggleSidebar}
        className="absolute -right-3 top-7 w-6 h-6 bg-slate-700 rounded-full flex items-center justify-center text-slate-300 hover:bg-slate-600 border border-slate-600 z-50"
      >
        {sidebarOpen ? <ChevronLeft size={12} /> : <ChevronRight size={12} />}
      </button>

      {/* Nav Items */}
      <nav className="flex-1 px-2 py-4 space-y-1 overflow-y-auto">
        {filteredItems.map((item) => {
          const active = isActive(item.path);
          return (
            <button
              key={item.id}
              onClick={() => navigate(item.path)}
              title={!sidebarOpen ? item.label : undefined}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-all duration-150 group ${
                active
                  ? 'bg-blue-600 text-white shadow-md shadow-blue-600/30'
                  : 'text-slate-400 hover:bg-slate-800 hover:text-white'
              }`}
            >
              <span className="flex-shrink-0">{item.icon}</span>
              {sidebarOpen && (
                <span className="truncate">{item.label}</span>
              )}
              {active && sidebarOpen && (
                <span className="ml-auto w-1.5 h-1.5 bg-white/70 rounded-full flex-shrink-0" />
              )}
            </button>
          );
        })}
      </nav>

      {/* Bottom section */}
      <div className="px-2 pb-4 space-y-1 border-t border-slate-800 pt-4">
        {/* User info */}
        {sidebarOpen && currentUser && (
          <div className="px-3 py-2 mb-2">
            <div className="flex items-center gap-2.5">
              <div className="w-8 h-8 bg-gradient-to-br from-violet-500 to-blue-500 rounded-lg flex items-center justify-center text-white text-xs font-bold flex-shrink-0">
                {currentUser.name.split(' ').pop()?.charAt(0) || 'U'}
              </div>
              <div className="overflow-hidden">
                <p className="text-white text-xs font-medium truncate">{currentUser.name}</p>
                <p className="text-slate-500 text-[10px] truncate">{currentUser.department}</p>
              </div>
            </div>
          </div>
        )}

        <button
          onClick={() => navigate('/settings')}
          title={!sidebarOpen ? 'Cài đặt' : undefined}
          className="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-slate-400 hover:bg-slate-800 hover:text-white text-sm transition-colors"
        >
          <Settings size={20} className="flex-shrink-0" />
          {sidebarOpen && <span>Cài đặt</span>}
        </button>

        <button
          onClick={handleLogout}
          title={!sidebarOpen ? 'Đăng xuất' : undefined}
          className="w-full flex items-center gap-3 px-3 py-2.5 rounded-xl text-slate-400 hover:bg-red-500/10 hover:text-red-400 text-sm transition-colors"
        >
          <LogOut size={20} className="flex-shrink-0" />
          {sidebarOpen && <span>Đăng xuất</span>}
        </button>
      </div>
    </div>
  );
};
