import React, { useState } from 'react';
import { Plus, Search, Edit2, Trash2, UserCog, Mail, Phone, Shield } from 'lucide-react';
import { useStore } from '../store/useStore';
import { Doctor } from '../types';
import { Card, CardHeader } from '../components/ui/Card';
import { Button } from '../components/ui/Button';
import { Badge } from '../components/ui/Badge';
import { Modal } from '../components/ui/Modal';
import { Input, Select } from '../components/ui/Input';
import { formatDate } from '../utils/helpers';
import toast from 'react-hot-toast';

const EMPTY_DOCTOR: Omit<Doctor, 'id' | 'createdAt'> = {
  name: '', email: '', phone: '', specialization: '', department: '',
  username: '', password: '', role: 'doctor',
};

export const DoctorsPage: React.FC = () => {
  const { doctors, patients, addDoctor, updateDoctor, deleteDoctor } = useStore();
  const [search, setSearch] = useState('');
  const [showAddModal, setShowAddModal] = useState(false);
  const [showEditModal, setShowEditModal] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [selectedDoctor, setSelectedDoctor] = useState<Doctor | null>(null);
  const [formData, setFormData] = useState(EMPTY_DOCTOR);

  const filtered = doctors.filter(
    (d) =>
      d.name.toLowerCase().includes(search.toLowerCase()) ||
      d.email.toLowerCase().includes(search.toLowerCase()) ||
      d.specialization.toLowerCase().includes(search.toLowerCase())
  );

  const handleAdd = () => {
    if (!formData.name || !formData.username || !formData.password) {
      toast.error('Vui lòng điền đầy đủ thông tin');
      return;
    }
    addDoctor(formData);
    setShowAddModal(false);
    setFormData(EMPTY_DOCTOR);
    toast.success('Thêm bác sĩ thành công!');
  };

  const handleEdit = () => {
    if (!selectedDoctor) return;
    updateDoctor(selectedDoctor.id, formData);
    setShowEditModal(false);
    toast.success('Cập nhật thông tin thành công!');
  };

  const handleDelete = () => {
    if (!selectedDoctor) return;
    deleteDoctor(selectedDoctor.id);
    setShowDeleteModal(false);
    toast.success('Đã xóa bác sĩ!');
  };

  const openEdit = (d: Doctor) => {
    setSelectedDoctor(d);
    setFormData({ ...d });
    setShowEditModal(true);
  };

  const DoctorForm = () => (
    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
      <Input
        label="Họ và tên" required placeholder="BS. Nguyễn Văn A"
        value={formData.name}
        onChange={(e) => setFormData({ ...formData, name: e.target.value })}
        className="sm:col-span-2"
      />
      <Input
        label="Email" type="email" placeholder="doctor@hospital.vn"
        value={formData.email}
        onChange={(e) => setFormData({ ...formData, email: e.target.value })}
      />
      <Input
        label="Số điện thoại" placeholder="09xxxxxxxx"
        value={formData.phone}
        onChange={(e) => setFormData({ ...formData, phone: e.target.value })}
      />
      <Input
        label="Chuyên khoa" placeholder="Phục hồi chức năng"
        value={formData.specialization}
        onChange={(e) => setFormData({ ...formData, specialization: e.target.value })}
      />
      <Input
        label="Khoa/Phòng" placeholder="Khoa PHCN"
        value={formData.department}
        onChange={(e) => setFormData({ ...formData, department: e.target.value })}
      />
      <Input
        label="Tên đăng nhập" required placeholder="doctor.name"
        value={formData.username}
        onChange={(e) => setFormData({ ...formData, username: e.target.value })}
      />
      <Input
        label="Mật khẩu" required type="password" placeholder="••••••••"
        value={formData.password}
        onChange={(e) => setFormData({ ...formData, password: e.target.value })}
      />
      <Select
        label="Vai trò"
        value={formData.role}
        onChange={(e) => setFormData({ ...formData, role: e.target.value as 'admin' | 'doctor' })}
        options={[
          { value: 'doctor', label: 'Bác sĩ' },
          { value: 'admin', label: 'Quản trị viên' },
        ]}
      />
    </div>
  );

  return (
    <div className="space-y-5">
      <div className="flex flex-wrap gap-3 items-center justify-between">
        <div className="relative flex-1 min-w-[200px] max-w-xs">
          <Search size={15} className="absolute left-3 top-1/2 -translate-y-1/2 text-slate-400" />
          <input
            placeholder="Tìm kiếm bác sĩ..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            className="w-full pl-9 pr-3 py-2 text-sm rounded-xl border border-slate-200 bg-white focus:outline-none focus:ring-2 focus:ring-blue-500/20"
          />
        </div>
        <Button variant="primary" icon={<Plus size={16} />} onClick={() => { setFormData(EMPTY_DOCTOR); setShowAddModal(true); }}>
          Thêm bác sĩ
        </Button>
      </div>

      {/* Grid of doctors */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-3 gap-4">
        {filtered.map((doctor) => {
          const patientCount = patients.filter((p) => p.assignedDoctorId === doctor.id).length;
          return (
            <div key={doctor.id} className="bg-white rounded-2xl border border-slate-100 shadow-sm p-5 card-hover">
              <div className="flex items-start justify-between mb-4">
                <div className="flex items-center gap-3">
                  <div className="w-12 h-12 bg-gradient-to-br from-blue-500 to-violet-500 rounded-xl flex items-center justify-center text-white text-lg font-bold">
                    {doctor.name.split(' ').pop()?.charAt(0)}
                  </div>
                  <div>
                    <h3 className="font-semibold text-slate-800 text-sm">{doctor.name}</h3>
                    <p className="text-xs text-slate-500">{doctor.specialization}</p>
                  </div>
                </div>
                <Badge status={doctor.role} />
              </div>

              <div className="space-y-2 mb-4">
                <div className="flex items-center gap-2 text-xs text-slate-500">
                  <Mail size={12} className="flex-shrink-0" />
                  <span className="truncate">{doctor.email}</span>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-500">
                  <Phone size={12} className="flex-shrink-0" />
                  <span>{doctor.phone}</span>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-500">
                  <UserCog size={12} className="flex-shrink-0" />
                  <span>{doctor.department}</span>
                </div>
                <div className="flex items-center gap-2 text-xs text-slate-500">
                  <Shield size={12} className="flex-shrink-0" />
                  <span>@{doctor.username}</span>
                </div>
              </div>

              <div className="flex items-center justify-between border-t border-slate-100 pt-3">
                <div className="text-center">
                  <div className="text-lg font-bold text-blue-600">{patientCount}</div>
                  <div className="text-[10px] text-slate-400">Bệnh nhân</div>
                </div>
                <div className="text-center">
                  <div className="text-xs text-slate-500">{formatDate(doctor.createdAt)}</div>
                  <div className="text-[10px] text-slate-400">Ngày vào</div>
                </div>
                <div className="flex gap-1">
                  <button
                    onClick={() => openEdit(doctor)}
                    className="p-1.5 text-slate-500 hover:bg-slate-100 rounded-lg transition-colors"
                  >
                    <Edit2 size={14} />
                  </button>
                  <button
                    onClick={() => { setSelectedDoctor(doctor); setShowDeleteModal(true); }}
                    className="p-1.5 text-red-500 hover:bg-red-50 rounded-lg transition-colors"
                  >
                    <Trash2 size={14} />
                  </button>
                </div>
              </div>
            </div>
          );
        })}
      </div>

      {/* Modals */}
      <Modal isOpen={showAddModal} onClose={() => setShowAddModal(false)} title="Thêm bác sĩ mới" size="xl"
        footer={<div className="flex justify-end gap-3"><Button variant="secondary" onClick={() => setShowAddModal(false)}>Hủy</Button><Button variant="primary" onClick={handleAdd}>Thêm bác sĩ</Button></div>}
      >
        <DoctorForm />
      </Modal>

      <Modal isOpen={showEditModal} onClose={() => setShowEditModal(false)} title="Chỉnh sửa thông tin" subtitle={selectedDoctor?.name} size="xl"
        footer={<div className="flex justify-end gap-3"><Button variant="secondary" onClick={() => setShowEditModal(false)}>Hủy</Button><Button variant="primary" onClick={handleEdit}>Lưu</Button></div>}
      >
        <DoctorForm />
      </Modal>

      <Modal isOpen={showDeleteModal} onClose={() => setShowDeleteModal(false)} title="Xóa bác sĩ" size="sm"
        footer={<div className="flex justify-end gap-3"><Button variant="secondary" onClick={() => setShowDeleteModal(false)}>Hủy</Button><Button variant="danger" onClick={handleDelete}>Xóa</Button></div>}
      >
        <div className="text-center py-4">
          <div className="w-14 h-14 bg-red-100 rounded-full flex items-center justify-center mx-auto mb-4">
            <Trash2 size={24} className="text-red-500" />
          </div>
          <p className="text-slate-700">Xóa <strong>{selectedDoctor?.name}</strong>?</p>
          <p className="text-sm text-slate-500 mt-2">Hành động không thể hoàn tác.</p>
        </div>
      </Modal>
    </div>
  );
};
