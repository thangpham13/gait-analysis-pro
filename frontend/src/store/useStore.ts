import { create } from "zustand";
import { persist } from "zustand/middleware";
import { Patient, Doctor, Session } from "../types";
import { generateId, generateMockSessions } from "../utils/helpers";

interface AppState {
  // Auth
  currentUser: Doctor | null;
  isAuthenticated: boolean;
  login: (username: string, password: string) => boolean;
  logout: () => void;

  // Patients
  patients: Patient[];
  addPatient: (patient: Omit<Patient, "id" | "createdAt">) => void;
  updatePatient: (id: string, data: Partial<Patient>) => void;
  deletePatient: (id: string) => void;
  getPatient: (id: string) => Patient | undefined;

  // Doctors
  doctors: Doctor[];
  addDoctor: (doctor: Omit<Doctor, "id" | "createdAt">) => void;
  updateDoctor: (id: string, data: Partial<Doctor>) => void;
  deleteDoctor: (id: string) => void;

  // Sessions
  sessions: Session[];
  addSession: (session: Omit<Session, "id" | "createdAt">) => void;
  updateSession: (id: string, data: Partial<Session>) => void;
  deleteSession: (id: string) => void;
  getPatientSessions: (patientId: string) => Session[];

  // UI
  sidebarOpen: boolean;
  toggleSidebar: () => void;
}

const MOCK_DOCTORS: Doctor[] = [
  {
    id: "dr001",
    name: "BS. Phạm Ngọc Thắng",
    email: "thang.pham@hospital.vn",
    phone: "0853941135",
    specialization: "Phục hồi chức năng",
    department: "Khoa PHCN",
    username: "admin",
    password: "admin123",
    role: "admin",
    avatar: "",
    createdAt: "2026-04-16",
  },
  {
    id: "dr003",
    name: "ThS. Gấu dâu",
    email: "gaudau@hospital.vn",
    phone: "0912345678",
    specialization: "Vật lý trị liệu",
    department: "Khoa PHCN",
    username: "tuan.le",
    password: "doctor123",
    role: "doctor",
    avatar: "",
    createdAt: "2026-04-16",
  },
];

const MOCK_PATIENTS: Patient[] = [
  {
    id: "pt001",
    name: "Đỗ Hữu Mạnh",
    dob: "2005-12-25",
    gender: "male",
    phone: "0932112233",
    address: "abc",
    diagnosis: "Đột quỵ não",
    assignedDoctorId: "dr001",
    medicalHistory: "Tăng huyết áp",
    emergencyContact: "abc - 0911223344",
    status: "active",
    createdAt: "2024-06-01",
  },
  {
    id: "pt002",
    name: "Nguyễn Thanh Bình",
    dob: "2005-03-30",
    gender: "male",
    phone: "0944556677",
    address: "xyz",
    diagnosis: "Đột quỵ",
    assignedDoctorId: "dr002",
    medicalHistory: "Cao huyết áp",
    emergencyContact: "abc - 0955667788",
    status: "active",
    createdAt: "2024-06-15",
  },
];

export const useStore = create<AppState>()(
  persist(
    (set, get) => ({
      // Auth
      currentUser: null,
      isAuthenticated: false,
      login: (username, password) => {
        const doctors = get().doctors;
        const doctor = doctors.find(
          (d) => d.username === username && d.password === password,
        );
        if (doctor) {
          set({ currentUser: doctor, isAuthenticated: true });
          return true;
        }
        return false;
      },
      logout: () => set({ currentUser: null, isAuthenticated: false }),

      // Patients
      patients: MOCK_PATIENTS,
      addPatient: (data) =>
        set((state) => ({
          patients: [
            ...state.patients,
            {
              ...data,
              id: generateId("pt"),
              createdAt: new Date().toISOString().split("T")[0],
            },
          ],
        })),
      updatePatient: (id, data) =>
        set((state) => ({
          patients: state.patients.map((p) =>
            p.id === id ? { ...p, ...data } : p,
          ),
        })),
      deletePatient: (id) =>
        set((state) => ({
          patients: state.patients.filter((p) => p.id !== id),
        })),
      getPatient: (id) => get().patients.find((p) => p.id === id),

      // Doctors
      doctors: MOCK_DOCTORS,
      addDoctor: (data) =>
        set((state) => ({
          doctors: [
            ...state.doctors,
            {
              ...data,
              id: generateId("dr"),
              createdAt: new Date().toISOString().split("T")[0],
            },
          ],
        })),
      updateDoctor: (id, data) =>
        set((state) => ({
          doctors: state.doctors.map((d) =>
            d.id === id ? { ...d, ...data } : d,
          ),
        })),
      deleteDoctor: (id) =>
        set((state) => ({
          doctors: state.doctors.filter((d) => d.id !== id),
        })),

      // Sessions
      sessions: generateMockSessions(MOCK_PATIENTS),
      addSession: (data) =>
        set((state) => ({
          sessions: [
            ...state.sessions,
            {
              ...data,
              id: generateId("ss"),
              createdAt: new Date().toISOString().split("T")[0],
            },
          ],
        })),
      updateSession: (id, data) =>
        set((state) => ({
          sessions: state.sessions.map((s) =>
            s.id === id ? { ...s, ...data } : s,
          ),
        })),
      deleteSession: (id) =>
        set((state) => ({
          sessions: state.sessions.filter((s) => s.id !== id),
        })),
      getPatientSessions: (patientId) =>
        get().sessions.filter((s) => s.patientId === patientId),

      // UI
      sidebarOpen: true,
      toggleSidebar: () =>
        set((state) => ({ sidebarOpen: !state.sidebarOpen })),
    }),
    {
      name: "gaitcare-storage",
      partialize: (state) => ({
        patients: state.patients,
        doctors: state.doctors,
        sessions: state.sessions,
        isAuthenticated: state.isAuthenticated,
        currentUser: state.currentUser,
      }),
    },
  ),
);
