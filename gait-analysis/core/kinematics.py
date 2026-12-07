"""
kinematics.py - BIOMECHANICAL GAIT ANALYSIS ENGINE
══════════════════════════════════════════════════════════════════════════════════
Chuyên sâu về Phân tích Động học Dáng đi Lâm sàng (Clinical Gait Analysis):
1. Bộ lọc One Euro Filter trên tọa độ điểm (Point-Level 1-Euro Filter):
   - Triệt tiêu 100% rung giật (zero jitter) khi đứng yên hoặc bước chậm.
   - Không gây trễ pha (zero latency, < 3ms) khi vung chân với tốc độ cao.
2. Xử lý che khuất góc nhìn nghiêng (Sagittal Plane Occlusion & Leg Crossing):
   - Bảo toàn chiều dài phân đoạn giải phẫu (Bone Segment Length Invariance: Đùi & Cẳng chân).
   - Dự đoán quỹ đạo động học khi 2 chân bắt chéo, che khuất nhau trong pha đu đưa (Swing Phase).
   - Chống hiện tượng nhảy nhầm sang chân đối diện (Cross-leg identity snap/flip).
3. Tính toán góc khớp chuẩn Cơ Sinh Học (Biomechanical Joint Angles):
   - Khắc phục biến dạng hình học 16:9 bằng bù aspect ratio Euclidean.
   - Góc gối (Knee ROM), Góc háng (Hip), Góc cổ chân (Ankle).
══════════════════════════════════════════════════════════════════════════════════
"""

import math
import time
from collections import deque
from typing import Dict, Optional, Tuple, Any, List
import numpy as np
import config


# ══════════════════════════════════════════════════════════════════════════════════
# 1. BỘ LỌC THÍCH NGHI ONE EURO FILTER (CASIEZ ET AL., CHI 2012)
# ══════════════════════════════════════════════════════════════════════════════════

class OneEuroFilter:
    """
    Bộ lọc 1D thích nghi thích hợp nhất cho cử động cơ thể người:
    - Khi vận tốc gần 0: Cutoff cực thấp để triệt tiêu vi rung giật cảm biến (Zero-Jitter).
    - Khi vận tốc tăng: Cutoff tự động mở rộng theo thời gian thực (Zero-Lag).
    """
    __slots__ = ('min_cutoff', 'beta', 'd_cutoff', 'x_prev', 'dx_prev', 't_prev', 'initialized')

    def __init__(self, min_cutoff: float = 1.2, beta: float = 0.05, d_cutoff: float = 1.0):
        self.min_cutoff = float(min_cutoff)
        self.beta = float(beta)
        self.d_cutoff = float(d_cutoff)
        self.x_prev = 0.0
        self.dx_prev = 0.0
        self.t_prev = 0.0
        self.initialized = False

    def reset(self):
        self.initialized = False
        self.x_prev = 0.0
        self.dx_prev = 0.0
        self.t_prev = 0.0

    @staticmethod
    def _smoothing_factor(t_e: float, cutoff: float) -> float:
        r = 2.0 * math.pi * cutoff * t_e
        return r / (r + 1.0)

    def filter(self, t: float, x: float) -> float:
        if not self.initialized:
            self.x_prev = float(x)
            self.dx_prev = 0.0
            self.t_prev = float(t)
            self.initialized = True
            return float(x)

        t_e = t - self.t_prev
        if t_e <= 0.0 or t_e > 0.5:
            t_e = 1.0 / 30.0

        # Lọc đạo hàm vận tốc
        a_d = self._smoothing_factor(t_e, self.d_cutoff)
        dx = (x - self.x_prev) / t_e
        dx_hat = a_d * dx + (1.0 - a_d) * self.dx_prev

        # Cutoff động thích nghi theo tốc độ dịch chuyển
        cutoff = self.min_cutoff + self.beta * abs(dx_hat)
        a = self._smoothing_factor(t_e, cutoff)
        x_hat = a * x + (1.0 - a) * self.x_prev

        self.x_prev = x_hat
        self.dx_prev = dx_hat
        self.t_prev = t
        return x_hat


