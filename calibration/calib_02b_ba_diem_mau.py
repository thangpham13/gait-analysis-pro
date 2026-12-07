"""
calib_02b_ba_diem_mau.py
Buoc 2 (cach re, khong can ban co lon) - Kiem tra camera co vuong goc voi duong di bo
bang 3 diem giay mau thang hang, cach deu nhau.

Chuan bi (yaw + roll):
  - Cang 1 thanh go/day thang NGANG (kiem bang nivo) o DUNG DO CAO ONG KINH,
    nam tren duong tam loi di, song song voi huong di.
  - Dan 3 mieng giay mau (tam ro, vd hinh tron 3 cm co dau + o giua) cach deu nhau D met:
    TRAI - GIUA - PHAI. Do D bang thuoc day cang chinh xac cang tot.
  - Camera dat dai khai doi dien diem GIUA (khong can chinh xac).
Chuan bi (pitch, tuy chon): 3 diem tren 1 cot THANG DUNG (kiem nivo) o tam loi di,
  cach deu D met theo chieu doc, dung --truc doc.

Cach dung:
  python calib_02b_ba_diem_mau.py --intrinsic camera_intrinsic.json --image khung.png --D 1.0
  python calib_02b_ba_diem_mau.py --intrinsic camera_intrinsic.json --source 1 --D 1.0      (chup 1 khung tu camera)
  Click lan luot: TRAI, GIUA, PHAI (hoac TREN, GIUA, DUOI voi --truc doc).
  Moi lan click se hien o phong to 4x de click lai cho chinh xac.

Ket qua: goc lech (yaw hoac pitch), khoang cach camera -> duong di (Z0),
         do lech vi tri camera so voi diem giua (e), va roll (chi truc ngang).
"""
import argparse
import json
import math
import time

import cv2
import numpy as np


def solve_three_points(u, D):
    """u: 3 toa do da chuan hoa (x/fx sau khu meo) theo thu tu dau-giua-cuoi.
    Mo hinh: tan(atan(u_i) + d) = X_i / Z0 voi X_i = e + (-D, 0, +D).
    Tra ve (goc_deg, Z0, e)."""
    p = np.arctan(np.asarray(u, float))
    f = lambda d: math.tan(p[0] + d) + math.tan(p[2] + d) - 2 * math.tan(p[1] + d)
    grid = np.linspace(-0.6, 0.6, 2401)
    vals = np.array([f(g) for g in grid])
    roots = []
    for i in np.where(np.sign(vals[:-1]) != np.sign(vals[1:]))[0]:
        a, b = grid[i], grid[i + 1]
        for _ in range(60):
            m = (a + b) / 2
            if np.sign(f(a)) == np.sign(f(m)):
                a = m
            else:
                b = m
        d = (a + b) / 2
        t = np.tan(p + d)
        Z0 = 2 * D / (t[2] - t[0])
        if Z0 > 0:
            roots.append((math.degrees(d), Z0, t[1] * Z0))
    if not roots:
        raise ValueError("Khong giai duoc - kiem tra thu tu click va gia tri D.")
    return min(roots, key=lambda r: abs(r[0]))


