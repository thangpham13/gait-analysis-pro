"""
=============================================================
  HỆ THỐNG PHÂN TÍCH DÁNG ĐI (GAIT ANALYSIS)
  Sử dụng MediaPipe Pose + OpenCV
  Hỗ trợ: Camera | Video file | Ảnh tĩnh
=============================================================
  Phím điều khiển:
    S  - Bắt đầu ghi log CSV
    P  - Tạm dừng / Tiếp tục ghi
    R  - Reset ROM (biên độ vận động)
    I  - Hiển thị / Ẩn hướng dẫn
    Q  - Thoát
=============================================================
"""

import cv2
import mediapipe as mp
import numpy as np
import pandas as pd
import os
import sys
import time
import math
import argparse
from datetime import datetime
from collections import deque
from pathlib import Path

# ─────────────────────────────────────────────
#  CẤU HÌNH HỆ THỐNG
# ─────────────────────────────────────────────
class Config:
    # Ngưỡng độ tin cậy của MediaPipe (0.0 – 1.0)
    MIN_DETECTION_CONFIDENCE = 0.6
    MIN_TRACKING_CONFIDENCE  = 0.5

    # Ngưỡng visibility để coi khớp là "thấy được"
    VISIBILITY_THRESHOLD = 0.5

    # Cửa sổ làm mượt góc (số frame)
    SMOOTHING_WINDOW = 7

    # Ngưỡng chất lượng tổng thể (%)
    QUALITY_GOOD      = 80
    QUALITY_ACCEPTABLE= 50

    # Thư mục lưu file CSV
    OUTPUT_DIR = "gait_output"

    # Màu sắc (BGR)
    COLOR_LEFT   = (255, 100,  50)   # Cam – chân trái
    COLOR_RIGHT  = ( 50, 200, 255)   # Vàng – chân phải
    COLOR_GOOD   = ( 80, 220,  80)   # Xanh lá
    COLOR_WARN   = ( 50, 200, 255)   # Vàng
    COLOR_BAD    = ( 60,  60, 230)   # Đỏ
    COLOR_WHITE  = (255, 255, 255)
    COLOR_BLACK  = (  0,   0,   0)
    COLOR_PANEL  = ( 30,  30,  30)

    # Giới hạn góc bình thường (độ)
    KNEE_NORMAL  = (0,  145)
    HIP_NORMAL   = (0,  120)
    ANKLE_NORMAL = (60, 130)


# ─────────────────────────────────────────────
#  TÍNH TOÁN GÓC
# ─────────────────────────────────────────────
class AngleCalculator:
    """Tính góc giữa 3 điểm (A–B–C), B là đỉnh góc."""

    @staticmethod
    def angle_3pts(a, b, c):
        """
        Trả về góc tại B (đơn vị: độ), dải [0, 180].
        a, b, c là (x, y) hoặc (x, y, z).
        """
        a, b, c = np.array(a[:2]), np.array(b[:2]), np.array(c[:2])
        ba = a - b
        bc = c - b
        cos_angle = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-9)
        cos_angle = np.clip(cos_angle, -1.0, 1.0)
        return math.degrees(math.acos(cos_angle))

    @staticmethod
    def angle_3pts_3d(a, b, c):
        """Tính góc trong không gian 3D (dùng khi có chiều sâu)."""
        a, b, c = np.array(a), np.array(b), np.array(c)
        ba = a - b
        bc = c - b
        cos_angle = np.dot(ba, bc) / (np.linalg.norm(ba) * np.linalg.norm(bc) + 1e-9)
        cos_angle = np.clip(cos_angle, -1.0, 1.0)
        return math.degrees(math.acos(cos_angle))

    @staticmethod
    def hip_flexion_angle(shoulder, hip, knee):
        """
        Góc gấp hông: đo góc giữa thân trên và đùi.
        Tham chiếu: đường thẳng đứng qua hông.
        """
        hip, knee = np.array(hip[:2]), np.array(knee[:2])
        # Vector đùi (hông → gối)
        thigh_vec = knee - hip
        # Vector thẳng đứng (hướng xuống)
        vertical = np.array([0, 1])
        cos_a = np.dot(thigh_vec, vertical) / (np.linalg.norm(thigh_vec) + 1e-9)
        cos_a = np.clip(cos_a, -1.0, 1.0)
        angle = math.degrees(math.acos(cos_a))
        return angle

    @staticmethod
    def ankle_dorsiflexion(knee, ankle, foot):
        """Góc bàn chân (dorsiflexion/plantarflexion)."""
        return AngleCalculator.angle_3pts(knee, ankle, foot)


