"""
gait_analysis_6marker.py - BILATERAL GAIT ANALYSIS (6 MARKERS)
════════════════════════════════════════════════════════════════════════════════
Hệ thống phân tích dáng đi 2 chân đồng thời.

Marker Setup:
    Chân TRÁI:  🔴 Đỏ (Hip) - 🟡 Vàng (Knee) - 🔵 Xanh dương (Ankle)
    Chân PHẢI:  🟢 Xanh lá (Hip) -  Tím (Knee) - 🟠 Cam (Ankle)

Controls:
    SPACE = Pause/Resume
    Q     = Quit
════════════════════════════════════════════════════════════════════════════════
"""

import cv2
import numpy as np
import csv
import argparse
import math
import time
import json
import os
from collections import deque
from typing import Optional, Tuple, Dict
from datetime import datetime

# ═════════════════════════════════════════════════════════════════
# CONFIG & CONSTANTS
# ══════════════════════════════════════════════════════════════════

CONFIG_FILE = "gait_config_6marker.json"

# 6 Màu cách xa nhau trên vòng tròn HSV
DEFAULT_CONFIG = {
    "hsv_ranges": {
        "hip_left":    [[[0, 100, 80], [10, 255, 255]], [[170, 100, 80], [180, 255, 255]]], # Đỏ
        "knee_left":   [[[20, 100, 100], [35, 255, 255]]],                                  # Vàng
        "ankle_left":  [[[95, 80, 60], [115, 255, 255]]],                                   # Xanh dương
        "hip_right":   [[[40, 100, 100], [80, 255, 255]]],                                  # Xanh lá
        "knee_right":  [[[130, 80, 60], [160, 255, 255]]],                                  # Tím
        "ankle_right": [[[5, 100, 100], [18, 255, 255]]]                                    # Cam
    },
    "min_marker_area": 300,
    "morphology_kernel": 5,
    "kalman_process_noise": 0.01,
    "kalman_measurement_noise": 5.0,
    "max_missing_frames": 10,
    "angle_smoothing_window": 7,
    "angle_smoothing_alpha": 0.25,
}

# Màu vẽ (BGR)
DRAW_COLORS = {
    "hip_left": (0, 0, 255), "knee_left": (0, 255, 255), "ankle_left": (255, 0, 0),
    "hip_right": (0, 255, 0), "knee_right": (128, 0, 128), "ankle_right": (0, 165, 255)
}

LABELS = {
    "hip_left": "L-Hip", "knee_left": "L-Knee", "ankle_left": "L-Ankle",
    "hip_right": "R-Hip", "knee_right": "R-Knee", "ankle_right": "R-Ankle"
}

ALL_MARKERS = list(DRAW_COLORS.keys())

# ══════════════════════════════════════════════════════════════════
# HELPER CLASSES
# ══════════════════════════════════════════════════════════════════

def load_config(path: str = CONFIG_FILE) -> dict:
    if os.path.exists(path):
        with open(path) as f: cfg = json.load(f)
        merged = DEFAULT_CONFIG.copy()
        for key in cfg:
            if key == "hsv_ranges": merged["hsv_ranges"].update(cfg["hsv_ranges"])
            else: merged[key] = cfg[key]
        return merged
    print(f"[Config] '{path}' not found. Using defaults.")
    return DEFAULT_CONFIG.copy()

