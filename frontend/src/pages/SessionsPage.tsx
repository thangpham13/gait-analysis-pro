import React, { useState } from 'react';
import {
  Plus, Search, Eye, Edit2, Trash2, Activity, Clock,
  Download, Filter, TrendingUp
} from 'lucide-react';
import { useStore } from '../store/useStore';
import { Session, GaitMetrics } from '../types';
import { Card, CardHeader, CardBody } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Modal } from '../components/ui/Modal';
import { Input, Select, Textarea } from '../components/ui/Input';
import { formatDate, formatDuration, getScoreColor, generateId } from '../utils/helpers';
import toast from 'react-hot-toast';

const DEFAULT_METRICS: GaitMetrics = {
  cadence: 95, walkingSpeed: 0.8, strideLength: 1.0, stepLength: 0.5, stepWidth: 12, doubleSupportTime: 28,
  kneeFlexionMax: 55, kneeFlexionMin: 5, kneeROM: 50, kneeAngleStance: 5, kneeAngleSwing: 47,
  hipFlexionMax: 28, hipExtensionMax: 12, hipROM: 40,
  ankleDorsiflexion: 10, anklePlantarflexion: 18, ankleROM: 28,
  symmetryIndex: 75, leftRightRatio: 0.92,
  cogSway: 5, stepTimeVariability: 12,
  overallScore: 58,
};

