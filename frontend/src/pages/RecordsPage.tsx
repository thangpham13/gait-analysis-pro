import React, { useState } from 'react';
import { FileText, Search, Download, Eye } from 'lucide-react';
import { useStore } from '../store/useStore';
import { Card, CardHeader, CardBody } from '../components/ui/Card';
import { Badge } from '../components/ui/Badge';
import { formatDate, calculateAge, getScoreColor } from '../utils/helpers';

export const RecordsPage: React.FC = () => {
  const { patients, sessions, doctors } = useStore();
  const [search, setSearch] = useState('');

  const filtered = patients.filter((p) =>
    p.name.toLowerCase().includes(search.toLowerCase()) ||
    p.diagnosis.toLowerCase().includes(search.toLowerCase())
  );

  return (
    <div className="space-y-5">
      <div className="relative max-w-sm">
        <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
        <input
          placeholder="Tìm kiếm hồ sơ..."
          value={search}
          onChange={(e) => setSearch(e.target.value)}
          className="w-full pl-9 pr-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
        />
      </div>

      <div className="space-y-4">
        {filtered.map((patient) => {
          const patientSessions = sessions.filter((s) => s.patientId === patient.id);
          const lastSession = patientSessions[0];
          const firstSession = patientSessions[patientSessions.length - 1];
          const doctor = doctors.find((d) => d.id === patient.assignedDoctorId);
          const improvement = patientSessions.length >= 2
            ? (lastSession?.metrics.overallScore || 0) - (firstSession?.metrics.overallScore || 0)
            : 0;

          return (
            <Card key={patient.id}>
              <CardBody>
                <div className="flex flex-wrap gap-4 items-start justify-between">
                  <div className="flex items-center gap-4">
                    <div className="w-12 h-12 bg-gradient-to-br from-blue-400 to-violet-500 rounded-xl flex items-center justify-center text-white text-lg font-bold flex-shrink-0">
                      {patient.name.split(' ').pop()?.charAt(0)}
                    </div>
                    <div>
                      <div className="flex items-center gap-2 flex-wrap">
                        <h3 className="font-semibold text-slate-800">{patient.name}</h3>
                        <Badge status={patient.status} />
                        <span className="text-xs text-slate-400">{patient.id}</span>
                      </div>
                      <p className="text-sm text-slate-500 mt-0.5">{patient.diagnosis}</p>
                      <p className="text-xs text-slate-400 mt-1">
                        {calculateAge(patient.dob)} tuổi • {patient.gender === 'male' ? 'Nam' : 'Nữ'} •
                        Phụ trách: {doctor?.name || 'N/A'}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-6">
                    <div className="text-center">
                      <div className="text-lg font-bold text-slate-800">{patientSessions.length}</div>
                      <div className="text-xs text-slate-400">Phiên đo</div>
                    </div>
                    {lastSession && (
                      <div className="text-center">
                        <div className={`text-lg font-bold ${getScoreColor(lastSession.metrics.overallScore)}`}>
                          {lastSession.metrics.overallScore}
                        </div>
                        <div className="text-xs text-slate-400">Điểm hiện tại</div>
                      </div>
                    )}
                    {patientSessions.length >= 2 && (
                      <div className="text-center">
                        <div className={`text-lg font-bold ${improvement >= 0 ? 'text-emerald-600' : 'text-red-600'}`}>
                          {improvement >= 0 ? '+' : ''}{improvement}
                        </div>
                        <div className="text-xs text-slate-400">Tiến triển</div>
                      </div>
                    )}
                    <div className="flex gap-2">
                      <button className="p-2 text-blue-600 hover:bg-blue-50 rounded-xl transition-colors" title="Xem">
                        <Eye size={16} />
                      </button>
                      <button className="p-2 text-slate-500 hover:bg-slate-100 rounded-xl transition-colors" title="Tải về">
                        <Download size={16} />
                      </button>
                    </div>
                  </div>
                </div>

                {/* Session timeline */}
                {patientSessions.length > 0 && (
                  <div className="mt-4 pt-4 border-t border-slate-100">
                    <p className="text-xs font-semibold text-slate-500 mb-2">Lịch sử phiên đo</p>
                    <div className="flex gap-2 overflow-x-auto pb-1">
                      {[...patientSessions].reverse().map((s) => (
                        <div
                          key={s.id}
                          className={`flex-shrink-0 px-3 py-1.5 rounded-lg text-center text-xs border ${
                            s.status === 'normal' ? 'bg-emerald-50 border-emerald-200 text-emerald-700' :
                            s.status === 'warning' ? 'bg-amber-50 border-amber-200 text-amber-700' :
                            'bg-red-50 border-red-200 text-red-700'
                          }`}
                        >
                          <div className="font-bold">#{s.sessionNumber}</div>
                          <div>{s.metrics.overallScore}đ</div>
                          <div className="text-[10px] opacity-70">{formatDate(s.date).slice(0, 5)}</div>
                        </div>
                      ))}
                    </div>
                  </div>
                )}
              </CardBody>
            </Card>
          );
        })}
      </div>
    </div>
  );
};