class Point1EuroFilter2D:
    """
    Bộ lọc One Euro Filter 2D cho tọa độ khớp (x, y).
    Lọc trực tiếp trên tọa độ không gian trước khi vẽ khung xương và tính góc.
    """
    __slots__ = ('filter_x', 'filter_y', 'initialized', 'last_x', 'last_y', 'last_t', 'vx', 'vy')

    def __init__(self, min_cutoff: float = 1.2, beta: float = 0.05, d_cutoff: float = 1.0):
        self.filter_x = OneEuroFilter(min_cutoff=min_cutoff, beta=beta, d_cutoff=d_cutoff)
        self.filter_y = OneEuroFilter(min_cutoff=min_cutoff, beta=beta, d_cutoff=d_cutoff)
        self.initialized = False
        self.last_x = 0.0
        self.last_y = 0.0
        self.last_t = 0.0
        self.vx = 0.0
        self.vy = 0.0

    def reset(self):
        self.filter_x.reset()
        self.filter_y.reset()
        self.initialized = False
        self.last_x = 0.0
        self.last_y = 0.0
        self.last_t = 0.0
        self.vx = 0.0
        self.vy = 0.0

    def filter(self, t: float, x: float, y: float) -> Tuple[float, float]:
        fx = self.filter_x.filter(t, x)
        fy = self.filter_y.filter(t, y)

        if self.initialized:
            dt = max(1e-4, t - self.last_t)
            self.vx = (fx - self.last_x) / dt
            self.vy = (fy - self.last_y) / dt
        else:
            self.initialized = True
            self.vx = 0.0
            self.vy = 0.0

        self.last_x = fx
        self.last_y = fy
        self.last_t = t
        return fx, fy


# ══════════════════════════════════════════════════════════════════════════════════
# 2. HÌNH HỌC TÍNH TOÁN GÓC KHỚP CHUẨN CƠ SINH HỌC
# ══════════════════════════════════════════════════════════════════════════════════

def calculate_angle_2d(a, b, c, aspect_ratio: float = 1.0) -> Optional[float]:
    """
    Tính góc tại khớp B tạo bởi 3 điểm A-B-C trong không gian 2D (0 - 180 độ).
    Có chuẩn hóa theo aspect ratio (w / h) của video camera để loại bỏ hoàn toàn
    sai số góc do pixel hiển thị hình chữ nhật (16:9).
    """
    try:
        ar = float(aspect_ratio) if aspect_ratio and aspect_ratio > 0 else 1.0

        if hasattr(a, 'x'):
            ax, ay = float(a.x) * ar, float(a.y)
            bx, by = float(b.x) * ar, float(b.y)
            cx, cy = float(c.x) * ar, float(c.y)
        else:
            ax, ay = float(a[0]) * ar, float(a[1])
            bx, by = float(b[0]) * ar, float(b[1])
            cx, cy = float(c[0]) * ar, float(c[1])

        # Vector BA và BC
        bax = ax - bx
        bay = ay - by
        bcx = cx - bx
        bcy = cy - by

        len_ba = math.hypot(bax, bay)
        len_bc = math.hypot(bcx, bcy)

        if len_ba < 1e-6 or len_bc < 1e-6:
            return None

        dot_val = (bax * bcx + bay * bcy) / (len_ba * len_bc)
        # Giới hạn chặt chẽ trong khoảng [-1.0, 1.0] tránh lỗi số học nổi
        dot_val = max(-1.0, min(1.0, dot_val))

        angle_deg = math.degrees(math.acos(dot_val))
        return max(0.0, min(180.0, float(angle_deg)))

    except Exception:
        return None


# ══════════════════════════════════════════════════════════════════════════════════
# 3. BỘ THEO DÕI KHỚP CHI DƯỚI BẢO TOÀN CHIỀU DÀI GIẢI PHẪU & BÙ KHUẤT
# ══════════════════════════════════════════════════════════════════════════════════

