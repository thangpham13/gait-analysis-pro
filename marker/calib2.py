"""
calibrate_hsv_markers.py
════════════════════════════════════════════════════════════════════
HSV Calibration Tool for Marker-Based Gait Analysis

Supports:
    Mode 3:
        red     → Hip
        yellow  → Knee
        blue    → Ankle

    Mode 6:
        hip_left
        knee_left
        ankle_left
        hip_right
        knee_right
        ankle_right

Controls:
    Mouse drag  → chọn ROI quanh marker
    C           → auto calibrate HSV từ ROI
    A           → add current trackbar range to current marker
    R           → replace current marker range with trackbar range
    X           → clear current marker ranges
    N           → next marker
    P           → previous marker
    S           → save config
    SPACE       → pause/resume
    Q           → quit

Usage:
    python calibrate_hsv_markers.py --source 0 --mode 3 --output gait_config_3marker.json
    python calibrate_hsv_markers.py --source 0 --mode 6 --output gait_config_6marker.json
════════════════════════════════════════════════════════════════════
"""

import cv2
import numpy as np
import argparse
import json
import os
import copy
from typing import List, Tuple


# ══════════════════════════════════════════════════════════════════
# DEFAULT CONFIG
# ══════════════════════════════════════════════════════════════════

COMMON_DEFAULTS = {
    "min_marker_area": 300,
    "morphology_kernel": 5,
    "kalman_process_noise": 0.01,
    "kalman_measurement_noise": 5.0,
    "max_missing_frames": 10,
    "angle_smoothing_window": 7,
    "angle_smoothing_alpha": 0.25,
}

MODE3_DEFAULT_RANGES = {
    "red": [
        [[0, 100, 80], [10, 255, 255]],
        [[170, 100, 80], [180, 255, 255]]
    ],
    "yellow": [
        [[20, 100, 100], [35, 255, 255]]
    ],
    "blue": [
        [[95, 80, 60], [130, 255, 255]]
    ]
}

MODE6_DEFAULT_RANGES = {
    # Chân trái
    "hip_left": [
        [[0, 100, 80], [10, 255, 255]],
        [[170, 100, 80], [180, 255, 255]]
    ],
    "knee_left": [
        [[20, 100, 100], [35, 255, 255]]
    ],
    "ankle_left": [
        [[95, 80, 60], [130, 255, 255]]
    ],

    # Chân phải
    "hip_right": [
        [[8, 120, 100], [18, 255, 255]]
    ],
    "knee_right": [
        [[45, 80, 80], [85, 255, 255]]
    ],
    "ankle_right": [
        [[135, 80, 80], [170, 255, 255]]
    ],
}

MODE3_MARKERS = ["red", "yellow", "blue"]

MODE6_MARKERS = [
    "hip_left",
    "knee_left",
    "ankle_left",
    "hip_right",
    "knee_right",
    "ankle_right",
]

MARKER_LABELS = {
    "red": "RED / Hip",
    "yellow": "YELLOW / Knee",
    "blue": "BLUE / Ankle",

    "hip_left": "Hip Left",
    "knee_left": "Knee Left",
    "ankle_left": "Ankle Left",
    "hip_right": "Hip Right",
    "knee_right": "Knee Right",
    "ankle_right": "Ankle Right",
}


def parse_source(src: str):
    return int(src) if str(src).isdigit() else src


def make_default_config(mode: int) -> dict:
    cfg = copy.deepcopy(COMMON_DEFAULTS)
    if mode == 3:
        cfg["hsv_ranges"] = copy.deepcopy(MODE3_DEFAULT_RANGES)
    else:
        cfg["hsv_ranges"] = copy.deepcopy(MODE6_DEFAULT_RANGES)
    return cfg


def load_or_default_config(path: str, mode: int) -> dict:
    default_cfg = make_default_config(mode)

    if not os.path.exists(path):
        print(f"[Config] '{path}' not found. Using default ranges.")
        return default_cfg

    try:
        with open(path, "r", encoding="utf-8") as f:
            loaded = json.load(f)

        print(f"[Config] Loaded existing config: {path}")

        merged = copy.deepcopy(default_cfg)

        for k, v in loaded.items():
            if k == "hsv_ranges":
                merged["hsv_ranges"].update(v)
            else:
                merged[k] = v

        return merged

    except Exception as e:
        print(f"[Warning] Cannot load config: {e}")
        print("[Config] Using defaults.")
        return default_cfg


