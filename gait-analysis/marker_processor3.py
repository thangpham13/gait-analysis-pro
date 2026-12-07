"""
gait_analysis_3marker_two_pass.py - IMPROVED EVENT DETECTION
════════════════════════════════════════════════════════════════════
"""

import cv2
import numpy as np
import csv
import argparse
import math
import time
import json
import os
import copy
from collections import deque
from typing import Optional, Tuple, Dict, List
from datetime import datetime


# ══════════════════════════════════════════════════════════════════
# CONFIG
# ══════════════════════════════════════════════════════════════════

CONFIG_FILE = "gait_config_3marker.json"

DEFAULT_CONFIG: dict = {
    "hsv_ranges": {
        "red": [
            [[0,   70, 60],  [12,  255, 255]],
            [[168, 70, 60],  [180, 255, 255]]
        ],
        "yellow": [
            [[18, 70, 70], [38, 255, 255]]
        ],
        "blue": [
            [[90, 60, 50],   [135, 255, 255]]
        ]
    },
    "min_marker_area":          150,
    "morphology_kernel":          5,
    "kalman_process_noise":    0.01,
    "kalman_measurement_noise": 5.0,
    "max_missing_frames":        10,
    "angle_smoothing_window":     7,
    "angle_smoothing_alpha":   0.25,
}

# BGR
DRAW_COLORS = {
    "red":    (0, 0, 255),
    "yellow": (0, 220, 220),
    "blue":   (255, 0, 0),
}

LABELS = {
    "red":    "Hip",
    "yellow": "Knee",
    "blue":   "Ankle",
}

ALL_MARKERS = ["red", "yellow", "blue"]

SIDE_LABEL = {
    "left":  "LEFT",
    "right": "RIGHT",
}

SIDE_VI = {
    "left":  "trai",
    "right": "phai",
}


def load_config(path: str = CONFIG_FILE) -> dict:
    if os.path.exists(path):
        with open(path, "r", encoding="utf-8") as f:
            cfg = json.load(f)

        print(f"[Config] Loaded from '{path}'")

        merged = copy.deepcopy(DEFAULT_CONFIG)
        for key, value in cfg.items():
            if key == "hsv_ranges":
                merged["hsv_ranges"].update(value)
            else:
                merged[key] = value

        return merged

    print(f"[Config] '{path}' not found — dùng config mặc định.")
    return copy.deepcopy(DEFAULT_CONFIG)


# ══════════════════════════════════════════════════════════════════
# UTILS
# ══════════════════════════════════════════════════════════════════

def parse_source(s: str):
    return int(s) if s.isdigit() else s


def safe_mean(values: List[float]) -> Optional[float]:
    vals = [v for v in values if v is not None and not np.isnan(v)]
    if not vals:
        return None
    return float(np.mean(vals))


def safe_symmetry(a: Optional[float], b: Optional[float]) -> Optional[float]:
    """
    100% = đối xứng hoàn hảo.
    0% = lệch rất lớn.
    """
    if a is None or b is None:
        return None
    if a <= 0 or b <= 0:
        return None

    avg = (a + b) / 2.0
    if avg <= 0:
        return None

    sym = 100.0 - abs(a - b) / avg * 100.0
    return max(0.0, min(100.0, sym))


def fmt(v: Optional[float], ndigits: int = 2) -> str:
    if v is None:
        return ""
    return f"{v:.{ndigits}f}"


