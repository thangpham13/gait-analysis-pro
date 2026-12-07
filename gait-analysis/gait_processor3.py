import cv2
import time
from datetime import datetime
from collections import deque

import matplotlib.pyplot as plt

import config
from core.pose_estimator import PoseEstimator
from core.kinematics import (
    compute_knee_angles,
    compute_ankle_x_signal,
    compute_hip_center_x_signal,
    compute_speed_from_window,
    update_angle_history,
    trim_time_series,
    compute_rom_from_window,
)
from core.gait_events import (
    moving_average,
    detect_peaks,
    detect_troughs,
    compute_cycle_from_peaks,
    compute_phase_durations,
    get_current_phase_label,
)
from core.gait_metrics import (
    compute_mean_cadence,
    compute_symmetry_index,
)
from storage.session_manager import SessionManager
from storage.csv_logger import CSVLogger
from core.quality_control import is_frame_valid_for_logging


def format_timestamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def safe_fmt(value, digits=2):
    if value is None:
        return ""
    return f"{value:.{digits}f}"


def main():
    cap = cv2.VideoCapture(config.CAMERA_INDEX)

    if not cap.isOpened():
        print("Không mở được webcam. Hãy thử đổi CAMERA_INDEX trong config.py")
        return

    cap.set(cv2.CAP_PROP_FRAME_WIDTH, config.FRAME_WIDTH)
    cap.set(cv2.CAP_PROP_FRAME_HEIGHT, config.FRAME_HEIGHT)

    pose_estimator = PoseEstimator()

    # =========================
    # Session + CSV logger
    # =========================
    session_manager = SessionManager()

    frame_logger = CSVLogger(
        session_manager.get_frame_csv_path(),
        header=[
            "thoi_gian",
            "goc_goi_trai_deg",
            "goc_goi_phai_deg",
            "rom_goi_trai_deg",
            "rom_goi_phai_deg",
            "chu_ky_buoc_trai_s",
            "chu_ky_buoc_phai_s",
            "cadence_tb_step_per_min",
            "doi_xung_chu_ky_percent",
            "doi_xung_rom_goi_percent",
            "toc_do_buoc_norm_s",
            "stance_trai_percent",
            "swing_trai_percent",
            "stance_phai_percent",
            "swing_phai_percent",
            "diem_chat_luong",
        ],
    )

    summary_logger = CSVLogger(
        session_manager.get_summary_csv_path(),
        header=[
            "ma_session",
            "thu_muc_session",
            "bat_dau",
            "ket_thuc",
            "thoi_luong_s",
            "so_dong_log_hop_le",
            "rom_goi_trai_tb_deg",
            "rom_goi_phai_tb_deg",
            "cadence_tb_step_per_min",
            "doi_xung_rom_goi_tb_percent",
            "toc_do_buoc_tb_norm_s",
            "diem_chat_luong_tb",
        ],
    )

    print(f"Session folder: {session_manager.get_session_dir()}")

    # =========================
    # Trạng thái logging
    # =========================
    is_logging = False
    session_start_time = None
    session_end_time = None
    rows_logged = 0
    last_log_time = 0.0

    # =========================
    # Dữ liệu tổng hợp summary
    # =========================
    summary_left_knee_rom = []
    summary_right_knee_rom = []
    summary_cadence = []
    summary_knee_rom_symmetry = []
    summary_gait_speed = []
    summary_quality_scores = []
    valid_rows_logged = 0

    # =========================
    # Lịch sử góc cho ROM (chỉ gối)
    # =========================
    left_knee_times = deque(maxlen=config.MAX_HISTORY_ANGLE)
    left_knee_values = deque(maxlen=config.MAX_HISTORY_ANGLE)

    right_knee_times = deque(maxlen=config.MAX_HISTORY_ANGLE)
    right_knee_values = deque(maxlen=config.MAX_HISTORY_ANGLE)

    # =========================
    # Lịch sử tín hiệu gait (ankle x)
    # =========================
    time_history = deque(maxlen=config.MAX_HISTORY_SIGNAL)
    left_signal_history = deque(maxlen=config.MAX_HISTORY_SIGNAL)
    right_signal_history = deque(maxlen=config.MAX_HISTORY_SIGNAL)

    # =========================
    # Lịch sử vị trí tâm hông để tính tốc độ bước (tương đối)
    # =========================
    hip_center_times = deque(maxlen=config.MAX_HISTORY_SIGNAL)
    hip_center_values = deque(maxlen=config.MAX_HISTORY_SIGNAL)
    SPEED_WINDOW_SECONDS = getattr(config, "SPEED_WINDOW_SECONDS", 2.0)

    cv2.namedWindow(config.WINDOW_NAME, cv2.WINDOW_NORMAL)
    cv2.resizeWindow(config.WINDOW_NAME, config.DISPLAY_WIDTH, config.DISPLAY_HEIGHT)

    # =========================
    # Biểu đồ góc gối real-time (matplotlib)
    # =========================
    plt.ion()
    fig, ax = plt.subplots(figsize=(6, 3))
    line_left, = ax.plot([], [], color="tab:cyan", label="Goi trai")
    line_right, = ax.plot([], [], color="tab:orange", label="Goi phai")
    ax.set_xlabel("Giay truoc")
    ax.set_ylabel("Goc (do)")
    ax.set_title("Goc goi theo thoi gian")
    ax.set_ylim(0, 180)
    ax.legend(loc="upper right")
    fig.tight_layout()
    plt.show(block=False)

    while True:
        success, frame = cap.read()
        if not success:
            print("Không đọc được frame từ webcam.")
            break

        current_time = time.time()

        # KHÔNG flip trước khi chạy pose để tránh đảo trái/phải.
        results = pose_estimator.process_frame(frame)
        pose_estimator.draw_landmarks(frame, results)

        measurement_valid = False
        quality_score = 0.0
        if results.pose_landmarks:
            measurement_valid, quality_score = is_frame_valid_for_logging(
                results.pose_landmarks.landmark,
                pose_estimator.mp_pose,
            )

        # =========================
        # Tính góc gối
        # =========================
        # Landmark MediaPipe chuẩn hoá riêng theo chiều rộng / chiều cao ảnh,
        # nên phải truyền tỉ lệ khung hình, nếu không góc bị méo (vd 30° đọc ra ~18° ở 16:9).
        frame_h, frame_w = frame.shape[:2]
        left_knee_angle, right_knee_angle = compute_knee_angles(
            results,
            pose_estimator.mp_pose,
            aspect_ratio=frame_w / frame_h,
        )

        # =========================
        # Cập nhật lịch sử góc gối để tính ROM
        # =========================
        update_angle_history(left_knee_times, left_knee_values, current_time, left_knee_angle)
        update_angle_history(right_knee_times, right_knee_values, current_time, right_knee_angle)

        trim_time_series(left_knee_times, left_knee_values, config.ROM_WINDOW_SECONDS)
        trim_time_series(right_knee_times, right_knee_values, config.ROM_WINDOW_SECONDS)

        left_knee_rom = compute_rom_from_window(left_knee_values)
        right_knee_rom = compute_rom_from_window(right_knee_values)

        # =========================
        # Cập nhật biểu đồ góc gối real-time
        # =========================
        if len(left_knee_times) > 1 or len(right_knee_times) > 1:
            if len(left_knee_times) > 1:
                xs_left = [t - current_time for t in left_knee_times]
                line_left.set_data(xs_left, list(left_knee_values))
            if len(right_knee_times) > 1:
                xs_right = [t - current_time for t in right_knee_times]
                line_right.set_data(xs_right, list(right_knee_values))

            ax.set_xlim(-config.ROM_WINDOW_SECONDS, 0)
            fig.canvas.draw_idle()
            fig.canvas.flush_events()

        # =========================
        # Gait cycle + gait phase (dựa trên ankle x)
        # =========================
        left_signal, right_signal = compute_ankle_x_signal(results, pose_estimator.mp_pose)
        if left_signal is not None and right_signal is not None:
            print(
                f"L={left_signal:.3f}, "
                f"R={right_signal:.3f}"
           )

        left_cycle = None
        right_cycle = None
        left_peaks, right_peaks = [], []
        left_troughs, right_troughs = [], []

        if left_signal is not None and right_signal is not None:
            time_history.append(current_time)
            left_signal_history.append(left_signal)
            right_signal_history.append(right_signal)

            smooth_left = moving_average(list(left_signal_history), config.SMOOTH_WINDOW)
            smooth_right = moving_average(list(right_signal_history), config.SMOOTH_WINDOW)

            left_prom = None
            right_prom = None

            if len(smooth_left) >= 10:
                left_prom = max(0.0005, 0.05 * (max(smooth_left) - min(smooth_left)))

            if len(smooth_right) >= 10:
                right_prom = max(0.0005, 0.05 * (max(smooth_right) - min(smooth_right)))

            left_peaks = detect_peaks(
                smooth_left,
                list(time_history),
                min_interval=config.PEAK_MIN_INTERVAL,
                prominence_threshold=left_prom,
            )
            right_peaks = detect_peaks(
                smooth_right,
                list(time_history),
                min_interval=config.PEAK_MIN_INTERVAL,
                prominence_threshold=right_prom,
            )
            left_troughs = detect_troughs(
                smooth_left,
                list(time_history),
                min_interval=config.PEAK_MIN_INTERVAL,
                prominence_threshold=left_prom,
            )
            right_troughs = detect_troughs(
                smooth_right,
                list(time_history),
                min_interval=config.PEAK_MIN_INTERVAL,
                prominence_threshold=right_prom,
            )

            left_cycle = compute_cycle_from_peaks(left_peaks)
            right_cycle = compute_cycle_from_peaks(right_peaks)

        left_phase = compute_phase_durations(left_peaks, left_troughs)
        right_phase = compute_phase_durations(right_peaks, right_troughs)
        left_phase_label = get_current_phase_label(left_peaks, left_troughs)
        right_phase_label = get_current_phase_label(right_peaks, right_troughs)

        # =========================
        # Tốc độ bước (tương đối, dựa trên dịch chuyển tâm hông)
        # =========================
        hip_center_x = compute_hip_center_x_signal(results, pose_estimator.mp_pose)
        gait_speed = None
        if hip_center_x is not None:
            update_angle_history(hip_center_times, hip_center_values, current_time, hip_center_x)
            trim_time_series(hip_center_times, hip_center_values, SPEED_WINDOW_SECONDS)
            gait_speed = compute_speed_from_window(hip_center_times, hip_center_values)

        # =========================
        # Cadence + symmetry
        # =========================
        mean_cadence = compute_mean_cadence(left_cycle, right_cycle)
        cycle_symmetry = compute_symmetry_index(left_cycle, right_cycle)
        knee_rom_symmetry = compute_symmetry_index(left_knee_rom, right_knee_rom)

        # =========================
        # Ghi frame_metrics.csv
        # =========================
        if is_logging and measurement_valid and (current_time - last_log_time) >= config.LOG_INTERVAL:
            timestamp_str = format_timestamp()

            frame_logger.log_row([
                timestamp_str,
                safe_fmt(left_knee_angle),
                safe_fmt(right_knee_angle),
                safe_fmt(left_knee_rom),
                safe_fmt(right_knee_rom),
                safe_fmt(left_cycle),
                safe_fmt(right_cycle),
                safe_fmt(mean_cadence),
                safe_fmt(cycle_symmetry),
                safe_fmt(knee_rom_symmetry),
                safe_fmt(gait_speed, 4),
                safe_fmt(left_phase["stance_percent"] if left_phase else None),
                safe_fmt(left_phase["swing_percent"] if left_phase else None),
                safe_fmt(right_phase["stance_percent"] if right_phase else None),
                safe_fmt(right_phase["swing_percent"] if right_phase else None),
                safe_fmt(quality_score, 3),
            ])

            rows_logged += 1
            last_log_time = current_time

            valid_rows_logged += 1
            summary_quality_scores.append(quality_score)

            if left_knee_rom is not None:
                summary_left_knee_rom.append(left_knee_rom)
            if right_knee_rom is not None:
                summary_right_knee_rom.append(right_knee_rom)
            if mean_cadence is not None:
                summary_cadence.append(mean_cadence)
            if knee_rom_symmetry is not None:
                summary_knee_rom_symmetry.append(knee_rom_symmetry)
            if gait_speed is not None:
                summary_gait_speed.append(gait_speed)

        # =========================
        # Overlay (hiển thị)
        # =========================
        cv2.putText(
            frame,
            "Nhan S: bat dau log | E: dung log | Q: thoat",
            (20, 35),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            (0, 255, 0),
            2,
            cv2.LINE_AA,
        )

        status_text = "DANG LOG" if is_logging else "CHUA LOG"
        status_color = (0, 0, 255) if is_logging else (0, 255, 255)

        cv2.putText(
            frame,
            f"Trang thai: {status_text}",
            (20, 70),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.8,
            status_color,
            2,
            cv2.LINE_AA,
        )

        quality_text = "TOT" if measurement_valid else "KHONG DAT"
        quality_color = (0, 255, 0) if measurement_valid else (0, 0, 255)

        cv2.putText(
            frame,
            f"Chat luong frame: {quality_text}",
            (20, 100),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.72,
            quality_color,
            2,
            cv2.LINE_AA,
        )

        cv2.putText(
            frame,
            f"Quality score: {quality_score:.2f}",
            (20, 128),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.72,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )

        cv2.putText(
            frame,
            f"So dong da log: {rows_logged}",
            (20, 156),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.72,
            (255, 255, 255),
            2,
            cv2.LINE_AA,
        )

        y0 = 190
        dy = 26

        if left_knee_angle is not None:
            cv2.putText(
                frame,
                f"Goc goi trai: {left_knee_angle:.1f} deg",
                (20, y0),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                (255, 255, 0),
                2,
                cv2.LINE_AA,
            )
        if right_knee_angle is not None:
            cv2.putText(
                frame,
                f"Goc goi phai: {right_knee_angle:.1f} deg",
                (20, y0 + dy),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                (255, 255, 0),
                2,
                cv2.LINE_AA,
            )

        if left_knee_rom is not None:
            cv2.putText(
                frame,
                f"ROM goi trai: {left_knee_rom:.1f} deg",
                (20, y0 + 2 * dy),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                (0, 255, 180),
                2,
                cv2.LINE_AA,
            )
        if right_knee_rom is not None:
            cv2.putText(
                frame,
                f"ROM goi phai: {right_knee_rom:.1f} deg",
                (20, y0 + 3 * dy),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                (0, 255, 180),
                2,
                cv2.LINE_AA,
            )

        if mean_cadence is not None:
            cv2.putText(
                frame,
                f"Cadence TB: {mean_cadence:.1f} step/min",
                (20, y0 + 5 * dy),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                (255, 150, 255),
                2,
                cv2.LINE_AA,
            )

        if cycle_symmetry is not None:
            cv2.putText(
                frame,
                f"Doi xung chu ky: {cycle_symmetry:.1f} %",
                (20, y0 + 6 * dy),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                (100, 200, 255),
                2,
                cv2.LINE_AA,
            )

        if knee_rom_symmetry is not None:
            cv2.putText(
                frame,
                f"Doi xung ROM goi: {knee_rom_symmetry:.1f} %",
                (20, y0 + 7 * dy),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                (100, 200, 255),
                2,
                cv2.LINE_AA,
            )

        if gait_speed is not None:
            cv2.putText(
                frame,
                f"Toc do buoc: {gait_speed:.3f} /s",
                (20, y0 + 8 * dy),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                (255, 255, 255),
                2,
                cv2.LINE_AA,
            )

        if left_phase_label is not None:
            phase_color = (0, 255, 0) if left_phase_label == "STANCE" else (0, 165, 255)
            cv2.putText(
                frame,
                f"Pha chan trai: {left_phase_label}",
                (20, y0 + 9 * dy),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                phase_color,
                2,
                cv2.LINE_AA,
            )

        if right_phase_label is not None:
            phase_color = (0, 255, 0) if right_phase_label == "STANCE" else (0, 165, 255)
            cv2.putText(
                frame,
                f"Pha chan phai: {right_phase_label}",
                (20, y0 + 10 * dy),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.62,
                phase_color,
                2,
                cv2.LINE_AA,
            )

        cv2.putText(
            frame,
            f"Session: {session_manager.session_id}",
            (20, y0 + 12 * dy),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.56,
            (180, 180, 255),
            2,
            cv2.LINE_AA,
        )

        display_frame = cv2.resize(frame, (config.DISPLAY_WIDTH, config.DISPLAY_HEIGHT))
        cv2.imshow(config.WINDOW_NAME, display_frame)
        key = cv2.waitKey(1) & 0xFF
        if key == ord("s"):
            if not is_logging:
                is_logging = True
                if session_start_time is None:
                    session_start_time = datetime.now()
                print("Da bat dau log.")
        elif key == ord("e"):
            if is_logging:
                is_logging = False
                print("Da dung log.")
        elif key == ord("q"):
            session_end_time = datetime.now()
            break

    # =========================
    # Ghi summary
    # =========================
    if session_start_time is None:
        session_start_time = datetime.now()
    if session_end_time is None:
        session_end_time = datetime.now()

    duration_s = (session_end_time - session_start_time).total_seconds()

    def mean_or_blank(values):
        if not values:
            return ""
        return f"{sum(values) / len(values):.2f}"

    summary_logger.log_row([
        session_manager.session_id,
        str(session_manager.get_session_dir()),
        session_start_time.strftime("%Y-%m-%d %H:%M:%S"),
        session_end_time.strftime("%Y-%m-%d %H:%M:%S"),
        f"{duration_s:.2f}",
        valid_rows_logged,
        mean_or_blank(summary_left_knee_rom),
        mean_or_blank(summary_right_knee_rom),
        mean_or_blank(summary_cadence),
        mean_or_blank(summary_knee_rom_symmetry),
        mean_or_blank(summary_gait_speed),
        mean_or_blank(summary_quality_scores),
    ])

    frame_logger.close()
    summary_logger.close()
    pose_estimator.close()
    plt.close(fig)
    cap.release()
    cv2.destroyAllWindows()

    print(f"Da luu du lieu tai: {session_manager.get_session_dir()}")


if __name__ == "__main__":
    main()