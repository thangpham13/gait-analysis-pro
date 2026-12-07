"""
calib_06_chay_offline.py
Chay DUNG code cua he thong (main.py: MediaPipeWebEngine, MarkerWebEngine) tren video goc
da quay, theo tung khung, voi THOI GIAN THAT cua khung (khong phai thoi gian may xu ly).
Xuat goc goi tung khung ra CSV de dien vao file so lieu calib.

Dau vao: thu muc anh tu calib_05 (co timestamps.csv) HOAC 1 file video (.mp4/.avi).
Can chay trong moi truong Python dang chay duoc backend (co mediapipe, fastapi...).

Cach dung:
  python calib_06_chay_offline.py --repo "duong/dan/gait-analysis-pro/gait-analysis" \
      --input quay/testA_60do_giua_lan1 --out ketqua/testA_60do_giua_lan1.csv --che_do marker_hinh_hoc
  python calib_06_chay_offline.py --repo ... --input quay/S01_luot1 --out ketqua/S01_luot1.csv --che_do tat_ca --leg right
  Them --intrinsic camera_intrinsic.json de co them cot goc da khu meo ong kinh (che do marker_hinh_hoc).
  Them --tu 2 --den 7 de chi lay doan 2-7 s va in trung binh / SD (dung cho test tinh).

Cac che do (--che_do):
  marker_web      : MarkerWebEngine.process() y nhu web (co loc "dang chan nguoi", lam muot, gap goc <90).
  mediapipe_web   : MediaPipeWebEngine.process() y nhu web.
  marker_hinh_hoc : chi phat hien tam marker (MarkerTracker cua he thong) + tinh goc hinh hoc,
                    KHONG qua bo loc dang chan nguoi, KHONG lam muot. Dung cho mau goc in (Test A, B).
  tat_ca          : ca 3.

Cot ket qua: goc GAP goi (0 = duoi thang) = 180 - goc trong ma he thong tra ve.
"""
import argparse
import csv
import glob
import math
import os
import sys
import time as _real_time

import numpy as np


class _FakeTime:
    """Thay module time trong main.py: time.time() tra ve thoi diem that cua khung dang xu ly."""
    def __init__(self):
        self.t = 0.0

    def time(self):
        return self.t

    def __getattr__(self, name):
        return getattr(_real_time, name)


def frames_from_input(path):
    import cv2
    if os.path.isdir(path):
        ts_file = os.path.join(path, "timestamps.csv")
        if os.path.exists(ts_file):
            with open(ts_file, encoding="utf-8") as f:
                rows = list(csv.DictReader(f))
            for r in rows:
                img = cv2.imread(os.path.join(path, r["file"]))
                if img is not None:
                    yield int(r["frame"]), float(r["t_s"]), img
        else:
            files = sorted(glob.glob(os.path.join(path, "*.jpg")) + glob.glob(os.path.join(path, "*.png")))
            print("Khong co timestamps.csv -> gia dinh 30 fps (thoi gian co the sai).")
            for i, fp in enumerate(files):
                yield i, i / 30.0, cv2.imread(fp)
    else:
        cap = cv2.VideoCapture(path)
        fps = cap.get(cv2.CAP_PROP_FPS) or 30.0
        i = 0
        while True:
            ok, img = cap.read()
            if not ok:
                break
            t_ms = cap.get(cv2.CAP_PROP_POS_MSEC)
            t = t_ms / 1000.0 if t_ms and t_ms > 0 else i / fps
            yield i, t, img
            i += 1
        cap.release()


def included_true(p1, v, p2):
    """Goc trong that (khong gap) tai v, don vi do."""
    a = np.asarray(p1, float) - np.asarray(v, float)
    b = np.asarray(p2, float) - np.asarray(v, float)
    na, nb = np.linalg.norm(a), np.linalg.norm(b)
    if na == 0 or nb == 0:
        return None
    return math.degrees(math.acos(float(np.clip(np.dot(a, b) / (na * nb), -1, 1))))