# ─────────────────────────────────────────────
#  LỌC & LÀM MƯỢT GÓC
# ─────────────────────────────────────────────
class AngleSmoother:
    def __init__(self, window=7):
        self.window = window
        self.buffers = {}

    def smooth(self, key, value):
        if key not in self.buffers:
            self.buffers[key] = deque(maxlen=self.window)
        self.buffers[key].append(value)
        return float(np.mean(self.buffers[key]))

    def reset(self):
        self.buffers.clear()


# ─────────────────────────────────────────────
#  THEO DÕI ROM (RANGE OF MOTION)
# ─────────────────────────────────────────────
class ROMTracker:
    def __init__(self):
        self.reset()

    def reset(self):
        self.min_angles = {}
        self.max_angles = {}
        self.angle_history = {}

    def update(self, key, value):
        if key not in self.min_angles:
            self.min_angles[key] = value
            self.max_angles[key] = value
            self.angle_history[key] = []
        else:
            self.min_angles[key] = min(self.min_angles[key], value)
            self.max_angles[key] = max(self.max_angles[key], value)
        self.angle_history[key].append(value)

    def get_rom(self, key):
        if key not in self.min_angles:
            return 0.0
        return self.max_angles[key] - self.min_angles[key]

    def get_min(self, key):
        return self.min_angles.get(key, 0.0)

    def get_max(self, key):
        return self.max_angles.get(key, 0.0)

    def get_summary(self):
        summary = {}
        for key in self.min_angles:
            summary[key] = {
                "min":  round(self.min_angles[key], 1),
                "max":  round(self.max_angles[key], 1),
                "ROM":  round(self.get_rom(key), 1),
            }
        return summary


# ─────────────────────────────────────────────
#  GHI FILE CSV
# ─────────────────────────────────────────────
class CSVLogger:
    COLUMNS = [
        "thoi_gian", "frame", "chan",
        "goc_goi", "goc_hong", "goc_co_chan",
        "ROM_goi", "ROM_hong", "ROM_co_chan",
        "goc_goi_min", "goc_goi_max",
        "goc_hong_min", "goc_hong_max",
        "goc_co_chan_min", "goc_co_chan_max",
        "chat_luong_pct", "chat_luong_nhan",
        "nguon_input",
    ]

    def __init__(self, output_dir=Config.OUTPUT_DIR):
        os.makedirs(output_dir, exist_ok=True)
        ts  = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.filepath = os.path.join(output_dir, f"gait_{ts}.csv")
        self.records  = []
        self.is_open  = False
        self._init_file()

    def _init_file(self):
        pd.DataFrame(columns=self.COLUMNS).to_csv(self.filepath, index=False, encoding="utf-8-sig")
        self.is_open = True
        print(f"[LOG] Đã tạo file: {self.filepath}")

    def log(self, frame_idx, side, angles, rom_tracker, quality_pct, source):
        if not self.is_open:
            return
        prefix = side  # "trai" hoặc "phai"
        row = {
            "thoi_gian":       datetime.now().strftime("%Y-%m-%d %H:%M:%S.%f")[:-3],
            "frame":           frame_idx,
            "chan":            "Trái" if side == "trai" else "Phải",
            "goc_goi":         round(angles.get("goi", 0), 2),
            "goc_hong":        round(angles.get("hong", 0), 2),
            "goc_co_chan":     round(angles.get("co_chan", 0), 2),
            "ROM_goi":         round(rom_tracker.get_rom(f"{prefix}_goi"), 2),
            "ROM_hong":        round(rom_tracker.get_rom(f"{prefix}_hong"), 2),
            "ROM_co_chan":     round(rom_tracker.get_rom(f"{prefix}_co_chan"), 2),
            "goc_goi_min":     round(rom_tracker.get_min(f"{prefix}_goi"), 2),
            "goc_goi_max":     round(rom_tracker.get_max(f"{prefix}_goi"), 2),
            "goc_hong_min":    round(rom_tracker.get_min(f"{prefix}_hong"), 2),
            "goc_hong_max":    round(rom_tracker.get_max(f"{prefix}_hong"), 2),
            "goc_co_chan_min":  round(rom_tracker.get_min(f"{prefix}_co_chan"), 2),
            "goc_co_chan_max":  round(rom_tracker.get_max(f"{prefix}_co_chan"), 2),
            "chat_luong_pct":  round(quality_pct, 1),
            "chat_luong_nhan": self._quality_label(quality_pct),
            "nguon_input":     source,
        }
        self.records.append(row)
        # Ghi ngay vào file (append mode)
        pd.DataFrame([row]).to_csv(
            self.filepath, mode="a", header=False,
            index=False, encoding="utf-8-sig"
        )

    @staticmethod
    def _quality_label(pct):
        if pct >= Config.QUALITY_GOOD:      return "Tốt"
        if pct >= Config.QUALITY_ACCEPTABLE: return "Chấp nhận"
        return "Kém"

    def close(self):
        self.is_open = False
        print(f"[LOG] Đã lưu {len(self.records)} bản ghi → {self.filepath}")

    def get_filepath(self):
        return self.filepath


