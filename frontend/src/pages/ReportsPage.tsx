import React, { useState } from 'react';
import { TrendingUp, Users, Activity, Download } from 'lucide-react';
import {
  LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, ResponsiveContainer,
  BarChart, Bar, Cell, ScatterChart, Scatter, ZAxis, Legend
} from 'recharts';
import { useStore } from '../store/useStore';
import { Card, CardHeader, CardBody } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { formatDate, getScoreColor } from '../utils/helpers';

const COLORS = ['#3b82f6', '#8b5cf6', '#06b6d4', '#10b981', '#f59e0b', '#ef4444'];

export const ReportsPage: React.FC = () => {
  const { patients, sessions, doctors } = useStore();
  const [selectedPatient, setSelectedPatient] = useState('all');
  const [selectedMetric, setSelectedMetric] = useState<'overallScore' | 'walkingSpeed' | 'kneeROM' | 'symmetryIndex' | 'cadence'>('overallScore');

  const metricLabels = {
    overallScore: { label: 'Điểm tổng thể', unit: 'điểm', color: '#3b82f6' },
    walkingSpeed: { label: 'Tốc độ đi', unit: 'm/s', color: '#8b5cf6' },
    kneeROM: { label: 'ROM Khớp gối', unit: '°', color: '#06b6d4' },
    symmetryIndex: { label: 'Đối xứng', unit: '%', color: '#10b981' },
    cadence: { label: 'Nhịp bước', unit: 'b/ph', color: '#f59e0b' },
  };

  // Filter sessions by patient
  const filteredSessions = selectedPatient === 'all'
    ? sessions
    : sessions.filter((s) => s.patientId === selectedPatient);

  // Trend data for selected patient
  const trendData = selectedPatient !== 'all'
    ? [...filteredSessions].reverse().map((s) => ({
        session: `#${s.sessionNumber}`,
        date: formatDate(s.date),
        value: s.metrics[selectedMetric],
        overallScore: s.metrics.overallScore,
      }))
    : [];

  // Progress by patient
  const progressData = patients.map((p) => {
    const pSessions = sessions.filter((s) => s.patientId === p.id);
    if (pSessions.length < 2) return null;
    const first = pSessions[pSessions.length - 1].metrics.overallScore;
    const last = pSessions[0].metrics.overallScore;
    return {
      name: p.name.split(' ').slice(-2).join(' '),
      start: first,
      current: last,
      improvement: last - first,
      sessions: pSessions.length,
    };
  }).filter(Boolean) as { name: string; start: number; current: number; improvement: number; sessions: number }[];

  // Monthly sessions count
  const monthlyData = Array.from({ length: 6 }, (_, i) => {
    const d = new Date();
    d.setMonth(d.getMonth() - (5 - i));
    const month = `T${d.getMonth() + 1}/${d.getFullYear().toString().slice(-2)}`;
    const count = sessions.filter((s) => {
      const sd = new Date(s.date);
      return sd.getMonth() === d.getMonth() && sd.getFullYear() === d.getFullYear();
    }).length;
    const avgScore = count > 0
      ? Math.round(sessions
          .filter((s) => {
            const sd = new Date(s.date);
            return sd.getMonth() === d.getMonth() && sd.getFullYear() === d.getFullYear();
          })
          .reduce((sum, s) => sum + s.metrics.overallScore, 0) / count)
      : 0;
    return { month, sessions: count, avgScore };
  });

  // Score distribution
  const scoreRanges = [
    { range: '0-30', label: 'Nghiêm trọng', color: '#ef4444' },
    { range: '31-50', label: 'Kém', color: '#f97316' },
    { range: '51-70', label: 'Trung bình', color: '#f59e0b' },
    { range: '71-85', label: 'Tốt', color: '#22c55e' },
    { range: '86-100', label: 'Rất tốt', color: '#10b981' },
  ].map((r) => {
    const [min, max] = r.range.split('-').map(Number);
    const count = sessions.filter(s => s.metrics.overallScore >= min && s.metrics.overallScore <= max).length;
    return { ...r, count };
  });

  // Doctor workload
  const doctorWorkload = doctors.map((d) => ({
    name: d.name.replace('BS. ', '').replace('ThS. ', ''),
    patients: patients.filter((p) => p.assignedDoctorId === d.id).length,
    sessions: sessions.filter((s) => s.doctorId === d.id).length,
  }));

  return (
    <div className="space-y-5">
      {/* Controls */}
      <div className="flex flex-wrap gap-3 items-center justify-between">
        <div className="flex flex-wrap gap-2">
          <select
            value={selectedPatient}
            onChange={(e) => setSelectedPatient(e.target.value)}
            className="px-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          >
            <option value="all">Tất cả bệnh nhân</option>
            {patients.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
          {selectedPatient !== 'all' && (
            <select
              value={selectedMetric}
              onChange={(e) => setSelectedMetric(e.target.value as any)}
              className="px-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none"
            >
              {Object.entries(metricLabels).map(([key, val]) => (
                <option key={key} value={key}>{val.label}</option>
              ))}
            </select>
          )}
        </div>
        <Button variant="secondary" size="sm" icon={<Download size={14} />}>
          Xuất báo cáo
        </Button>
      </div>

      {/* Summary KPIs */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
        {[
          {
            label: 'Điểm TB toàn hệ thống',
            value: sessions.length > 0 ? Math.round(sessions.reduce((s, ss) => s + ss.metrics.overallScore, 0) / sessions.length) : 0,
            unit: '/100',
            color: 'text-blue-600',
            bg: 'bg-blue-50',
          },
          {
            label: 'Tốc độ TB',
            value: sessions.length > 0 ? (sessions.reduce((s, ss) => s + ss.metrics.walkingSpeed, 0) / sessions.length).toFixed(2) : 0,
            unit: 'm/s',
            color: 'text-violet-600',
            bg: 'bg-violet-50',
          },
          {
            label: 'ROM Gối TB',
            value: sessions.length > 0 ? Math.round(sessions.reduce((s, ss) => s + ss.metrics.kneeROM, 0) / sessions.length) : 0,
            unit: '°',
            color: 'text-cyan-600',
            bg: 'bg-cyan-50',
          },
          {
            label: 'Đối xứng TB',
            value: sessions.length > 0 ? Math.round(sessions.reduce((s, ss) => s + ss.metrics.symmetryIndex, 0) / sessions.length) : 0,
            unit: '%',
            color: 'text-emerald-600',
            bg: 'bg-emerald-50',
          },
        ].map((kpi) => (
          <div key={kpi.label} className={`${kpi.bg} rounded-2xl p-4 text-center`}>
            <div className={`text-2xl font-bold ${kpi.color}`}>
              {kpi.value}<span className="text-sm font-normal">{kpi.unit}</span>
            </div>
            <div className="text-xs text-slate-500 mt-1">{kpi.label}</div>
          </div>
        ))}
      </div>

      {/* Patient trend (if selected) or Progress chart */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
        {selectedPatient !== 'all' && trendData.length > 0 ? (
          <Card className="lg:col-span-2">
            <CardHeader
              title={`Tiến triển: ${metricLabels[selectedMetric].label}`}
              subtitle={patients.find(p => p.id === selectedPatient)?.name}
              icon={<div className="w-8 h-8 bg-blue-50 rounded-lg flex items-center justify-center"><TrendingUp size={16} className="text-blue-600" /></div>}
            />
            <CardBody>
              <ResponsiveContainer width="100%" height={250}>
                <LineChart data={trendData}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" />
                  <XAxis dataKey="session" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', fontSize: 12 }}
                    formatter={(v) => [`${v} ${metricLabels[selectedMetric].unit}`, metricLabels[selectedMetric].label]}
                    labelFormatter={(l, items) => `${l} • ${items[0]?.payload?.date || ''}`}
                  />
                  <Line
                    type="monotone"
                    dataKey="value"
                    stroke={metricLabels[selectedMetric].color}
                    strokeWidth={2.5}
                    dot={{ r: 5, fill: metricLabels[selectedMetric].color, stroke: '#fff', strokeWidth: 2 }}
                    activeDot={{ r: 7 }}
                    name={metricLabels[selectedMetric].label}
                  />
                </LineChart>
              </ResponsiveContainer>
            </CardBody>
          </Card>
        ) : (
          <>
            {/* Monthly trend */}
            <Card>
              <CardHeader
                title="Phiên đo theo tháng"
                subtitle="6 tháng gần nhất"
                icon={<div className="w-8 h-8 bg-violet-50 rounded-lg flex items-center justify-center"><Activity size={16} className="text-violet-600" /></div>}
              />
              <CardBody>
                <ResponsiveContainer width="100%" height={220}>
                  <BarChart data={monthlyData} barGap={4}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#f1f5f9" vertical={false} />
                    <XAxis dataKey="month" tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                    <YAxis tick={{ fontSize: 11, fill: '#94a3b8' }} axisLine={false} tickLine={false} />
                    <Tooltip contentStyle={{ borderRadius: '12px', border: '1px solid #e2e8f0', fontSize: 12 }} />
                    <Bar dataKey="sessions" fill="#8b5cf6" radius={[6, 6, 0, 0]} name="Số phiên" barSize={24} />
                    <Bar dataKey="avgScore" fill="#06b6d4" radius={[6, 6, 0, 0]} name="Điểm TB" barSize={24} />
                    <Legend wrapperStyle={{ fontSize: 11 }} />
                  </BarChart>
                </ResponsiveContainer>
              </CardBody>
            </Card>

            {/* Score distribution */}
            <Card>
              <CardHeader
                title="Phân bố điểm đánh giá"
                subtitle="Tất cả phiên đo"
              />
              <CardBody>
                <div className="space-y-3">
                  {scoreRanges.map((r) => (
                    <div key={r.range}>
                      <div className="flex justify-between text-xs mb-1">
                        <div className="flex items-center gap-2">
                          <div className="w-2.5 h-2.5 rounded-full" style={{ background: r.color }} />
                          <span className="text-slate-600">{r.label} ({r.range})</span>
                        </div>
                        <span className="font-semibold text-slate-700">{r.count} phiên</span>
                      </div>
                      <div className="h-2 bg-slate-100 rounded-full overflow-hidden">
                        <div
                          className="h-full rounded-full transition-all duration-500"
                          style={{
                            width: `${sessions.length > 0 ? (r.count / sessions.length) * 100 : 0}%`,
                            background: r.color
                          }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              </CardBody>
            </Card>
          </>
        )}
      </div>

      {/* Patient Progress Table */}
      <Card>
        <CardHeader
          title="Tiến triển theo bệnh nhân"
          subtitle="So sánh phiên đầu và phiên gần nhất"
          icon={<div className="w-8 h-8 bg-emerald-50 rounded-lg flex items-center justify-center"><Users size={16} className="text-emerald-600" /></div>}
        />
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-slate-50">
              <tr>
                {['Bệnh nhân', 'Điểm ban đầu', 'Điểm hiện tại', 'Tiến triển', 'Số phiên', 'Đánh giá'].map(h => (
                  <th key={h} className="text-left text-xs font-semibold text-slate-500 px-4 py-3">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {progressData.map((p) => (
                <tr key={p.name} className="border-t border-slate-100 hover:bg-slate-50/50">
                  <td className="px-4 py-3 text-sm font-medium text-slate-700">{p.name}</td>
                  <td className="px-4 py-3">
                    <span className={`text-sm font-bold ${getScoreColor(p.start)}`}>{p.start}</span>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`text-sm font-bold ${getScoreColor(p.current)}`}>{p.current}</span>
                  </td>
                  <td className="px-4 py-3">
                    <span className={`text-sm font-bold ${p.improvement >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                      {p.improvement >= 0 ? '+' : ''}{p.improvement}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-sm text-slate-600">{p.sessions}</td>
                  <td className="px-4 py-3">
                    <span className={`text-xs font-medium px-2 py-1 rounded-full ${
                      p.improvement >= 15 ? 'bg-emerald-100 text-emerald-700' :
                      p.improvement >= 5 ? 'bg-blue-100 text-blue-700' :
                      p.improvement >= 0 ? 'bg-amber-100 text-amber-700' :
                      'bg-red-100 text-red-700'
                    }`}>
                      {p.improvement >= 15 ? 'Tiến bộ rất tốt' :
                       p.improvement >= 5 ? 'Tiến bộ tốt' :
                       p.improvement >= 0 ? 'Ổn định' : 'Cần chú ý'}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Doctor workload */}
      <Card>
        <CardHeader title="Khối lượng công việc bác sĩ" />
        <CardBody>
          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
            {doctorWorkload.map((d) => (
              <div key={d.name} className="bg-slate-50 rounded-xl p-4">
                <h4 className="text-sm font-semibold text-slate-700 mb-3">{d.name}</h4>
                <div className="flex justify-around">
                  <div className="text-center">
                    <div className="text-xl font-bold text-blue-600">{d.patients}</div>
                    <div className="text-xs text-slate-500">Bệnh nhân</div>
                  </div>
                  <div className="text-center">
                    <div className="text-xl font-bold text-violet-600">{d.sessions}</div>
                    <div className="text-xs text-slate-500">Phiên đo</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </CardBody>
      </Card>
    </div>
  );
};