def pick_points(img, n=3, names=("1", "2", "3"), max_w=1600):
    h, w = img.shape[:2]
    sc = min(1.0, max_w / w)
    small = cv2.resize(img, (int(w * sc), int(h * sc)))
    pts = []
    state = {"click": None}

    def cb(ev, x, y, *_):
        if ev == cv2.EVENT_LBUTTONDOWN:
            state["click"] = (x, y)

    for k in range(n):
        vis = small.copy()
        for q in pts:
            cv2.drawMarker(vis, (int(q[0] * sc), int(q[1] * sc)), (0, 255, 0), cv2.MARKER_CROSS, 20, 2)
        cv2.putText(vis, f"Click diem {names[k]}", (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.9, (0, 0, 255), 2)
        cv2.imshow("chon diem", vis)
        cv2.setMouseCallback("chon diem", cb)
        state["click"] = None
        while state["click"] is None:
            if cv2.waitKey(20) & 0xFF == 27:
                raise SystemExit("Huy.")
        cx, cy = state["click"][0] / sc, state["click"][1] / sc
        # phong to 4x quanh diem vua click de chinh lai
        r, z = 60, 4
        x0, y0 = int(max(0, cx - r)), int(max(0, cy - r))
        crop = img[y0:int(min(h, cy + r)), x0:int(min(w, cx + r))]
        big = cv2.resize(crop, None, fx=z, fy=z, interpolation=cv2.INTER_NEAREST)
        cv2.imshow("phong to - click chinh xac tam", big)
        cv2.setMouseCallback("phong to - click chinh xac tam", cb)
        state["click"] = None
        while state["click"] is None:
            if cv2.waitKey(20) & 0xFF == 27:
                raise SystemExit("Huy.")
        cv2.destroyWindow("phong to - click chinh xac tam")
        pts.append((x0 + state["click"][0] / z, y0 + state["click"][1] / z))
    cv2.destroyAllWindows()
    return np.array(pts, np.float64)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--intrinsic", required=True)
    ap.add_argument("--image", default=None)
    ap.add_argument("--source", default=None)
    ap.add_argument("--D", type=float, required=True, help="khoang cach giua 2 diem lien tiep (met)")
    ap.add_argument("--truc", choices=["ngang", "doc"], default="ngang")
    ap.add_argument("--points", nargs=6, type=float, default=None,
                    help="bo qua click: x1 y1 x2 y2 x3 y3 (pixel anh goc)")
    ap.add_argument("--tol", type=float, default=1.0)
    ap.add_argument("--out", default="camera_three_point_check.json")
    args = ap.parse_args()

    d = json.load(open(args.intrinsic, encoding="utf-8"))
    K = np.array(d["camera_matrix_K"], float)
    dist = np.array(d["dist_coeffs"], float)
    w, h = d["image_size_wh"]

    if args.points:
        pts = np.array(args.points, float).reshape(3, 2)
    else:
        if args.image:
            img = cv2.imread(args.image)
        else:
            src = int(args.source) if str(args.source).isdigit() else args.source
            cap = cv2.VideoCapture(src)
            cap.set(cv2.CAP_PROP_FRAME_WIDTH, w)
            cap.set(cv2.CAP_PROP_FRAME_HEIGHT, h)
            for _ in range(15):
                ok, img = cap.read()
            cap.release()
            cv2.imwrite("khung_ba_diem.png", img)
        if img.shape[1] != w or img.shape[0] != h:
            raise SystemExit(f"Anh {img.shape[1]}x{img.shape[0]} khac do phan giai luc calib {w}x{h}.")
        names = ("TRAI", "GIUA", "PHAI") if args.truc == "ngang" else ("TREN", "GIUA", "DUOI")
        pts = pick_points(img, 3, names)

    und = cv2.undistortPoints(pts.reshape(-1, 1, 2), K, dist).reshape(-1, 2)  # toa do chuan hoa
    axis = 0 if args.truc == "ngang" else 1
    ang, Z0, e = solve_three_points(und[:, axis], args.D)
    name = "yaw" if args.truc == "ngang" else "pitch"
    res = {name + "_deg": ang, "Z0_m": Z0, "camera_offset_e_m": e, "points_px": pts.tolist(),
           "D_m": args.D, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    print(f"{name}: {ang:+.2f} deg  [{'DAT' if abs(ang) <= args.tol else 'CHUA DAT'}, nguong +/-{args.tol}]")
    print(f"Khoang cach camera -> duong 3 diem: {Z0:.3f} m")
    print(f"Camera lech so voi diem GIUA: {e * 100:+.1f} cm (theo chieu {'ngang' if axis == 0 else 'doc'})")
    if axis == 0:
        dx, dy = und[2] - und[0]
        roll = math.degrees(math.atan2(dy, dx))
        res["roll_deg"] = roll
        print(f"roll: {roll:+.2f} deg (chi dung neu 3 diem nam NGANG o dung do cao ong kinh)")
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(res, f, indent=2, ensure_ascii=False)
    print("Da luu ->", args.out)


if __name__ == "__main__":
    main()