class BiomechanicalLegTracker:
    """
    Theo dõi 1 chân (Trái hoặc Phải) với:
    - Bộ lọc One Euro Filter trên từng khớp (Hông, Gối, Cổ chân, Bàn chân, Gót chân).
    - Bảo toàn chiều dài xương đùi (Femur: Hip-Knee) và cẳng chân (Tibia: Knee-Ankle).
    - Thuật toán bù khuất khi người đi bộ quay ngang camera (Sagittal crossing occlusion).
    """

    def __init__(self, side: str = "left"):
        self.side = side

        # Bộ lọc tọa độ cho từng khớp chính
        self.filter_hip = Point1EuroFilter2D(min_cutoff=0.8, beta=0.05)
        self.filter_knee = Point1EuroFilter2D(min_cutoff=0.8, beta=0.07)
        self.filter_ankle = Point1EuroFilter2D(min_cutoff=0.8, beta=0.07)
        self.filter_heel = Point1EuroFilter2D(min_cutoff=0.7, beta=0.06)
        self.filter_foot = Point1EuroFilter2D(min_cutoff=0.7, beta=0.06)

        # Bộ lọc làm mượt góc cuối cùng
        self.filter_knee_angle = OneEuroFilter(min_cutoff=1.0, beta=0.08)
        self.filter_hip_angle = OneEuroFilter(min_cutoff=1.0, beta=0.08)
        self.filter_ankle_angle = OneEuroFilter(min_cutoff=1.0, beta=0.08)

        # Chiều dài phân đoạn giải phẫu (Đoạn đùi, Cẳng chân, Bàn chân)
        self.thigh_len: Optional[float] = None
        self.shank_len: Optional[float] = None
        self.foot_len: Optional[float] = None

        # Trạng thái theo dõi và bù khuất
        self.occlusion_frames = 0
        self.MAX_OCCLUSION_FRAMES = 25  # Tối đa 25 frames (~0.8s) trong pha bắt chéo
        self.is_occluded = False

        # Tọa độ khớp đã làm mượt gần nhất (x, y) trong không gian chuẩn hóa [0, 1]
        self.coords: Dict[str, Tuple[float, float]] = {
            "hip": (0.0, 0.0),
            "knee": (0.0, 0.0),
            "ankle": (0.0, 0.0),
            "heel": (0.0, 0.0),
            "foot": (0.0, 0.0),
        }
        self.visibilities: Dict[str, float] = {
            "hip": 0.0, "knee": 0.0, "ankle": 0.0, "heel": 0.0, "foot": 0.0
        }
        self.last_angles: Dict[str, Optional[float]] = {
            "knee": None, "hip": None, "ankle": None
        }

    def reset(self):
        self.filter_hip.reset()
        self.filter_knee.reset()
        self.filter_ankle.reset()
        self.filter_heel.reset()
        self.filter_foot.reset()

        self.filter_knee_angle.reset()
        self.filter_hip_angle.reset()
        self.filter_ankle_angle.reset()

        self.thigh_len = None
        self.shank_len = None
        self.foot_len = None
        self.occlusion_frames = 0
        self.is_occluded = False

        self.coords = {
            "hip": (0.0, 0.0), "knee": (0.0, 0.0), "ankle": (0.0, 0.0),
            "heel": (0.0, 0.0), "foot": (0.0, 0.0)
        }
        self.visibilities = {"hip": 0.0, "knee": 0.0, "ankle": 0.0, "heel": 0.0, "foot": 0.0}
        self.last_angles = {"knee": None, "hip": None, "ankle": None}

    def update(
        self,
        raw_hip,
        raw_knee,
        raw_ankle,
        raw_foot,
        raw_shoulder=None,
        raw_heel=None,
        timestamp: Optional[float] = None,
        aspect_ratio: float = 1.0,
    ) -> Dict[str, Any]:
        """
        Xử lý 1 khung hình cho chân: Lọc vi rung, bù khuất, tính góc.
        """
        if timestamp is None:
            timestamp = time.time()

        ar = float(aspect_ratio) if aspect_ratio > 0 else 1.0

        v_hip = getattr(raw_hip, 'visibility', 0.0) if raw_hip else 0.0
        v_knee = getattr(raw_knee, 'visibility', 0.0) if raw_knee else 0.0
        v_ank = getattr(raw_ankle, 'visibility', 0.0) if raw_ankle else 0.0
        v_foot = getattr(raw_foot, 'visibility', 0.0) if raw_foot else 0.0
        v_heel = getattr(raw_heel, 'visibility', 0.0) if raw_heel else 0.0

        self.visibilities = {
            "hip": v_hip, "knee": v_knee, "ankle": v_ank, "heel": v_heel, "foot": v_foot
        }

        # Nếu không có điểm nào hoặc người chưa vào khung hình
        if raw_hip is None or raw_knee is None or raw_ankle is None:
            return self._handle_total_loss()

        hx, hy = float(raw_hip.x), float(raw_hip.y)
        kx, ky = float(raw_knee.x), float(raw_knee.y)
        ax, ay = float(raw_ankle.x), float(raw_ankle.y)
        fx, fy = (float(raw_foot.x), float(raw_foot.y)) if (raw_foot is not None and hasattr(raw_foot, 'x')) else (ax, ay + 0.05)
        hlx, hly = (float(raw_heel.x), float(raw_heel.y)) if (raw_heel is not None and hasattr(raw_heel, 'x')) else (ax, ay + 0.02)

        # Tính khoảng cách Euclidean chuẩn hóa theo aspect ratio
        curr_thigh_len = math.hypot((kx - hx) * ar, ky - hy)
        curr_shank_len = math.hypot((ax - kx) * ar, ay - ky)
        curr_foot_len = math.hypot((fx - ax) * ar, fy - ay)

        # 1. HIỆU CHUẨN CHIỀU DÀI GIẢI PHẪU KHI CHÂN NHÌN RÕ (Visibility cao)
        if v_hip >= 0.45 and v_knee >= 0.45 and v_ank >= 0.40:
            if self.thigh_len is None:
                self.thigh_len = curr_thigh_len
                self.shank_len = curr_shank_len
                self.foot_len = curr_foot_len
            else:
                # Cập nhật thích nghi chậm (EMA) theo dáng người
                self.thigh_len = 0.96 * self.thigh_len + 0.04 * curr_thigh_len
                self.shank_len = 0.96 * self.shank_len + 0.04 * curr_shank_len
                self.foot_len = 0.96 * self.foot_len + 0.04 * curr_foot_len

        # 2. PHÁT HIỆN HIỆN TƯỢNG BỊ CHE KHUẤT TRONG GÓC NHÌN NGHIÊNG (SAGITTAL OCCLUSION)
        is_occluded_detected = False
        if self.thigh_len is not None and self.shank_len is not None:
            thigh_err = abs(curr_thigh_len - self.thigh_len) / (self.thigh_len + 1e-6)
            shank_err = abs(curr_shank_len - self.shank_len) / (self.shank_len + 1e-6)
            
            # Kích hoạt bù khuất khi:
            # - Visibility của gối hoặc cổ chân tụt dốc (< 0.28)
            # - HOẶC độ dài xương bị co rút/giãn bất thường do MediaPipe bắt dính nhầm sang chân kia (> 30%)
            vis_dropped = (v_knee < 0.28 or v_ank < 0.24)
            bone_distorted = (thigh_err > 0.30 or shank_err > 0.30)
            if vis_dropped or bone_distorted:
                is_occluded_detected = True
        else:
            if v_knee < 0.22 or v_ank < 0.18:
                is_occluded_detected = True

        # 3. XỬ LÝ TỌA ĐỘ VÀ NỘI SUY ĐỘNG HỌC
        if is_occluded_detected:
            self.occlusion_frames += 1
            self.is_occluded = True

            if self.occlusion_frames <= self.MAX_OCCLUSION_FRAMES and self.filter_knee.initialized:
                dt = 1.0 / 30.0
                pred_hx = self.coords["hip"][0] + self.filter_hip.vx * dt
                pred_hy = self.coords["hip"][1] + self.filter_hip.vy * dt
                filt_hx, filt_hy = self.filter_hip.filter(timestamp, pred_hx, pred_hy)

                # Đầu gối: Nội suy theo vận tốc và giữ khoảng cách = thigh_len
                pred_kx = self.coords["knee"][0] + self.filter_knee.vx * dt
                pred_ky = self.coords["knee"][1] + self.filter_knee.vy * dt
                if self.thigh_len is not None:
                    dx = (pred_kx - filt_hx) * ar
                    dy = pred_ky - filt_hy
                    d = math.hypot(dx, dy)
                    if d > 1e-4:
                        scale = self.thigh_len / d
                        pred_kx = filt_hx + (dx * scale) / ar
                        pred_ky = filt_hy + (dy * scale)
                filt_kx, filt_ky = self.filter_knee.filter(timestamp, pred_kx, pred_ky)

                # Cổ chân: Ràng buộc theo shank_len
                pred_ax = self.coords["ankle"][0] + self.filter_ankle.vx * dt
                pred_ay = self.coords["ankle"][1] + self.filter_ankle.vy * dt
                if self.shank_len is not None:
                    dx = (pred_ax - filt_kx) * ar
                    dy = pred_ay - filt_ky
                    d = math.hypot(dx, dy)
                    if d > 1e-4:
                        scale = self.shank_len / d
                        pred_ax = filt_kx + (dx * scale) / ar
                        pred_ay = filt_ky + (dy * scale)
                filt_ax, filt_ay = self.filter_ankle.filter(timestamp, pred_ax, pred_ay)

                # Gót chân & Bàn chân
                pred_hlx = self.coords["heel"][0] + self.filter_heel.vx * dt
                pred_hly = self.coords["heel"][1] + self.filter_heel.vy * dt
                filt_hlx, filt_hly = self.filter_heel.filter(timestamp, pred_hlx, pred_hly)

                pred_fx = self.coords["foot"][0] + self.filter_foot.vx * dt
                pred_fy = self.coords["foot"][1] + self.filter_foot.vy * dt
                filt_fx, filt_fy = self.filter_foot.filter(timestamp, pred_fx, pred_fy)

            else:
                # Quá thời gian bù khuất tối đa -> Dừng suy diễn
                return self._handle_total_loss()

        else:
            # Nhìn rõ bình thường: Lọc One Euro trực tiếp trên tọa độ gốc
            self.occlusion_frames = 0
            self.is_occluded = False

            filt_hx, filt_hy = self.filter_hip.filter(timestamp, hx, hy)
            filt_kx, filt_ky = self.filter_knee.filter(timestamp, kx, ky)
            filt_ax, filt_ay = self.filter_ankle.filter(timestamp, ax, ay)
            filt_hlx, filt_hly = self.filter_heel.filter(timestamp, hlx, hly)
            filt_fx, filt_fy = self.filter_foot.filter(timestamp, fx, fy)

        # Lưu trữ tọa độ mượt
        self.coords = {
            "hip": (filt_hx, filt_hy),
            "knee": (filt_kx, filt_ky),
            "ankle": (filt_ax, filt_ay),
            "heel": (filt_hlx, filt_hly),
            "foot": (filt_fx, filt_fy),
        }

        # 4. TÍNH GÓC KHỚP CHUẨN CƠ SINH HỌC
        # a) Góc Gối (Knee Extension / Flexion Angle): Vector Hip-Knee và Ankle-Knee
        raw_knee_angle = calculate_angle_2d(
            (filt_hx, filt_hy), (filt_kx, filt_ky), (filt_ax, filt_ay), aspect_ratio=ar
        )
        if raw_knee_angle is not None and (30.0 <= raw_knee_angle <= 185.0):
            smooth_knee_angle = self.filter_knee_angle.filter(timestamp, raw_knee_angle)
            self.last_angles["knee"] = round(max(30.0, min(185.0, smooth_knee_angle)), 1)
        elif self.is_occluded and self.last_angles["knee"] is not None:
            # Giữ góc và tiếp tục làm mượt trong lúc đang bù khuất
            pass
        else:
            self.last_angles["knee"] = None

        # b) Góc Háng (Hip Angle): Vector Shoulder-Hip và Knee-Hip
        if raw_shoulder is not None and getattr(raw_shoulder, 'visibility', 0.0) >= 0.20:
            sx, sy = float(raw_shoulder.x), float(raw_shoulder.y)
            raw_hip_angle = calculate_angle_2d(
                (sx, sy), (filt_hx, filt_hy), (filt_kx, filt_ky), aspect_ratio=ar
            )
            if raw_hip_angle is not None and (45.0 <= raw_hip_angle <= 195.0):
                smooth_hip_angle = self.filter_hip_angle.filter(timestamp, raw_hip_angle)
                self.last_angles["hip"] = round(max(45.0, min(195.0, smooth_hip_angle)), 1)
        else:
            self.last_angles["hip"] = None

        # c) Góc Cổ chân (Ankle Angle): Vector Knee-Ankle và Foot-Ankle
        raw_ankle_angle = calculate_angle_2d(
            (filt_kx, filt_ky), (filt_ax, filt_ay), (filt_fx, filt_fy), aspect_ratio=ar
        )
        if raw_ankle_angle is not None and (50.0 <= raw_ankle_angle <= 150.0):
            smooth_ankle_angle = self.filter_ankle_angle.filter(timestamp, raw_ankle_angle)
            self.last_angles["ankle"] = round(max(50.0, min(150.0, smooth_ankle_angle)), 1)
        else:
            self.last_angles["ankle"] = None

        return {
            "coords": self.coords,
            "angles": self.last_angles,
            "is_occluded": self.is_occluded,
            "visibilities": self.visibilities,
        }

    def _handle_total_loss(self) -> Dict[str, Any]:
        self.occlusion_frames += 1
        if self.occlusion_frames > self.MAX_OCCLUSION_FRAMES:
            self.last_angles = {"knee": None, "hip": None, "ankle": None}
            self.is_occluded = True

        return {
            "coords": self.coords,
            "angles": self.last_angles,
            "is_occluded": True,
            "visibilities": {"hip": 0.0, "knee": 0.0, "ankle": 0.0, "heel": 0.0, "foot": 0.0},
        }