def generate_csv_filename(output_dir: str) -> str:
    os.makedirs(output_dir, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    return os.path.join(output_dir, f"gait_bilateral_{timestamp}.csv")

class AngleSmoother:
    def __init__(self, window_size: int = 7, alpha: float = 0.25):
        self.buffer = deque(maxlen=window_size)
        self.alpha = alpha
        self.ema_value = None
    
    def update(self, angle: Optional[float]) -> Optional[float]:
        if angle is None: return self.ema_value
        self.buffer.append(angle)
        if len(self.buffer) < 3:
            self.ema_value = angle
            return angle
        
        arr = np.array(list(self.buffer))
        if len(arr) >= 5:
            q1, q3 = np.percentile(arr, [25, 75])
            iqr = q3 - q1
            filtered = arr[(arr >= q1 - 1.5*iqr) & (arr <= q3 + 1.5*iqr)]
            current = np.mean(filtered) if len(filtered) > 0 else angle
        else:
            current = np.median(arr)
            
        self.ema_value = self.alpha * current + (1 - self.alpha) * self.ema_value if self.ema_value else current
        return float(self.ema_value)

class MarkerTracker:
    def __init__(self, name: str, cfg: dict):
        self.name = name
        self.hsv_ranges = cfg["hsv_ranges"][name]
        self.min_area = cfg["min_marker_area"]
        self.kernel = np.ones((cfg["morphology_kernel"], cfg["morphology_kernel"]), np.uint8)
        self.max_miss = cfg["max_missing_frames"]

        self.kf = cv2.KalmanFilter(4, 2)
        self.kf.transitionMatrix = np.array([[1,0,1,0],[0,1,0,1],[0,0,1,0],[0,0,0,1]], np.float32)
        self.kf.measurementMatrix = np.array([[1,0,0,0],[0,1,0,0]], np.float32)
        self.kf.processNoiseCov = np.eye(4, dtype=np.float32) * cfg["kalman_process_noise"]
        self.kf.measurementNoiseCov = np.eye(2, dtype=np.float32) * cfg["kalman_measurement_noise"]
        self.kf.errorCovPost = np.eye(4, dtype=np.float32)
        self.initialized = False
        self.missing_frames = 0
        self.pos_buffer = deque(maxlen=5)

    def update(self, hsv: np.ndarray) -> Tuple[Optional[Tuple[int,int]], float, bool]:
        mask = None
        for lower, upper in self.hsv_ranges:
            m = cv2.inRange(hsv, np.array(lower, np.uint8), np.array(upper, np.uint8))
            mask = m if mask is None else cv2.bitwise_or(mask, m)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self.kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, self.kernel)

        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        detection, conf = None, 0.0
        if contours:
            largest = max(contours, key=cv2.contourArea)
            area = cv2.contourArea(largest)
            if area >= self.min_area:
                M = cv2.moments(largest)
                if M["m00"] != 0:
                    cx, cy = int(M["m10"]/M["m00"]), int(M["m01"]/M["m00"])
                    detection = (cx, cy)
                    conf = min(area / (self.min_area * 10.0), 1.0)

        if detection is not None:
            meas = np.array([[np.float32(detection[0])], [np.float32(detection[1])]])
            if not self.initialized:
                self.kf.statePre = np.array([[np.float32(detection[0])],[np.float32(detection[1])],[0.],[0.]], np.float32)
                self.initialized = True
            self.kf.correct(meas)
            self.missing_frames = 0
            pred = self.kf.predict().flatten()
            pos = (int(pred[0]), int(pred[1]))
            self.pos_buffer.append(pos)
            return (int(np.mean([p[0] for p in self.pos_buffer])), int(np.mean([p[1] for p in self.pos_buffer]))), conf, True
        
        if not self.initialized: return None, 0.0, False
        self.missing_frames += 1
        if self.missing_frames > self.max_miss: return None, 0.0, False
        
        pred = self.kf.predict().flatten()
        pos = (int(pred[0]), int(pred[1]))
        self.pos_buffer.append(pos)
        return (int(np.mean([p[0] for p in self.pos_buffer])), int(np.mean([p[1] for p in self.pos_buffer]))), 0.0, False

def angle_three_points(p1, vertex, p2) -> Optional[float]:
    if not (p1 and vertex and p2): return None
    v1 = np.array(p1, np.float32) - np.array(vertex, np.float32)
    v2 = np.array(p2, np.float32) - np.array(vertex, np.float32)
    n1, n2 = np.linalg.norm(v1), np.linalg.norm(v2)
    if n1 == 0 or n2 == 0: return None
    angle = math.degrees(math.acos(np.clip(np.dot(v1, v2) / (n1 * n2), -1.0, 1.0)))
    return 180 - angle if angle < 90 else angle

# ══════════════════════════════════════════════════════════════════
# VISUALIZATION
# ══════════════════════════════════════════════════════════════════

def draw_skeletons(frame, centers):
    # Left Skeleton
    if centers.get("hip_left") and centers.get("knee_left"):
        cv2.line(frame, centers["hip_left"], centers["knee_left"], (200, 200, 200), 2, cv2.LINE_AA)
    if centers.get("knee_left") and centers.get("ankle_left"):
        cv2.line(frame, centers["knee_left"], centers["ankle_left"], (200, 200, 200), 2, cv2.LINE_AA)
        
    # Right Skeleton
    if centers.get("hip_right") and centers.get("knee_right"):
        cv2.line(frame, centers["hip_right"], centers["knee_right"], (200, 200, 200), 2, cv2.LINE_AA)
    if centers.get("knee_right") and centers.get("ankle_right"):
        cv2.line(frame, centers["knee_right"], centers["ankle_right"], (200, 200, 200), 2, cv2.LINE_AA)