# ─────────────────────────────────────────────
#  PHÂN TÍCH KHUNG HÌNH (CORE)
# ─────────────────────────────────────────────
class GaitAnalyzer:
    # Chỉ số landmark của MediaPipe Pose
    LANDMARKS = {
        "l_shoulder": 11, "r_shoulder": 12,
        "l_hip":      23, "r_hip":      24,
        "l_knee":     25, "r_knee":     26,
        "l_ankle":    27, "r_ankle":    28,
        "l_heel":     29, "r_heel":     30,
        "l_foot":     31, "r_foot":     32,
    }

    def __init__(self):
        self.mp_pose = mp.solutions.pose
        self.mp_draw  = mp.solutions.drawing_utils
        self.mp_style = mp.solutions.drawing_styles
        self.pose = self.mp_pose.Pose(
            static_image_mode=False,
            model_complexity=2,          # 0=nhanh, 1=cân bằng, 2=chính xác nhất
            smooth_landmarks=True,
            enable_segmentation=False,
            min_detection_confidence=Config.MIN_DETECTION_CONFIDENCE,
            min_tracking_confidence=Config.MIN_TRACKING_CONFIDENCE,
        )
        self.calc    = AngleCalculator()
        self.smoother= AngleSmoother(Config.SMOOTHING_WINDOW)
        self.rom     = ROMTracker()

    def _lm(self, landmarks, name, w, h):
        """Lấy tọa độ pixel và visibility của một landmark."""
        idx = self.LANDMARKS[name]
        lm  = landmarks[idx]
        return (lm.x * w, lm.y * h, lm.z), lm.visibility

    def _visible(self, vis):
        return vis >= Config.VISIBILITY_THRESHOLD

    def process_frame(self, frame):
        """
        Xử lý 1 frame, trả về:
          - result_frame : frame đã vẽ
          - angles       : dict góc đã tính
          - quality_pct  : % chất lượng
          - detected     : True/False
        """
        h, w = frame.shape[:2]
        rgb   = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        result= self.pose.process(rgb)

        angles_out = {}
        quality_pct = 0.0
        detected = False

        if result.pose_landmarks:
            detected = True
            lms = result.pose_landmarks.landmark

            # ── Lấy tọa độ các khớp ──────────────────────
            def get(name):
                return self._lm(lms, name, w, h)

            (l_sh, l_sh_v) = get("l_shoulder")
            (r_sh, r_sh_v) = get("r_shoulder")
            (l_hip, l_hip_v) = get("l_hip")
            (r_hip, r_hip_v) = get("r_hip")
            (l_kn, l_kn_v)  = get("l_knee")
            (r_kn, r_kn_v)  = get("r_knee")
            (l_an, l_an_v)  = get("l_ankle")
            (r_an, r_an_v)  = get("r_ankle")
            (l_ft, l_ft_v)  = get("l_foot")
            (r_ft, r_ft_v)  = get("r_foot")

            vis_list = [l_hip_v, r_hip_v, l_kn_v, r_kn_v, l_an_v, r_an_v]
            quality_pct = np.mean([v * 100 for v in vis_list])

            # ── Chân TRÁI ────────────────────────────────
            if all(self._visible(v) for v in [l_hip_v, l_kn_v, l_an_v]):
                raw_knee_l  = self.calc.angle_3pts(l_hip, l_kn, l_an)
                raw_hip_l   = self.calc.hip_flexion_angle(l_sh, l_hip, l_kn)
                goi_l   = self.smoother.smooth("goi_trai",   raw_knee_l)
                hong_l  = self.smoother.smooth("hong_trai",  raw_hip_l)
                self.rom.update("trai_goi",  goi_l)
                self.rom.update("trai_hong", hong_l)
                angles_out["trai_goi"]  = goi_l
                angles_out["trai_hong"] = hong_l

                if self._visible(l_ft_v):
                    raw_ankle_l = self.calc.ankle_dorsiflexion(l_kn, l_an, l_ft)
                    co_chan_l   = self.smoother.smooth("co_chan_trai", raw_ankle_l)
                    self.rom.update("trai_co_chan", co_chan_l)
                    angles_out["trai_co_chan"] = co_chan_l

            # ── Chân PHẢI ────────────────────────────────
            if all(self._visible(v) for v in [r_hip_v, r_kn_v, r_an_v]):
                raw_knee_r  = self.calc.angle_3pts(r_hip, r_kn, r_an)
                raw_hip_r   = self.calc.hip_flexion_angle(r_sh, r_hip, r_kn)
                goi_r   = self.smoother.smooth("goi_phai",   raw_knee_r)
                hong_r  = self.smoother.smooth("hong_phai",  raw_hip_r)
                self.rom.update("phai_goi",  goi_r)
                self.rom.update("phai_hong", hong_r)
                angles_out["phai_goi"]  = goi_r
                angles_out["phai_hong"] = hong_r

                if self._visible(r_ft_v):
                    raw_ankle_r = self.calc.ankle_dorsiflexion(r_kn, r_an, r_ft)
                    co_chan_r   = self.smoother.smooth("co_chan_phai", raw_ankle_r)
                    self.rom.update("phai_co_chan", co_chan_r)
                    angles_out["phai_co_chan"] = co_chan_r

            # ── Vẽ skeleton (chỉ chi dưới + hông) ────────
            frame = self._draw_skeleton(frame, lms, w, h, angles_out)

        return frame, angles_out, quality_pct, detected

    def _draw_skeleton(self, frame, lms, w, h, angles):
        """Vẽ skeleton chi dưới với màu sắc trực quan."""
        def pt(name):
            idx = self.LANDMARKS[name]
            lm  = lms[idx]
            return (int(lm.x * w), int(lm.y * h)), lm.visibility

        joints = {k: pt(k) for k in self.LANDMARKS}

        def draw_bone(n1, n2, color, thick=3):
            p1, v1 = joints[n1]
            p2, v2 = joints[n2]
            if v1 >= Config.VISIBILITY_THRESHOLD and v2 >= Config.VISIBILITY_THRESHOLD:
                alpha = min(v1, v2)
                cv2.line(frame, p1, p2, color, thick, cv2.LINE_AA)

        def draw_joint(name, color, radius=8):
            p, v = joints[name]
            if v >= Config.VISIBILITY_THRESHOLD:
                cv2.circle(frame, p, radius, color, -1, cv2.LINE_AA)
                cv2.circle(frame, p, radius + 2, Config.COLOR_WHITE, 1, cv2.LINE_AA)

        CL = Config.COLOR_LEFT
        CR = Config.COLOR_RIGHT

        # Xương
        draw_bone("l_hip",   "l_knee",  CL, 4)
        draw_bone("l_knee",  "l_ankle", CL, 4)
        draw_bone("l_ankle", "l_foot",  CL, 3)
        draw_bone("r_hip",   "r_knee",  CR, 4)
        draw_bone("r_knee",  "r_ankle", CR, 4)
        draw_bone("r_ankle", "r_foot",  CR, 3)
        draw_bone("l_hip",   "r_hip",   Config.COLOR_WHITE, 3)

        # Khớp
        for name, color in [
            ("l_hip", CL), ("l_knee", CL), ("l_ankle", CL), ("l_foot", CL),
            ("r_hip", CR), ("r_knee", CR), ("r_ankle", CR), ("r_foot", CR),
        ]:
            draw_joint(name, color)

        # Vẽ góc tại gối
        for side, kn_name, hip_name, an_name, key, color in [
            ("T", "l_knee", "l_hip", "l_ankle", "trai_goi", CL),
            ("P", "r_knee", "r_hip", "r_ankle", "phai_goi", CR),
        ]:
            if key in angles:
                p_kn, v = joints[kn_name]
                if v >= Config.VISIBILITY_THRESHOLD:
                    ang_txt = f"{angles[key]:.1f}\u00b0"
                    ox, oy = p_kn[0] + 12, p_kn[1] - 12
                    cv2.putText(frame, ang_txt, (ox, oy),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.55, Config.COLOR_BLACK, 3, cv2.LINE_AA)
                    cv2.putText(frame, ang_txt, (ox, oy),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.55, color, 1, cv2.LINE_AA)

        return frame

    def reset_rom(self):
        self.rom.reset()
        self.smoother.reset()

    def close(self):
        self.pose.close()