export const SessionsPage: React.FC = () => {
  const { sessions, patients, doctors, addSession, deleteSession, currentUser } = useStore();

  const [search, setSearch] = useState('');
  const [filterStatus, setFilterStatus] = useState('all');
  const [filterPatient, setFilterPatient] = useState('all');
  const [showAddModal, setShowAddModal] = useState(false);
  const [showDetailModal, setShowDetailModal] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [selectedSession, setSelectedSession] = useState<Session | null>(null);

  const [formData, setFormData] = useState({
    patientId: '',
    date: new Date().toISOString().split('T')[0],
    duration: 300,
    notes: '',
    metrics: DEFAULT_METRICS,
  });

  const filtered = sessions.filter((s) => {
    const patient = patients.find((p) => p.id === s.patientId);
    const matchSearch = (patient?.name || '').toLowerCase().includes(search.toLowerCase());
    const matchStatus = filterStatus === 'all' || s.status === filterStatus;
    const matchPatient = filterPatient === 'all' || s.patientId === filterPatient;
    return matchSearch && matchStatus && matchPatient;
  });

  const handleAdd = () => {
    if (!formData.patientId) {
      toast.error('Vui lòng chọn bệnh nhân');
      return;
    }
    const patientSessions = sessions.filter(s => s.patientId === formData.patientId);
    const score = formData.metrics.overallScore;
    addSession({
      ...formData,
      doctorId: currentUser?.id || 'dr001',
      status: score >= 70 ? 'normal' : score >= 50 ? 'warning' : 'critical',
      sessionNumber: patientSessions.length + 1,
    });
    setShowAddModal(false);
    toast.success('Đã thêm phiên đo mới!');
  };

  const handleDelete = () => {
    if (!selectedSession) return;
    deleteSession(selectedSession.id);
    setShowDeleteModal(false);
    toast.success('Đã xóa phiên đo!');
  };

  const MetricInput = ({ label, field, unit }: { label: string; field: keyof GaitMetrics; unit: string }) => (
    <div>
      <label className="block text-xs font-medium text-slate-600 mb-1">{label} ({unit})</label>
      <input
        type="number"
        step="0.01"
        value={formData.metrics[field]}
        onChange={(e) => setFormData({
          ...formData,
          metrics: { ...formData.metrics, [field]: parseFloat(e.target.value) || 0 }
        })}
        className="w-full px-3 py-2 text-sm rounded-xl border border-slate-200 focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-400"
      />
    </div>
  );

  return (
    <div className="space-y-5">
      {/* Toolbar */}
      <div className="flex flex-wrap gap-3 items-center justify-between">
        <div className="flex flex-wrap gap-2 flex-1">
          <div className="relative flex-1 min-w-[200px] max-w-xs">
            <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
            <input
              placeholder="Tìm theo tên bệnh nhân..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-9 pr-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
            />
          </div>
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
            className="px-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none"
          >
            <option value="all">Tất cả trạng thái</option>
            <option value="normal">Bình thường</option>
            <option value="warning">Cần chú ý</option>
            <option value="critical">Nghiêm trọng</option>
          </select>
          <select
            value={filterPatient}
            onChange={(e) => setFilterPatient(e.target.value)}
            className="px-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none"
          >
            <option value="all">Tất cả bệnh nhân</option>
            {patients.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
          </select>
        </div>
        <Button variant="primary" icon={<Plus size={16} />} onClick={() => setShowAddModal(true)}>
          Thêm phiên đo
        </Button>
      </div>

      {/* Summary cards */}
      <div className="grid grid-cols-3 gap-3">
        {[
          { label: 'Bình thường', count: sessions.filter(s => s.status === 'normal').length, color: 'text-emerald-600 bg-emerald-50 border-emerald-100' },
          { label: 'Cần chú ý', count: sessions.filter(s => s.status === 'warning').length, color: 'text-amber-600 bg-amber-50 border-amber-100' },
          { label: 'Nghiêm trọng', count: sessions.filter(s => s.status === 'critical').length, color: 'text-red-600 bg-red-50 border-red-100' },
        ].map(s => (
          <div key={s.label} className={`rounded-xl px-4 py-3 text-center border ${s.color}`}>
            <div className={`text-xl font-bold`}>{s.count}</div>
            <div className="text-xs text-slate-500 mt-0.5">{s.label}</div>
          </div>
        ))}
      </div>

      {/* Table */}
      <Card>
        <CardHeader
          title={`Danh sách phiên đo (${filtered.length})`}
          icon={<div className="w-8 h-8 bg-blue-50 rounded-lg flex items-center justify-center"><Activity size={16} className="text-blue-600" /></div>}
        />
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-slate-50/80">
              <tr>
                {['Bệnh nhân', 'Ngày đo', 'Phiên', 'Tốc độ', 'ROM Gối', 'Đối xứng', 'Thời gian', 'Điểm', 'Trạng thái', ''].map(h => (
                  <th key={h} className="text-left text-xs font-semibold text-slate-500 px-4 py-3">{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.length === 0 ? (
                <tr><td colSpan={10} className="text-center py-12 text-slate-400 text-sm">Không có phiên đo</td></tr>
              ) : filtered.map((session) => {
                const patient = patients.find((p) => p.id === session.patientId);
                return (
                  <tr key={session.id} className="border-t border-slate-100 hover:bg-slate-50/50 transition-colors">
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-2.5">
                        <div className="w-8 h-8 bg-gradient-to-br from-blue-400 to-violet-500 rounded-lg flex items-center justify-center text-white text-xs font-bold flex-shrink-0">
                          {patient?.name.split(' ').pop()?.charAt(0) || '?'}
                        </div>
                        <span className="text-sm font-medium text-slate-700">{patient?.name || 'N/A'}</span>
                      </div>
                    </td>
                    <td className="px-4 py-3.5 text-sm text-slate-600">{formatDate(session.date)}</td>
                    <td className="px-4 py-3.5 text-sm text-slate-600">#{session.sessionNumber}</td>
                    <td className="px-4 py-3.5 text-sm text-slate-600">{session.metrics.walkingSpeed} m/s</td>
                    <td className="px-4 py-3.5 text-sm text-slate-600">{session.metrics.kneeROM}°</td>
                    <td className="px-4 py-3.5 text-sm text-slate-600">{session.metrics.symmetryIndex}%</td>
                    <td className="px-4 py-3.5 text-sm text-slate-500">{formatDuration(session.duration)}</td>
                    <td className="px-4 py-3.5">
                      <span className={`text-sm font-bold ${getScoreColor(session.metrics.overallScore)}`}>
                        {session.metrics.overallScore}
                      </span>
                      <span className="text-xs text-slate-400">/100</span>
                    </td>
                    <td className="px-4 py-3.5"><Badge status={session.status} /></td>
                    <td className="px-4 py-3.5">
                      <div className="flex items-center gap-1">
                        <button
                          onClick={() => { setSelectedSession(session); setShowDetailModal(true); }}
                          className="p-1.5 text-blue-600 hover:bg-blue-50 rounded-lg"
                          title="Chi tiết"
                        >
                          <Eye size={14} />
                        </button>
                        <button
                          onClick={() => { setSelectedSession(session); setShowDeleteModal(true); }}
                          className="p-1.5 text-red-500 hover:bg-red-50 rounded-lg"
                          title="Xóa"
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Add Session Modal */}
      <Modal
        isOpen={showAddModal}
        onClose={() => setShowAddModal(false)}
        title="Thêm phiên đo mới"
        subtitle="Nhập kết quả từ phần mềm MediaPipe"
        size="2xl"
        footer={
          <div className="flex justify-end gap-3">
            <Button variant="secondary" onClick={() => setShowAddModal(false)}>Hủy</Button>
            <Button variant="primary" onClick={handleAdd}>Lưu phiên đo</Button>
          </div>
        }
      >
        <div className="space-y-5">
          <div className="grid grid-cols-2 gap-4">
            <Select
              label="Bệnh nhân" required
              value={formData.patientId}
              onChange={(e) => setFormData({ ...formData, patientId: e.target.value })}
              options={[
                { value: '', label: '-- Chọn bệnh nhân --' },
                ...patients.map(p => ({ value: p.id, label: p.name })),
              ]}
            />
            <Input
              label="Ngày đo" type="date" required
              value={formData.date}
              onChange={(e) => setFormData({ ...formData, date: e.target.value })}
            />
            <Input
              label="Thời gian (giây)"
              type="number"
              value={formData.duration}
              onChange={(e) => setFormData({ ...formData, duration: parseInt(e.target.value) || 0 })}
            />
          </div>

          {/* Metrics sections */}
          <div>
            <h4 className="text-sm font-semibold text-slate-700 mb-3 flex items-center gap-2">
              <div className="w-1 h-4 bg-blue-500 rounded" />
              Chỉ số Không-Thời gian
            </h4>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              <MetricInput label="Tốc độ" field="walkingSpeed" unit="m/s" />
              <MetricInput label="Nhịp bước" field="cadence" unit="bước/ph" />
              <MetricInput label="Sải bước" field="strideLength" unit="m" />
              <MetricInput label="Bước đơn" field="stepLength" unit="m" />
              <MetricInput label="Rộng bước" field="stepWidth" unit="cm" />
              <MetricInput label="2 chân chống" field="doubleSupportTime" unit="%" />
            </div>
          </div>

          <div>
            <h4 className="text-sm font-semibold text-slate-700 mb-3 flex items-center gap-2">
              <div className="w-1 h-4 bg-violet-500 rounded" />
              Kinematics (ROM)
            </h4>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              <MetricInput label="ROM Gối" field="kneeROM" unit="°" />
              <MetricInput label="Gập gối max" field="kneeFlexionMax" unit="°" />
              <MetricInput label="ROM Háng" field="hipROM" unit="°" />
              <MetricInput label="Gập háng" field="hipFlexionMax" unit="°" />
              <MetricInput label="ROM Cổ chân" field="ankleROM" unit="°" />
              <MetricInput label="Gập lưng cổ chân" field="ankleDorsiflexion" unit="°" />
            </div>
          </div>

          <div>
            <h4 className="text-sm font-semibold text-slate-700 mb-3 flex items-center gap-2">
              <div className="w-1 h-4 bg-emerald-500 rounded" />
              Đối xứng & Thăng bằng
            </h4>
            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              <MetricInput label="Đối xứng" field="symmetryIndex" unit="%" />
              <MetricInput label="Dao động COG" field="cogSway" unit="cm" />
              <MetricInput label="Biến thiên bước" field="stepTimeVariability" unit="%" />
              <MetricInput label="Điểm tổng thể" field="overallScore" unit="điểm" />
            </div>
          </div>

          <Textarea
            label="Ghi chú lâm sàng"
            placeholder="Nhận xét về buổi tập, tiến triển của bệnh nhân..."
            value={formData.notes}
            onChange={(e) => setFormData({ ...formData, notes: e.target.value })}
            rows={3}
          />
        </div>
      </Modal>

      {/* Detail Modal */}
      {selectedSession && (
        <Modal
          isOpen={showDetailModal}
          onClose={() => setShowDetailModal(false)}
          title={`Chi tiết phiên đo #${selectedSession.sessionNumber}`}
          subtitle={`${patients.find(p => p.id === selectedSession.patientId)?.name} • ${formatDate(selectedSession.date)}`}
          size="xl"
        >
          <div className="space-y-4">
            <div className="flex items-center justify-between">
              <Badge status={selectedSession.status} size="md" />
              <span className={`text-2xl font-bold ${getScoreColor(selectedSession.metrics.overallScore)}`}>
                {selectedSession.metrics.overallScore}/100
              </span>
            </div>

            <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
              {[
                { label: 'Tốc độ', value: `${selectedSession.metrics.walkingSpeed} m/s` },
                { label: 'Nhịp bước', value: `${selectedSession.metrics.cadence} b/ph` },
                { label: 'Sải bước', value: `${selectedSession.metrics.strideLength} m` },
                { label: 'ROM Gối', value: `${selectedSession.metrics.kneeROM}°` },
                { label: 'ROM Háng', value: `${selectedSession.metrics.hipROM}°` },
                { label: 'ROM Cổ chân', value: `${selectedSession.metrics.ankleROM}°` },
                { label: 'Đối xứng', value: `${selectedSession.metrics.symmetryIndex}%` },
                { label: 'Dao động COG', value: `${selectedSession.metrics.cogSway} cm` },
                { label: 'Thời gian', value: formatDuration(selectedSession.duration) },
              ].map(m => (
                <div key={m.label} className="bg-slate-50 rounded-xl px-3 py-2.5 text-center">
                  <div className="text-sm font-bold text-slate-800">{m.value}</div>
                  <div className="text-xs text-slate-500 mt-0.5">{m.label}</div>
                </div>
              ))}
            </div>

            {selectedSession.notes && (
              <div className="bg-blue-50 rounded-xl p-3">
                <p className="text-xs font-semibold text-blue-700 mb-1">Ghi chú lâm sàng</p>
                <p className="text-sm text-slate-700">{selectedSession.notes}</p>
              </div>
            )}
          </div>
        </Modal>
      )}

      {/* Delete confirm */}
      <Modal
        isOpen={showDeleteModal}
        onClose={() => setShowDeleteModal(false)}
        title="Xác nhận xóa phiên đo"
        size="sm"
        footer={
          <div className="flex justify-end gap-3">
            <Button variant="secondary" onClick={() => setShowDeleteModal(false)}>Hủy</Button>
            <Button variant="danger" onClick={handleDelete}>Xóa</Button>
          </div>
        }
      >
        <div className="text-center py-4">
          <div className="w-14 h-14 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-4">
            <Trash2 size={24} className="text-red-500" />
          </div>
          <p className="text-slate-600 text-sm">Xóa phiên đo #{selectedSession?.sessionNumber} không thể hoàn tác.</p>
        </div>
      </Modal>
    </div>
  );
};
