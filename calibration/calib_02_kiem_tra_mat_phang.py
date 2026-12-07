"""
calib_02_kiem_tra_mat_phang.py
Buoc 2 - Kiem tra camera co VUONG GOC voi mat phang di bo (mat phang dung doc) khong,
         va tinh ty le mm/pixel tai mat phang do.

Chuan bi: dat ban co THANG DUNG (dung thuoc nivo), mat ban co quay ve camera,
          canh ngang cua ban co SONG SONG voi duong di bo,
          tam ban co nam dung tren duong tam cua loi di (noi chan se buoc qua).

Cach dung:
  python calib_02_kiem_tra_mat_phang.py --intrinsic camera_intrinsic.json --source 1 --cols 9 --rows 6 --square_mm 25
  python calib_02_kiem_tra_mat_phang.py --intrinsic camera_intrinsic.json --image anh_mat_phang.png --cols 9 --rows 6 --square_mm 25
  Che do camera: dieu chinh camera den khi yaw/pitch gan 0, nhan S de luu, Q de thoat.

Y nghia goc (he truc OpenCV: x sang phai, y xuong duoi, z huong ra truoc camera):
  yaw   = camera quay trai/phai so voi phap tuyen mat phang di bo
  pitch = camera cui/ngua
  roll  = camera nghieng quanh truc quang (lam truc doc/ngang trong anh bi xoay)
"""
import argparse
import json
import math
import time

import cv2
import numpy as np


def load_intrinsic(path):
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    return np.array(d["camera_matrix_K"], np.float64), np.array(d["dist_coeffs"], np.float64), d["image_size_wh"]


def board_pose(gray, cols, rows, square_mm, K, dist):
    ok, c = cv2.findChessboardCorners(gray, (cols, rows),
                                      cv2.CALIB_CB_ADAPTIVE_THRESH | cv2.CALIB_CB_NORMALIZE_IMAGE)
    if not ok:
        return None
    c = cv2.cornerSubPix(gray, c, (11, 11), (-1, -1),
                         (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 30, 1e-3))
    objp = np.zeros((rows * cols, 3), np.float32)
    objp[:, :2] = np.mgrid[0:cols, 0:rows].T.reshape(-1, 2) * square_mm
    ok, rvec, tvec = cv2.solvePnP(objp, c, K, dist)
    if not ok:
        return None
    R, _ = cv2.Rodrigues(rvec)
    n = R[:, 2]                      # phap tuyen ban co trong he camera
    if n[2] < 0:
        n = -n
    xb = R[:, 0]                     # truc ngang cua ban co trong he camera
    yaw = math.degrees(math.atan2(n[0], n[2]))
    pitch = math.degrees(math.atan2(n[1], n[2]))
    roll = math.degrees(math.atan2(xb[1], xb[0]))
    if roll > 90:
        roll -= 180
    if roll < -90:
        roll += 180
    center = (R @ (objp.mean(axis=0).reshape(3, 1)) + tvec).ravel()
    dist_mm = float(center[2])
    mm_per_px = dist_mm / float(K[0, 0])
    # Kiem tra truc tiep: do dai canh ngang ban co (mm) / do dai do duoc tren anh (px)
    p = c.reshape(-1, 2)
    width_px = float(np.linalg.norm(p[cols - 1] - p[0]))
    return {
        "yaw_deg": yaw, "pitch_deg": pitch, "roll_deg": roll,
        "board_center_depth_m": dist_mm / 1000.0,
        "mm_per_px_at_board_plane_from_K": mm_per_px,
        "mm_per_px_direct_top_edge": (cols - 1) * square_mm / width_px,
        "corners": c,
    }


def report(res, tol_yaw, tol_pitch, tol_roll):
    def flag(v, t):
        return "DAT" if abs(v) <= t else "CHUA DAT"
    return [
        f"yaw   {res['yaw_deg']:+6.2f} deg  [{flag(res['yaw_deg'], tol_yaw)}, nguong +/-{tol_yaw}]",
        f"pitch {res['pitch_deg']:+6.2f} deg  [{flag(res['pitch_deg'], tol_pitch)}, nguong +/-{tol_pitch}]",
        f"roll  {res['roll_deg']:+6.2f} deg  [{flag(res['roll_deg'], tol_roll)}, nguong +/-{tol_roll}]",
        f"khoang cach den ban co: {res['board_center_depth_m']:.2f} m",
        f"ty le: {res['mm_per_px_at_board_plane_from_K']:.3f} mm/px (tu K) | "
        f"{res['mm_per_px_direct_top_edge']:.3f} mm/px (do truc tiep)",
    ]


def save(res, out):
    d = {k: v for k, v in res.items() if k != "corners"}
    d["time"] = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(out, "w", encoding="utf-8") as f:
        json.dump(d, f, indent=2, ensure_ascii=False)
    print("Da luu ->", out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--intrinsic", required=True)
    ap.add_argument("--source", default=None)
    ap.add_argument("--image", default=None)
    ap.add_argument("--cols", type=int, required=True)
    ap.add_argument("--rows", type=int, required=True)
    ap.add_argument("--square_mm", type=float, required=True)
    ap.add_argument("--tol_yaw", type=float, default=3.0)
    ap.add_argument("--tol_pitch", type=float, default=3.0)
    ap.add_argument("--tol_roll", type=float, default=1.0)
    ap.add_argument("--out", default="camera_plane_check.json")
    args = ap.parse_args()
    K, dist, (w, h) = load_intrinsic(args.intrinsic)

    if args.image:
        img = cv2.imread(args.image)
        if img.shape[1] != w or img.shape[0] != h:
            raise SystemExit(f"Anh {img.shape[1]}x{img.shape[0]} khac do phan giai luc calib {w}x{h}.")
        res = board_pose(cv2.cvtColor(img, cv2.COLOR_BGR2GRAY), args.cols, args.rows, args.square_mm, K, dist)
        if res is None:
            raise SystemExit("Khong tim thay ban co.")
        print("\n".join(report(res, args.tol_yaw, args.tol_pitch, args.tol_roll)))
        save(res, args.out)
        return

    src = int(args.source) if str(args.source).isdigit() else args.source
    cap = cv2.VideoCapture(src)
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
    last = None
    while True:
        ok, frame = cap.read()
        if not ok:
            break
        if frame.shape[1] != w or frame.shape[0] != h:
            raise SystemExit(f"Camera dang chay {frame.shape[1]}x{frame.shape[0]}, khac luc calib {w}x{h}.")
        res = board_pose(cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY), args.cols, args.rows, args.square_mm, K, dist)
        vis = frame.copy()
        cv2.line(vis, (w // 2, 0), (w // 2, h), (255, 255, 0), 1)
        cv2.line(vis, (0, h // 2), (w, h // 2), (255, 255, 0), 1)
        if res is not None:
            last = res
            cv2.drawChessboardCorners(vis, (args.cols, args.rows), res["corners"], True)
            for i, line in enumerate(report(res, args.tol_yaw, args.tol_pitch, args.tol_roll)):
                cv2.putText(vis, line, (10, 30 + 28 * i), cv2.FONT_HERSHEY_SIMPLEX, 0.65, (0, 255, 255), 2)
        else:
            cv2.putText(vis, "Khong thay ban co", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8, (0, 0, 255), 2)
        cv2.imshow("kiem tra mat phang", vis)
        k = cv2.waitKey(1) & 0xFF
        if k == ord("s") and last is not None:
            print("\n".join(report(last, args.tol_yaw, args.tol_pitch, args.tol_roll)))
            save(last, args.out)
        elif k == ord("q"):
            break
    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()