def flex(inc):
    return None if inc is None else 180.0 - float(inc)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="thu muc gait-analysis (chua main.py)")
    ap.add_argument("--input", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--che_do", default="tat_ca",
                    choices=["marker_web", "mediapipe_web", "marker_hinh_hoc", "tat_ca"])
    ap.add_argument("--leg", default="right", help="chan dang quay ve phia camera: left/right")
    ap.add_argument("--intrinsic", default=None)
    ap.add_argument("--tu", type=float, default=None)
    ap.add_argument("--den", type=float, default=None)
    args = ap.parse_args()

    inp = os.path.abspath(args.input)
    out = os.path.abspath(args.out)
    intr = os.path.abspath(args.intrinsic) if args.intrinsic else None
    repo = os.path.abspath(args.repo)
    os.makedirs(os.path.dirname(out) or ".", exist_ok=True)

    sys.path.insert(0, repo)
    os.chdir(repo)                       # main.py doc gait_config_3marker.json theo duong dan tuong doi
    import cv2
    import main as sysmain
    fake = _FakeTime()
    sysmain.time = fake                  # moi time.time() trong main.py -> thoi diem that cua khung

    K = dist = None
    if intr:
        import json
        d = json.load(open(intr, encoding="utf-8"))
        K, dist = np.array(d["camera_matrix_K"], float), np.array(d["dist_coeffs"], float)

    modes = ["marker_web", "mediapipe_web", "marker_hinh_hoc"] if args.che_do == "tat_ca" else [args.che_do]
    mp_eng = sysmain.MediaPipeWebEngine() if "mediapipe_web" in modes else None
    mk_eng = sysmain.MarkerWebEngine() if "marker_web" in modes else None
    geo_trackers = None
    if "marker_hinh_hoc" in modes:
        cfg = sysmain.get_marker_config()
        geo_trackers = {n: sysmain.MarkerTracker(n, cfg) for n in sysmain.ALL_MARKERS}

    side = "left" if args.leg.startswith("l") else "right"
    cols = ["frame", "t_s"]
    if mk_eng:
        cols += ["marker_web_flex"]
    if mp_eng:
        cols += ["mediapipe_web_flex"]
    if geo_trackers:
        cols += ["hip_x", "hip_y", "knee_x", "knee_y", "ankle_x", "ankle_y",
                 "hinh_hoc_flex_code", "hinh_hoc_flex_that"]
        if K is not None:
            cols += ["hinh_hoc_flex_khu_meo"]
    rows = []
    t0 = None
    tic = _real_time.perf_counter()
    for i, t, frame in frames_from_input(inp):
        if frame is None:
            continue
        if t0 is None:
            t0 = t
        fake.t = 1_000_000.0 + (t - t0)   # moc tuy y, chi khoang cach giua cac khung la quan trong
        r = {"frame": i, "t_s": round(t - t0, 6)}
        if mk_eng:
            res = mk_eng.process(frame.copy(), side)
            r["marker_web_flex"] = flex(res["joint_angles"].get(f"{side}_knee"))
        if mp_eng:
            res = mp_eng.process(frame.copy(), side)
            r["mediapipe_web_flex"] = flex(res["joint_angles"].get(f"{side}_knee"))
        if geo_trackers:
            hsv = cv2.cvtColor(cv2.GaussianBlur(frame, (5, 5), 0), cv2.COLOR_BGR2HSV)
            c = {}
            for n, trk in geo_trackers.items():
                pos, conf, det = trk.update(hsv)
                c[n] = pos if det else None   # chi lay khung PHAT HIEN THAT, khong lay vi tri Kalman doan
            hip, knee, ankle = c.get("red"), c.get("yellow"), c.get("blue")
            for nm, p in (("hip", hip), ("knee", knee), ("ankle", ankle)):
                r[f"{nm}_x"], r[f"{nm}_y"] = (p[0], p[1]) if p is not None else (None, None)
            if hip is not None and knee is not None and ankle is not None:
                r["hinh_hoc_flex_code"] = flex(sysmain.angle_three_points(hip, knee, ankle))
                r["hinh_hoc_flex_that"] = flex(included_true(hip, knee, ankle))
                if K is not None:
                    pts = np.array([hip, knee, ankle], np.float64).reshape(-1, 1, 2)
                    u = cv2.undistortPoints(pts, K, dist, P=K).reshape(-1, 2)
                    r["hinh_hoc_flex_khu_meo"] = flex(included_true(u[0], u[1], u[2]))
        rows.append(r)
        if len(rows) % 100 == 0:
            el = _real_time.perf_counter() - tic
            print(f"  {len(rows)} khung, {len(rows) / el:.1f} khung/s")

    with open(out, "w", newline="", encoding="utf-8") as f:
        wr = csv.DictWriter(f, fieldnames=cols)
        wr.writeheader()
        for r in rows:
            wr.writerow({k: ("" if r.get(k) is None else (round(r[k], 3) if isinstance(r[k], float) else r[k]))
                         for k in cols})
    print(f"Da xu ly {len(rows)} khung -> {out}")

    if args.tu is not None or args.den is not None:
        a = args.tu if args.tu is not None else -1e9
        b = args.den if args.den is not None else 1e9
        sel = [r for r in rows if a <= r["t_s"] <= b]
        print(f"\nTrung binh trong doan {a:g}-{b:g} s ({len(sel)} khung):")
        for k in cols:
            if k.endswith("flex") or k.endswith("_code") or k.endswith("_that") or k.endswith("_khu_meo"):
                v = np.array([r[k] for r in sel if r.get(k) is not None], float)
                if len(v):
                    print(f"  {k:28s} = {v.mean():7.2f} +/- {v.std(ddof=1) if len(v) > 1 else 0:5.2f} do "
                          f"(co gia tri o {len(v)}/{len(sel)} khung)")
                else:
                    print(f"  {k:28s} = khong co gia tri")


if __name__ == "__main__":
    main()