def draw_markers(frame, centers, det_flags):
    for name in ALL_MARKERS:
        pos = centers.get(name)
        if not pos: continue
        color, det = DRAW_COLORS[name], det_flags.get(name, False)
        cv2.circle(frame, pos, 8, color, -1 if det else 2, cv2.LINE_AA)
        cv2.putText(frame, LABELS[name], (pos[0]+10, pos[1]-10), cv2.FONT_HERSHEY_SIMPLEX, 0.4, color, 1, cv2.LINE_AA)

def draw_hud(frame, angles, frame_id, fps, is_paused):
    h = frame.shape[0]
    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (280, h), (15, 15, 15), -1)
    cv2.addWeighted(overlay, 0.5, frame, 0.5, 0, frame)

    y = 0
    def put(text, color=(210,210,210), scale=0.45, bold=1):
        nonlocal y; y += 20; cv2.putText(frame, text, (8, y), cv2.FONT_HERSHEY_SIMPLEX, scale, color, bold, cv2.LINE_AA)
    def div(): cv2.line(frame, (8, y+8), (272, y+8), (60,60,60), 1)

    status = "[PAUSED]" if is_paused else f"FPS {fps:.1f}"
    put(f"Frame {frame_id} | {status}", (140, 140, 140), 0.5, 2)
    div()

    put("LEFT LEG", (0, 255, 255), 0.5, 2) # Cyan
    put(f"  Knee: {angles.get('knee_left', 0):.1f}°", (0, 255, 255))
    
    put("RIGHT LEG", (0, 165, 255), 0.5, 2) # Orange
    put(f"  Knee: {angles.get('knee_right', 0):.1f}°", (0, 165, 255))
    div()

    put("SYMMETRY (Diff)", (255, 255, 0), 0.5, 2) # Yellow
    diff = abs(angles.get('knee_left', 0) - angles.get('knee_right', 0))
    put(f"  Angle Diff: {diff:.1f}°", (255, 255, 0))

    y += 10
    put("SPACE: Pause", (100, 100, 100), 0.4)
    put("Q: Quit", (100, 100, 100), 0.4)