def save_config(path: str, cfg: dict) -> None:
    out_dir = os.path.dirname(path)
    if out_dir:
        os.makedirs(out_dir, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=4, ensure_ascii=False)

    print(f"[SAVE] Config saved → {path}")


# ══════════════════════════════════════════════════════════════════
# HSV RANGE UTILS
# ══════════════════════════════════════════════════════════════════

def range_from_trackbars() -> List[List[List[int]]]:
    h_min = cv2.getTrackbarPos("H_min", "Controls")
    h_max = cv2.getTrackbarPos("H_max", "Controls")
    s_min = cv2.getTrackbarPos("S_min", "Controls")
    s_max = cv2.getTrackbarPos("S_max", "Controls")
    v_min = cv2.getTrackbarPos("V_min", "Controls")
    v_max = cv2.getTrackbarPos("V_max", "Controls")

    # Bình thường
    if h_min <= h_max:
        return [
            [[h_min, s_min, v_min], [h_max, s_max, v_max]]
        ]

    # Wrap hue, ví dụ đỏ: H_min=170, H_max=10
    return [
        [[0, s_min, v_min], [h_max, s_max, v_max]],
        [[h_min, s_min, v_min], [180, s_max, v_max]]
    ]


def set_trackbars_from_range(ranges: List[List[List[int]]]) -> None:
    if not ranges:
        return

    lower, upper = ranges[0]

    cv2.setTrackbarPos("H_min", "Controls", int(lower[0]))
    cv2.setTrackbarPos("S_min", "Controls", int(lower[1]))
    cv2.setTrackbarPos("V_min", "Controls", int(lower[2]))

    cv2.setTrackbarPos("H_max", "Controls", int(upper[0]))
    cv2.setTrackbarPos("S_max", "Controls", int(upper[1]))
    cv2.setTrackbarPos("V_max", "Controls", int(upper[2]))


def build_mask(hsv: np.ndarray, ranges: List[List[List[int]]], kernel_size: int) -> np.ndarray:
    mask = None

    for lower, upper in ranges:
        lower_np = np.array(lower, np.uint8)
        upper_np = np.array(upper, np.uint8)

        m = cv2.inRange(hsv, lower_np, upper_np)
        mask = m if mask is None else cv2.bitwise_or(mask, m)

    if mask is None:
        mask = np.zeros(hsv.shape[:2], dtype=np.uint8)

    k = max(1, int(kernel_size))
    if k % 2 == 0:
        k += 1

    kernel = np.ones((k, k), np.uint8)

    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

    return mask


def auto_ranges_from_roi(hsv_roi: np.ndarray) -> List[List[List[int]]]:
    """
    Tự động lấy HSV range từ ROI.

    Có xử lý riêng trường hợp màu đỏ wrap quanh H=0/180.
    """

    if hsv_roi is None or hsv_roi.size == 0:
        return []

    pixels = hsv_roi.reshape(-1, 3).astype(np.int32)

    h = pixels[:, 0]
    s = pixels[:, 1]
    v = pixels[:, 2]

    # Lọc bớt nền tối/nhạt màu
    good = (s > 45) & (v > 45)

    if np.sum(good) > 20:
        h = h[good]
        s = s[good]
        v = v[good]

    s_min = int(max(30, np.percentile(s, 5) - 35))
    v_min = int(max(30, np.percentile(v, 5) - 35))
    s_max = 255
    v_max = 255

    # Detect red wrap: có cả cụm gần 0 và gần 180
    low_h = h[h <= 20]
    high_h = h[h >= 160]

    if len(low_h) > 10 and len(high_h) > 10:
        low_upper = int(min(180, np.percentile(low_h, 98) + 8))
        high_lower = int(max(0, np.percentile(high_h, 2) - 8))

        return [
            [[0, s_min, v_min], [low_upper, s_max, v_max]],
            [[high_lower, s_min, v_min], [180, s_max, v_max]],
        ]

    h_min = int(max(0, np.percentile(h, 2) - 8))
    h_max = int(min(180, np.percentile(h, 98) + 8))

    return [
        [[h_min, s_min, v_min], [h_max, s_max, v_max]]
    ]