# ─────────────────────────────────────────────
#  VẼ BẢNG THÔNG TIN (HUD)
# ─────────────────────────────────────────────
class HUDRenderer:
    FONT      = cv2.FONT_HERSHEY_SIMPLEX
    FONT_BOLD = cv2.FONT_HERSHEY_DUPLEX

    @staticmethod
    def quality_color(pct):
        if pct >= Config.QUALITY_GOOD:       return Config.COLOR_GOOD
        if pct >= Config.QUALITY_ACCEPTABLE:  return Config.COLOR_WARN
        return Config.COLOR_BAD

    @staticmethod
    def angle_color(key, value):
        if "goi"     in key: lo, hi = Config.KNEE_NORMAL
        elif "hong"  in key: lo, hi = Config.HIP_NORMAL
        elif "co_chan" in key: lo, hi = Config.ANKLE_NORMAL
        else: return Config.COLOR_WHITE
        return Config.COLOR_GOOD if lo <= value <= hi else Config.COLOR_WARN

    @staticmethod
    def draw_panel(frame, x, y, w, h, alpha=0.75):
        overlay = frame.copy()
        cv2.rectangle(overlay, (x, y), (x + w, y + h), Config.COLOR_PANEL, -1)
        cv2.addWeighted(overlay, alpha, frame, 1 - alpha, 0, frame)
        cv2.rectangle(frame, (x, y), (x + w, y + h), (80, 80, 80), 1)

    @staticmethod
    def text(frame, txt, x, y, scale=0.5, color=Config.COLOR_WHITE, thick=1):
        cv2.putText(frame, txt, (x, y), HUDRenderer.FONT,
                    scale, Config.COLOR_BLACK, thick + 2, cv2.LINE_AA)
        cv2.putText(frame, txt, (x, y), HUDRenderer.FONT,
                    scale, color, thick, cv2.LINE_AA)

    @classmethod
    def render(cls, frame, angles, rom_tracker, quality_pct,
               is_logging, is_paused, frame_idx, source_name, show_help):
        h_fr, w_fr = frame.shape[:2]

        # ── Bảng trái: Góc hiện tại ──────────────────────
        pw, ph = 260, 380
        px, py = 10, 10
        cls.draw_panel(frame, px, py, pw, ph)

        cls.text(frame, "PHAN TICH DANG DI", px+8, py+22, 0.55, (200,200,255), 1)
        cls.text(frame, "=== GOC CHI DUOI ===", px+8, py+42, 0.42, (180,180,180))

        row_y = py + 62
        row_h = 28

        def row(label, key_l, key_r):
            nonlocal row_y
            cls.text(frame, label, px+8, row_y, 0.43, (200,200,200))
            row_y += 16
            # Trái
            if key_l in angles:
                v = angles[key_l]
                c = cls.angle_color(key_l, v)
                cls.text(frame, f"  T: {v:6.1f}", px+8, row_y, 0.44, c)
            else:
                cls.text(frame, "  T: ---  ", px+8, row_y, 0.44, (120,120,120))
            # Phải
            if key_r in angles:
                v = angles[key_r]
                c = cls.angle_color(key_r, v)
                cls.text(frame, f"  P: {v:6.1f}", px+8+120, row_y, 0.44, c)
            else:
                cls.text(frame, "  P: ---  ", px+8+120, row_y, 0.44, (120,120,120))
            row_y += row_h

        row("Goc Goi (do)",     "trai_goi",     "phai_goi")
        row("Goc Hong (do)",    "trai_hong",     "phai_hong")
        row("Co Chan (do)",     "trai_co_chan",   "phai_co_chan")

        # Divider
        cv2.line(frame, (px+8, row_y-4), (px+pw-8, row_y-4), (80,80,80), 1)
        row_y += 6

        cls.text(frame, "=== ROM (BIEN DO VD) ===", px+8, row_y, 0.42, (180,180,180))
        row_y += 18

        def rom_row(label, key_l, key_r):
            nonlocal row_y
            rom_l = rom_tracker.get_rom(key_l)
            rom_r = rom_tracker.get_rom(key_r)
            cls.text(frame, label, px+8, row_y, 0.43, (200,200,200))
            row_y += 16
            cls.text(frame, f"  T:{rom_l:5.1f}", px+8,     row_y, 0.44, Config.COLOR_WARN)
            cls.text(frame, f"  P:{rom_r:5.1f}", px+8+120, row_y, 0.44, Config.COLOR_WARN)
            row_y += row_h

        rom_row("ROM Goi",    "trai_goi",     "phai_goi")
        rom_row("ROM Hong",   "trai_hong",     "phai_hong")
        rom_row("ROM Co Chan","trai_co_chan",   "phai_co_chan")

        # ── Bảng phải: Trạng thái hệ thống ──────────────
        sw, sh = 230, 170
        sx = w_fr - sw - 10
        sy = 10
        cls.draw_panel(frame, sx, sy, sw, sh)

        cls.text(frame, "TRANG THAI HE THONG", sx+8, sy+22, 0.45, (200,200,255))

        # Chất lượng
        qc = cls.quality_color(quality_pct)
        ql = "Tot" if quality_pct >= Config.QUALITY_GOOD else \
             ("Chap nhan" if quality_pct >= Config.QUALITY_ACCEPTABLE else "Kem")
        cls.text(frame, f"Chat luong: {quality_pct:.0f}% [{ql}]",
                 sx+8, sy+46, 0.44, qc)

        # Thanh chất lượng
        bar_x, bar_y = sx+8, sy+54
        bar_w, bar_h = sw-16, 8
        cv2.rectangle(frame, (bar_x, bar_y), (bar_x+bar_w, bar_y+bar_h), (60,60,60), -1)
        fill_w = int(bar_w * quality_pct / 100)
        cv2.rectangle(frame, (bar_x, bar_y), (bar_x+fill_w, bar_y+bar_h), qc, -1)

        # Frame & nguồn
        cls.text(frame, f"Frame: {frame_idx}", sx+8, sy+80, 0.44, Config.COLOR_WHITE)
        cls.text(frame, f"Nguon: {source_name[:20]}", sx+8, sy+100, 0.43, (180,180,180))

        # Trạng thái ghi
        if is_logging and not is_paused:
            log_color = Config.COLOR_GOOD
            log_txt   = "● DANG GHI LOG"
        elif is_logging and is_paused:
            log_color = Config.COLOR_WARN
            log_txt   = "|| TAM DUNG"
        else:
            log_color = (120, 120, 120)
            log_txt   = "○ CHUA GHI"
        cls.text(frame, log_txt, sx+8, sy+125, 0.5, log_color, 1)

        # ── Hướng dẫn phím ────────────────────────────────
        if show_help:
            hx, hy = 10, h_fr - 120
            cls.draw_panel(frame, hx, hy, 320, 110, 0.7)
            cls.text(frame, "[S] Bat dau ghi  [P] Tam dung", hx+8, hy+22, 0.42, Config.COLOR_WHITE)
            cls.text(frame, "[R] Reset ROM    [I] An/Hien HD", hx+8, hy+42, 0.42, Config.COLOR_WHITE)
            cls.text(frame, "[Q] Thoat", hx+8, hy+62, 0.42, Config.COLOR_WHITE)
            cls.text(frame, "Mau: CAM=Chan trai | VANG=Chan phai", hx+8, hy+82, 0.40, (180,180,180))
            cls.text(frame, "Xanh=Binh thuong | Vang=Canh bao", hx+8, hy+100, 0.40, (180,180,180))

        return frame