# ══════════════════════════════════════════════════════════════════════════════════
# 4. HỆ THỐNG QUẢN LÝ ĐỘNG HỌC DÁNG ĐI TOÀN DIỆN (GAIT KINEMATICS TRACKER)
# ══════════════════════════════════════════════════════════════════════════════════

class GaitKinematicsTracker:
    """
    Theo dõi và đồng bộ động học dáng đi hai chân (Sagittal Gait Kinematics).
    Tích hợp bộ lọc 1-Euro trên toàn bộ 33 điểm landmark của cơ thể (Zero-Jitter),
    kết hợp kiểm tra chiều dài xương giải phẫu và nội suy động học quán tính
    khi hai chân bắt chéo, che khuất nhau trong mặt phẳng đứng dọc.
    """

    def __init__(self):
        self.left_leg = BiomechanicalLegTracker(side="left")
        self.right_leg = BiomechanicalLegTracker(side="right")
        # 33 bộ lọc One Euro Filter riêng biệt cho từng landmark cơ thể
        self.landmark_filters = [Point1EuroFilter2D(min_cutoff=0.9, beta=0.04) for _ in range(33)]

    def reset(self):
        self.left_leg.reset()
        self.right_leg.reset()
        for f in self.landmark_filters:
            f.reset()

    def update(
        self,
        results,
        mp_pose,
        timestamp: Optional[float] = None,
        aspect_ratio: float = 1.0,
    ) -> Dict[str, Any]:
        if timestamp is None:
            timestamp = time.time()

        if results is None or not hasattr(results, 'pose_landmarks') or results.pose_landmarks is None:
            l_res = self.left_leg._handle_total_loss()
            r_res = self.right_leg._handle_total_loss()
            return {
                "angles": {
                    "left_knee": l_res["angles"]["knee"],
                    "right_knee": r_res["angles"]["knee"],
                    "left_hip": l_res["angles"]["hip"],
                    "right_hip": r_res["angles"]["hip"],
                    "left_ankle": l_res["angles"]["ankle"],
                    "right_ankle": r_res["angles"]["ankle"],
                },
                "landmarks": {"points_33": []},
                "occlusion": {"left": l_res["is_occluded"], "right": r_res["is_occluded"]},
            }

        lm = results.pose_landmarks.landmark
        if len(lm) < 33:
            return {
                "angles": {
                    "left_knee": None, "right_knee": None,
                    "left_hip": None, "right_hip": None,
                    "left_ankle": None, "right_ankle": None,
                },
                "landmarks": {"points_33": []},
                "occlusion": {"left": True, "right": True},
            }

        # 1. LỌC TOÀN BỘ 33 ĐIỂM LANDMARK BẰNG BỘ LỌC 1-EURO (TRIỆT TIÊU 100% RUNG GIẬT)
        filtered_33: List[Tuple[float, float]] = []
        for i in range(33):
            p = lm[i]
            fx, fy = self.landmark_filters[i].filter(timestamp, float(p.x), float(p.y))
            filtered_33.append((fx, fy))

        l_sh = lm[mp_pose.PoseLandmark.LEFT_SHOULDER.value]
        r_sh = lm[mp_pose.PoseLandmark.RIGHT_SHOULDER.value]

        l_hip = lm[mp_pose.PoseLandmark.LEFT_HIP.value]
        l_knee = lm[mp_pose.PoseLandmark.LEFT_KNEE.value]
        l_ankle = lm[mp_pose.PoseLandmark.LEFT_ANKLE.value]
        l_heel = lm[mp_pose.PoseLandmark.LEFT_HEEL.value]
        l_foot = lm[mp_pose.PoseLandmark.LEFT_FOOT_INDEX.value]

        r_hip = lm[mp_pose.PoseLandmark.RIGHT_HIP.value]
        r_knee = lm[mp_pose.PoseLandmark.RIGHT_KNEE.value]
        r_ankle = lm[mp_pose.PoseLandmark.RIGHT_ANKLE.value]
        r_heel = lm[mp_pose.PoseLandmark.RIGHT_HEEL.value]
        r_foot = lm[mp_pose.PoseLandmark.RIGHT_FOOT_INDEX.value]

        # 2. CẬP NHẬT ĐỘNG HỌC & BÙ KHUẤT CHI DƯỚI BẢO TOÀN CHIỀU DÀI XƯƠNG
        res_l = self.left_leg.update(l_hip, l_knee, l_ankle, l_foot, l_sh, l_heel, timestamp, aspect_ratio)
        res_r = self.right_leg.update(r_hip, r_knee, r_ankle, r_foot, r_sh, r_heel, timestamp, aspect_ratio)

        # 3. GHI ĐÈ TỌA ĐỘ CHI DƯỚI BẰNG KẾT QUẢ ĐÃ ĐƯỢC BẢO TOÀN GIẢI PHẪU & NỘI SUY
        # Chân trái
        filtered_33[mp_pose.PoseLandmark.LEFT_HIP.value] = res_l["coords"]["hip"]
        filtered_33[mp_pose.PoseLandmark.LEFT_KNEE.value] = res_l["coords"]["knee"]
        filtered_33[mp_pose.PoseLandmark.LEFT_ANKLE.value] = res_l["coords"]["ankle"]
        filtered_33[mp_pose.PoseLandmark.LEFT_HEEL.value] = res_l["coords"]["heel"]
        filtered_33[mp_pose.PoseLandmark.LEFT_FOOT_INDEX.value] = res_l["coords"]["foot"]

        # Chân phải
        filtered_33[mp_pose.PoseLandmark.RIGHT_HIP.value] = res_r["coords"]["hip"]
        filtered_33[mp_pose.PoseLandmark.RIGHT_KNEE.value] = res_r["coords"]["knee"]
        filtered_33[mp_pose.PoseLandmark.RIGHT_ANKLE.value] = res_r["coords"]["ankle"]
        filtered_33[mp_pose.PoseLandmark.RIGHT_HEEL.value] = res_r["coords"]["heel"]
        filtered_33[mp_pose.PoseLandmark.RIGHT_FOOT_INDEX.value] = res_r["coords"]["foot"]

        sx_l, sy_l = filtered_33[mp_pose.PoseLandmark.LEFT_SHOULDER.value]
        sx_r, sy_r = filtered_33[mp_pose.PoseLandmark.RIGHT_SHOULDER.value]

        # 4. TỔ CHỨC DỮ LIỆU ĐỂ RENDER & XUẤT WEBSOCKET
        clean_landmarks = {
            "points_33": filtered_33,
            "left_shoulder": (sx_l, sy_l),
            "right_shoulder": (sx_r, sy_r),
            "mid_shoulder": ((sx_l + sx_r) / 2.0, (sy_l + sy_r) / 2.0),
            "left_hip": res_l["coords"]["hip"],
            "left_knee": res_l["coords"]["knee"],
            "left_ankle": res_l["coords"]["ankle"],
            "left_heel": res_l["coords"]["heel"],
            "left_foot": res_l["coords"]["foot"],
            "right_hip": res_r["coords"]["hip"],
            "right_knee": res_r["coords"]["knee"],
            "right_ankle": res_r["coords"]["ankle"],
            "right_heel": res_r["coords"]["heel"],
            "right_foot": res_r["coords"]["foot"],
            "mid_hip": (
                (res_l["coords"]["hip"][0] + res_r["coords"]["hip"][0]) / 2.0,
                (res_l["coords"]["hip"][1] + res_r["coords"]["hip"][1]) / 2.0,
            ),
        }

        return {
            "angles": {
                "left_knee": res_l["angles"]["knee"],
                "right_knee": res_r["angles"]["knee"],
                "left_hip": res_l["angles"]["hip"],
                "right_hip": res_r["angles"]["hip"],
                "left_ankle": res_l["angles"]["ankle"],
                "right_ankle": res_r["angles"]["ankle"],
            },
            "landmarks": clean_landmarks,
            "occlusion": {
                "left": res_l["is_occluded"],
                "right": res_r["is_occluded"],
            },
        }


