import React, { useState } from 'react';
import { useParams, useNavigate } from 'react-router-dom';
import {
  ArrowLeft, User, Phone, MapPin, Calendar, Activity,
  TrendingUp, AlertCircle, FileText, Edit2, Plus, Clock
} from 'lucide-react';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  RadarChart, PolarGrid, PolarAngleAxis, Radar
} from 'recharts';
import { useStore } from '../store/useStore';
import { Card, CardBody, CardHeader } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { formatDate, calculateAge, getScoreColor, NORMAL_RANGES } from '../utils/helpers';

export const PatientDetailPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const navigate = useNavigate();
  const { patients, doctors, getPatientSessions } = useStore();
  const [activeTab, setActiveTab] = useState<'overview' | 'sessions' | 'metrics' | 'notes'>('overview');

  const patient = patients.find((p) => p.id === id);
  const sessions = id ? getPatientSessions(id) : [];
  const doctor = doctors.find((d) => d.id === patient?.assignedDoctorId);

  if (!patient) {
    return (
      <div className="flex flex-col items-center justify-center py-20">
        <AlertCircle size={40} className="text-slate-300 mb-4" />
        <p className="text-slate-500">Không tìm thấy bệnh nhân</p>
        <Button variant="ghost" onClick={() => navigate('/patients')} className="mt-4">
          Quay lại
        </Button>
      </div>
    );
  }

  const lastSession = sessions[0];
  const firstSession = sessions[sessions.length - 1];

  // Score trend data
  const trendData = [...sessions].reverse().map((s, i) => ({
    session: `#${s.sessionNumber}`,
    score: s.metrics.overallScore,
    speed: s.metrics.walkingSpeed,
    cadence: s.metrics.cadence,
    kneeROM: s.metrics.kneeROM,
    symmetry: s.metrics.symmetryIndex,
  }));

  // Radar data for latest session
  const radarData = lastSession ? [
    { metric: 'Tốc độ', value: Math.min(100, (lastSession.metrics.walkingSpeed / 1.6) * 100), fullMark: 100 },
    { metric: 'Nhịp bước', value: Math.min(100, (lastSession.metrics.cadence / 130) * 100), fullMark: 100 },
    { metric: 'ROM Gối', value: Math.min(100, (lastSession.metrics.kneeROM / 75) * 100), fullMark: 100 },
    { metric: 'Đối xứng', value: lastSession.metrics.symmetryIndex, fullMark: 100 },
    { metric: 'Thăng bằng', value: Math.max(0, 100 - lastSession.metrics.cogSway * 10), fullMark: 100 },
    { metric: 'ROM Cổ chân', value: Math.min(100, (lastSession.metrics.ankleROM / 50) * 100), fullMark: 100 },
  ] : [];

  // Improvement calculation
  const improvement = sessions.length >= 2
    ? lastSession.metrics.overallScore - (sessions[sessions.length - 1]?.metrics.overallScore || 0)
    : 0;

  const tabs = [
    { id: 'overview', label: 'Tổng quan', icon: <User size={14} /> },
    { id: 'sessions', label: 'Phiên đo', icon: <Activity size={14} /> },
    { id: 'metrics', label: 'Chỉ số', icon: <TrendingUp size={14} /> },
    { id: 'notes', label: 'Ghi chú', icon: <FileText size={14} /> },
  ];

  return (
    <div className="space-y-5">
      {/* Back button + Patient header */}
      <div className="flex items-start gap-4">
        <button
          onClick={() => navigate('/patients')}
          className="p-2 hover:bg-white rounded-xl border border-slate-200 text-slate-500 hover:text-slate-700 transition-colors mt-1"
        >
          <ArrowLeft size={18} />
        </button>

        <div className="flex-1 bg-white rounded-2xl border border-slate-100 shadow-sm p-5">
          <div className="flex flex-wrap items-start gap-4 justify-between">
            <div className="flex items-center gap-4">
              <div className="w-16 h-16 bg-gradient-to-br from-blue-400 to-violet-500 rounded-2xl flex items-center justify-center text-white text-2xl font-bold">
                {patient.name.split(' ').pop()?.charAt(0)}
              </div>
              <div>
                <div className="flex items-center gap-2 flex-wrap">
                  <h1 className="text-xl font-bold text-slate-800">{patient.name}</h1>
                  <Badge status={patient.status} size="md" />
                </div>
                <p className="text-sm text-slate-500 mt-1">{patient.diagnosis}</p>
                <div className="flex items-center gap-4 mt-2 text-xs text-slate-400">
                  <span>{calculateAge(patient.dob)} tuổi • {patient.gender === 'male' ? 'Nam' : 'Nữ'}</span>
                  <span>•</span>
                  <span>{patient.id}</span>
                  <span>•</span>
                  <span>Từ {formatDate(patient.createdAt)}</span>
                </div>
              </div>
            </div>

            <div className="flex gap-2">
              <Button variant="secondary" size="sm" icon={<Edit2 size={14} />}>
                Chỉnh sửa
              </Button>
              <Button
                variant="primary"
                size="sm"
                icon={<Plus size={14} />}
                onClick={() => navigate('/sessions')}
              >
                Tạo phiên đo
              </Button>
            </div>
          </div>

          {/* Quick stats */}
          <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 mt-4 pt-4 border-t border-slate-100">
            {[
              { label: 'Tổng phiên đo', value: sessions.length },
              { label: 'Điểm hiện tại', value: lastSession ? `${lastSession.metrics.overallScore}/100` : 'N/A' },
              { label: 'Tiến triển', value: improvement > 0 ? `+${improvement}` : `${improvement}` },
              { label: 'Buổi gần nhất', value: lastSession ? formatDate(lastSession.date) : 'N/A' },
            ].map((stat) => (
              <div key={stat.label} className="text-center">
                <div className={`text-lg font-bold ${stat.label === 'Tiến triển' ? (improvement >= 0 ? 'text-emerald-600' : 'text-red-600') : 'text-slate-800'}`}>
                  {stat.value}
                </div>
                <div className="text-xs text-slate-400">{stat.label}</div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {/* Tabs */}
      <div className="flex gap-1 bg-white rounded-xl border border-slate-100 p-1 shadow-sm w-fit">
        {tabs.map((tab) => (
          <button
            key={tab.id}
            onClick={() => setActiveTab(tab.id as any)}
            className={`flex items-center gap-1.5 px-4 py-2 rounded-lg text-sm font-medium transition-all ${
              activeTab === tab.id
                ? 'bg-blue-600 text-white shadow-sm'
                : 'text-slate-500 hover:text-slate-700 hover:bg-slate-50'
            }`}
          >
            {tab.icon}
            {tab.label}
          </button>
        ))}
      </div>

      {/* Tab content */}
      {activeTab === 'overview' && (
        <div className="grid grid-cols-1 lg:grid-cols-3 gap-4">
          {/* Info */}
          <Card>
            <CardHeader title="Thông tin cá nhân" icon={<div className="w-7 h-7 bg-blue-50 rounded-lg flex items-center justify-center"><User size={14} className="text-blue-600" /></div>} />
            <CardBody>
              <div className="space-y-3">
                {[
                  { label: 'Ngày sinh', value: formatDate(patient.dob), icon: <Calendar size={13} /> },
                  { label: 'Điện thoại', value: patient.phone, icon: <Phone size={13} /> },
                  { label: 'Địa chỉ', value: patient.address, icon: <MapPin size={13} /> },
                  { label: 'Bác sĩ phụ trách', value: doctor?.name || 'N/A', icon: <User size={13} /> },
                  { label: 'Liên hệ khẩn cấp', value: patient.emergencyContact, icon: <Phone size={13} /> },
                ].map((item) => (
                  <div key={item.label} className="flex gap-2">
                    <div className="text-slate-400 mt-0.5 flex-shrink-0">{item.icon}</div>
                    <div>
                      <p className="text-xs text-slate-400">{item.label}</p>
                      <p className="text-sm text-slate-700 font-medium">{item.value || 'N/A'}</p>
                    </div>
                  </div>
                ))}
              </div>
            </CardBody>
          </Card>

          {/* Medical */}
          <Card>
            <CardHeader title="Thông tin y tế" icon={<div className="w-7 h-7 bg-red-50 rounded-lg flex items-center justify-center"><FileText size={14} className="text-red-500" /></div>} />
            <CardBody>
              <div className="space-y-4">
                <div>
                  <p className="text-xs text-slate-400 mb-1">Chẩn đoán</p>
                  <p className="text-sm text-slate-700 font-medium bg-blue-50 rounded-xl px-3 py-2">{patient.diagnosis}</p>
                </div>
                <div>
                  <p className="text-xs text-slate-400 mb-1">Tiền sử bệnh</p>
                  <p className="text-sm text-slate-600 leading-relaxed">{patient.medicalHistory || 'Không có'}</p>
                </div>
              </div>
            </CardBody>
          </Card>

          {/* Radar */}
          <Card>
            <CardHeader title="Đánh giá tổng thể" subtitle={lastSession ? `Phiên #${lastSession.sessionNumber}` : 'Chưa có dữ liệu'} />
            <CardBody>
              {radarData.length > 0 ? (
                <ResponsiveContainer width="100%" height={220}>
                  <RadarChart data={radarData}>
                    <PolarGrid stroke="#e2e8f0" />
                    <PolarAngleAxis dataKey="metric" tick={{ fontSize: 10, fill: '#94a3b8' }} />
                    <Radar dataKey="value" stroke="#3b82f6" fill="#3b82f6" fillOpacity={0.15} strokeWidth={2} />
                  </RadarChart>
                </ResponsiveContainer>
              ) : (
                <div className="h-48 flex items-center justify-center text-slate-400 text-sm">
                  Chưa có dữ liệu phiên đo
                </div>
              )}
            </CardBody>
          </Card>

          {/* Score trend */}
          {trendData.length > 0 && (
            <Card className="lg:col-span-3">
              <CardHeader title="Xu hướng phục hồi" subtitle="Điểm tổng thể qua các phiên đo" />
              <CardBody>
                <ResponsiveContainer width="100%" height={220}>
                  <LineChart data={trendData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                    <XAxis dataKey="session" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                    <YAxis domain={[0, 100]} tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', fontSize: 12 }} />
                    <Line type="monotone" dataKey="score" stroke="#3b82f6" strokeWidth={2.5} dot={{ r: 4, fill: '#3b82f6', stroke: '#fff', strokeWidth: 2 }} name="Điểm tổng" />
                    <Line type="monotone" dataKey="symmetry" stroke="#8b5cf6" strokeWidth={1.5} strokeDasharray="4 2" dot={false} name="Đối xứng %" />
                  </LineChart>
                </ResponsiveContainer>
              </CardBody>
            </Card>
          )}
        </div>
      )}

      {activeTab === 'sessions' && (
        <Card>
          <CardHeader title="Lịch sử phiên đo" subtitle={`${sessions.length} phiên`} />
          <div className="overflow-x-auto">
            <table className="w-full">
              <thead className="bg-slate-50">
                <tr>
                  {['Phiên', 'Ngày', 'Tốc độ', 'Nhịp bước', 'ROM Gối', 'Đối xứng', 'Điểm', 'Trạng thái'].map(h => (
                    <th key={h} className="text-left text-xs font-semibold text-slate-500 px-4 py-3">{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {sessions.map((session) => (
                  <tr key={session.id} className="border-t border-slate-100 hover:bg-slate-50/50">
                    <td className="px-4 py-3 text-sm font-medium text-slate-700">#{session.sessionNumber}</td>
                    <td className="px-4 py-3 text-sm text-slate-600">{formatDate(session.date)}</td>
                    <td className="px-4 py-3 text-sm text-slate-600">{session.metrics.walkingSpeed} m/s</td>
                    <td className="px-4 py-3 text-sm text-slate-600">{session.metrics.cadence} b/ph</td>
                    <td className="px-4 py-3 text-sm text-slate-600">{session.metrics.kneeROM}°</td>
                    <td className="px-4 py-3 text-sm text-slate-600">{session.metrics.symmetryIndex}%</td>
                    <td className="px-4 py-3">
                      <span className={`text-sm font-bold ${getScoreColor(session.metrics.overallScore)}`}>
                        {session.metrics.overallScore}
                      </span>
                    </td>
                    <td className="px-4 py-3"><Badge status={session.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Card>
      )}

      {activeTab === 'metrics' && lastSession && (
        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
          {/* Temporal-Spatial */}
          <Card className="sm:col-span-2 lg:col-span-3">
            <CardHeader title="Chỉ số Không-Thời gian (Temporal-Spatial)" subtitle={`Phiên mới nhất: ${formatDate(lastSession.date)}`} />
            <CardBody>
              <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
                {[
                  { label: 'Tốc độ', value: lastSession.metrics.walkingSpeed, unit: 'm/s', normal: [1.0, 1.6] },
                  { label: 'Nhịp bước', value: lastSession.metrics.cadence, unit: 'b/phút', normal: [100, 130] },
                  { label: 'Sải bước', value: lastSession.metrics.strideLength, unit: 'm', normal: [1.3, 1.7] },
                  { label: 'Bước đơn', value: lastSession.metrics.stepLength, unit: 'm', normal: [0.6, 0.9] },
                  { label: 'Rộng bước', value: lastSession.metrics.stepWidth, unit: 'cm', normal: [5, 15] },
                  { label: '2 chân chống', value: lastSession.metrics.doubleSupportTime, unit: '%', normal: [10, 30] },
                ].map((m) => {
                  const isNormal = m.value >= m.normal[0] && m.value <= m.normal[1];
                  return (
                    <div key={m.label} className={`rounded-xl p-3 text-center ${isNormal ? 'bg-emerald-50' : 'bg-amber-50'}`}>
                      <div className={`text-xl font-bold ${isNormal ? 'text-emerald-700' : 'text-amber-700'}`}>{m.value}</div>
                      <div className="text-xs text-slate-500 mt-0.5">{m.unit}</div>
                      <div className="text-xs font-medium text-slate-600 mt-1">{m.label}</div>
                      <div className="text-[10px] text-slate-400">TB: {m.normal[0]}-{m.normal[1]}</div>
                    </div>
                  );
                })}
              </div>
            </CardBody>
          </Card>

          {/* Kinematics */}
          {[
            {
              title: 'Khớp Gối (Knee)', color: 'blue',
              metrics: [
                { label: 'ROM', value: lastSession.metrics.kneeROM, unit: '°', normal: [55, 75] },
                { label: 'Gập max', value: lastSession.metrics.kneeFlexionMax, unit: '°', normal: [55, 75] },
                { label: 'Gập min', value: lastSession.metrics.kneeFlexionMin, unit: '°', normal: [0, 10] },
              ]
            },
            {
              title: 'Khớp Háng (Hip)', color: 'violet',
              metrics: [
                { label: 'ROM', value: lastSession.metrics.hipROM, unit: '°', normal: [40, 55] },
                { label: 'Gập max', value: lastSession.metrics.hipFlexionMax, unit: '°', normal: [20, 35] },
                { label: 'Duỗi max', value: lastSession.metrics.hipExtensionMax, unit: '°', normal: [10, 20] },
              ]
            },
            {
              title: 'Khớp Cổ chân (Ankle)', color: 'cyan',
              metrics: [
                { label: 'ROM', value: lastSession.metrics.ankleROM, unit: '°', normal: [30, 50] },
                { label: 'Gập lưng', value: lastSession.metrics.ankleDorsiflexion, unit: '°', normal: [10, 20] },
                { label: 'Gập lòng', value: lastSession.metrics.anklePlantarflexion, unit: '°', normal: [20, 35] },
              ]
            },
          ].map((group) => (
            <Card key={group.title}>
              <CardHeader title={group.title} />
              <CardBody>
                <div className="space-y-3">
                  {group.metrics.map((m) => {
                    const pct = Math.min(100, ((m.value - 0) / (m.normal[1] * 1.5 - 0)) * 100);
                    const isNormal = m.value >= m.normal[0] && m.value <= m.normal[1];
                    return (
                      <div key={m.label}>
                        <div className="flex justify-between text-xs mb-1">
                          <span className="text-slate-600">{m.label}</span>
                          <span className={`font-semibold ${isNormal ? 'text-emerald-600' : 'text-amber-600'}`}>
                            {m.value}{m.unit}
                          </span>
                        </div>
                        <div className="h-1.5 bg-slate-100 rounded-full overflow-hidden">
                          <div
                            className={`h-full rounded-full ${isNormal ? 'bg-emerald-500' : 'bg-amber-500'}`}
                            style={{ width: `${pct}%` }}
                          />
                        </div>
                        <div className="text-[10px] text-slate-400 mt-0.5">Bình thường: {m.normal[0]}-{m.normal[1]}{m.unit}</div>
                      </div>
                    );
                  })}
                </div>
              </CardBody>
            </Card>
          ))}
        </div>
      )}

      {activeTab === 'notes' && (
        <Card>
          <CardHeader title="Ghi chú lâm sàng" action={<Button variant="primary" size="sm" icon={<Plus size={14} />}>Thêm ghi chú</Button>} />
          <CardBody>
            <div className="space-y-4">
              {sessions.slice(0, 5).map((session) => (
                <div key={session.id} className="flex gap-3 p-3 bg-slate-50 rounded-xl">
                  <div className="flex-shrink-0">
                    <div className="w-8 h-8 bg-blue-100 rounded-lg flex items-center justify-center">
                      <Clock size={14} className="text-blue-600" />
                    </div>
                  </div>
                  <div className="flex-1">
                    <div className="flex items-center gap-2 mb-1">
                      <span className="text-xs font-semibold text-slate-700">Phiên #{session.sessionNumber}</span>
                      <span className="text-xs text-slate-400">{formatDate(session.date)}</span>
                      <Badge status={session.status} />
                    </div>
                    <p className="text-sm text-slate-600">{session.notes}</p>
                  </div>
                </div>
              ))}
            </div>
          </CardBody>
        </Card>
      )}
    </div>
  );
};
