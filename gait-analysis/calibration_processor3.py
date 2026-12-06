

import cv2
import numpy as np
import json
import argparse
import os

CONFIG_FILE = "gait_config_3marker.json"

MARKERS = ["red", "yellow", "blue"]

HINTS = {
    "red":    "ĐỎ   → Eo (Hip)      |  H 0–10 và 170–180 (wrap)",
    "yellow": "VÀNG → Gối (Knee)    |  H ~20–35",
    "blue":   "XANH → Cổ chân (Ankle) |  H ~95–130",
}

# Giá trị khởi đầu tốt cho môi trường lab (trackbar bắt đầu từ đây)
DEFAULTS = {
    "red":    [  0, 100,  80,  10, 255, 255],   # chỉ dải thấp, dải cao calibrate lần 2
    "yellow": [ 20, 100, 100,  35, 255, 255],
    "blue":   [ 95,  80,  60, 130, 255, 255],
}

DEFAULT_CONFIG_BASE = {
    "min_marker_area":          300,
    "morphology_kernel":          5,
    "kalman_process_noise":    0.03,
    "kalman_measurement_noise": 1.0,
    "max_missing_frames":        10,
}


def nothing(_): pass


def load_or_init_config() -> dict:
    if os.path.exists(CONFIG_FILE):
        with open(CONFIG_FILE) as f:
            cfg = json.load(f)
        print(f"[Config] Đã load '{CONFIG_FILE}' — sẽ cập nhật HSV ranges.")
        return cfg
    cfg = DEFAULT_CONFIG_BASE.copy()
    cfg["hsv_ranges"] = {}
    return cfg


def save_config(cfg: dict) -> None:
    with open(CONFIG_FILE, "w") as f:
        json.dump(cfg, f, indent=2)
    print(f"\n[Config] Đã lưu → '{CONFIG_FILE}'")


def calibrate_one(cap: cv2.VideoCapture,
                  marker: str,
                  title_suffix: str = "") -> list | None:
    """
    Mở cửa sổ 2 panel với 6 trackbar.
    Trả về [lower_list, upper_list] hoặc None nếu bỏ qua/thoát.
    """
    win_title = f"{HINTS[marker]}  {title_suffix}  |  S=luu  N=boqua  Q=thoat"
    cv2.namedWindow(win_title, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(win_title, 900, 340)

    s       = DEFAULTS[marker]
    params  = ["H_low", "S_low", "V_low", "H_hi", "S_hi", "V_hi"]
    maxvals = [180, 255, 255, 180, 255, 255]
    for name, mx, val in zip(params, maxvals, s):
        cv2.createTrackbar(name, win_title, int(val), mx, nothing)

    result = None

    while True:
        ret, frame = cap.read()
        if not ret:
            cap.set(cv2.CAP_PROP_POS_FRAMES, 0)
            continue

        blurred = cv2.GaussianBlur(frame, (5, 5), 0)
        hsv     = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)

        lo = np.array([cv2.getTrackbarPos(n, win_title) for n in params[:3]])
        hi = np.array([cv2.getTrackbarPos(n, win_title) for n in params[3:]])

        mask   = cv2.inRange(hsv, lo, hi)
        kernel = np.ones((5, 5), np.uint8)
        mask   = cv2.morphologyEx(mask, cv2.MORPH_OPEN,  kernel)
        mask   = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)

        masked = cv2.bitwise_and(frame, frame, mask=mask)

        # Vẽ contour lên frame gốc
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL,
                                        cv2.CHAIN_APPROX_SIMPLE)
        vis = frame.copy()
        if contours:
            largest = max(contours, key=cv2.contourArea)
            cv2.drawContours(vis, [largest], -1, (0, 255, 0), 2)
            M = cv2.moments(largest)
            if M["m00"] > 0:
                cx = int(M["m10"] / M["m00"])
                cy = int(M["m01"] / M["m00"])
                cv2.circle(vis, (cx, cy), 8, (0, 0, 255), -1)

        # Panel 2 bên
        target_h = 300
        scale    = target_h / frame.shape[0]
        nw       = int(frame.shape[1] * scale)
        left_p   = cv2.resize(vis,    (nw, target_h))
        right_p  = cv2.resize(masked, (nw, target_h))

        cv2.putText(left_p,  "Frame goc  (contour xanh = detect duoc)",
                    (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255,255,255), 1)
        cv2.putText(right_p, "Mask  (trang = chap nhan / den = loai)",
                    (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.55, (255,255,255), 1)

        cv2.imshow(win_title, np.hstack([left_p, right_p]))

        key = cv2.waitKey(1) & 0xFF
        if key == ord("s"):
            result = [lo.tolist(), hi.tolist()]
            print(f"  ✓ {marker:8s}  lower={lo.tolist()}  upper={hi.tolist()}")
            break
        elif key == ord("n"):
            print(f"  – {marker:8s}  bo qua")
            break
        elif key == ord("q"):
            print("  Thoat.")
            cv2.destroyWindow(win_title)
            return None

    cv2.destroyWindow(win_title)
    return result


def main() -> None:
    parser = argparse.ArgumentParser(description="HSV Calibration – 3 Marker")
    parser.add_argument("--source", type=str, required=True,
                        help="Webcam index (0,1,...) hoặc đường dẫn video")
    parser.add_argument("--marker", type=str, default=None,
                        choices=MARKERS,
                        help="Chỉ calibrate 1 marker cụ thể")
    args = parser.parse_args()

    source = int(args.source) if args.source.isdigit() else args.source
    cap    = cv2.VideoCapture(source)
    if not cap.isOpened():
        print("ERROR: Không mở được nguồn video.")
        return

    cfg = load_or_init_config()
    cfg.setdefault("hsv_ranges", {})

    print("\n══ HSV Calibration – 3 Marker ══════════════════════════")
    print("  Mục tiêu: panel PHẢI chỉ hiện TRẮNG tại vị trí marker,")
    print("           phần còn lại phải ĐEN hoàn toàn.")
    print("  S = lưu   N = bỏ qua   Q = thoát\n")

    targets = [args.marker] if args.marker else MARKERS

    for marker in targets:
        print(f"\n→  {HINTS[marker]}")

        # Marker đỏ cần 2 sub-range vì đỏ wrap quanh H=0/180
        if marker == "red":
            print("   Dải 1/2: Kéo H_low=0, H_hi=10  (đỏ cam)")
            r1 = calibrate_one(cap, marker, title_suffix="[Dai 1/2: H 0-10]")
            if r1 is None:
                break

            # Reset trackbar về dải cao cho lần 2
            DEFAULTS["red"] = [170, 100, 80, 180, 255, 255]
            print("   Dải 2/2: Kéo H_low=170, H_hi=180  (đỏ hồng)")
            r2 = calibrate_one(cap, marker, title_suffix="[Dai 2/2: H 170-180]")
            if r2 is None:
                break

            cfg["hsv_ranges"][marker] = [r1, r2]
        else:
            result = calibrate_one(cap, marker)
            if result is None:
                break
            cfg["hsv_ranges"][marker] = [result]

    cap.release()
    save_config(cfg)

    print("\n  Xong! Chạy phân tích bằng lệnh:")
    print("  python gait_analysis_3marker.py --source <nguon>")
    print("═" * 57)


if __name__ == "__main__":
    main()