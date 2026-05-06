export interface Doctor {
  id: string;
  name: string;
  email: string;
  phone: string;
  specialization: string;
  department: string;
  username: string;
  password: string;
  role: 'admin' | 'doctor';
  avatar?: string;
  createdAt: string;
}

export interface Patient {
  id: string;
  name: string;
  dob: string;
  gender: 'male' | 'female';
  phone: string;
  address: string;
  diagnosis: string;
  assignedDoctorId: string;
  medicalHistory: string;
  emergencyContact: string;
  status: 'active' | 'completed' | 'inactive';
  avatar?: string;
  createdAt: string;
}

export interface GaitMetrics {
  // Temporal-Spatial Parameters
  cadence: number;            // bước/phút
  walkingSpeed: number;       // m/s
  strideLength: number;       // m
  stepLength: number;         // m
  stepWidth: number;          // m
  doubleSupportTime: number;  // % chu kỳ
  
  // Kinematics - Knee
  kneeFlexionMax: number;     // độ
  kneeFlexionMin: number;     // độ
  kneeROM: number;            // độ
  kneeAngleStance: number;    // độ
  kneeAngleSwing: number;     // độ
  
  // Kinematics - Hip
  hipFlexionMax: number;      // độ
  hipExtensionMax: number;    // độ
  hipROM: number;             // độ
  
  // Kinematics - Ankle
  ankleDorsiflexion: number;  // độ
  anklePlantarflexion: number;// độ
  ankleROM: number;           // độ
  
  // Symmetry
  symmetryIndex: number;      // 0-100%
  leftRightRatio: number;     // tỷ lệ trái/phải
  
  // Balance
  cogSway: number;            // cm - trung tâm trọng lực
  stepTimeVariability: number;// % - biến thiên thời gian bước
  
  // Quality Score
  overallScore: number;       // 0-100
}

export interface Session {
  id: string;
  patientId: string;
  doctorId: string;
  date: string;
  duration: number;           // giây
  videoPath?: string;
  csvPath?: string;
  metrics: GaitMetrics;
  notes: string;
  status: 'normal' | 'warning' | 'critical';
  sessionNumber: number;
  createdAt: string;
}

export interface ChartDataPoint {
  date: string;
  value: number;
  label?: string;
}

export type NavItem = {
  id: string;
  label: string;
  icon: string;
  path: string;
  roles?: ('admin' | 'doctor')[];
};

export type MetricStatus = 'good' | 'normal' | 'warning' | 'poor';

export interface MetricInfo {
  label: string;
  value: number;
  unit: string;
  normalRange: [number, number];
  status: MetricStatus;
  description: string;
}
