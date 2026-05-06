import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Footprints, Eye, EyeOff, AlertCircle } from 'lucide-react';
import { useStore } from '../store/useStore';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';

export const LoginPage: React.FC = () => {
  const navigate = useNavigate();
  const { login } = useStore();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState('');
  const [loading, setLoading] = useState(false);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!username || !password) {
      setError('Vui lòng nhập đầy đủ thông tin');
      return;
    }
    setLoading(true);
    setError('');
    await new Promise((r) => setTimeout(r, 800));
    const success = login(username, password);
    setLoading(false);
    if (success) {
      navigate('/');
    } else {
      setError('Tên đăng nhập hoặc mật khẩu không đúng');
    }
  };

  return (
    <div className="min-h-screen flex bg-slate-50">
      {/* Left panel */}
      <div className="hidden lg:flex w-1/2 bg-gradient-to-br from-slate-900 via-blue-950 to-slate-900 flex-col justify-between p-12">
        {/* Logo */}
        <div className="flex items-center gap-3">
          <div className="w-10 h-10 bg-gradient-to-br from-blue-500 to-cyan-400 rounded-xl flex items-center justify-center shadow-lg shadow-blue-500/25">
            <Footprints size={20} className="text-white" />
          </div>
          <div>
            <h1 className="text-white font-bold text-xl">GaitCare</h1>
            <p className="text-blue-300 text-xs">Phân tích dáng đi thông minh</p>
          </div>
        </div>

        {/* Content */}
        <div className="space-y-6">
          <div>
            <h2 className="text-3xl font-bold text-white leading-tight">
              Hệ thống quản lý<br />
              <span className="bg-gradient-to-r from-blue-400 to-cyan-400 bg-clip-text text-transparent">
                phục hồi chức năng
              </span>
            </h2>
            <p className="text-slate-400 text-sm mt-4 leading-relaxed">
              Phân tích dáng đi bằng MediaPipe, theo dõi tiến độ phục hồi và quản lý hồ sơ bệnh nhân một cách hiệu quả.
            </p>
          </div>

          {/* Features */}
          <div className="space-y-4">
            {[
              { icon: '📊', label: 'Phân tích chỉ số Gait theo thời gian thực' },
              { icon: '👥', label: 'Quản lý bệnh nhân và bác sĩ' },
              { icon: '📈', label: 'Báo cáo tiến độ phục hồi trực quan' },
              { icon: '🔬', label: 'Tích hợp MediaPipe pose estimation' },
            ].map((f) => (
              <div key={f.label} className="flex items-center gap-3">
                <span className="text-xl">{f.icon}</span>
                <span className="text-slate-300 text-sm">{f.label}</span>
              </div>
            ))}
          </div>
        </div>

        {/* Footer */}
        <div>
          <div className="grid grid-cols-3 gap-4 mb-6">
            {[
              { value: '500+', label: 'Bệnh nhân' },
              { value: '2000+', label: 'Phiên đo' },
              { value: '95%', label: 'Độ chính xác' },
            ].map((stat) => (
              <div key={stat.label} className="text-center">
                <div className="text-blue-400 font-bold text-xl">{stat.value}</div>
                <div className="text-slate-500 text-xs">{stat.label}</div>
              </div>
            ))}
          </div>
          <p className="text-slate-600 text-xs">© 2024 GaitCare Medical System. All rights reserved.</p>
        </div>
      </div>

      {/* Right panel - Login form */}
      <div className="flex-1 flex items-center justify-center p-8">
        <div className="w-full max-w-md">
          {/* Mobile logo */}
          <div className="flex items-center gap-3 mb-8 lg:hidden">
            <div className="w-10 h-10 bg-gradient-to-br from-blue-500 to-cyan-400 rounded-xl flex items-center justify-center">
              <Footprints size={20} className="text-white" />
            </div>
            <h1 className="text-slate-800 font-bold text-xl">GaitCare</h1>
          </div>

          <div className="mb-8">
            <h2 className="text-2xl font-bold text-slate-800">Đăng nhập</h2>
            <p className="text-slate-500 text-sm mt-1">Chào mừng trở lại! Vui lòng đăng nhập để tiếp tục.</p>
          </div>

          <form onSubmit={handleLogin} className="space-y-4">
            <Input
              label="Tên đăng nhập"
              placeholder="Nhập tên đăng nhập..."
              value={username}
              onChange={(e) => setUsername(e.target.value)}
              required
            />

            <div>
              <label className="block text-sm font-medium text-slate-700 mb-1.5">
                Mật khẩu <span className="text-red-500">*</span>
              </label>
              <div className="relative">
                <input
                  type={showPassword ? 'text' : 'password'}
                  placeholder="Nhập mật khẩu..."
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  className="w-full px-3.5 py-2.5 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-400 transition-all placeholder:text-slate-400 pr-10"
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                >
                  {showPassword ? <EyeOff size={16} /> : <Eye size={16} />}
                </button>
              </div>
            </div>

            {error && (
              <div className="flex items-center gap-2 text-red-600 bg-red-50 border border-red-100 rounded-xl px-3.5 py-2.5">
                <AlertCircle size={15} className="flex-shrink-0" />
                <span className="text-sm">{error}</span>
              </div>
            )}

            <Button
              type="submit"
              variant="primary"
              size="lg"
              loading={loading}
              className="w-full mt-2"
            >
              {loading ? 'Đang đăng nhập...' : 'Đăng nhập'}
            </Button>
          </form>

          {/* Demo credentials */}
          <div className="mt-6 p-4 bg-blue-50 border border-blue-100 rounded-xl">
            <p className="text-xs font-semibold text-blue-700 mb-2">Tài khoản demo:</p>
            <div className="space-y-1.5">
              {[
                { role: 'Admin', user: 'admin', pass: 'admin123' },
                { role: 'Bác sĩ', user: 'bich.tran', pass: 'doctor123' },
              ].map((acc) => (
                <button
                  key={acc.user}
                  type="button"
                  onClick={() => { setUsername(acc.user); setPassword(acc.pass); }}
                  className="flex items-center gap-2 text-xs text-blue-600 hover:text-blue-800 w-full text-left"
                >
                  <span className="font-medium">{acc.role}:</span>
                  <code className="bg-blue-100 px-1.5 py-0.5 rounded text-[11px]">{acc.user} / {acc.pass}</code>
                </button>
              ))}
            </div>
          </div>
        </div>
      </div>
    </div>
  );
};