def normalize_roi(roi: Tuple[int, int, int, int], w: int, h: int):
    x1, y1, x2, y2 = roi

    x1, x2 = sorted([x1, x2])
    y1, y2 = sorted([y1, y2])

    x1 = max(0, min(w - 1, x1))
    x2 = max(0, min(w - 1, x2))
    y1 = max(0, min(h - 1, y1))
    y2 = max(0, min(h - 1, y2))

    if x2 - x1 < 5 or y2 - y1 < 5:
        return None

    return x1, y1, x2, y2


# ══════════════════════════════════════════════════════════════════
# UI DRAW
# ══════════════════════════════════════════════════════════════════

def draw_text_panel(
    frame: np.ndarray,
    marker_name: str,
    marker_idx: int,
    marker_count: int,
    saved_ranges_count: int,
    min_area: int,
    kernel_size: int,
    paused: bool,
    dirty: bool,
) -> None:
    h, w = frame.shape[:2]

    overlay = frame.copy()
    cv2.rectangle(overlay, (0, 0), (w, 165), (0, 0, 0), -1)
    cv2.addWeighted(overlay, 0.55, frame, 0.45, 0, frame)

    y = 25

    def put(txt, color=(220, 220, 220), scale=0.55, thick=1):
        nonlocal y
        cv2.putText(frame, txt, (10, y), cv2.FONT_HERSHEY_SIMPLEX,
                    scale, color, thick, cv2.LINE_AA)
        y += 22

    label = MARKER_LABELS.get(marker_name, marker_name)

    put(f"Marker {marker_idx + 1}/{marker_count}: {marker_name} ({label})",
        (0, 255, 255), 0.65, 2)

    put(f"Saved ranges: {saved_ranges_count} | MinArea: {min_area} | Kernel: {kernel_size}")
    put(f"Status: {'PAUSED' if paused else 'RUNNING'} | Unsaved changes: {'YES' if dirty else 'NO'}",
        (0, 180, 255) if paused else (160, 220, 160))

    put("Mouse drag ROI, C auto-calib | A add | R replace | X clear")
    put("N next | P previous | S save | SPACE pause | Q quit")


def draw_detection_preview(
    frame: np.ndarray,
    mask: np.ndarray,
    min_area: int,
) -> None:
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

    if not contours:
        cv2.putText(frame, "No marker detected", (10, frame.shape[0] - 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 0, 255), 2, cv2.LINE_AA)
        return

    largest = max(contours, key=cv2.contourArea)
    area = cv2.contourArea(largest)

    if area < min_area:
        cv2.putText(frame, f"Area too small: {area:.0f} < {min_area}",
                    (10, frame.shape[0] - 20),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 150, 255), 2, cv2.LINE_AA)
        return

    M = cv2.moments(largest)
    if M["m00"] == 0:
        return

    cx = int(M["m10"] / M["m00"])
    cy = int(M["m01"] / M["m00"])

    cv2.drawContours(frame, [largest], -1, (0, 255, 0), 2)
    cv2.circle(frame, (cx, cy), 8, (0, 255, 0), -1)

    cv2.putText(frame, f"Detected center=({cx},{cy}) area={area:.0f}",
                (10, frame.shape[0] - 20),
                cv2.FONT_HERSHEY_SIMPLEX, 0.6, (0, 255, 0), 2, cv2.LINE_AA)


# ══════════════════════════════════════════════════════════════════
# MAIN
# ══════════════════════════════════════════════════════════════════

