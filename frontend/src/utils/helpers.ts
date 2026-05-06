import { GaitMetrics, MetricStatus, Patient, Session } from '../types';
import { format, differenceInYears, parseISO } from 'date-fns';
import { vi } from 'date-fns/locale';

// Generate unique ID
export const generateId = (prefix: string): string => {
  return `${prefix}${Date.now().toString(36)}${Math.random().toString(36).substr(2, 5)}`;
};

// Format date
export const formatDate = (dateStr: string): string => {
  try {
    return format(parseISO(dateStr), 'dd/MM/yyyy', { locale: vi });
  } catch {
    return dateStr;
  }
};

export const formatDateTime = (dateStr: string): string => {
  try {
    return format(parseISO(dateStr), 'dd/MM/yyyy HH:mm', { locale: vi });
  } catch {
    return dateStr;
  }
};

// Calculate age
export const calculateAge = (dob: string): number => {
  try {
    return differenceInYears(new Date(), parseISO(dob));
  } catch {
    return 0;
  }
};

// Get metric status based on normal range
export const getMetricStatus = (
  value: number,
  normalMin: number,
  normalMax: number,
  lowerIsBetter = false
): MetricStatus => {
  if (lowerIsBetter) {
    if (value <= normalMax) return 'good';
    if (value <= normalMax * 1.2) return 'normal';
    if (value <= normalMax * 1.5) return 'warning';
    return 'poor';
  }
  if (value >= normalMin && value <= normalMax) return 'good';
  const range = normalMax - normalMin;
  if (value >= normalMin - range * 0.2 && value <= normalMax + range * 0.2) return 'normal';
  if (value >= normalMin - range * 0.5 && value <= normalMax + range * 0.5) return 'warning';
  return 'poor';
};

// Format duration
export const formatDuration = (seconds: number): string => {
  const mins = Math.floor(seconds / 60);
  const secs = seconds % 60;
  return `${mins}:${secs.toString().padStart(2, '0')}`;
};

// Generate mock gait metrics
const generateMetrics = (sessionNum: number, diagnosisType: string): GaitMetrics => {
  const isStroke = diagnosisType.includes('đột quỵ') || diagnosisType.includes('Đột quỵ');
  const isParkinson = diagnosisType.includes('Parkinson') || diagnosisType.includes('parkinson');
  
  // Base values with progression over sessions
  const progress = Math.min(sessionNum / 10, 1); // 0 to 1 improvement
  const noise = () => (Math.random() - 0.5) * 4;

  let baseKneeROM = isStroke ? 35 + progress * 25 : isParkinson ? 40 + progress * 20 : 55 + progress * 10;
  let baseSpeed = isStroke ? 0.5 + progress * 0.7 : isParkinson ? 0.7 + progress * 0.5 : 1.0 + progress * 0.3;
  let baseCadence = isStroke ? 65 + progress * 25 : isParkinson ? 80 + progress * 20 : 100 + progress * 15;
  let baseSymmetry = isStroke ? 60 + progress * 30 : isParkinson ? 70 + progress * 20 : 85 + progress * 10;
  let baseScore = isStroke ? 40 + progress * 40 : isParkinson ? 50 + progress * 35 : 65 + progress * 25;

  const kneeROM = Math.max(10, baseKneeROM + noise());
  const kneeFlexionMax = 20 + kneeROM * 0.8 + noise();
  const kneeFlexionMin = Math.max(0, 5 + noise());

  return {
    cadence: Math.round(baseCadence + noise()),
    walkingSpeed: Math.max(0.1, parseFloat((baseSpeed + noise() * 0.05).toFixed(2))),
    strideLength: Math.max(0.3, parseFloat(((baseSpeed / baseCadence) * 120 + noise() * 0.02).toFixed(2))),
    stepLength: Math.max(0.2, parseFloat(((baseSpeed / baseCadence) * 60 + noise() * 0.01).toFixed(2))),
    stepWidth: Math.max(5, parseFloat((12 - progress * 3 + noise() * 0.5).toFixed(1))),
    doubleSupportTime: Math.max(5, parseFloat((35 - progress * 15 + noise()).toFixed(1))),

    kneeFlexionMax: parseFloat(kneeFlexionMax.toFixed(1)),
    kneeFlexionMin: parseFloat(kneeFlexionMin.toFixed(1)),
    kneeROM: parseFloat(kneeROM.toFixed(1)),
    kneeAngleStance: parseFloat((5 + noise()).toFixed(1)),
    kneeAngleSwing: parseFloat((kneeFlexionMax * 0.85 + noise()).toFixed(1)),

    hipFlexionMax: parseFloat((25 + progress * 10 + noise()).toFixed(1)),
    hipExtensionMax: parseFloat((10 + progress * 8 + noise()).toFixed(1)),
    hipROM: parseFloat((35 + progress * 18 + noise()).toFixed(1)),

    ankleDorsiflexion: parseFloat((8 + progress * 7 + noise()).toFixed(1)),
    anklePlantarflexion: parseFloat((15 + progress * 10 + noise()).toFixed(1)),
    ankleROM: parseFloat((23 + progress * 17 + noise()).toFixed(1)),

    symmetryIndex: Math.min(100, Math.max(0, parseFloat((baseSymmetry + noise()).toFixed(1)))),
    leftRightRatio: parseFloat((1 - (1 - baseSymmetry / 100) * 0.5 + noise() * 0.01).toFixed(2)),

    cogSway: Math.max(1, parseFloat((8 - progress * 4 + noise() * 0.5).toFixed(1))),
    stepTimeVariability: Math.max(2, parseFloat((20 - progress * 12 + noise()).toFixed(1))),

    overallScore: Math.min(100, Math.max(0, Math.round(baseScore + noise()))),
  };
};

