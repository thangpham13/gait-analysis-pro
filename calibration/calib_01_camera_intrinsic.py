"""
calib_01_camera_intrinsic.py
Buoc 1 - Hieu chuan noi tai camera (intrinsic): ma tran camera K + he so meo ong kinh.

Cach dung:
  # A) Chup truc tiep tu webcam (SPACE = chup 1 anh khi thay ban co, Q = ket thuc va tinh)
  python calib_01_camera_intrinsic.py --source 1 --cols 9 --rows 6 --square_mm 25 --width 1280 --height 720

  # B) Dung thu muc anh co san (*.jpg / *.png)
  python calib_01_camera_intrinsic.py --images ./anh_ban_co --cols 9 --rows 6 --square_mm 25

  --cols / --rows la SO GOC TRONG (inner corners) cua ban co, KHONG phai so o vuong.
  Vi du ban co 10 x 7 o vuong -> 9 x 6 goc trong.

Ket qua: camera_intrinsic.json (K, dist, kich thuoc anh, sai so chieu lai RMS,
         sai so tung anh, do dich chuyen lon nhat do meo o mep anh).
"""
import argparse
import glob
import json
import os
import time

import cv2
import numpy as np


def make_object_points(cols, rows, square_mm):
    objp = np.zeros((rows * cols, 3), np.float32)
    objp[:, :2] = np.mgrid[0:cols, 0:rows].T.reshape(-1, 2) * square_mm
    return objp


def find_corners(gray, cols, rows):
    flags = cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE
    ok, corners = cv2.findChessboardCorners(gray, (cols, rows), flags)
    if not ok:
        return None
    crit = (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 1e-3)
    return cv2.cornerSubPix(gray, corners, (11, 11), (-1, -1), crit)


def collect_from_camera(args):
    src = int(args.source) if str(args.source).isdigit() else args.source
    cap = cv2.VideoCapture(src)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    if not cap.isOpened():
        raise SystemExit("Khong mo duoc camera.")
    os.makedirs(args.save_dir, exist_ok=True)
    frames = []
    print("SPACE = chup (chi luu khi tim thay ban co), Q = ket thuc. Can >= 15 anh, phu kin ca 4 goc khung hinh.")
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        corners = find_corners(gray, args.cols, args.rows)
        vis = frame.copy()
        if corners is not None:
            cv2.drawChessboardCorners(vis, (args.cols, args.rows), corners, True)
        cv2.putText(vis, f"Da chup: {len(frames)}  | SPACE chup, Q xong", (10, 30),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 255, 0) if corners is not None else (0, 0, 255), 2)
        cv2.imshow("calib intrinsic", vis)
        k = cv2.waitKey(1) & 0xFF
        if k == ord(" ") and corners is not None:
            path = os.path.join(args.save_dir, f"calib_{len(frames):03d}.png")
            cv2.imwrite(path, frame)
            frames.append(frame)
            print("  luu", path)
        elif k == ord("q"):
            break
    cap.release()
    cv2.destroyAllWindows()
    return frames


def collect_from_folder(folder):
    paths = sorted(glob.glob(os.path.join(folder, "*.png")) + glob.glob(os.path.join(folder, "*.jpg")))
    return [cv2.imread(p) for p in paths], paths


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default=None)
    ap.add_argument("--images", default=None)
    ap.add_argument("--cols", type=int, required=True)
    ap.add_argument("--rows", type=int, required=True)
    ap.add_argument("--square_mm", type=float, required=True)
    ap.add_argument("--width", type=int, default=1280)
    ap.add_argument("--height", type=int, default=720)
    ap.add_argument("--save_dir", default="anh_ban_co")
    ap.add_argument("--out", default="camera_intrinsic.json")
    args = ap.parse_args()

    if args.images:
        frames, names = collect_from_folder(args.images)
    elif args.source is not None:
        frames = collect_from_camera(args)
        names = [f"cam_{i:03d}" for i in range(len(frames))]
    else:
        raise SystemExit("Can --source hoac --images")

    objp = make_object_points(args.cols, args.rows, args.square_mm)
    obj_pts, img_pts, used = [], [], []
    size = None
    for f, n in zip(frames, names):
        if f is None:
            continue
        gray = cv2.cvtColor(f, cv2.COLOR_BGR2GRAY)
        if size is None:
            size = gray.shape[::-1]
        elif gray.shape[::-1] != size:
            print(f"  BO QUA {n}: kich thuoc anh khac {size}")
            continue
        c = find_corners(gray, args.cols, args.rows)
        if c is None:
            print(f"  BO QUA {n}: khong tim thay ban co")
            continue
        obj_pts.append(objp)
        img_pts.append(c)
        used.append(n)

    if len(used) < 10:
        raise SystemExit(f"Chi co {len(used)} anh hop le - can it nhat 10 (nen 15-25).")

    rms, K, dist, rvecs, tvecs = cv2.calibrateCamera(obj_pts, img_pts, size, None, None)

    per_view = []
    for o, i, r, t in zip(obj_pts, img_pts, rvecs, tvecs):
        proj, _ = cv2.projectPoints(o, r, t, K, dist)
        per_view.append(float(np.sqrt(np.mean(np.sum((i.reshape(-1, 2) - proj.reshape(-1, 2)) ** 2, axis=1)))))

    # Meo o mep anh: diem goc/mep anh bi dich bao nhieu pixel khi khu meo
    w, h = size
    probe = np.array([[[0, 0]], [[w - 1, 0]], [[0, h - 1]], [[w - 1, h - 1]],
                      [[w / 2, 0]], [[0, h / 2]], [[w - 1, h / 2]], [[w / 2, h - 1]]], np.float32)
    und = cv2.undistortPoints(probe, K, dist, P=K)
    shift = np.linalg.norm(und.reshape(-1, 2) - probe.reshape(-1, 2), axis=1)

    out = {
        "image_size_wh": [int(w), int(h)],
        "board_inner_corners_cols_rows": [args.cols, args.rows],
        "square_mm": args.square_mm,
        "n_images_used": len(used),
        "rms_reprojection_px": float(rms),
        "per_view_rms_px": dict(zip(used, per_view)),
        "camera_matrix_K": K.tolist(),
        "dist_coeffs": dist.ravel().tolist(),
        "fx_fy_ratio": float(K[0, 0] / K[1, 1]),
        "max_undistort_shift_px_at_border": float(shift.max()),
        "time": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(out, f, indent=2, ensure_ascii=False)

    print(f"\nRMS sai so chieu lai: {rms:.3f} px  (anh dung: {len(used)})")
    print(f"fx/fy = {out['fx_fy_ratio']:.4f}  (gan 1.0 nghia la pixel vuong)")
    print(f"Dich chuyen lon nhat o mep anh khi khu meo: {shift.max():.1f} px")
    worst = sorted(zip(per_view, used), reverse=True)[:3]
    print("3 anh sai so lon nhat:", [(n, round(e, 3)) for e, n in worst])
    print("Da luu ->", args.out)


if __name__ == "__main__":
    main()