def format_elapsed(seconds: float) -> str:
    if seconds < 0:
        seconds = 0
    hh = int(seconds // 3600)
    mm = int((seconds % 3600) // 60)
    ss = int(seconds % 60)
    ms = int((seconds - int(seconds)) * 1000)
    return f"{hh:02d}:{mm:02d}:{ss:02d}.{ms:03d}"


def create_run_dir(output_dir: str, session_id: Optional[str]) -> Tuple[str, str]:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    sid = session_id.strip() if session_id else "session"
    sid = "".join(c if c.isalnum() or c in ("_", "-") else "_" for c in sid)
    run_id = f"{sid}_{stamp}"
    run_dir = os.path.join(output_dir, run_id)
    os.makedirs(run_dir, exist_ok=True)
    return run_dir, run_id


# ══════════════════════════════════════════════════════════════════
# ANGLE SMOOTHER
# ══════════════════════════════════════════════════════════════════

class AngleSmoother:
    """
    IQR outlier rejection + EMA smoothing.
    """

    def __init__(self, window_size: int = 7, alpha: float = 0.25):
        self.buffer = deque(maxlen=window_size)
        self.alpha = alpha
        self.ema_value: Optional[float] = None

    def update(self, angle: Optional[float]) -> Optional[float]:
        if angle is None:
            return self.ema_value

        self.buffer.append(angle)

        if len(self.buffer) < 3:
            self.ema_value = angle
            return angle

        arr = np.array(list(self.buffer), dtype=np.float32)

        if len(arr) >= 5:
            q1, q3 = np.percentile(arr, [25, 75])
            iqr = q3 - q1
            lower = q1 - 1.5 * iqr
            upper = q3 + 1.5 * iqr
            filtered = arr[(arr >= lower) & (arr <= upper)]
            current = float(np.mean(filtered)) if len(filtered) > 0 else angle
        else:
            current = float(np.median(arr))

        if self.ema_value is None:
            self.ema_value = current
        else:
            self.ema_value = self.alpha * current + (1.0 - self.alpha) * self.ema_value

        return float(self.ema_value)


# ══════════════════════════════════════════════════════════════════
# MARKER TRACKER
# ══════════════════════════════════════════════════════════════════

class MarkerTracker:
    def __init__(self, name: str, cfg: dict) -> None:
        self.name = name
        self.hsv_ranges = cfg["hsv_ranges"][name]
        self.min_area = cfg["min_marker_area"]

        k = cfg["morphology_kernel"]
        self.kernel = np.ones((k, k), np.uint8)
        self.max_miss = cfg["max_missing_frames"]

        # Kalman: state = [x, y, vx, vy]
        self.kf = cv2.KalmanFilter(4, 2)
        self.kf.transitionMatrix = np.array(
            [[1, 0, 1, 0],
             [0, 1, 0, 1],
             [0, 0, 1, 0],
             [0, 0, 0, 1]], np.float32
        )
        self.kf.measurementMatrix = np.array(
            [[1, 0, 0, 0],
             [0, 1, 0, 0]], np.float32
        )
        self.kf.processNoiseCov = np.eye(4, dtype=np.float32) * cfg["kalman_process_noise"]
        self.kf.measurementNoiseCov = np.eye(2, dtype=np.float32) * cfg["kalman_measurement_noise"]
        self.kf.errorCovPost = np.eye(4, dtype=np.float32)

        self.initialized = False
        self.missing_frames = 0
        self.pos_buffer = deque(maxlen=5)

    def _build_mask(self, hsv: np.ndarray) -> np.ndarray:
        mask = None

        for lower, upper in self.hsv_ranges:
            m = cv2.inRange(
                hsv,
                np.array(lower, np.uint8),
                np.array(upper, np.uint8)
            )
            mask = m if mask is None else cv2.bitwise_or(mask, m)

        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self.kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self.kernel)
        return mask

    def _detect_raw(self, hsv: np.ndarray) -> Tuple[Optional[Tuple[int, int]], float]:
        mask = self._build_mask(hsv)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if not contours:
            return None, 0.0

        # Vị trí kỳ vọng từ Kalman filter để ưu tiên bám đuổi (tránh nhảy sang vật thể khác ở xa)
        expected_pos = None
        if self.initialized and len(self.pos_buffer) > 0:
            expected_pos = self.pos_buffer[-1]

        best_candidate = None
        best_score = -1.0

        for cnt in contours:
            area = cv2.contourArea(cnt)
            # 1. Giới hạn diện tích thực tế của Marker (loại bỏ nhiễu li ti và mảng lớn như tường/quần áo)
            if area < self.min_area or area > 20000:
                continue

            # 2. Độ tròn (Circularity = 4 * pi * Area / Perimeter^2)
            perimeter = cv2.arcLength(cnt, True)
            if perimeter < 1e-4:
                continue
            circularity = (4.0 * np.pi * area) / (perimeter * perimeter)
            # Marker dán hình tròn thường có circularity > 0.25 (khi nhìn nghiêng có thể dẹt thành elip)
            if circularity < 0.20:
                continue

            # 3. Tỷ lệ bao quanh (Aspect Ratio)
            x, y, w, h = cv2.boundingRect(cnt)
            aspect_ratio = min(w, h) / max(w, h)
            if aspect_ratio < 0.30:  # Loại bỏ vệt dài, sọc kẻ của quần áo
                continue

            # 4. Độ đặc (Solidity = Area / ConvexHull Area)
            hull = cv2.convexHull(cnt)
            hull_area = cv2.contourArea(hull)
            solidity = area / hull_area if hull_area > 0 else 0
            if solidity < 0.50:
                continue

            M = cv2.moments(cnt)
            if M["m00"] == 0:
                continue
            # Giữ tâm dạng số thực (sub-pixel). Làm tròn về pixel nguyên gây sai số góc
            # ~0,4° khi marker nhỏ trong khung; chỉ ép kiểu int ở bước vẽ (xem _ipt).
            cx = float(M["m10"] / M["m00"])
            cy = float(M["m01"] / M["m00"])

            # Điểm hình học (ưu tiên hình tròn, đặc, cân đối)
            geom_score = 0.4 * min(circularity, 1.0) + 0.3 * solidity + 0.3 * aspect_ratio

            # Điểm khoảng cách (Distance consistency)
            dist_weight = 1.0
            if expected_pos is not None:
                dist = np.hypot(cx - expected_pos[0], cy - expected_pos[1])
                # Nếu khoảng cách nhảy quá xa trong 1 frame, phạt điểm
                dist_weight = np.exp(-dist / 120.0)

            total_score = geom_score * (0.5 + 0.5 * dist_weight)

            if total_score > best_score:
                best_score = total_score
                best_candidate = (cx, cy)

        if best_candidate is None:
            return None, 0.0

        conf = min(best_score, 1.0)
        return best_candidate, conf

    def update(self, hsv: np.ndarray) -> Tuple[Optional[Tuple[float, float]], float, bool]:
        detection, conf = self._detect_raw(hsv)

        if detection is not None:
            meas = np.array(
                [[np.float32(detection[0])],
                 [np.float32(detection[1])]],
                np.float32
            )

            if not self.initialized:
                self.kf.statePre = np.array(
                    [[np.float32(detection[0])],
                     [np.float32(detection[1])],
                     [0.0],
                     [0.0]],
                    np.float32
                )
                self.kf.statePost = self.kf.statePre.copy()
                self.initialized = True

            self.kf.correct(meas)
            self.missing_frames = 0

            pred = self.kf.predict().flatten()
            pos = (float(pred[0]), float(pred[1]))
            self.pos_buffer.append(pos)

            avg_x = float(np.mean([p[0] for p in self.pos_buffer]))
            avg_y = float(np.mean([p[1] for p in self.pos_buffer]))

            return (avg_x, avg_y), conf, True

        if not self.initialized:
            return None, 0.0, False

        self.missing_frames += 1

        if self.missing_frames > self.max_miss:
            return None, 0.0, False

        pred = self.kf.predict().flatten()
        pos = (float(pred[0]), float(pred[1]))
        self.pos_buffer.append(pos)

        avg_x = float(np.mean([p[0] for p in self.pos_buffer]))
        avg_y = float(np.mean([p[1] for p in self.pos_buffer]))

        return (avg_x, avg_y), 0.0, False


# ══════════════════════════════════════════════════════════════════
# BIOMECHANICS
# ══════════════════════════════════════════════════════════════════

def angle_three_points(p1, vertex, p2) -> Optional[float]:
    """
    Góc trong tại vertex giữa vertex→p1 và vertex→p2.
    Thang 0–180° (180° = chân duỗi thẳng; góc gấp gối = 180° − giá trị trả về).
    Đã bỏ bước "nếu < 90° thì đổi thành 180° − góc": bước đó làm gấp gối > 90°
    bị đọc sai (vd gấp thật 120° → ra 60°).
    """
    if p1 is None or vertex is None or p2 is None:
        return None

    v1 = np.array(p1, np.float32) - np.array(vertex, np.float32)
    v2 = np.array(p2, np.float32) - np.array(vertex, np.float32)

    n1, n2 = np.linalg.norm(v1), np.linalg.norm(v2)

    if n1 == 0 or n2 == 0:
        return None

    cos_a = np.clip(np.dot(v1, v2) / (n1 * n2), -1.0, 1.0)
    angle = math.degrees(math.acos(cos_a))

    return float(angle)


class ROMTracker:
    def __init__(self) -> None:
        self._samples: Dict[str, List[float]] = {}

    def update(self, angles: Dict[str, Optional[float]]) -> None:
        for name, val in angles.items():
            if val is None:
                continue
            self._samples.setdefault(name, []).append(float(val))

    def rom(self, name: str) -> Optional[Tuple[float, float, float]]:
        data = self._samples.get(name)
        if not data or len(data) < 2:
            return None

        mn = min(data)
        mx = max(data)
        return mn, mx, mx - mn

    def summary(self) -> Dict[str, Tuple[float, float, float]]:
        out = {}
        for key in self._samples:
            r = self.rom(key)
            if r is not None:
                out[key] = r
        return out


class GaitPhaseDetector:
    """
    IMPROVED: Phát hiện pha bước chính xác hơn
    
    Dựa trên góc gối:
    - stance  : >= 155° (duỗi gần thẳng)
    - loading : 135° - 155° (hạ xuống)
    - swing   : < 135° (gập nhiều)
    """
    STANCE_MIN = 155.0   # Giảm từ 160 → 155 để dễ phát hiện hơn
    SWING_MAX = 135.0

    @classmethod
    def detect(cls, knee_angle: Optional[float]) -> str:
        if knee_angle is None:
            return "unknown"

        if knee_angle >= cls.STANCE_MIN:
            return "stance"

        if knee_angle < cls.SWING_MAX:
            return "swing"

        return "loading"


# ══════════════════════════════════════════════════════════════════
# LEG METRICS - IMPROVED EVENT DETECTION
# ══════════════════════════════════════════════════════════════════

class LegMetricsTracker:
    """
    IMPROVED: Phát hiện sự kiện gait chính xác hơn
    
    Phương pháp:
    1. Phát hiện peak (góc gối max) trong swing phase
    2. Phát hiện valley (góc gối min) trong stance phase
    3. Tính chu kỳ từ peak-to-peak hoặc valley-to-valley
    """

    def __init__(self, side: str):
        self.side = side

        self.frame_count = 0
        self.last_phase = "unknown"
        
        # Lưu lịch sử góc gối để phát hiện peak/valley
        self.knee_history = deque(maxlen=30)
        
        # Event times
        self.peak_times: List[float] = []      # Swing phase peaks
        self.valley_times: List[float] = []    # Stance phase valleys
        self.event_times: List[float] = []     # Phase transitions
        
        self.cycle_times: List[float] = []
        self.knee_angles: List[float] = []
        self.confidences: List[float] = []

        # Thời gian tối thiểu giữa 2 sự kiện (phòng false positive)
        self.min_event_interval_s = 0.30  # Giảm từ 0.40 → 0.30

    def _detect_peak(self) -> bool:
        """Phát hiện peak (local maximum) trong knee angle history"""
        if len(self.knee_history) < 7:
            return False
        
        # Lấy giá trị giữa làm candidate
        mid_idx = len(self.knee_history) // 2
        mid_val = self.knee_history[mid_idx]
        
        if mid_val is None:
            return False
        
        # Kiểm tra mid_val có phải max trong window không
        window = [v for v in list(self.knee_history)[mid_idx-3:mid_idx+4] if v is not None]
        
        if not window or mid_val < max(window) - 2.0:  # Tolerance 2 độ
            return False
        
        return True

    def _detect_valley(self) -> bool:
        """Phát hiện valley (local minimum) trong knee angle history"""
        if len(self.knee_history) < 7:
            return False
        
        mid_idx = len(self.knee_history) // 2
        mid_val = self.knee_history[mid_idx]
        
        if mid_val is None:
            return False
        
        window = [v for v in list(self.knee_history)[mid_idx-3:mid_idx+4] if v is not None]
        
        if not window or mid_val > min(window) + 2.0:  # Tolerance 2 độ
            return False
        
        return True

    def update(
        self,
        knee_angle: Optional[float],
        phase: str,
        confidence: float,
        time_s: float
    ) -> dict:
        self.frame_count += 1

        if knee_angle is not None:
            self.knee_angles.append(float(knee_angle))
            self.knee_history.append(float(knee_angle))
        else:
            self.knee_history.append(None)

        self.confidences.append(float(confidence))

        # METHOD 1: Phase transition detection (swing → stance)
        if self.last_phase == "swing" and phase == "stance":
            if not self.event_times or (time_s - self.event_times[-1]) >= self.min_event_interval_s:
                self.event_times.append(time_s)
                
                if len(self.event_times) >= 2:
                    cycle = self.event_times[-1] - self.event_times[-2]
                    if cycle > 0:
                        self.cycle_times.append(cycle)

        # METHOD 2: Peak detection trong stance phase
        if phase == "stance" and self._detect_peak():
            if not self.peak_times or (time_s - self.peak_times[-1]) >= self.min_event_interval_s:
                self.peak_times.append(time_s)
                
                if len(self.peak_times) >= 2:
                    cycle = self.peak_times[-1] - self.peak_times[-2]
                    if 0.4 < cycle < 2.5:  # Sanity check: 24-150 bpm
                        self.cycle_times.append(cycle)

        # METHOD 3: Valley detection trong swing phase  
        if phase == "swing" and self._detect_valley():
            if not self.valley_times or (time_s - self.valley_times[-1]) >= self.min_event_interval_s:
                self.valley_times.append(time_s)
                
                if len(self.valley_times) >= 2:
                    cycle = self.valley_times[-1] - self.valley_times[-2]
                    if 0.4 < cycle < 2.5:
                        self.cycle_times.append(cycle)

        self.last_phase = phase

        return self.current_metrics(time_s)

    def current_metrics(self, duration_s: float) -> dict:
        # Lấy cycle time trung bình từ các detection methods
        avg_cycle = safe_mean(self.cycle_times[-5:]) if self.cycle_times else None

        # Tính cadence
        cadence = None
        if avg_cycle and avg_cycle > 0:
            # Cadence = steps per minute
            # 1 cycle = 2 steps (cả 2 chân)
            cadence = (60.0 / avg_cycle) * 2.0
        elif duration_s > 0:
            # Fallback: ước lượng từ tổng số events
            total_events = len(self.event_times) + len(self.peak_times) + len(self.valley_times)
            if total_events > 0:
                cadence = (total_events * 2.0) / (duration_s / 60.0)

        quality = self.quality_score()

        return {
            "cycle_time_s": avg_cycle,
            "cadence_step_min": cadence,
            "quality_score": quality,
        }

    def quality_score(self) -> float:
        score = 0.0

        # 1. Confidence 40 điểm
        if self.confidences:
            avg_conf = float(np.mean(self.confidences[-60:]))
            score += max(0.0, min(1.0, avg_conf)) * 40.0

        # 2. Có đủ event/cycle 30 điểm
        total_events = len(self.event_times) + len(self.peak_times) + len(self.valley_times)
        if len(self.cycle_times) >= 3:
            score += 30.0
        elif len(self.cycle_times) >= 2:
            score += 20.0
        elif total_events >= 1:
            score += 10.0

        # 3. Độ mượt tín hiệu góc 30 điểm
        if len(self.knee_angles) >= 10:
            arr = np.array(self.knee_angles[-60:], dtype=np.float32)
            dif = np.diff(arr)

            if len(dif) > 0:
                jitter = float(np.std(dif))
                smooth_factor = 1.0 - min(jitter / 8.0, 1.0)
                score += smooth_factor * 30.0
        else:
            score += 10.0

        return float(max(0.0, min(100.0, score)))

    def final_summary(self, duration_s: float) -> dict:
        avg_knee = safe_mean(self.knee_angles)

        if self.knee_angles:
            rom = float(max(self.knee_angles) - min(self.knee_angles))
        else:
            rom = None

        current = self.current_metrics(duration_s)

        # Debug info
        total_events = len(self.event_times) + len(self.peak_times) + len(self.valley_times)

        return {
            "side": self.side,
            "frames": self.frame_count,
            "duration_s": duration_s,
            "events": total_events,
            "cycles_detected": len(self.cycle_times),
            "avg_knee_deg": avg_knee,
            "rom_knee_deg": rom,
            "cycle_time_s": current["cycle_time_s"],
            "cadence_step_min": current["cadence_step_min"],
            "quality_score": current["quality_score"],
        }


# ══════════════════════════════════════════════════════════════════
# CSV LOGGER PER TRIAL
# ══════════════════════════════════════════════════════════════════

class TrialCSVLogger:
    def __init__(self, run_dir: str, side: str, trial_index: int):
        self.side = side
        self.trial_index = trial_index

        side_name = SIDE_VI[side]
        filename = f"{side_name}_trial_{trial_index:02d}.csv"
        self.path = os.path.join(run_dir, filename)

        self.file = open(self.path, "w", newline="", encoding="utf-8")
        self.writer = csv.writer(self.file)

        self.writer.writerow([
            "thoi_gian",
            "chan",
            "frame_trial",
            "goc_goi",
            "rom_goi",
            "chu_ky_buoc",
            "cadence_step",
            "gait_phase",
            "diem_chat_luong",
        ])

    def write_row(
        self,
        timestamp: str,
        frame_trial: int,
        knee_angle: Optional[float],
        rom_value: Optional[float],
        cycle_time: Optional[float],
        cadence: Optional[float],
        phase: str,
        quality: Optional[float],
    ) -> None:

        self.writer.writerow([
            timestamp,
            self.side,
            frame_trial,
            fmt(knee_angle, 2),
            fmt(rom_value, 2),
            fmt(cycle_time, 3),
            fmt(cadence, 2),
            phase,
            fmt(quality, 1),
        ])

    def close(self):
        if not self.file.closed:
            self.file.close()


# ══════════════════════════════════════════════════════════════════
# VISUALISATION
# ══════════════════════════════════════════════════════════════════

def _ipt(p) -> Tuple[int, int]:
    """Tâm marker giờ là số thực; OpenCV cần số nguyên khi vẽ."""
    return (int(round(p[0])), int(round(p[1])))


def draw_skeleton(frame: np.ndarray, centers: dict) -> None:
    if centers.get("red") and centers.get("yellow"):
        cv2.line(frame, _ipt(centers["red"]), _ipt(centers["yellow"]), (180, 180, 180), 2, cv2.LINE_AA)

    if centers.get("yellow") and centers.get("blue"):
        cv2.line(frame, _ipt(centers["yellow"]), _ipt(centers["blue"]), (180, 180, 180), 2, cv2.LINE_AA)


def draw_markers(frame: np.ndarray, centers: dict, det_flags: dict) -> None:
    for name in ALL_MARKERS:
        pos = centers.get(name)
        if pos is None:
            continue

        pos = _ipt(pos)
        color = DRAW_COLORS[name]
        detected = det_flags.get(name, False)

        if detected:
            cv2.circle(frame, pos, 9, color, -1, cv2.LINE_AA)
            cv2.circle(frame, pos, 10, (255, 255, 255), 2, cv2.LINE_AA)
            cv2.circle(frame, pos, 2, (0, 0, 0), -1, cv2.LINE_AA)
        else:
            cv2.circle(frame, pos, 9, color, 2, cv2.LINE_AA)
            cv2.circle(frame, pos, 2, (0, 0, 255), -1, cv2.LINE_AA)


def draw_angle_arc(
    frame: np.ndarray,
    vertex,
    p1,
    p2,
    angle: Optional[float],
    color
) -> None:
    if vertex is None or p1 is None or p2 is None or angle is None:
        return

    v1 = np.array(p1) - np.array(vertex)
    start_deg = math.degrees(math.atan2(v1[1], v1[0]))

    cv2.ellipse(
        frame,
        _ipt(vertex),
        (24, 24),
        0,
        start_deg,
        start_deg + angle,
        color,
        2,
        cv2.LINE_AA
    )


def draw_hud(
    frame: np.ndarray,
    side: str,
    trial_no: int,
    knee_angle: Optional[float],
    phase: str,
    rom_tracker: ROMTracker,
    frame_trial: int,
    fps: float,
    metrics: dict,
) -> None:
    h = frame.shape[0]
    panel_w = 275

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (panel_w, h), (15, 15, 15), -1)
    cv2.addWeighted(overlay, 0.45, frame, 0.55, 0, frame)

    y = 0

    def put(text: str, color=(210, 210, 210), scale: float = 0.52, bold: int = 1):
        nonlocal y
        y += 22
        cv2.putText(frame, text, (8, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, bold, cv2.LINE_AA)

    def divider():
        cv2.line(frame, (8, y + 8), (panel_w - 8, y + 8), (60, 60, 60), 1)

    side_color = (0, 220, 255) if side == "left" else (255, 120, 220)

    put(f"SIDE: {SIDE_LABEL[side]}  Trial {trial_no}", side_color, 0.55, 2)
    put(f"Frame {frame_trial}   FPS {fps:.1f}", (140, 140, 140))
    divider()

    put("KNEE FLEXION", (160, 220, 160), 0.46)
    put(f"  {knee_angle:.1f} deg" if knee_angle is not None else "  ---", DRAW_COLORS["yellow"])
    divider()

    put("GAIT PHASE", (160, 220, 160), 0.46)
    phase_color = {
        "stance":  (0, 220, 0),
        "loading": (0, 180, 255),
        "swing":   (0, 100, 255),
    }.get(phase, (160, 160, 160))
    put(f"  {phase}", phase_color)
    divider()

    put("ROM", (210, 200, 140), 0.46)
    rom = rom_tracker.rom("knee_flexion")
    if rom:
        mn, mx, r = rom
        put(f"  Knee: {mn:.0f}\u00b0-{mx:.0f}\u00b0  ROM={r:.0f}\u00b0", (200, 200, 120))
    else:
        put("  ---", (200, 200, 120))
    divider()

    put("CYCLE / CADENCE", (160, 220, 160), 0.46)
    cycle_val = metrics.get('cycle_time_s')
    cadence_val = metrics.get('cadence_step_min')
    
    if cycle_val is not None:
        put(f"  Cycle: {cycle_val:.2f} s", (0, 255, 100))
    else:
        put(f"  Cycle: detecting...", (200, 150, 100))
        
    if cadence_val is not None:
        put(f"  Cadence: {cadence_val:.1f} step/min", (0, 255, 100))
    else:
        put(f"  Cadence: detecting...", (200, 150, 100))
    
    divider()

    put("QUALITY", (160, 220, 160), 0.46)
    put(f"  {fmt(metrics.get('quality_score'), 1)} / 100", (200, 200, 200))
    divider()

    y += 10
    put("SPACE: Pause/Resume", (110, 110, 110), 0.42)
    put("N: Finish & Switch Leg", (110, 110, 110), 0.42)
    put("Q: Quit + Summary", (110, 110, 110), 0.42)


def draw_pause_banner(frame: np.ndarray, side: str) -> None:
    h, w = frame.shape[:2]

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 70), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

    text = f"PAUSED - Current side: {SIDE_LABEL[side]} | SPACE resume | N switch leg | Q quit"
    cv2.putText(
        frame,
        text,
        (20, 45),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.75,
        (0, 180, 255),
        2,
        cv2.LINE_AA
    )