# ─────────────────────────────────────────────
#  BỘ XỬ LÝ INPUT (Camera / Video / Ảnh)
# ─────────────────────────────────────────────
class InputSource:
    MODE_CAMERA = "camera"
    MODE_VIDEO  = "video"
    MODE_IMAGE  = "image"

    def __init__(self, source=None):
        """
        source = None hoặc 0,1,2  → Camera
        source = "path/to/video"  → Video file
        source = "path/to/image"  → Ảnh tĩnh
        """
        self.mode    = None
        self.cap     = None
        self.image   = None
        self.name    = ""
        self.total_frames = 0
        self._detect_source(source)

    def _detect_source(self, source):
        IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp", ".tiff"}
        VIDEO_EXTS = {".mp4", ".avi", ".mov", ".mkv", ".wmv", ".flv"}

        if source is None or (isinstance(source, int)):
            cam_id = source if source is not None else 0
            self.cap  = cv2.VideoCapture(cam_id)
            if not self.cap.isOpened():
                raise RuntimeError(f"Không thể mở camera {cam_id}")
            # Tăng độ phân giải camera nếu được
            self.cap.set(cv2.CAP_PROP_FRAME_WIDTH,  1280)
            self.cap.set(cv2.CAP_PROP_FRAME_HEIGHT, 720)
            self.mode = self.MODE_CAMERA
            self.name = f"Camera {cam_id}"
            print(f"[INPUT] Camera {cam_id} đã sẵn sàng")

        elif isinstance(source, str):
            ext = Path(source).suffix.lower()
            if ext in IMAGE_EXTS:
                self.image = cv2.imread(source)
                if self.image is None:
                    raise RuntimeError(f"Không thể đọc ảnh: {source}")
                self.mode = self.MODE_IMAGE
                self.name = Path(source).name
                self.total_frames = 1
                print(f"[INPUT] Ảnh: {source}  ({self.image.shape[1]}×{self.image.shape[0]})")

            elif ext in VIDEO_EXTS:
                self.cap = cv2.VideoCapture(source)
                if not self.cap.isOpened():
                    raise RuntimeError(f"Không thể mở video: {source}")
                self.mode = self.MODE_VIDEO
                self.name = Path(source).name
                self.total_frames = int(self.cap.get(cv2.CAP_PROP_FRAME_COUNT))
                fps = self.cap.get(cv2.CAP_PROP_FPS)
                print(f"[INPUT] Video: {source}  ({self.total_frames} frames @ {fps:.1f}fps)")
            else:
                raise ValueError(f"Định dạng không hỗ trợ: {ext}")
        else:
            raise ValueError("source phải là None, số nguyên (camera id), hoặc đường dẫn file")

    def read(self):
        """Đọc frame tiếp theo. Trả về (ok, frame)."""
        if self.mode == self.MODE_IMAGE:
            return True, self.image.copy()
        elif self.cap:
            ret, frame = self.cap.read()
            return ret, frame
        return False, None

    def get_fps(self):
        if self.mode == self.MODE_CAMERA:
            return self.cap.get(cv2.CAP_PROP_FPS) or 30
        if self.mode == self.MODE_VIDEO:
            return self.cap.get(cv2.CAP_PROP_FPS) or 30
        return 1  # ảnh tĩnh

    def release(self):
        if self.cap:
            self.cap.release()


