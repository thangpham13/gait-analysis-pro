"""
calib_03_kiem_tra_fps.py
Buoc 3 - Hieu chuan thoi gian: do FPS THUC cua camera va do deu giua cac khung hinh.

Vi sao can: thoi gian chu ky buoc (gait cycle duration) va cadence deu suy ra tu thoi gian.
Neu FPS thuc khac FPS gia dinh, thoi gian se lech theo ty le.

Cach dung:
  python calib_03_kiem_tra_fps.py --source 1 --width 1280 --height 720 --seconds 30
  CHI dung voi camera truc tiep: neu --source la file video, OpenCV doc nhanh hon thoi gian thuc nen FPS do duoc vo nghia.
  (Tuy chon) --show : hien hinh de kiem tra; hien hinh co the lam giam FPS, nen chay ca 2 kieu.
"""
import argparse
import json
import time

import cv2
import numpy as np

PROPS = {
    "CAP_PROP_FPS": cv2.CAP_PROP_FPS,
    "CAP_PROP_AUTO_EXPOSURE": cv2.CAP_PROP_AUTO_EXPOSURE,
    "CAP_PROP_EXPOSURE": cv2.CAP_PROP_EXPOSURE,
    "CAP_PROP_AUTOFOCUS": cv2.CAP_PROP_AUTOFOCUS,
    "CAP_PROP_FOCUS": cv2.CAP_PROP_FOCUS,
    "CAP_PROP_AUTO_WB": cv2.CAP_PROP_AUTO_WB,
    "CAP_PROP_WB_TEMPERATURE": cv2.CAP_PROP_WB_TEMPERATURE,
}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="0")
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--seconds", type=float, default=30)
    ap.add_argument("--show", action="store_true")
    ap.add_argument("--out", default="camera_fps_check.json")
    args = ap.parse_args()

    src = int(args.source) if args.source.isdigit() else args.source
    cap = cv2.VideoCapture(src)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    if not cap.isOpened():
        raise SystemExit("Khong mo duoc camera.")

    props = {k: float(cap.get(v)) for k, v in PROPS.items()}
    for _ in range(10):          # bo qua vai khung dau (camera dang khoi dong)
        cap.read()

    stamps = []
    t0 = time.perf_counter()
    size = None
    while time.perf_counter() - t0 < args.seconds:
        ok, frame = cap.read()
        if not ok:
            break
        stamps.append(time.perf_counter())
        size = frame.shape[1::-1]
        if args.show:
            cv2.imshow("fps", frame)
            if cv2.waitKey(1) & 0xFF == ord("q"):
                break
    cap.release()
    cv2.destroyAllWindows()

    s = np.array(stamps)
    dt = np.diff(s)
    nominal = props["CAP_PROP_FPS"]
    fps_meas = (len(s) - 1) / (s[-1] - s[0])
    gap_thr = 1.5 * np.median(dt)
    res = {
        "requested_wh": [args.width, args.height],
        "actual_wh": list(size) if size else None,
        "camera_reported_props": props,
        "n_frames": int(len(s)),
        "measured_fps": float(fps_meas),
        "median_frame_interval_ms": float(np.median(dt) * 1000),
        "sd_frame_interval_ms": float(np.std(dt) * 1000),
        "max_frame_interval_ms": float(dt.max() * 1000),
        "n_gaps_over_1.5x_median": int(np.sum(dt > gap_thr)),
        "time_error_if_assume_nominal_pct": (float((nominal - fps_meas) / fps_meas * 100) if nominal > 1 else None),
        "show_window": args.show,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)

    print(f"Do phan giai thuc: {res['actual_wh']} (yeu cau {args.width}x{args.height})")
    print(f"FPS camera bao: {nominal:.2f} | FPS do duoc: {fps_meas:.2f}")
    print(f"Khoang giua khung: trung vi {res['median_frame_interval_ms']:.1f} ms, "
          f"SD {res['sd_frame_interval_ms']:.1f} ms, lon nhat {res['max_frame_interval_ms']:.1f} ms, "
          f"so lan hut khung: {res['n_gaps_over_1.5x_median']}")
    if res["time_error_if_assume_nominal_pct"] is not None:
        print(f"Neu phan mem gia dinh FPS = {nominal:.0f} thi thoi gian lech ~"
              f"{res['time_error_if_assume_nominal_pct']:+.1f}%")
    print("Thuoc tinh camera (gia tri -1/0 co the nghia la driver khong ho tro):", props)
    print("Da luu ->", args.out)


if __name__ == "__main__":
    main()
