import React, { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import {
  Plus, Search, Filter, Eye, Edit2, Trash2,
  Phone, MapPin, Calendar, User, ChevronRight
} from 'lucide-react';
import { useStore } from '../store/useStore';
import { Patient } from '../types';
import { Card, CardBody, CardHeader } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Modal } from '../components/ui/Modal';
import { Input, Select, Textarea } from '../components/ui/Input';
import { formatDate, calculateAge } from '../utils/helpers';
import toast from 'react-hot-toast';

const EMPTY_PATIENT: Omit<Patient, 'id' | 'createdAt'> = {
  name: '', dob: '', gender: 'male', phone: '', address: '',
  diagnosis: '', assignedDoctorId: '', medicalHistory: '',
  emergencyContact: '', status: 'active',
};

export const PatientsPage: React.FC = () => {
  const navigate = useNavigate();
  const { patients, doctors, addPatient, updatePatient, deletePatient, getPatientSessions } = useStore();

  const [search, setSearch] = useState('');
  const [filterStatus, setFilterStatus] = useState('all');
  const [filterDoctor, setFilterDoctor] = useState('all');

  const [showAddModal, setShowAddModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [selectedPatient, setSelectedPatient] = useState<Patient | null>(null);
  const [formData, setFormData] = useState(EMPTY_PATIENT);
  const [viewMode, setViewMode] = useState<'table' | 'grid'>('table');

  // Filter
  const filtered = patients.filter((p) => {
    const matchSearch = p.name.toLowerCase().includes(search.toLowerCase()) ||
      p.id.toLowerCase().includes(search.toLowerCase()) ||
      p.diagnosis.toLowerCase().includes(search.toLowerCase());
    const matchStatus = filterStatus === 'all' || p.status === filterStatus;
    const matchDoctor = filterDoctor === 'all' || p.assignedDoctorId === filterDoctor;
    return matchSearch && matchStatus && matchDoctor;
  });

  const handleAdd = () => {
    if (!formData.name || !formData.dob || !formData.assignedDoctorId) {
      toast.error('Vui lòng điền đầy đủ thông tin bắt buộc');
      return;
    }
    addPatient(formData);
    setShowAddModal(false);
    setFormData(EMPTY_PATIENT);
    toast.success('Thêm bệnh nhân thành công!');
  };

  const handleEdit = () => {
    if (!selectedPatient) return;
    updatePatient(selectedPatient.id, formData);
    setShowEditModal(false);
    toast.success('Cập nhật thông tin thành công!');
  };

  const handleDelete = () => {
    if (!selectedPatient) return;
    deletePatient(selectedPatient.id);
    setShowDeleteModal(false);
    toast.success('Đã xóa bệnh nhân!');
  };

  const openEdit = (p: Patient) => {
    setSelectedPatient(p);
    setFormData({ ...p });
    setShowEditModal(true);
  };

  const openDelete = (p: Patient) => {
    setSelectedPatient(p);
    setShowDeleteModal(true);
  };

  const PatientForm = () => (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <Input
        label="Họ và tên" required
        placeholder="Nguyễn Văn A"
        value={formData.name}
        onChange={(e) => setFormData({ ...formData, name: e.target.value })}
        className="sm:col-span-2"
      />
      <Input
        label="Ngày sinh" required type="date"
        value={formData.dob}
        onChange={(e) => setFormData({ ...formData, dob: e.target.value })}
      />
      <Select
        label="Giới tính" required
        value={formData.gender}
        onChange={(e) => setFormData({ ...formData, gender: e.target.value as 'male' | 'female' })}
        options={[{ value: 'male', label: 'Nam' }, { value: 'female', label: 'Nữ' }]}
      />
      <Input
        label="Số điện thoại"
        placeholder="09xxxxxxxx"
        value={formData.phone}
        onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
      />
      <Select
        label="Bác sĩ phụ trách" required
        value={formData.assignedDoctorId}
        onChange={(e) => setFormData({ ...formData, assignedDoctorId: e.target.value })}
        options={[
          { value: '', label: '-- Chọn bác sĩ --' },
          ...doctors.map((d) => ({ value: d.id, label: d.name })),
        ]}
      />
      <Textarea
        label="Chẩn đoán"
        placeholder="Mô tả chẩn đoán..."
        value={formData.diagnosis}
        onChange={(e) => setFormData({ ...formData, diagnosis: e.target.value })}
        className="sm:col-span-2"
        rows={2}
      />
      <Textarea
        label="Địa chỉ"
        placeholder="Địa chỉ bệnh nhân..."
        value={formData.address}
        onChange={(e) => setFormData({ ...formData, address: e.target.value })}
        className="sm:col-span-2"
        rows={2}
      />
      <Textarea
        label="Tiền sử bệnh"
        placeholder="Các bệnh lý nền, tiền sử..."
        value={formData.medicalHistory}
        onChange={(e) => setFormData({ ...formData, medicalHistory: e.target.value })}
        className="sm:col-span-2"
        rows={2}
      />
      <Input
        label="Liên hệ khẩn cấp"
        placeholder="Tên - Số điện thoại"
        value={formData.emergencyContact}
        onChange={(e) => setFormData({ ...formData, emergencyContact: e.target.value })}
        className="sm:col-span-2"
      />
      <Select
        label="Trạng thái"
        value={formData.status}
        onChange={(e) => setFormData({ ...formData, status: e.target.value as Patient['status'] })}
        options={[
          { value: 'active', label: 'Đang điều trị' },
          { value: 'completed', label: 'Hoàn thành' },
          { value: 'inactive', label: 'Tạm dừng' },
        ]}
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
              placeholder="Tìm theo tên, chẩn đoán..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              className="w-full pl-9 pr-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20 focus:border-blue-400"
            />
          </div>
          <select
            value={filterStatus}
            onChange={(e) => setFilterStatus(e.target.value)}
            className="px-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          >
            <option value="all">Tất cả trạng thái</option>
            <option value="active">Đang điều trị</option>
            <option value="completed">Hoàn thành</option>
            <option value="inactive">Tạm dừng</option>
          </select>
          <select
            value={filterDoctor}
            onChange={(e) => setFilterDoctor(e.target.value)}
            className="px-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          >
            <option value="all">Tất cả bác sĩ</option>
            {doctors.map((d) => (
              <option key={d.id} value={d.id}>{d.name}</option>
            ))}
          </select>
        </div>
        <Button
          variant="primary"
          icon={<Plus size={16} />}
          onClick={() => { setFormData(EMPTY_PATIENT); setShowAddModal(true); }}
        >
          Thêm bệnh nhân
        </Button>
      </div>

      {/* Summary */}
      <div className="grid grid-cols-3 gap-3">
        {[
          { label: 'Đang điều trị', count: patients.filter(p => p.status === 'active').length, color: 'text-emerald-600 bg-emerald-50' },
          { label: 'Hoàn thành', count: patients.filter(p => p.status === 'completed').length, color: 'text-blue-600 bg-blue-50' },
          { label: 'Tạm dừng', count: patients.filter(p => p.status === 'inactive').length, color: 'text-slate-500 bg-slate-50' },
        ].map(s => (
          <div key={s.label} className={`rounded-xl ${s.color.split(' ')[1]} px-4 py-3 text-center`}>
            <div className={`text-xl font-bold ${s.color.split(' ')[0]}`}>{s.count}</div>
            <div className="text-xs text-slate-500 mt-0.5">{s.label}</div>
          </div>
        ))}
      </div>

      {/* Table */}
      <Card>
        <CardHeader
          title={`Danh sách bệnh nhân (${filtered.length})`}
          subtitle="Kéo ngang để xem đầy đủ"
        />
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead className="bg-slate-50/80">
              <tr>
                {['Bệnh nhân', 'Tuổi / Giới', 'Chẩn đoán', 'Bác sĩ', 'Phiên đo', 'Trạng thái', 'Thao tác'].map((h) => (
                  <th key={h} className="text-left text-xs font-semibold text-slate-500 px-4 py-3 first:pl-5 last:pr-5">
                    {h}
                  </th>
                ))}
              </tr>
            </thead>
            <tbody>
              {filtered.length === 0 ? (
                <tr>
                  <td colSpan={7} className="text-center py-12 text-slate-400 text-sm">
                    Không tìm thấy bệnh nhân nào
                  </td>
                </tr>
              ) : (
                filtered.map((patient) => {
                  const doctor = doctors.find((d) => d.id === patient.assignedDoctorId);
                  const patientSessions = getPatientSessions(patient.id);
                  const lastSession = patientSessions[0];

                  return (
                    <tr key={patient.id} className="border-t border-slate-100 hover:bg-blue-50/30 transition-colors">
                      <td className="px-5 py-3.5">
                        <div className="flex items-center gap-3">
                          <div className="w-9 h-9 bg-gradient-to-br from-blue-400 to-violet-500 rounded-xl flex items-center justify-center text-white text-sm font-bold flex-shrink-0">
                            {patient.name.split(' ').pop()?.charAt(0)}
                          </div>
                          <div>
                            <p className="text-sm font-semibold text-slate-800">{patient.name}</p>
                            <p className="text-xs text-slate-400">{patient.id}</p>
                          </div>
                        </div>
                      </td>
                      <td className="px-4 py-3.5">
                        <p className="text-sm text-slate-700">{calculateAge(patient.dob)} tuổi</p>
                        <p className="text-xs text-slate-400">{patient.gender === 'male' ? '♂ Nam' : '♀ Nữ'}</p>
                      </td>
                      <td className="px-4 py-3.5 max-w-[200px]">
                        <p className="text-sm text-slate-700 truncate" title={patient.diagnosis}>
                          {patient.diagnosis}
                        </p>
                        <p className="text-xs text-slate-400">{formatDate(patient.createdAt)}</p>
                      </td>
                      <td className="px-4 py-3.5">
                        <p className="text-sm text-slate-700">{doctor?.name.replace('BS. ', '') || 'N/A'}</p>
                        <p className="text-xs text-slate-400">{doctor?.specialization}</p>
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex items-center gap-2">
                          <span className="text-sm font-semibold text-slate-800">{patientSessions.length}</span>
                          {lastSession && (
                            <Badge status={lastSession.status} />
                          )}
                        </div>
                        {lastSession && (
                          <p className="text-xs text-slate-400">Gần nhất: {formatDate(lastSession.date)}</p>
                        )}
                      </td>
                      <td className="px-4 py-3.5">
                        <Badge status={patient.status} size="md" />
                      </td>
                      <td className="px-4 py-3.5">
                        <div className="flex items-center gap-1">
                          <button
                            onClick={() => navigate(`/patients/${patient.id}`)}
                            className="p-1.5 text-blue-600 hover:bg-blue-50 rounded-lg transition-colors"
                            title="Xem chi tiết"
                          >
                            <Eye size={15} />
                          </button>
                          <button
                            onClick={() => openEdit(patient)}
                            className="p-1.5 text-slate-600 hover:bg-slate-100 rounded-lg transition-colors"
                            title="Chỉnh sửa"
                          >
                            <Edit2 size={15} />
                          </button>
                          <button
                            onClick={() => openDelete(patient)}
                            className="p-1.5 text-red-500 hover:bg-red-50 rounded-lg transition-colors"
                            title="Xóa"
                          >
                            <Trash2 size={15} />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })
              )}
            </tbody>
          </table>
        </div>
      </Card>

      {/* Add Modal */}
      <Modal
        isOpen={showAddModal}
        onClose={() => setShowAddModal(false)}
        title="Thêm bệnh nhân mới"
        subtitle="Điền đầy đủ thông tin bệnh nhân"
        size="xl"
        footer={
          <div className="flex justify-end gap-3">
            <Button variant="secondary" onClick={() => setShowAddModal(false)}>Hủy</Button>
            <Button variant="primary" onClick={handleAdd}>Thêm bệnh nhân</Button>
          </div>
        }
      >
        <PatientForm />
      </Modal>

      {/* Edit Modal */}
      <Modal
        isOpen={showEditModal}
        onClose={() => setShowEditModal(false)}
        title="Chỉnh sửa thông tin"
        subtitle={selectedPatient?.name}
        size="xl"
        footer={
          <div className="flex justify-end gap-3">
            <Button variant="secondary" onClick={() => setShowEditModal(false)}>Hủy</Button>
            <Button variant="primary" onClick={handleEdit}>Lưu thay đổi</Button>
          </div>
        }
      >
        <PatientForm />
      </Modal>

      {/* Delete Confirm */}
      <Modal
        isOpen={showDeleteModal}
        onClose={() => setShowDeleteModal(false)}
        title="Xác nhận xóa"
        size="sm"
        footer={
          <div className="flex justify-end gap-3">
            <Button variant="secondary" onClick={() => setShowDeleteModal(false)}>Hủy</Button>
            <Button variant="danger" onClick={handleDelete}>Xóa bệnh nhân</Button>
          </div>
        }
      >
        <div className="text-center py-4">
          <div className="w-14 h-14 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-4">
            <Trash2 size={24} className="text-red-500" />
          </div>
          <p className="text-slate-700 font-medium">Xóa bệnh nhân <span className="text-red-600">{selectedPatient?.name}</span>?</p>
          <p className="text-sm text-slate-500 mt-2">Hành động này không thể hoàn tác. Tất cả dữ liệu phiên đo sẽ bị xóa.</p>
        </div>
      </Modal>
    </div>
  );
};