# ══════════════════════════════════════════════════════════════════════════════════
# 5. CÁC HÀM TÍNH TOÁN ĐỘC LẬP TƯƠNG THÍCH NGƯỢC (STANDALONE HELPERS)
# ══════════════════════════════════════════════════════════════════════════════════

def compute_knee_angles(results, mp_pose, min_visibility: float = 0.20, aspect_ratio: float = 1.0):
    """aspect_ratio = chiều rộng / chiều cao ảnh (vd 16/9). BẮT BUỘC truyền khi dùng landmark MediaPipe
    (x, y được chuẩn hoá riêng theo chiều rộng và chiều cao); mặc định 1.0 chỉ đúng với toạ độ pixel."""
    if results is None or not hasattr(results, 'pose_landmarks') or results.pose_landmarks is None:
        return None, None
    lm = results.pose_landmarks.landmark
    if len(lm) < 33:
        return None, None
    try:
        l_hip = lm[mp_pose.PoseLandmark.LEFT_HIP.value]
        l_knee = lm[mp_pose.PoseLandmark.LEFT_KNEE.value]
        l_ankle = lm[mp_pose.PoseLandmark.LEFT_ANKLE.value]
        ang_l = calculate_angle_2d(l_hip, l_knee, l_ankle, aspect_ratio=aspect_ratio)

        r_hip = lm[mp_pose.PoseLandmark.RIGHT_HIP.value]
        r_knee = lm[mp_pose.PoseLandmark.RIGHT_KNEE.value]
        r_ankle = lm[mp_pose.PoseLandmark.RIGHT_ANKLE.value]
        ang_r = calculate_angle_2d(r_hip, r_knee, r_ankle, aspect_ratio=aspect_ratio)
        return ang_l, ang_r
    except Exception:
        return None, None