def draw_inline_graph(
    frame: np.ndarray,
    data_buffer: deque,
    side: str,
    x_start: int = 290,
    y_start: int = 20,
    width: int = 400,
    height: int = 210,
) -> None:
    if len(data_buffer) < 2:
        return

    fh, fw = frame.shape[:2]

    if x_start + width > fw - 10:
        width = fw - x_start - 10

    if width < 240:
        return

    x_end = x_start + width
    y_end = y_start + height

    overlay = frame.copy()
    cv2.rectangle(overlay, (x_start, y_start), (x_end, y_end), (25, 25, 25), -1)
    cv2.addWeighted(overlay, 0.75, frame, 0.25, 0, frame)

    cv2.rectangle(frame, (x_start, y_start), (x_end, y_end), (100, 100, 100), 2)

    title = f"{SIDE_LABEL[side]} Knee Flexion"
    title_color = (0, 220, 255) if side == "left" else (255, 120, 220)

    cv2.putText(
        frame,
        title,
        (x_start + 10, y_start + 20),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.50,
        title_color,
        2,
        cv2.LINE_AA
    )

    plot_x_start = x_start + 45
    plot_x_end = x_end - 10
    plot_y_start = y_start + 35
    plot_y_end = y_end - 25

    plot_width = plot_x_end - plot_x_start
    plot_height = plot_y_end - plot_y_start

    label_x = x_start + 5
    angle_marks = [180, 155, 135, 90, 0]

    for angle in angle_marks:
        y_pos = plot_y_end - int((angle / 180.0) * plot_height)

        cv2.putText(
            frame,
            f"{angle}",
            (label_x, y_pos + 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.36,
            (150, 150, 150),
            1,
            cv2.LINE_AA
        )

    # Thresholds
    thresholds = [
        (155, "Stance", (0, 200, 0)),
        (135, "Swing", (0, 100, 200)),
    ]

    for angle, label, color in thresholds:
        y_pos = plot_y_end - int((angle / 180.0) * plot_height)
        cv2.line(frame, (plot_x_start, y_pos), (plot_x_end, y_pos), color, 1, cv2.LINE_AA)
        cv2.putText(
            frame,
            label,
            (plot_x_end - 70, y_pos - 5),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.32,
            color,
            1,
            cv2.LINE_AA
        )

    data = list(data_buffer)
    n = len(data)

    x_step = plot_width / max(n - 1, 1)

    points = []
    for i, angle in enumerate(data):
        if angle is None:
            angle = 0

        angle = max(0, min(180, float(angle)))

        x = plot_x_start + int(i * x_step)
        y = plot_y_end - int((angle / 180.0) * plot_height)

        points.append((x, y))

    if len(points) >= 2:
        fill_points = points.copy()
        fill_points.append((points[-1][0], plot_y_end))
        fill_points.append((points[0][0], plot_y_end))

        overlay_fill = frame.copy()
        cv2.fillPoly(overlay_fill, [np.array(fill_points, np.int32)], (0, 180, 180))
        cv2.addWeighted(overlay_fill, 0.18, frame, 0.82, 0, frame)

        for i in range(len(points) - 1):
            cv2.line(frame, points[i], points[i + 1], (0, 220, 220), 2, cv2.LINE_AA)

        cv2.circle(frame, points[-1], 5, (0, 255, 255), -1, cv2.LINE_AA)
        cv2.circle(frame, points[-1], 7, (255, 255, 255), 1, cv2.LINE_AA)

    current_angle = data[-1] if data[-1] is not None else 0

    value_text = f"{current_angle:.1f}"
    value_box_x = x_end - 105
    value_box_y = y_start + 15

    cv2.rectangle(frame, (value_box_x, value_box_y), (x_end - 10, value_box_y + 32), (0, 220, 220), -1)
    cv2.rectangle(frame, (value_box_x, value_box_y), (x_end - 10, value_box_y + 32), (255, 255, 255), 1)

    cv2.putText(
        frame,
        value_text,
        (value_box_x + 5, value_box_y + 23),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.65,
        (0, 0, 0),
        2,
        cv2.LINE_AA
    )

    cv2.putText(
        frame,
        f"Last {n} frames",
        (plot_x_start, y_end - 8),
        cv2.FONT_HERSHEY_SIMPLEX,
        0.35,
        (150, 150, 150),
        1,
        cv2.LINE_AA
    )


# ══════════════════════════════════════════════════════════════════
# SUMMARY WRITER
# ══════════════════════════════════════════════════════════════════

def write_summary_files(run_dir: str, trial_summaries: List[dict]) -> Tuple[str, str, dict]:
    trial_summary_path = os.path.join(run_dir, "trial_summary.csv")
    final_summary_path = os.path.join(run_dir, "final_summary.csv")

    # Trial summary
    with open(trial_summary_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "chan",
            "trial",
            "frames",
            "duration_s",
            "events",
            "cycles_detected",
            "goc_goi_tb",
            "rom_goi",
            "chu_ky_buoc",
            "cadence_step",
            "diem_chat_luong",
            "file_log",
        ])

        for s in trial_summaries:
            w.writerow([
                s.get("side"),
                s.get("trial_index"),
                s.get("frames"),
                fmt(s.get("duration_s"), 3),
                s.get("events"),
                s.get("cycles_detected"),
                fmt(s.get("avg_knee_deg"), 2),
                fmt(s.get("rom_knee_deg"), 2),
                fmt(s.get("cycle_time_s"), 3),
                fmt(s.get("cadence_step_min"), 2),
                fmt(s.get("quality_score"), 1),
                s.get("file_path", ""),
            ])

    # Aggregate by side
    def aggregate(side: str) -> dict:
        rows = [s for s in trial_summaries if s.get("side") == side and s.get("frames", 0) > 0]

        return {
            "avg_knee": safe_mean([s.get("avg_knee_deg") for s in rows]),
            "rom": safe_mean([s.get("rom_knee_deg") for s in rows]),
            "cycle": safe_mean([s.get("cycle_time_s") for s in rows if s.get("cycle_time_s") is not None]),
            "cadence": safe_mean([s.get("cadence_step_min") for s in rows if s.get("cadence_step_min") is not None]),
            "quality": safe_mean([s.get("quality_score") for s in rows]),
            "n_trials": len(rows),
        }

    left = aggregate("left")
    right = aggregate("right")

    cadence_tb = safe_mean([
        v for v in [left["cadence"], right["cadence"]]
        if v is not None
    ])

    doi_xung_chu_ky = safe_symmetry(left["cycle"], right["cycle"])
    doi_xung_rom = safe_symmetry(left["rom"], right["rom"])

    # Điểm chất lượng tổng
    if left["quality"] is not None and right["quality"] is not None:
        diem_chat_luong = (left["quality"] + right["quality"]) / 2.0
    elif left["quality"] is not None:
        diem_chat_luong = left["quality"] * 0.5
    elif right["quality"] is not None:
        diem_chat_luong = right["quality"] * 0.5
    else:
        diem_chat_luong = None

    final = {
        "thoi_gian_do": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "goc_goi_trai_tb": left["avg_knee"],
        "goc_goi_phai_tb": right["avg_knee"],
        "rom_goi_trai_tb": left["rom"],
        "rom_goi_phai_tb": right["rom"],
        "chu_ky_buoc_trai_tb": left["cycle"],
        "chu_ky_buoc_phai_tb": right["cycle"],
        "cadence_tb_step": cadence_tb,
        "doi_xung_chu_ky": doi_xung_chu_ky,
        "doi_xung_rom_goi": doi_xung_rom,
        "diem_chat_luong": diem_chat_luong,
        "so_trial_trai": left["n_trials"],
        "so_trial_phai": right["n_trials"],
    }

    # Final summary
    with open(final_summary_path, "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow([
            "thoi_gian_do",
            "goc_goi_trai_tb",
            "goc_goi_phai_tb",
            "rom_goi_trai_tb",
            "rom_goi_phai_tb",
            "chu_ky_buoc_trai_tb",
            "chu_ky_buoc_phai_tb",
            "cadence_tb_step",
            "doi_xung_chu_ky",
            "doi_xung_rom_goi",
            "diem_chat_luong",
            "so_trial_trai",
            "so_trial_phai",
        ])

        w.writerow([
            final["thoi_gian_do"],
            fmt(final["goc_goi_trai_tb"], 2),
            fmt(final["goc_goi_phai_tb"], 2),
            fmt(final["rom_goi_trai_tb"], 2),
            fmt(final["rom_goi_phai_tb"], 2),
            fmt(final["chu_ky_buoc_trai_tb"], 3),
            fmt(final["chu_ky_buoc_phai_tb"], 3),
            fmt(final["cadence_tb_step"], 2),
            fmt(final["doi_xung_chu_ky"], 2),
            fmt(final["doi_xung_rom_goi"], 2),
            fmt(final["diem_chat_luong"], 1),
            final["so_trial_trai"],
            final["so_trial_phai"],
        ])

    return trial_summary_path, final_summary_path, final


