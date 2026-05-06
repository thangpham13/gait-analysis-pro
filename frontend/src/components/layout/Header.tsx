import React from 'react';
import { useLocation } from 'react-router-dom';
import { Bell, Search } from 'lucide-react';
import { useStore } from '../../store/useStore';

const pageTitles: Record<string, { title: string; subtitle: string }> = {
  '/': { title: 'Tổng quan', subtitle: 'Xem tóm tắt dữ liệu và hoạt động gần đây' },
  '/patients': { title: 'Quản lý Bệnh nhân', subtitle: 'Danh sách và thông tin chi tiết bệnh nhân' },
  '/sessions': { title: 'Phiên đo Gait', subtitle: 'Quản lý các phiên đo phân tích dáng đi' },
  '/reports': { title: 'Báo cáo & Phân tích', subtitle: 'Biểu đồ tiến độ và đánh giá phục hồi' },
  '/doctors': { title: 'Quản lý Bác sĩ', subtitle: 'Danh sách bác sĩ và phân quyền hệ thống' },
  '/records': { title: 'Hồ sơ bệnh án', subtitle: 'Lưu trữ và tra cứu hồ sơ bệnh nhân' },
  '/settings': { title: 'Cài đặt', subtitle: 'Cấu hình hệ thống và tài khoản' },
};

export const Header: React.FC = () => {
  const location = useLocation();
  const { currentUser, sidebarOpen } = useStore();

  const getPageInfo = () => {
    const exactMatch = pageTitles[location.pathname];
    if (exactMatch) return exactMatch;
    const prefix = Object.keys(pageTitles).find(
      (k) => k !== '/' && location.pathname.startsWith(k)
    );
    return prefix ? pageTitles[prefix] : { title: 'GaitCare', subtitle: '' };
  };

  const { title, subtitle } = getPageInfo();

  return (
    <header
      className={`fixed top-0 right-0 z-30 bg-white/80 backdrop-blur-md border-b border-slate-100 transition-all duration-300 ${
        sidebarOpen ? 'left-64' : 'left-[72px]'
      }`}
    >
      <div className="flex items-center justify-between px-6 py-3.5">
        {/* Page title */}
        <div>
          <h2 className="text-base font-semibold text-slate-800">{title}</h2>
          <p className="text-xs text-slate-500 mt-0.5">{subtitle}</p>
        </div>

        {/* Right section */}
        <div className="flex items-center gap-2">
          {/* Search */}
          <button className="p-2 text-slate-500 hover:text-slate-700 hover:bg-slate-100 rounded-xl transition-colors">
            <Search size={18} />
          </button>

          {/* Notifications */}
          <button className="relative p-2 text-slate-500 hover:text-slate-700 hover:bg-slate-100 rounded-xl transition-colors">
            <Bell size={18} />
            <span className="absolute top-1.5 right-1.5 w-2 h-2 bg-red-500 rounded-full" />
          </button>

          {/* Divider */}
          <div className="w-px h-6 bg-slate-200 mx-1" />

          {/* User avatar */}
          <div className="flex items-center gap-2.5">
            <div className="w-8 h-8 bg-gradient-to-br from-violet-500 to-blue-500 rounded-lg flex items-center justify-center text-white text-xs font-bold">
              {currentUser?.name.split(' ').pop()?.charAt(0) || 'U'}
            </div>
            <div className="hidden sm:block">
              <p className="text-sm font-medium text-slate-700 leading-tight">{currentUser?.name}</p>
              <p className="text-xs text-slate-500 leading-tight">{currentUser?.specialization}</p>
            </div>
          </div>
        </div>
      </div>
    </header>
  );
};