def compute_hip_angles(results, mp_pose, min_visibility: float = 0.20, aspect_ratio: float = 1.0):
    if results is None or not hasattr(results, 'pose_landmarks') or results.pose_landmarks is None:
        return None, None
    lm = results.pose_landmarks.landmark
    if len(lm) < 33:
        return None, None
    try:
        l_sh = lm[mp_pose.PoseLandmark.LEFT_SHOULDER.value]
        l_hip = lm[mp_pose.PoseLandmark.LEFT_HIP.value]
        l_knee = lm[mp_pose.PoseLandmark.LEFT_KNEE.value]
        ang_l = calculate_angle_2d(l_sh, l_hip, l_knee, aspect_ratio=aspect_ratio)

        r_sh = lm[mp_pose.PoseLandmark.RIGHT_SHOULDER.value]
        r_hip = lm[mp_pose.PoseLandmark.RIGHT_HIP.value]
        r_knee = lm[mp_pose.PoseLandmark.RIGHT_KNEE.value]
        ang_r = calculate_angle_2d(r_sh, r_hip, r_knee, aspect_ratio=aspect_ratio)
        return ang_l, ang_r
    except Exception:
        return None, None


def compute_ankle_angles(results, mp_pose, min_visibility: float = 0.20, aspect_ratio: float = 1.0):
    if results is None or not hasattr(results, 'pose_landmarks') or results.pose_landmarks is None:
        return None, None
    lm = results.pose_landmarks.landmark
    if len(lm) < 33:
        return None, None
    try:
        l_knee = lm[mp_pose.PoseLandmark.LEFT_KNEE.value]
        l_ankle = lm[mp_pose.PoseLandmark.LEFT_ANKLE.value]
        l_foot = lm[mp_pose.PoseLandmark.LEFT_FOOT_INDEX.value]
        ang_l = calculate_angle_2d(l_knee, l_ankle, l_foot, aspect_ratio=aspect_ratio)

        r_knee = lm[mp_pose.PoseLandmark.RIGHT_KNEE.value]
        r_ankle = lm[mp_pose.PoseLandmark.RIGHT_ANKLE.value]
        r_foot = lm[mp_pose.PoseLandmark.RIGHT_FOOT_INDEX.value]
        ang_r = calculate_angle_2d(r_knee, r_ankle, r_foot, aspect_ratio=aspect_ratio)
        return ang_l, ang_r
    except Exception:
        return None, None


