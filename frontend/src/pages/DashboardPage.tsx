import React from 'react';
import {
  Users, Activity, TrendingUp, AlertTriangle,
  Calendar, ArrowUpRight, ArrowDownRight, Clock
} from 'lucide-react';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  BarChart, Bar, PieChart, Pie, Cell, Legend
} from 'recharts';
import { useStore } from '../store/useStore';
import { Card, CardBody, CardHeader } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { formatDate, calculateAge } from '../utils/helpers';

const StatCard: React.FC<{
  title: string;
  value: string | number;
  subtitle: string;
  icon: React.ReactNode;
  color: string;
  trend?: { value: number; positive: boolean };
}> = ({ title, value, subtitle, icon, color, trend }) => (
  <Card className="card-hover">
    <CardBody>
      <div className="flex items-start justify-between">
        <div>
          <p className="text-sm text-slate-500 mb-1">{title}</p>
          <p className="text-2xl font-bold text-slate-800">{value}</p>
          <p className="text-xs text-slate-400 mt-1">{subtitle}</p>
        </div>
        <div className={`w-12 h-12 ${color} rounded-2xl flex items-center justify-center flex-shrink-0`}>
          {icon}
        </div>
      </div>
      {trend && (
        <div className="flex items-center gap-1 mt-3 pt-3 border-t border-slate-50">
          {trend.positive ? (
            <ArrowUpRight size={14} className="text-emerald-500" />
          ) : (
            <ArrowDownRight size={14} className="text-red-500" />
          )}
          <span className={`text-xs font-medium ${trend.positive ? 'text-emerald-600' : 'text-red-600'}`}>
            {trend.value}%
          </span>
          <span className="text-xs text-slate-400">so với tháng trước</span>
        </div>
      )}
    </CardBody>
  </Card>
);