# ─────────────────────────────────────────────
#  VÒNG LẶP CHÍNH
# ─────────────────────────────────────────────
class GaitSystem:
    def __init__(self, source=None):
        self.input   = InputSource(source)
        self.analyzer= GaitAnalyzer()
        self.hud     = HUDRenderer()
        self.logger  = CSVLogger()

        self.is_logging = False
        self.is_paused  = False
        self.show_help  = True
        self.frame_idx  = 0

        # Tốc độ phát lại video (ms giữa các frame)
        fps = self.input.get_fps()
        self.delay_ms = max(1, int(1000 / fps)) if fps > 0 else 30

    def run(self):
        window = "Phan Tich Dang Di - Nhan [I] xem huong dan"
        cv2.namedWindow(window, cv2.WINDOW_NORMAL)
        cv2.resizeWindow(window, 1280, 720)

        print("\n" + "="*55)
        print("  HỆ THỐNG PHÂN TÍCH DÁNG ĐI ĐÃ KHỞI ĐỘNG")
        print("  [S] Bắt đầu ghi  |  [P] Tạm dừng  |  [R] Reset ROM")
        print("  [I] Hiển thị/Ẩn hướng dẫn  |  [Q] Thoát")
        print("="*55 + "\n")

        while True:
            ok, frame = self.input.read()

            # Hết video → dừng hoặc lặp
            if not ok:
                if self.input.mode == InputSource.MODE_VIDEO:
                    print("[INFO] Video kết thúc.")
                    break
                elif self.input.mode == InputSource.MODE_IMAGE:
                    # Với ảnh: không thoát, giữ hiển thị
                    pass
                else:
                    break

            if frame is None:
                continue

            self.frame_idx += 1

            # ── Phân tích ──────────────────────────────────
            frame, angles, quality_pct, detected = self.analyzer.process_frame(frame)

            # ── Ghi log ────────────────────────────────────
            if self.is_logging and not self.is_paused and detected:
                for side in ["trai", "phai"]:
                    side_angles = {
                        "goi":     angles.get(f"{side}_goi"),
                        "hong":    angles.get(f"{side}_hong"),
                        "co_chan": angles.get(f"{side}_co_chan"),
                    }
                    # Chỉ ghi nếu có ít nhất góc gối
                    if side_angles["goi"] is not None:
                        side_angles_clean = {k: v if v is not None else 0.0
                                             for k, v in side_angles.items()}
                        self.logger.log(
                            self.frame_idx, side,
                            side_angles_clean,
                            self.analyzer.rom,
                            quality_pct,
                            self.input.name,
                        )

            # ── Vẽ HUD ─────────────────────────────────────
            frame = self.hud.render(
                frame, angles,
                self.analyzer.rom, quality_pct,
                self.is_logging, self.is_paused,
                self.frame_idx, self.input.name,
                self.show_help,
            )

            # ── Cảnh báo chất lượng thấp ───────────────────
            if not detected:
                cv2.putText(frame, "KHONG PHAT HIEN NGUOI!",
                            (frame.shape[1]//2 - 180, frame.shape[0]//2),
                            cv2.FONT_HERSHEY_DUPLEX, 1.0, (0,0,230), 3, cv2.LINE_AA)

            cv2.imshow(window, frame)

            # ── Xử lý phím ─────────────────────────────────
            wait = self.delay_ms if self.input.mode != InputSource.MODE_IMAGE else 30
            key  = cv2.waitKey(wait) & 0xFF

            if key == ord('q') or key == ord('Q') or key == 27:
                break
            elif key == ord('s') or key == ord('S'):
                if not self.is_logging:
                    self.is_logging = True
                    self.is_paused  = False
                    print("[LOG] Bắt đầu ghi log CSV...")
                else:
                    print("[LOG] Đang ghi rồi. Nhấn [P] để tạm dừng.")
            elif key == ord('p') or key == ord('P'):
                if self.is_logging:
                    self.is_paused = not self.is_paused
                    state = "Tạm dừng" if self.is_paused else "Tiếp tục"
                    print(f"[LOG] {state} ghi log.")
            elif key == ord('r') or key == ord('R'):
                self.analyzer.reset_rom()
                print("[ROM] Đã reset biên độ vận động.")
            elif key == ord('i') or key == ord('I'):
                self.show_help = not self.show_help

        self._cleanup()

    def _cleanup(self):
        self.logger.close()
        self.analyzer.close()
        self.input.release()
        cv2.destroyAllWindows()

        # In tổng kết ROM
        summary = self.analyzer.rom.get_summary()
        if summary:
            print("\n" + "="*55)
            print("  TỔNG KẾT BIÊN ĐỘ VẬN ĐỘNG (ROM)")
            print("="*55)
            for key, vals in summary.items():
                print(f"  {key:20s}: min={vals['min']:6.1f}°  max={vals['max']:6.1f}°  ROM={vals['ROM']:6.1f}°")
            print("="*55)
        print(f"\n[DONE] File CSV: {self.logger.get_filepath()}")


# ─────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────
def parse_args():
    parser = argparse.ArgumentParser(
        description="Hệ thống Phân tích Dáng đi bằng MediaPipe",
        formatter_class=argparse.RawTextHelpFormatter,
    )
    parser.add_argument(
        "--input", "-i", default=None,
        help=(
            "Nguồn đầu vào:\n"
            "  (bỏ trống)          → Camera mặc định (ID=0)\n"
            "  0, 1, 2, ...        → Camera theo ID\n"
            "  path/video.mp4      → File video\n"
            "  path/image.jpg      → Ảnh tĩnh\n"
        )
    )
    parser.add_argument(
        "--auto-log", action="store_true",
        help="Tự động bắt đầu ghi log ngay khi khởi động"
    )
    return parser.parse_args()


def main():
    args = parse_args()

    # Xác định nguồn input
    source = args.input
    if source is not None:
        # Nếu là số nguyên → camera id
        try:
            source = int(source)
        except (ValueError, TypeError):
            pass  # giữ nguyên string (video/ảnh)

    system = GaitSystem(source=source)

    if args.auto_log:
        system.is_logging = True
        print("[LOG] Tự động ghi log đã bật.")

    system.run()


if __name__ == "__main__":
    main()