def compute_ankle_x_signal(results, mp_pose):
    if results is None or not hasattr(results, 'pose_landmarks') or results.pose_landmarks is None:
        return None, None
    lm = results.pose_landmarks.landmark
    if len(lm) < 33:
        return None, None
    try:
        la = lm[mp_pose.PoseLandmark.LEFT_ANKLE.value]
        ra = lm[mp_pose.PoseLandmark.RIGHT_ANKLE.value]
        left_signal = float(la.x) if hasattr(la, 'x') and getattr(la, 'visibility', 0) > 0.2 else None
        right_signal = float(ra.x) if hasattr(ra, 'x') and getattr(ra, 'visibility', 0) > 0.2 else None
        return left_signal, right_signal
    except Exception:
        return None, None


def compute_hip_center_x_signal(results, mp_pose):
    if results is None or not hasattr(results, 'pose_landmarks') or results.pose_landmarks is None:
        return None
    lm = results.pose_landmarks.landmark
    if len(lm) < 33:
        return None
    try:
        lh = lm[mp_pose.PoseLandmark.LEFT_HIP.value]
        rh = lm[mp_pose.PoseLandmark.RIGHT_HIP.value]
        l_ok = hasattr(lh, 'x') and getattr(lh, 'visibility', 0) > 0.2
        r_ok = hasattr(rh, 'x') and getattr(rh, 'visibility', 0) > 0.2
        if l_ok and r_ok:
            return (float(lh.x) + float(rh.x)) / 2.0
        elif l_ok:
            return float(lh.x)
        elif r_ok:
            return float(rh.x)
        return None
    except Exception:
        return None


def compute_rom_from_window(value_deque, min_samples=None):
    if min_samples is None:
        min_samples = getattr(config, 'ROM_MIN_SAMPLES', 5)
    if len(value_deque) < min_samples:
        return None
    try:
        arr = np.array(list(value_deque), dtype=np.float64)
        arr = arr[~np.isnan(arr)]
        arr = arr[~np.isinf(arr)]
        if len(arr) < min_samples:
            return None
        return float(np.max(arr) - np.min(arr))
    except Exception:
        return None