export const DashboardPage: React.FC = () => {
  const { patients, sessions, doctors, currentUser } = useStore();

  // Stats
  const activePatients = patients.filter((p) => p.status === 'active').length;
  const totalSessions = sessions.length;
  const thisMonthSessions = sessions.filter((s) => {
    const d = new Date(s.date);
    const now = new Date();
    return d.getMonth() === now.getMonth() && d.getFullYear() === now.getFullYear();
  }).length;
  const criticalPatients = sessions.filter((s) => s.status === 'critical').length;

  // Recent sessions
  const recentSessions = sessions.slice(0, 8);

  // Score trend (last 8 weeks)
  const weeklyData = Array.from({ length: 8 }, (_, i) => {
    const weekAgo = new Date();
    weekAgo.setDate(weekAgo.getDate() - (7 - i) * 7);
    const label = `T${weekAgo.getDate()}/${weekAgo.getMonth() + 1}`;
    const weekSessions = sessions.filter((s) => {
      const d = new Date(s.date);
      const diff = Math.abs(d.getTime() - weekAgo.getTime()) / (1000 * 60 * 60 * 24);
      return diff < 7;
    });
    const avgScore = weekSessions.length > 0
      ? Math.round(weekSessions.reduce((sum, s) => sum + s.metrics.overallScore, 0) / weekSessions.length)
      : 0;
    return { label, avgScore, sessions: weekSessions.length };
  });

  // Diagnosis distribution
  const diagnosisData = [
    { name: 'Đột quỵ', value: patients.filter(p => p.diagnosis.toLowerCase().includes('đột quỵ')).length, color: '#3b82f6' },
    { name: 'Parkinson', value: patients.filter(p => p.diagnosis.toLowerCase().includes('parkinson')).length, color: '#8b5cf6' },
    { name: 'Chấn thương tủy', value: patients.filter(p => p.diagnosis.toLowerCase().includes('tủy')).length, color: '#06b6d4' },
    { name: 'Khác', value: patients.filter(p => !['đột quỵ', 'parkinson', 'tủy'].some(k => p.diagnosis.toLowerCase().includes(k))).length, color: '#10b981' },
  ].filter(d => d.value > 0);

  // Session status distribution
  const statusData = [
    { name: 'Bình thường', value: sessions.filter(s => s.status === 'normal').length, color: '#10b981' },
    { name: 'Cần chú ý', value: sessions.filter(s => s.status === 'warning').length, color: '#f59e0b' },
    { name: 'Nghiêm trọng', value: sessions.filter(s => s.status === 'critical').length, color: '#ef4444' },
  ];

  return (
    <div className="space-y-6">
      {/* Welcome */}
      <div className="bg-gradient-to-r from-blue-600 to-cyan-500 rounded-2xl p-6 text-white">
        <div className="flex items-start justify-between">
          <div>
            <h2 className="text-xl font-bold">
              Chào buổi {new Date().getHours() < 12 ? 'sáng' : new Date().getHours() < 18 ? 'chiều' : 'tối'}, {currentUser?.name.split(' ').pop()}! 👋
            </h2>
            <p className="text-blue-100 text-sm mt-1">
              {new Date().toLocaleDateString('vi-VN', { weekday: 'long', year: 'numeric', month: 'long', day: 'numeric' })}
            </p>
          </div>
          <div className="text-right">
            <p className="text-blue-100 text-xs">Khoa</p>
            <p className="font-semibold text-sm">{currentUser?.department}</p>
          </div>
        </div>
        <div className="mt-4 grid grid-cols-3 gap-4">
          {[
            { label: 'Phiên hôm nay', value: sessions.filter(s => s.date === new Date().toISOString().split('T')[0]).length },
            { label: 'Bệnh nhân đang điều trị', value: activePatients },
            { label: 'Cần theo dõi', value: sessions.filter(s => s.status === 'critical').length },
          ].map(stat => (
            <div key={stat.label} className="bg-white/10 rounded-xl px-4 py-3 backdrop-blur-sm">
              <div className="text-2xl font-bold">{stat.value}</div>
              <div className="text-blue-100 text-xs mt-0.5">{stat.label}</div>
            </div>
          ))}
        </div>
      </div>

      {/* Stat Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Tổng bệnh nhân"
          value={patients.length}
          subtitle={`${activePatients} đang điều trị`}
          icon={<Users size={22} className="text-blue-600" />}
          color="bg-blue-50"
          trend={{ value: 12, positive: true }}
        />
        <StatCard
          title="Phiên đo tháng này"
          value={thisMonthSessions}
          subtitle={`${totalSessions} tổng cộng`}
          icon={<Activity size={22} className="text-violet-600" />}
          color="bg-violet-50"
          trend={{ value: 8, positive: true }}
        />
        <StatCard
          title="Đội ngũ bác sĩ"
          value={doctors.length}
          subtitle="Đang hoạt động"
          icon={<TrendingUp size={22} className="text-emerald-600" />}
          color="bg-emerald-50"
        />
        <StatCard
          title="Cần chú ý"
          value={criticalPatients}
          subtitle="Phiên đánh giá nghiêm trọng"
          icon={<AlertTriangle size={22} className="text-amber-600" />}
          color="bg-amber-50"
        />
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Score trend */}
        <Card className="lg:col-span-2">
          <CardHeader
            title="Xu hướng điểm phục hồi"
            subtitle="Điểm trung bình các phiên đo theo tuần"
            icon={<div className="w-8 h-8 bg-blue-50 rounded-lg flex items-center justify-center"><TrendingUp size={16} className="text-blue-600" /></div>}
          />
          <CardBody>
            <ResponsiveContainer width="100%" height={220}>
              <LineChart data={weeklyData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                <XAxis dataKey="label" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                <Tooltip
                  contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', fontSize: 12 }}
                  formatter={(v) => [`${v} điểm`, 'Điểm TB']}
                />
                <Line
                  type="monotone"
                  dataKey="avgScore"
                  stroke="#3b82f6"
                  strokeWidth={2.5}
                  dot={{ fill: '#3b82f6', r: 4, strokeWidth: 2, stroke: '#fff' }}
                  activeDot={{ r: 6 }}
                />
              </LineChart>
            </ResponsiveContainer>
          </CardBody>
        </Card>

        {/* Diagnosis pie */}
        <Card>
          <CardHeader
            title="Phân loại chẩn đoán"
            subtitle="Theo bệnh lý"
            icon={<div className="w-8 h-8 bg-violet-50 rounded-lg flex items-center justify-center"><Users size={16} className="text-violet-600" /></div>}
          />
          <CardBody>
            <ResponsiveContainer width="100%" height={180}>
              <PieChart>
                <Pie data={diagnosisData} dataKey="value" nameKey="name" cx="50%" cy="50%" innerRadius={50} outerRadius={75}>
                  {diagnosisData.map((entry, i) => (
                    <Cell key={i} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', fontSize: 11 }} />
              </PieChart>
            </ResponsiveContainer>
            <div className="space-y-2 mt-2">
              {diagnosisData.map((d) => (
                <div key={d.name} className="flex items-center justify-between text-xs">
                  <div className="flex items-center gap-2">
                    <div className="w-2.5 h-2.5 rounded-full flex-shrink-0" style={{ background: d.color }} />
                    <span className="text-slate-600">{d.name}</span>
                  </div>
                  <span className="font-semibold text-slate-800">{d.value}</span>
                </div>
              ))}
            </div>
          </CardBody>
        </Card>
      </div>

      {/* Sessions & Weekly Bar */}
      <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
        {/* Bar chart sessions per week */}
        <Card>
          <CardHeader
            title="Số phiên đo theo tuần"
            subtitle="8 tuần gần nhất"
            icon={<div className="w-8 h-8 bg-emerald-50 rounded-lg flex items-center justify-center"><Activity size={16} className="text-emerald-600" /></div>}
          />
          <CardBody>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={weeklyData} barSize={20}>
                <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                <XAxis dataKey="label" tick={{ fontSize: 10, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                <YAxis tick={{ fontSize: 10, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', fontSize: 12 }} />
                <Bar dataKey="sessions" fill="#3b82f6" radius={[6, 6, 0, 0]} name="Số phiên" />
              </BarChart>
            </ResponsiveContainer>
          </CardBody>
        </Card>

        {/* Recent sessions */}
        <Card className="lg:col-span-2">
          <CardHeader
            title="Phiên đo gần đây"
            subtitle="Cập nhật mới nhất"
            icon={<div className="w-8 h-8 bg-cyan-50 rounded-lg flex items-center justify-center"><Clock size={16} className="text-cyan-600" /></div>}
            action={
              <button className="text-xs text-blue-600 hover:underline">Xem tất cả</button>
            }
          />
          <CardBody className="p-0">
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b border-slate-100">
                    <th className="text-left text-xs font-medium text-slate-500 px-5 py-3">Bệnh nhân</th>
                    <th className="text-left text-xs font-medium text-slate-500 px-3 py-3">Ngày</th>
                    <th className="text-left text-xs font-medium text-slate-500 px-3 py-3">Điểm</th>
                    <th className="text-left text-xs font-medium text-slate-500 px-3 py-3">Trạng thái</th>
                  </tr>
                </thead>
                <tbody>
                  {recentSessions.map((session) => {
                    const patient = patients.find((p) => p.id === session.patientId);
                    return (
                      <tr key={session.id} className="border-b border-slate-50 hover:bg-slate-50/50 transition-colors">
                        <td className="px-5 py-3">
                          <div className="flex items-center gap-2.5">
                            <div className="w-7 h-7 bg-gradient-to-br from-blue-400 to-violet-500 rounded-lg flex items-center justify-center text-white text-xs font-bold flex-shrink-0">
                              {patient?.name.split(' ').pop()?.charAt(0) || '?'}
                            </div>
                            <div>
                              <p className="text-sm font-medium text-slate-700">{patient?.name || 'N/A'}</p>
                              <p className="text-xs text-slate-400">Phiên #{session.sessionNumber}</p>
                            </div>
                          </div>
                        </td>
                        <td className="px-3 py-3 text-xs text-slate-500">{formatDate(session.date)}</td>
                        <td className="px-3 py-3">
                          <span className={`text-sm font-bold ${
                            session.metrics.overallScore >= 70 ? 'text-emerald-600' :
                            session.metrics.overallScore >= 50 ? 'text-amber-600' : 'text-red-600'
                          }`}>
                            {session.metrics.overallScore}
                          </span>
                          <span className="text-xs text-slate-400">/100</span>
                        </td>
                        <td className="px-3 py-3">
                          <Badge status={session.status} />
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </CardBody>
        </Card>
      </div>
    </div>
  );
};
