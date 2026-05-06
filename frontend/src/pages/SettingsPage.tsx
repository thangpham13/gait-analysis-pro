import React, { useState } from 'react';
import { Save, User, Lock, Bell, Database } from 'lucide-react';
import { useStore } from '../store/useStore';
import { Card, CardHeader, CardBody } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';
import toast from 'react-hot-toast';

export const SettingsPage: React.FC = () => {
  const { currentUser, updateDoctor } = useStore();
  const [activeTab, setActiveTab] = useState('profile');

  const [profile, setProfile] = useState({
    name: currentUser?.name || '',
    email: currentUser?.email || '',
    phone: currentUser?.phone || '',
    specialization: currentUser?.specialization || '',
    department: currentUser?.department || '',
  });

  const [passwords, setPasswords] = useState({ current: '', newPass: '', confirm: '' });

  const handleSaveProfile = () => {
    if (currentUser) {
      updateDoctor(currentUser.id, profile);
      toast.success('Cập nhật thông tin thành công!');
    }
  };

  const handleChangePassword = () => {
    if (!passwords.current || !passwords.newPass || !passwords.confirm) {
      toast.error('Vui lòng điền đầy đủ thông tin');
      return;
    }
    if (passwords.current !== currentUser?.password) {
      toast.error('Mật khẩu hiện tại không đúng');
      return;
    }
    if (passwords.newPass !== passwords.confirm) {
      toast.error('Mật khẩu xác nhận không khớp');
      return;
    }
    if (currentUser) {
      updateDoctor(currentUser.id, { password: passwords.newPass });
      setPasswords({ current: '', newPass: '', confirm: '' });
      toast.success('Đổi mật khẩu thành công!');
    }
  };

  const tabs = [
    { id: 'profile', label: 'Hồ sơ', icon: <User size={16} /> },
    { id: 'security', label: 'Bảo mật', icon: <Lock size={16} /> },
    { id: 'notifications', label: 'Thông báo', icon: <Bell size={16} /> },
    { id: 'system', label: 'Hệ thống', icon: <Database size={16} /> },
  ];

  return (
    <div className="max-w-3xl space-y-5">
      {/* Tabs */}
      <div className="flex gap-1 bg-white rounded-xl border border-slate-100 shadow-sm p-1 w-fit">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id)}
            className={`flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
              activeTab === tab.id
                ? 'bg-blue-600 text-white'
                : 'text-slate-500 hover:text-slate-700 hover:bg-slate-50'
            }`}
          >
            {tab.icon}
            {tab.label}
          </button>
        ))}
      </div>

      {activeTab === 'profile' && (
        <Card>
          <CardHeader title="Thông tin cá nhân" subtitle="Cập nhật thông tin tài khoản của bạn" icon={<div className="w-8 h-8 bg-blue-50 rounded-lg flex items-center justify-center"><User size={16} className="text-blue-600" /></div>} />
          <CardBody>
            <div className="flex items-center gap-4 mb-6 pb-6 border-b border-slate-100">
              <div className="w-16 h-16 bg-gradient-to-br from-violet-500 to-blue-500 rounded-2xl flex items-center justify-center text-white text-2xl font-bold">
                {currentUser?.name.split(' ').pop()?.charAt(0)}
              </div>
              <div>
                <h3 className="font-semibold text-slate-800">{currentUser?.name}</h3>
                <p className="text-sm text-slate-500">{currentUser?.specialization} • {currentUser?.department}</p>
                <p className="text-xs text-slate-400">@{currentUser?.username}</p>
              </div>
            </div>

            <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
              <Input
                label="Họ và tên" value={profile.name}
                onChange={(e) => setProfile({ ...profile, name: e.target.value })}
                className="sm:col-span-2"
              />
              <Input label="Email" type="email" value={profile.email}
                onChange={(e) => setProfile({ ...profile, email: e.target.value })}
              />
              <Input label="Số điện thoại" value={profile.phone}
                onChange={(e) => setProfile({ ...profile, phone: e.target.value })}
              />
              <Input label="Chuyên khoa" value={profile.specialization}
                onChange={(e) => setProfile({ ...profile, specialization: e.target.value })}
              />
              <Input label="Khoa/Phòng" value={profile.department}
                onChange={(e) => setProfile({ ...profile, department: e.target.value })}
              />
            </div>

            <div className="mt-5 flex justify-end">
              <Button variant="primary" icon={<Save size={15} />} onClick={handleSaveProfile}>
                Lưu thay đổi
              </Button>
            </div>
          </CardBody>
        </Card>
      )}

      {activeTab === 'security' && (
        <Card>
          <CardHeader title="Bảo mật tài khoản" subtitle="Đổi mật khẩu đăng nhập" icon={<div className="w-8 h-8 bg-violet-50 rounded-lg flex items-center justify-center"><Lock size={16} className="text-violet-600" /></div>} />
          <CardBody>
            <div className="space-y-4 max-w-sm">
              <Input
                label="Mật khẩu hiện tại" type="password"
                value={passwords.current}
                onChange={(e) => setPasswords({ ...passwords, current: e.target.value })}
              />
              <Input
                label="Mật khẩu mới" type="password"
                value={passwords.newPass}
                onChange={(e) => setPasswords({ ...passwords, newPass: e.target.value })}
              />
              <Input
                label="Xác nhận mật khẩu mới" type="password"
                value={passwords.confirm}
                onChange={(e) => setPasswords({ ...passwords, confirm: e.target.value })}
              />
              <Button variant="primary" icon={<Lock size={15} />} onClick={handleChangePassword}>
                Đổi mật khẩu
              </Button>
            </div>
          </CardBody>
        </Card>
      )}

      {activeTab === 'notifications' && (
        <Card>
          <CardHeader title="Cài đặt thông báo" icon={<div className="w-8 h-8 bg-amber-50 rounded-lg flex items-center justify-center"><Bell size={16} className="text-amber-600" /></div>} />
          <CardBody>
            <div className="space-y-4">
              {[
                { label: 'Thông báo phiên đo mới', desc: 'Khi có kết quả mới từ hệ thống MediaPipe' },
                { label: 'Cảnh báo chỉ số bất thường', desc: 'Khi điểm đánh giá dưới ngưỡng an toàn' },
                { label: 'Nhắc nhở lịch tái khám', desc: 'Thông báo trước 24h cho mỗi buổi tập' },
                { label: 'Báo cáo hàng tuần', desc: 'Tổng kết tiến triển vào mỗi thứ Hai' },
              ].map((item, i) => (
                <div key={item.label} className="flex items-center justify-between py-3 border-b border-slate-100 last:border-0">
                  <div>
                    <p className="text-sm font-medium text-slate-700">{item.label}</p>
                    <p className="text-xs text-slate-500">{item.desc}</p>
                  </div>
                  <label className="relative inline-flex items-center cursor-pointer">
                    <input type="checkbox" defaultChecked={i < 3} className="sr-only peer" />
                    <div className="w-10 h-5 bg-slate-200 peer-focus:ring-2 peer-focus:ring-blue-300 rounded-full peer peer-checked:after:translate-x-full peer-checked:after:border-white after:content-[''] after:absolute after:top-0.5 after:left-0.5 after:bg-white after:rounded-full after:h-4 after:w-4 after:transition-all peer-checked:bg-blue-600" />
                  </label>
                </div>
              ))}
            </div>
          </CardBody>
        </Card>
      )}

      {activeTab === 'system' && (
        <Card>
          <CardHeader title="Thông tin hệ thống" icon={<div className="w-8 h-8 bg-emerald-50 rounded-lg flex items-center justify-center"><Database size={16} className="text-emerald-600" /></div>} />
          <CardBody>
            <div className="space-y-3">
              {[
                { label: 'Phiên bản', value: 'GaitCare v1.0.0' },
                { label: 'Framework', value: 'React 19 + Vite + Tailwind CSS' },
                { label: 'Lưu trữ', value: 'LocalStorage (Zustand Persist)' },
                { label: 'MediaPipe', value: 'Python Backend (localhost:5000)' },
                { label: 'Định dạng dữ liệu', value: 'CSV + JSON' },
              ].map((item) => (
                <div key={item.label} className="flex items-center justify-between py-2.5 border-b border-slate-100 last:border-0">
                  <span className="text-sm text-slate-500">{item.label}</span>
                  <span className="text-sm font-medium text-slate-700">{item.value}</span>
                </div>
              ))}
              <div className="pt-4">
                <Button variant="danger" size="sm" onClick={() => {
                  if (confirm('Xóa toàn bộ dữ liệu cục bộ?')) {
                    localStorage.clear();
                    window.location.reload();
                  }
                }}>
                  Xóa dữ liệu cache
                </Button>
              </div>
            </div>
          </CardBody>
        </Card>
      )}
    </div>
  );
};
