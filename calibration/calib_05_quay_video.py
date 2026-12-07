"""
calib_05_quay_video.py
Quay video GOC tu webcam 4K, luu kem THOI DIEM CHUP cua tung khung (timestamps.csv).

Vi sao: webcam khong tu luu video; ghi thoi diem that cua tung khung giup tinh thoi gian
chu ky buoc chinh xac ngay ca khi camera hut khung hoac FPS dao dong.

Mac dinh luu thanh chuoi anh JPEG (nen bang nhieu luong song song de theo kip 4K):
  <thu_muc_ra>/frame_000000.jpg ...  +  <thu_muc_ra>/timestamps.csv  +  <thu_muc_ra>/thong_tin.json

Cach dung:
  python calib_05_quay_video.py --source 1 --out quay/testA_60do_giua_lan1
  python calib_05_quay_video.py --source 1 --out quay/S01_di_trai_sang_phai_luot1 --seconds 15
  Phim tat khi dang xem: R = bat dau / dung ghi, Q = thoat.

Ghi chu:
  - --fourcc MJPG (mac dinh) thuong can thiet de webcam 4K chay duoc 30 fps qua USB
    (CHUA KIEM CHUNG voi webcam cua ban: script in ra do phan giai/FPS thuc te de ban xem).
  - Moi khung 4K ~1,5-3 MB JPEG; 10 s o 30 fps ~ 0,5-1 GB. Can o cung con trong.
"""
import argparse
import csv
import json
import os
import queue
import threading
import time

import cv2


def writer_worker(q, quality, stats):
    params = [int(cv2.IMWRITE_JPEG_QUALITY), quality]
    while True:
        item = q.get()
        if item is None:
            q.task_done()
            break
        path, frame = item
        cv2.imwrite(path, frame, params)
        stats["written"] += 1
        q.task_done()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--source", default="0")
    ap.add_argument("--width", type=int, default=3840)
    ap.add_argument("--height", type=int, default=2160)
    ap.add_argument("--fps", type=float, default=30)
    ap.add_argument("--fourcc", default="MJPG")
    ap.add_argument("--out", required=True)
    ap.add_argument("--seconds", type=float, default=0, help="tu dung sau N giay ghi (0 = dung bang phim R)")
    ap.add_argument("--quality", type=int, default=95)
    ap.add_argument("--workers", type=int, default=4)
    ap.add_argument("--queue", type=int, default=24, help="so khung toi da cho ghi dia (moi khung 4K ~25 MB RAM)")
    ap.add_argument("--auto_start", action="store_true", help="bat dau ghi ngay, khong cho phim R")
    ap.add_argument("--no_preview", action="store_true")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    src = int(args.source) if args.source.isdigit() else args.source
    cap = cv2.VideoCapture(src)
    if args.fourcc:
        cap.set(cv2.CAP_PROP_FOURCC, cv2.VideoWriter_fourcc(*args.fourcc))
    cap.set(cv2.CAP_PROP_FRAME_WIDTH, args.width)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, args.height)
    cap.set(cv2.CAP_PROP_FPS, args.fps)
    if not cap.isOpened():
        raise SystemExit("Khong mo duoc camera.")
    ok, frame = cap.read()
    if not ok:
        raise SystemExit("Camera khong tra ve khung hinh.")
    h, w = frame.shape[:2]
    fcc = int(cap.get(cv2.CAP_PROP_FOURCC))
    fcc_s = "".join(chr((fcc >> 8 * i) & 0xFF) for i in range(4)) if fcc > 0 else "?"
    fps_rep = float(cap.get(cv2.CAP_PROP_FPS))
    print(f"Camera dang chay: {w}x{h}, FPS bao cao {fps_rep:.2f}, fourcc {fcc_s}")
    if (w, h) != (args.width, args.height):
        print(f"CANH BAO: yeu cau {args.width}x{args.height} nhung camera tra {w}x{h}.")

    q = queue.Queue(maxsize=args.queue)
    stats = {"written": 0}
    workers = [threading.Thread(target=writer_worker, args=(q, args.quality, stats), daemon=True)
               for _ in range(args.workers)]
    for t in workers:
        t.start()

    rows, dropped = [], 0
    recording = args.auto_start
    t_rec0 = time.perf_counter() if recording else None
    idx = 0
    sc = min(1.0, 1280 / w)
    try:
        while True:
            ok, frame = cap.read()
            t = time.perf_counter()
            if not ok:
                print("Mat tin hieu camera.")
                break
            if recording:
                path = os.path.join(args.out, f"frame_{idx:06d}.jpg")
                try:
                    q.put_nowait((path, frame))
                    rows.append((idx, f"frame_{idx:06d}.jpg", t - t_rec0))
                    idx += 1
                except queue.Full:
                    dropped += 1
                if args.seconds and (t - t_rec0) >= args.seconds:
                    break
            if not args.no_preview:
                vis = cv2.resize(frame, None, fx=sc, fy=sc)
                txt = f"DANG GHI {idx} khung, bo {dropped}" if recording else "R = bat dau ghi, Q = thoat"
                cv2.putText(vis, txt, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.8,
                            (0, 0, 255) if recording else (0, 255, 0), 2)
                cv2.imshow("quay video", vis)
                k = cv2.waitKey(1) & 0xFF
                if k == ord("q"):
                    break
                if k == ord("r"):
                    if not recording:
                        recording, t_rec0 = True, time.perf_counter()
                    else:
                        break
    finally:
        cap.release()
        cv2.destroyAllWindows()
        print("Dang ghi not cac khung con lai ra dia...")
        q.join()
        for _ in workers:
            q.put(None)
        for t in workers:
            t.join()

    with open(os.path.join(args.out, "timestamps.csv"), "w", newline="", encoding="utf-8") as f:
        wr = csv.writer(f)
        wr.writerow(["frame", "file", "t_s"])
        wr.writerows([(i, fn, f"{ts:.6f}") for i, fn, ts in rows])

    n = len(rows)
    dur = rows[-1][2] - rows[0][2] if n > 1 else 0.0
    fps_meas = (n - 1) / dur if dur > 0 else 0.0
    info = {
        "resolution_wh": [w, h], "fourcc": fcc_s, "fps_requested": args.fps,
        "fps_reported": fps_rep, "n_frames_saved": n,
        "n_frames_dropped_queue_full": dropped, "duration_s": dur, "fps_measured": fps_meas,
        "jpeg_quality": args.quality, "time": time.strftime("%Y-%m-%d %H:%M:%S"),
    }
    with open(os.path.join(args.out, "thong_tin.json"), "w", encoding="utf-8") as f:
        json.dump(info, f, indent=2, ensure_ascii=False)
    print(f"Da luu {n} khung trong {dur:.2f} s -> FPS do duoc {fps_meas:.2f}; bo {dropped} khung vi ghi dia khong kip.")
    if dropped:
        print("CANH BAO: co khung bi bo. Thu --workers 6, --quality 90, hoac o cung nhanh hon.")


if __name__ == "__main__":
    main()