def draw_dual_graph(frame, buf_left, buf_right, x_start=290, y_start=20, width=380, height=200):
    if len(buf_left) < 2 and len(buf_right) < 2: return
    
    x_end, y_end = x_start + width, y_start + height
    overlay = frame.copy()
    cv2.rectangle(overlay, (x_start, y_start), (x_end, y_end), (25, 25, 25), -1)
    cv2.addWeighted(overlay, 0.8, frame, 0.2, 0, frame)
    cv2.rectangle(frame, (x_start, y_start), (x_end, y_end), (100, 100, 100), 2)
    
    cv2.putText(frame, "KNEE FLEXION COMPARISON", (x_start + 10, y_start + 20), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 255), 2, cv2.LINE_AA)
    
    px_s, px_e = x_start + 40, x_end - 10
    py_s, py_e = y_start + 35, y_end - 25
    pw, ph = px_e - px_s, py_e - py_s
    
    # Grid & Labels
    for angle in [180, 135, 90, 45, 0]:
        y_pos = py_e - int((angle / 180.0) * ph)
        cv2.putText(frame, str(angle), (x_start + 5, y_pos + 5), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (150, 150, 150), 1)
        cv2.line(frame, (px_s, y_pos), (px_e, y_pos), (50, 50, 50), 1)

    def draw_line(buf, color):
        if len(buf) < 2: return
        data = list(buf)
        pts = [(px_s + int(i * pw / (len(data)-1)), py_e - int((max(0, min(180, a or 0)) / 180.0) * ph)) for i, a in enumerate(data)]
        for i in range(len(pts)-1): cv2.line(frame, pts[i], pts[i+1], color, 2, cv2.LINE_AA)

    draw_line(buf_left, (0, 255, 255))   # Cyan for Left
    draw_line(buf_right, (0, 165, 255))  # Orange for Right

    # Legend
    cv2.line(frame, (x_end - 120, y_end - 15), (x_end - 100, y_end - 15), (0, 255, 255), 2)
    cv2.putText(frame, "Left", (x_end - 95, y_end - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (0, 255, 255), 1)
    cv2.line(frame, (x_end - 60, y_end - 15), (x_end - 40, y_end - 15), (0, 165, 255), 2)
    cv2.putText(frame, "Right", (x_end - 35, y_end - 10), cv2.FONT_HERSHEY_SIMPLEX, 0.3, (0, 165, 255), 1)

# ══════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--source", type=str, required=True)
    parser.add_argument("--output_dir", type=str, default="logs")
    parser.add_argument("--config", type=str, default=CONFIG_FILE)
    args = parser.parse_args()

    cfg = load_config(args.config)
    trackers = {n: MarkerTracker(n, cfg) for n in ALL_MARKERS}
    
    # Smoothers for both knees
    smoother_left = AngleSmoother(cfg["angle_smoothing_window"], cfg["angle_smoothing_alpha"])
    smoother_right = AngleSmoother(cfg["angle_smoothing_window"], cfg["angle_smoothing_alpha"])
    
    cap = cv2.VideoCapture(int(args.source) if args.source.isdigit() else args.source)
    if not cap.isOpened():
        print("ERROR: Cannot open source."); return

    csv_path = generate_csv_filename(args.output_dir)
    csv_file = open(csv_path, "w", newline="", encoding="utf-8")
    writer = csv.writer(csv_file)
    header = ["thoi_gian", "goc_goi_trai", "goc_goi_phai", "chenh_lech_goc"]
    writer.writerow(header)

    buf_left = deque(maxlen=150)
    buf_right = deque(maxlen=150)
    
    frame_id = 0
    t_prev = time.perf_counter()
    fps_disp = 0.0
    t_start = time.perf_counter()
    is_paused = False

    print("\n" + "="*60)
    print("  BILATERAL GAIT ANALYSIS (6 MARKERS)")
    print("="*60)
    print("  Controls:")
    print("    SPACE = Pause / Resume")
    print("    Q     = Quit")
    print("="*60 + "\n")

    try:
        while True:
            if not is_paused:
                ret, frame = cap.read()
                if not ret: break
                
                frame_id += 1
                t_now = time.perf_counter()
                fps_disp = 0.9 * fps_disp + 0.1 / max(t_now - t_prev, 1e-9)
                t_prev = t_now
                
                elapsed = t_now - t_start
                ts_str = time.strftime("%H:%M:%S", time.gmtime(elapsed)) + f".{int((elapsed%1)*1000):03d}"

                blurred = cv2.GaussianBlur(frame, (5, 5), 0)
                hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)

                centers, confs, det_flags = {}, {}, {}
                for name, trk in trackers.items():
                    pos, conf, is_det = trk.update(hsv)
                    centers[name], confs[name], det_flags[name] = pos, conf, is_det

                # Calculate Angles
                angle_left = angle_three_points(centers.get("hip_left"), centers.get("knee_left"), centers.get("ankle_left"))
                angle_right = angle_three_points(centers.get("hip_right"), centers.get("knee_right"), centers.get("ankle_right"))
                
                smooth_left = smoother_left.update(angle_left)
                smooth_right = smoother_right.update(angle_right)

                angles = {"knee_left": smooth_left or 0, "knee_right": smooth_right or 0}
                diff = abs(angles["knee_left"] - angles["knee_right"])

                # Draw
                draw_skeletons(frame, centers)
                draw_markers(frame, centers, det_flags)
                draw_hud(frame, angles, frame_id, fps_disp, is_paused)
                
                buf_left.append(smooth_left or 0)
                buf_right.append(smooth_right or 0)
                draw_dual_graph(frame, buf_left, buf_right)

                # Log CSV
                writer.writerow([ts_str, f"{smooth_left:.2f}" if smooth_left else "", f"{smooth_right:.2f}" if smooth_right else "", f"{diff:.2f}"])

            else:
                if frame is not None:
                    draw_hud(frame, angles, frame_id, fps_disp, is_paused)
                    draw_dual_graph(frame, buf_left, buf_right)

            if frame is not None:
                cv2.imshow("Gait Analysis - Bilateral", frame)
            
            key = cv2.waitKey(30 if is_paused else 1) & 0xFF
            if key == ord('q') or key == ord('Q'): break
            elif key == ord(' '):
                is_paused = not is_paused
                print(f"  {'⏸ PAUSED' if is_paused else '▶ RESUMED'}")

    except KeyboardInterrupt: pass
    finally:
        cap.release()
        csv_file.close()
        cv2.destroyAllWindows()

    print(f"\n[INFO] Saved to {csv_path}")

if __name__ == "__main__":
    main()