// Generate mock sessions for patients
export const generateMockSessions = (patients: Patient[]): Session[] => {
  const sessions: Session[] = [];
  const doctorIds = ['dr001', 'dr002', 'dr003'];

  patients.forEach((patient) => {
    const numSessions = patient.status === 'completed' ? 8 : Math.floor(Math.random() * 6) + 3;
    
    for (let i = 1; i <= numSessions; i++) {
      const daysAgo = (numSessions - i) * 7 + Math.floor(Math.random() * 3);
      const sessionDate = new Date();
      sessionDate.setDate(sessionDate.getDate() - daysAgo);

      const metrics = generateMetrics(i, patient.diagnosis);
      const status = metrics.overallScore >= 70 ? 'normal' : metrics.overallScore >= 50 ? 'warning' : 'critical';

      sessions.push({
        id: `ss_${patient.id}_${i}`,
        patientId: patient.id,
        doctorId: patient.assignedDoctorId || doctorIds[0],
        date: sessionDate.toISOString().split('T')[0],
        duration: 180 + Math.floor(Math.random() * 120),
        csvPath: `csv_logs/${patient.id}_session${i}.csv`,
        metrics,
        notes: i === 1
          ? 'Buổi đánh giá ban đầu. Bệnh nhân hợp tác tốt.'
          : i === numSessions
          ? 'Buổi đánh giá kết thúc chu kỳ điều trị. Tiến triển rõ rệt.'
          : `Buổi tập thứ ${i}. Bệnh nhân ${metrics.overallScore > 65 ? 'tiến bộ tốt' : 'cần tiếp tục tập luyện'}.`,
        status,
        sessionNumber: i,
        createdAt: sessionDate.toISOString().split('T')[0],
      });
    }
  });

  return sessions.sort((a, b) => new Date(b.date).getTime() - new Date(a.date).getTime());
};

// Get score color
export const getScoreColor = (score: number): string => {
  if (score >= 75) return 'text-emerald-600';
  if (score >= 55) return 'text-amber-600';
  if (score >= 35) return 'text-orange-600';
  return 'text-red-600';
};

export const getScoreBg = (score: number): string => {
  if (score >= 75) return 'bg-emerald-100';
  if (score >= 55) return 'bg-amber-100';
  if (score >= 35) return 'bg-orange-100';
  return 'bg-red-100';
};

export const getStatusLabel = (status: string): string => {
  const map: Record<string, string> = {
    active: 'Đang điều trị',
    completed: 'Hoàn thành',
    inactive: 'Tạm dừng',
    normal: 'Bình thường',
    warning: 'Cần chú ý',
    critical: 'Nghiêm trọng',
    male: 'Nam',
    female: 'Nữ',
    admin: 'Quản trị',
    doctor: 'Bác sĩ',
  };
  return map[status] || status;
};

export const getStatusColor = (status: string): string => {
  const map: Record<string, string> = {
    active: 'bg-emerald-100 text-emerald-700 border-emerald-200',
    completed: 'bg-blue-100 text-blue-700 border-blue-200',
    inactive: 'bg-slate-100 text-slate-600 border-slate-200',
    normal: 'bg-emerald-100 text-emerald-700 border-emerald-200',
    warning: 'bg-amber-100 text-amber-700 border-amber-200',
    critical: 'bg-red-100 text-red-700 border-red-200',
    good: 'bg-emerald-100 text-emerald-700 border-emerald-200',
    poor: 'bg-red-100 text-red-700 border-red-200',
    admin: 'bg-violet-100 text-violet-700 border-violet-200',
    doctor: 'bg-sky-100 text-sky-700 border-sky-200',
  };
  return map[status] || 'bg-slate-100 text-slate-600 border-slate-200';
};

// Normal ranges for gait metrics
export const NORMAL_RANGES = {
  cadence: { min: 100, max: 130, unit: 'bước/phút', label: 'Nhịp bước' },
  walkingSpeed: { min: 1.0, max: 1.6, unit: 'm/s', label: 'Tốc độ đi bộ' },
  strideLength: { min: 1.3, max: 1.7, unit: 'm', label: 'Độ dài sải bước' },
  stepLength: { min: 0.6, max: 0.9, unit: 'm', label: 'Độ dài bước' },
  stepWidth: { min: 5, max: 15, unit: 'cm', label: 'Độ rộng bước' },
  doubleSupportTime: { min: 10, max: 30, unit: '%', label: 'Thời gian chống hai chân' },
  kneeROM: { min: 55, max: 75, unit: '°', label: 'ROM khớp gối' },
  hipROM: { min: 40, max: 55, unit: '°', label: 'ROM khớp háng' },
  ankleROM: { min: 30, max: 50, unit: '°', label: 'ROM khớp cổ chân' },
  symmetryIndex: { min: 85, max: 100, unit: '%', label: 'Chỉ số đối xứng' },
  cogSway: { min: 0, max: 4, unit: 'cm', label: 'Biên độ dao động COG' },
  stepTimeVariability: { min: 0, max: 8, unit: '%', label: 'Biến thiên thời gian bước' },
  overallScore: { min: 75, max: 100, unit: 'điểm', label: 'Điểm tổng thể' },
};