# ══════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Gait Analysis 3 Marker - Two Pass Bilateral Workflow (Improved Event Detection)"
    )

    parser.add_argument("--source", type=str, required=True,
                        help="Video file hoặc webcam index")

    parser.add_argument("--output_dir", type=str, default="logs",
                        help="Thư mục lưu logs")

    parser.add_argument("--session_id", type=str, default=None,
                        help="ID bệnh nhân/session")

    parser.add_argument("--start_side", type=str, default="left",
                        choices=["left", "right"],
                        help="Chân đo đầu tiên")

    parser.add_argument("--config", type=str, default=CONFIG_FILE,
                        help="File config HSV")

    parser.add_argument("--plot", action="store_true",
                        help="Hiện biểu đồ matplotlib")

    args = parser.parse_args()

    cfg = load_config(args.config)

    run_dir, run_id = create_run_dir(args.output_dir, args.session_id)

    cap = cv2.VideoCapture(parse_source(args.source))
    if not cap.isOpened():
        print("ERROR: Không mở được video/webcam.")
        return

    source_fps = cap.get(cv2.CAP_PROP_FPS)
    if source_fps is None or source_fps <= 1 or np.isnan(source_fps):
        source_fps = 30.0

    # File video: lấy thời gian từ timestamp của từng khung trong file (đúng cả với video
    # có FPS thay đổi). Camera trực tiếp: cộng thời gian thật giữa các lần đọc khung.
    is_file_source = not isinstance(parse_source(args.source), int)

    # Plot setup
    plt_ref = None
    if args.plot:
        try:
            import matplotlib.pyplot as plt
            plt_ref = plt
            plt.ion()
            fig, ax = plt.subplots(figsize=(10, 4))
            plot_mode = "matplotlib"
        except ImportError:
            print("[Warning] matplotlib not found. Dùng inline graph.")
            plot_mode = "inline"
    else:
        plot_mode = "inline"

    smoothing_window = cfg.get("angle_smoothing_window", 7)
    smoothing_alpha = cfg.get("angle_smoothing_alpha", 0.25)

    # Runtime state
    current_side = args.start_side
    side_trial_count = {"left": 0, "right": 0}

    trackers: Dict[str, MarkerTracker] = {}
    angle_smoother: AngleSmoother = AngleSmoother(smoothing_window, smoothing_alpha)
    rom_trk: ROMTracker = ROMTracker()
    metrics_trk: LegMetricsTracker = LegMetricsTracker(current_side)
    csv_logger: Optional[TrialCSVLogger] = None

    knee_buf = deque(maxlen=150)

    total_frame_id = 0
    trial_frame_id = 0
    trial_duration_s = 0.0
    trial_t0_ms: Optional[float] = None

    fps_display = 0.0
    t_prev = time.perf_counter()

    is_paused = False
    frame = None

    trial_summaries: List[dict] = []

    def reset_processing_state(side: str):
        nonlocal trackers, angle_smoother, rom_trk, metrics_trk, knee_buf
        nonlocal trial_frame_id, trial_duration_s, trial_t0_ms

        trackers = {name: MarkerTracker(name, cfg) for name in ALL_MARKERS}
        angle_smoother = AngleSmoother(smoothing_window, smoothing_alpha)
        rom_trk = ROMTracker()
        metrics_trk = LegMetricsTracker(side)
        knee_buf = deque(maxlen=150)

        trial_frame_id = 0
        trial_duration_s = 0.0
        trial_t0_ms = None

    def start_new_trial(side: str):
        nonlocal csv_logger

        side_trial_count[side] += 1
        trial_no = side_trial_count[side]

        reset_processing_state(side)

        csv_logger = TrialCSVLogger(run_dir, side, trial_no)

        print("\n" + "-" * 70)
        print(f"[START] Measuring {SIDE_LABEL[side]} leg | Trial {trial_no}")
        print(f"[LOG]   {csv_logger.path}")
        print(f"[TIP]   Hãy đi bộ ít nhất 5-10 bước để hệ thống phát hiện chu kỳ")
        print("-" * 70)

    def finalize_current_trial():
        nonlocal csv_logger

        if csv_logger is None:
            return

        summary = metrics_trk.final_summary(trial_duration_s)
        summary["trial_index"] = csv_logger.trial_index
        summary["file_path"] = csv_logger.path

        csv_logger.close()

        if summary.get("frames", 0) > 0:
            trial_summaries.append(summary)

            print("\n" + "-" * 70)
            print(f"[FINISH] {SIDE_LABEL[summary['side']]} Trial {summary['trial_index']}")
            print(f"  Frames        : {summary['frames']}")
            print(f"  Duration      : {summary['duration_s']:.2f} s")
            print(f"  Events        : {summary['events']}")
            print(f"  Cycles found  : {summary['cycles_detected']}")
            print(f"  Avg knee      : {fmt(summary['avg_knee_deg'], 2)} deg")
            print(f"  ROM knee      : {fmt(summary['rom_knee_deg'], 2)} deg")
            print(f"  Cycle time    : {fmt(summary['cycle_time_s'], 3)} s")
            print(f"  Cadence       : {fmt(summary['cadence_step_min'], 2)} step/min")
            print(f"  Quality       : {fmt(summary['quality_score'], 1)} / 100")
            print("-" * 70)

        csv_logger = None

    def switch_side():
        nonlocal current_side, is_paused
        finalize_current_trial()

        current_side = "right" if current_side == "left" else "left"

        start_new_trial(current_side)

        is_paused = True

        print(f"[SWITCH] Đã đổi sang chân {SIDE_LABEL[current_side]}.")
        print("         Dán/chỉnh marker xong thì nhấn SPACE để tiếp tục đo.")

    start_new_trial(current_side)

    print("\n" + "=" * 70)
    print(" GAIT ANALYSIS 3-MARKER - IMPROVED EVENT DETECTION")
    print("=" * 70)
    print(f" Run folder : {run_dir}")
    print(f" Start side : {SIDE_LABEL[current_side]}")
    print(" Controls:")
    print("   SPACE = Pause / Resume")
    print("   N     = Finish current trial + switch leg")
    print("   Q     = Quit + create summary")
    print("=" * 70 + "\n")

    try:
        while True:
            if not is_paused:
                ret, raw_frame = cap.read()

                if not ret:
                    print("\n[INFO] Video ended or camera disconnected.")
                    break

                frame = raw_frame
                total_frame_id += 1
                trial_frame_id += 1

                t_now = time.perf_counter()
                dt_wall = max(t_now - t_prev, 1e-9)
                fps_display = 0.9 * fps_display + 0.1 / dt_wall
                t_prev = t_now

                # Trước đây: trial_duration_s = số khung / FPS xử lý (sai khi máy xử lý
                # nhanh/chậm hơn camera, hoặc video có FPS thay đổi).
                if is_file_source:
                    pos_ms = cap.get(cv2.CAP_PROP_POS_MSEC)
                    if trial_t0_ms is None:
                        trial_t0_ms = pos_ms
                    if trial_frame_id == 1 or pos_ms > trial_t0_ms:
                        trial_duration_s = (pos_ms - trial_t0_ms) / 1000.0
                    else:
                        # Backend không trả timestamp khung -> dùng FPS khai báo của file
                        trial_duration_s = (trial_frame_id - 1) / source_fps
                else:
                    trial_duration_s += dt_wall
                timestamp = format_elapsed(trial_duration_s)

                blurred = cv2.GaussianBlur(frame, (5, 5), 0)
                hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)

                centers: Dict[str, Optional[Tuple[int, int]]] = {}
                confs: Dict[str, float] = {}
                det_flags: Dict[str, bool] = {}

                for name, tracker in trackers.items():
                    pos, conf, is_det = tracker.update(hsv)
                    centers[name] = pos
                    confs[name] = conf
                    det_flags[name] = is_det

                hip = centers["red"]
                knee = centers["yellow"]
                ankle = centers["blue"]

                avg_conf = float(np.mean([confs.get(m, 0.0) for m in ALL_MARKERS]))

                knee_angle_raw = angle_three_points(hip, knee, ankle)
                knee_angle = angle_smoother.update(knee_angle_raw)

                rom_trk.update({"knee_flexion": knee_angle})
                
                phase = GaitPhaseDetector.detect(knee_angle)

                metrics = metrics_trk.update(
                    knee_angle=knee_angle,
                    phase=phase,
                    confidence=avg_conf,
                    time_s=trial_duration_s,
                )

                # Draw
                draw_skeleton(frame, centers)
                draw_markers(frame, centers, det_flags)
                draw_angle_arc(frame, knee, hip, ankle, knee_angle, DRAW_COLORS["yellow"])
                draw_hud(
                    frame=frame,
                    side=current_side,
                    trial_no=side_trial_count[current_side],
                    knee_angle=knee_angle,
                    phase=phase,
                    rom_tracker=rom_trk,
                    frame_trial=trial_frame_id,
                    fps=fps_display,
                    metrics=metrics,
                )

                knee_buf.append(knee_angle or 0)

                # Graph
                if plot_mode == "matplotlib" and total_frame_id % 5 == 0:
                    ax.clear()
                    ax.plot(
                        list(knee_buf),
                        color="#00dd88" if current_side == "left" else "#ff66cc",
                        linewidth=2,
                        label=f"{SIDE_LABEL[current_side]} knee flexion"
                    )

                    ax.axhline(155, color="green", linestyle="--", linewidth=1, label="Stance 155°")
                    ax.axhline(135, color="orange", linestyle="--", linewidth=1, label="Swing 135°")

                    ax.set_ylim(0, 190)
                    ax.set_xlim(0, max(len(knee_buf), 10))

                    ax.set_ylabel("Angle (°)")
                    ax.set_xlabel("Time (frames)")
                    ax.set_title(f"{SIDE_LABEL[current_side]} Knee Flexion Timeline")
                    ax.legend(loc="upper right", fontsize=8)
                    ax.grid(True, alpha=0.3)
                    ax.set_facecolor("#f0f0f0")

                    plt_ref.tight_layout()
                    plt_ref.pause(0.001)

                elif plot_mode == "inline":
                    draw_inline_graph(frame, knee_buf, current_side)

                # CSV log
                knee_rom = rom_trk.rom("knee_flexion")
                rom_value = knee_rom[2] if knee_rom else None

                if csv_logger is not None:
                    csv_logger.write_row(
                        timestamp=timestamp,
                        frame_trial=trial_frame_id,
                        knee_angle=knee_angle,
                        rom_value=rom_value,
                        cycle_time=metrics.get("cycle_time_s"),
                        cadence=metrics.get("cadence_step_min"),
                        phase=phase,
                        quality=metrics.get("quality_score"),
                    )

            # Display
            if frame is not None:
                if is_paused:
                    display = frame.copy()
                    draw_pause_banner(display, current_side)
                    cv2.imshow("Gait Analysis – 3 Marker Two-Pass", display)
                else:
                    cv2.imshow("Gait Analysis – 3 Marker Two-Pass", frame)

            key = cv2.waitKey(30 if is_paused else 1) & 0xFF

            if key == ord("q") or key == ord("Q"):
                print("\n[INFO] User quit.")
                break

            elif key == ord(" "):
                is_paused = not is_paused

                if is_paused:
                    print(f"[PAUSE] Current side: {SIDE_LABEL[current_side]}")
                else:
                    print(f"[RESUME] Measuring {SIDE_LABEL[current_side]} leg")

                t_prev = time.perf_counter()

            elif key == ord("n") or key == ord("N"):
                switch_side()
                t_prev = time.perf_counter()

    except KeyboardInterrupt:
        print("\n[INFO] Interrupted by Ctrl+C.")

    finally:
        finalize_current_trial()

        cap.release()
        cv2.destroyAllWindows()

        if plt_ref is not None:
            plt_ref.close("all")

    trial_summary_path, final_summary_path, final = write_summary_files(run_dir, trial_summaries)

    print("\n" + "=" * 70)
    print(" FINAL SUMMARY")
    print("=" * 70)
    print(f" Trial summary : {trial_summary_path}")
    print(f" Final summary : {final_summary_path}")
    print("-" * 70)
    print(f" Left avg knee       : {fmt(final['goc_goi_trai_tb'], 2)} deg")
    print(f" Right avg knee      : {fmt(final['goc_goi_phai_tb'], 2)} deg")
    print(f" Left ROM            : {fmt(final['rom_goi_trai_tb'], 2)} deg")
    print(f" Right ROM           : {fmt(final['rom_goi_phai_tb'], 2)} deg")
    print(f" Left cycle          : {fmt(final['chu_ky_buoc_trai_tb'], 3)} s")
    print(f" Right cycle         : {fmt(final['chu_ky_buoc_phai_tb'], 3)} s")
    print(f" Cadence avg         : {fmt(final['cadence_tb_step'], 2)} step/min")
    print(f" Cycle symmetry      : {fmt(final['doi_xung_chu_ky'], 2)} %")
    print(f" ROM symmetry        : {fmt(final['doi_xung_rom_goi'], 2)} %")
    print(f" Quality score       : {fmt(final['diem_chat_luong'], 1)} / 100")
    print(f" Left trials         : {final['so_trial_trai']}")
    print(f" Right trials        : {final['so_trial_phai']}")
    print("=" * 70 + "\n")


if __name__ == "__main__":
    main()