def main():
    parser = argparse.ArgumentParser(description="HSV calibration for gait marker tracking")

    parser.add_argument("--source", type=str, default="0",
                        help="Camera index hoặc video file")

    parser.add_argument("--mode", type=int, choices=[3, 6], default=3,
                        help="3 = red/yellow/blue, 6 = bilateral 6 markers")

    parser.add_argument("--output", type=str, default=None,
                        help="Output JSON config")

    args = parser.parse_args()

    if args.output is None:
        args.output = "gait_config_3marker.json" if args.mode == 3 else "gait_config_6marker.json"

    markers = MODE3_MARKERS if args.mode == 3 else MODE6_MARKERS
    cfg = load_or_default_config(args.output, args.mode)

    cap = cv2.VideoCapture(parse_source(args.source))
    if not cap.isOpened():
        print("ERROR: Không mở được camera/video.")
        return

    cv2.namedWindow("Calibration", cv2.WINDOW_NORMAL)
    cv2.namedWindow("Mask", cv2.WINDOW_NORMAL)
    cv2.namedWindow("Controls", cv2.WINDOW_NORMAL)

    def nothing(_):
        pass

    cv2.createTrackbar("H_min", "Controls", 0, 180, nothing)
    cv2.createTrackbar("H_max", "Controls", 180, 180, nothing)
    cv2.createTrackbar("S_min", "Controls", 0, 255, nothing)
    cv2.createTrackbar("S_max", "Controls", 255, 255, nothing)
    cv2.createTrackbar("V_min", "Controls", 0, 255, nothing)
    cv2.createTrackbar("V_max", "Controls", 255, 255, nothing)

    cv2.createTrackbar("MinArea", "Controls", int(cfg.get("min_marker_area", 300)), 5000, nothing)
    cv2.createTrackbar("Kernel", "Controls", int(cfg.get("morphology_kernel", 5)), 25, nothing)

    state = {
        "idx": 0,
        "paused": False,
        "last_frame": None,
        "roi": None,
        "dragging": False,
        "drag_start": None,
        "dirty": False,
    }

    def current_marker():
        return markers[state["idx"]]

    def load_current_marker_to_trackbars():
        marker = current_marker()
        ranges = cfg["hsv_ranges"].get(marker, [])

        if not ranges:
            default_cfg = make_default_config(args.mode)
            ranges = default_cfg["hsv_ranges"].get(marker, [])

        set_trackbars_from_range(ranges)

    def mouse_callback(event, x, y, flags, param):
        if event == cv2.EVENT_LBUTTONDOWN:
            state["dragging"] = True
            state["drag_start"] = (x, y)
            state["roi"] = (x, y, x, y)

        elif event == cv2.EVENT_MOUSEMOVE and state["dragging"]:
            x0, y0 = state["drag_start"]
            state["roi"] = (x0, y0, x, y)

        elif event == cv2.EVENT_LBUTTONUP:
            state["dragging"] = False
            x0, y0 = state["drag_start"]
            state["roi"] = (x0, y0, x, y)

    cv2.setMouseCallback("Calibration", mouse_callback)

    load_current_marker_to_trackbars()

    print("\n" + "=" * 70)
    print(" HSV MARKER CALIBRATION")
    print("=" * 70)
    print(f" Mode   : {args.mode}")
    print(f" Output : {args.output}")
    print(" Controls:")
    print("   Mouse drag ROI around marker")
    print("   C     auto calibrate from ROI")
    print("   A     add current trackbar range")
    print("   R     replace current marker range")
    print("   X     clear current marker ranges")
    print("   N/P   next/previous marker")
    print("   S     save config")
    print("   SPACE pause/resume")
    print("   Q     quit")
    print("=" * 70 + "\n")

    while True:
        if not state["paused"] or state["last_frame"] is None:
            ret, frame = cap.read()
            if not ret:
                print("[INFO] End of video or camera disconnected.")
                break

            state["last_frame"] = frame.copy()
        else:
            frame = state["last_frame"].copy()

        display = frame.copy()
        h_img, w_img = frame.shape[:2]

        blurred = cv2.GaussianBlur(frame, (5, 5), 0)
        hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)

        marker = current_marker()

        min_area = cv2.getTrackbarPos("MinArea", "Controls")
        kernel_size = cv2.getTrackbarPos("Kernel", "Controls")

        if kernel_size < 1:
            kernel_size = 1
        if kernel_size % 2 == 0:
            kernel_size += 1

        cfg["min_marker_area"] = int(max(1, min_area))
        cfg["morphology_kernel"] = int(kernel_size)

        saved_ranges = cfg["hsv_ranges"].get(marker, [])

        if saved_ranges:
            preview_ranges = saved_ranges
        else:
            preview_ranges = range_from_trackbars()

        mask = build_mask(hsv, preview_ranges, kernel_size)
        masked = cv2.bitwise_and(frame, frame, mask=mask)

        draw_detection_preview(display, mask, cfg["min_marker_area"])

        # Draw ROI rectangle
        if state["roi"] is not None:
            roi_norm = normalize_roi(state["roi"], w_img, h_img)
            if roi_norm is not None:
                x1, y1, x2, y2 = roi_norm
                cv2.rectangle(display, (x1, y1), (x2, y2), (0, 255, 255), 2)

        draw_text_panel(
            display,
            marker_name=marker,
            marker_idx=state["idx"],
            marker_count=len(markers),
            saved_ranges_count=len(saved_ranges),
            min_area=cfg["min_marker_area"],
            kernel_size=cfg["morphology_kernel"],
            paused=state["paused"],
            dirty=state["dirty"],
        )

        cv2.imshow("Calibration", display)
        cv2.imshow("Mask", masked)

        key = cv2.waitKey(30 if state["paused"] else 1) & 0xFF

        if key == ord("q") or key == ord("Q"):
            if state["dirty"]:
                print("[Warning] Có thay đổi chưa lưu. Nhấn S trước khi Q nếu muốn lưu.")
            break

        elif key == ord(" "):
            state["paused"] = not state["paused"]
            print("[PAUSE]" if state["paused"] else "[RESUME]")

        elif key == ord("n") or key == ord("N"):
            state["idx"] = (state["idx"] + 1) % len(markers)
            load_current_marker_to_trackbars()
            print(f"[Marker] Current: {current_marker()}")

        elif key == ord("p") or key == ord("P"):
            state["idx"] = (state["idx"] - 1) % len(markers)
            load_current_marker_to_trackbars()
            print(f"[Marker] Current: {current_marker()}")

        elif key == ord("c") or key == ord("C"):
            if state["roi"] is None:
                print("[Auto] Chưa chọn ROI. Kéo chuột quanh marker trước.")
                continue

            roi_norm = normalize_roi(state["roi"], w_img, h_img)
            if roi_norm is None:
                print("[Auto] ROI quá nhỏ.")
                continue

            x1, y1, x2, y2 = roi_norm
            hsv_roi = hsv[y1:y2, x1:x2]

            ranges = auto_ranges_from_roi(hsv_roi)

            if not ranges:
                print("[Auto] Không lấy được HSV từ ROI.")
                continue

            cfg["hsv_ranges"][marker] = ranges
            set_trackbars_from_range(ranges)
            state["dirty"] = True

            print(f"[Auto] {marker}: {ranges}")

        elif key == ord("a") or key == ord("A"):
            ranges = range_from_trackbars()

            if marker not in cfg["hsv_ranges"]:
                cfg["hsv_ranges"][marker] = []

            cfg["hsv_ranges"][marker].extend(ranges)
            state["dirty"] = True

            print(f"[Add] {marker}: added {ranges}")

        elif key == ord("r") or key == ord("R"):
            ranges = range_from_trackbars()
            cfg["hsv_ranges"][marker] = ranges
            state["dirty"] = True

            print(f"[Replace] {marker}: {ranges}")

        elif key == ord("x") or key == ord("X"):
            cfg["hsv_ranges"][marker] = []
            state["dirty"] = True

            print(f"[Clear] {marker} ranges cleared. Preview now uses trackbars.")

        elif key == ord("s") or key == ord("S"):
            save_config(args.output, cfg)
            state["dirty"] = False

    cap.release()
    cv2.destroyAllWindows()

    print("\n[Done] Calibration closed.")
    print(f"Config file: {args.output}")


if __name__ == "__main__":
    main()