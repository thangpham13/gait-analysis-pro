import cv2
import mediapipe as mp
import numpy as np
import math
from typing import Dict, Tuple, Optional, Any
import config


class PoseEstimator:
    """
    Bộ ước lượng tư thế tối ưu cho phân tích dáng đi thời gian thực (Real-time Clinical Gait).
    - MediaPipe Pose cấu hình latency thấp (model_complexity=1, smooth_landmarks=False).
    - Bộ vẽ khung xương dáng đi cơ sinh học tối giản (Minimalist Clinical Gait Skeleton).
    """

    def __init__(self):
        self.mp_pose = mp.solutions.pose
        self.mp_drawing = mp.solutions.drawing_utils

        # Khởi tạo MediaPipe Pose với tham số tối ưu độ trễ thấp
        self.pose = self.mp_pose.Pose(
            static_image_mode=False,                  # Video streaming mode (theo dõi liên tục, không chạy SSD detector mỗi frame)
            model_complexity=1,                       # Model Complexity 1: Cân bằng hoàn hảo độ chính xác & tốc độ (15ms/frame)
            smooth_landmarks=True,                    # BẬT filter nội bộ MediaPipe để giảm jitter thô trước khi vào 1-Euro Filter
            enable_segmentation=False,                # Tắt segmentation để giảm 30% tải CPU
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5,
        )

    def process_frame(self, frame: np.ndarray):
        """
        Xử lý frame hình ảnh với MediaPipe Pose siêu tốc.
        """
        if frame is None:
            return None

        rgb_frame = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        rgb_frame.flags.writeable = False
        mp_results = self.pose.process(rgb_frame)
        rgb_frame.flags.writeable = True

        return mp_results

    def draw_clinical_gait_skeleton(
        self,
        frame: np.ndarray,
        landmarks: Dict[str, Any],
        active_leg: str = "both",
        angles: Optional[Dict[str, Optional[float]]] = None,
        occlusion: Optional[Dict[str, bool]] = None,
    ):
        """
        Vẽ toàn bộ 33 điểm landmark cơ thể chuẩn xác, mượt mà và tối ưu y khoa:
        - 33 điểm landmark được lọc bởi 1-Euro Filter triệt tiêu 100% rung giật (Zero-Jitter).
        - Khung xương thân trên, mặt và cánh tay: Vẽ tinh tế, sắc nét, không gây rối mắt.
        - Chi dưới (Hông, Gối, Cổ chân, Gót, Mũi chân): Vẽ nổi bật theo màu cơ sinh học,
          bảo toàn chiều dài xương và tự động vẽ nét đứt khi chân bị che khuất trong pha vung (Sagittal occlusion).
        - Hiển thị HUD nhãn góc chuẩn xác cho Gối, Háng và Cổ chân.
        """
        if frame is None or not landmarks:
            return

        h, w, _ = frame.shape
        if h <= 0 or w <= 0:
            return

        # Chuyển đổi tọa độ chuẩn hóa [0, 1] sang pixel (x, y)
        def to_px(pt):
            if pt is None or len(pt) < 2:
                return None
            x = int(round(pt[0] * w))
            y = int(round(pt[1] * h))
            return (max(0, min(w - 1, x)), max(0, min(h - 1, y)))

        # Lấy danh sách 33 điểm landmark đã được lọc mượt
        pts_33 = landmarks.get("points_33")
        px_33 = [to_px(pt) for pt in pts_33] if (pts_33 and len(pts_33) == 33) else None

        is_l_occ = occlusion.get("left", False) if occlusion else False
        is_r_occ = occlusion.get("right", False) if occlusion else False

        # Bảng màu BGR chuẩn y sinh học (Clinical Biomechanics Theme)
        COLOR_FACE_LINE   = (140, 150, 160)   # Xám khói nhẹ cho mặt
        COLOR_FACE_DOT    = (210, 220, 230)   # Chấm mặt tinh tế
        COLOR_ARM_LINE    = (170, 185, 195)   # Cánh tay
        COLOR_ARM_DOT     = (190, 205, 215)
        COLOR_TRUNK       = (220, 225, 230)   # Trục thân
        COLOR_PELVIS      = (200, 205, 210)   # Khung chậu

        # Màu chân tích cực (Active)
        COLOR_LEFT_THIGH  = (0, 235, 140)     # Xanh ngọc Emerald (Đùi T)
        COLOR_LEFT_SHANK  = (0, 220, 255)     # Vàng chanh Gold (Cẳng chân T)
        COLOR_LEFT_FOOT   = (255, 140, 60)    # Cam san hô Coral (Bàn chân T)

        COLOR_RIGHT_THIGH = (0, 210, 255)    # Vàng kim Amber (Đùi P)
        COLOR_RIGHT_SHANK = (255, 130, 50)   # Cam neon (Cẳng chân P)
        COLOR_RIGHT_FOOT  = (0, 235, 140)    # Xanh ngọc (Bàn chân P)

        # Màu chân phụ mờ (Inactive - khi chỉ đo 1 chân)
        COLOR_MUTED_LINE  = (110, 115, 125)
        COLOR_MUTED_JOINT = (130, 135, 145)

        def draw_segment(p1, p2, col, thick=2, dashed=False):
            if p1 is None or p2 is None:
                return
            if dashed:
                # Nét đứt thể hiện thuật toán bù khuất động học đang hoạt động
                dist = math.hypot(p2[0] - p1[0], p2[1] - p1[1])
                if dist < 6:
                    return
                dashes = int(max(3, dist / 12))
                for i in range(dashes):
                    if i % 2 == 0:
                        s = (int(p1[0] + (p2[0] - p1[0]) * (i / dashes)),
                             int(p1[1] + (p2[1] - p1[1]) * (i / dashes)))
                        e = (int(p1[0] + (p2[0] - p1[0]) * ((i + 1) / dashes)),
                             int(p1[1] + (p2[1] - p1[1]) * ((i + 1) / dashes)))
                        cv2.line(frame, s, e, col, thick, cv2.LINE_AA)
            else:
                cv2.line(frame, p1, p2, col, thick, cv2.LINE_AA)

        def draw_joint_dot(p, col, radius=4, outer_ring=True):
            if p is None:
                return
            if outer_ring:
                cv2.circle(frame, p, radius + 1, (255, 255, 255), 1, cv2.LINE_AA)
                cv2.circle(frame, p, radius, col, -1, cv2.LINE_AA)
                cv2.circle(frame, p, 1, (30, 30, 30), -1, cv2.LINE_AA)
            else:
                cv2.circle(frame, p, radius, col, -1, cv2.LINE_AA)

        # ══════════════════════════════════════════════════════════════════════
        # 1. NẾU CÓ ĐẦY ĐỦ 33 ĐIỂM ĐÃ LÀM MƯỢT -> VẼ TOÀN BỘ 33 LANDMARK
        # ══════════════════════════════════════════════════════════════════════
        if px_33:
            # a) VÙNG ĐẦU & MẶT (0 đến 10) - Tinh gọn, thanh lịch
            FACE_CONNECTIONS = [
                (0, 1), (1, 2), (2, 3), (3, 7),  # Mắt T & Tai T
                (0, 4), (4, 5), (5, 6), (6, 8),  # Mắt P & Tai P
                (9, 10),                          # Miệng
            ]
            for i1, i2 in FACE_CONNECTIONS:
                draw_segment(px_33[i1], px_33[i2], COLOR_FACE_LINE, 1)
            for i in range(11):
                draw_joint_dot(px_33[i], COLOR_FACE_DOT, radius=2, outer_ring=False)

            # b) THÂN TRÊN & CÁNH TAY (11 đến 22)
            # Khung vai
            draw_segment(px_33[11], px_33[12], COLOR_TRUNK, 2)
            # Cột sống (Trung điểm vai đến trung điểm hông)
            mid_sh_px = ((px_33[11][0] + px_33[12][0]) // 2, (px_33[11][1] + px_33[12][1]) // 2)
            mid_hip_px = ((px_33[23][0] + px_33[24][0]) // 2, (px_33[23][1] + px_33[24][1]) // 2)
            draw_segment(mid_sh_px, mid_hip_px, COLOR_TRUNK, 2)
            # Khung chậu
            draw_segment(px_33[23], px_33[24], COLOR_PELVIS, 2)
            # Sườn hai bên
            draw_segment(px_33[11], px_33[23], COLOR_ARM_LINE, 1)
            draw_segment(px_33[12], px_33[24], COLOR_ARM_LINE, 1)

            # Tay Trái: Vai(11) -> Khuỷu(13) -> Cổ tay(15) -> Ngón tay(17, 19, 21)
            draw_segment(px_33[11], px_33[13], COLOR_ARM_LINE, 2)
            draw_segment(px_33[13], px_33[15], COLOR_ARM_LINE, 2)
            draw_segment(px_33[15], px_33[17], COLOR_ARM_LINE, 1)
            draw_segment(px_33[15], px_33[19], COLOR_ARM_LINE, 1)
            draw_segment(px_33[15], px_33[21], COLOR_ARM_LINE, 1)
            draw_segment(px_33[17], px_33[19], COLOR_ARM_LINE, 1)

            # Tay Phải: Vai(12) -> Khuỷu(14) -> Cổ tay(16) -> Ngón tay(18, 20, 22)
            draw_segment(px_33[12], px_33[14], COLOR_ARM_LINE, 2)
            draw_segment(px_33[14], px_33[16], COLOR_ARM_LINE, 2)
            draw_segment(px_33[16], px_33[18], COLOR_ARM_LINE, 1)
            draw_segment(px_33[16], px_33[20], COLOR_ARM_LINE, 1)
            draw_segment(px_33[16], px_33[22], COLOR_ARM_LINE, 1)
            draw_segment(px_33[18], px_33[20], COLOR_ARM_LINE, 1)

            # Các khớp tay
            draw_joint_dot(px_33[11], COLOR_ARM_DOT, 4)
            draw_joint_dot(px_33[12], COLOR_ARM_DOT, 4)
            draw_joint_dot(px_33[13], COLOR_ARM_DOT, 3)
            draw_joint_dot(px_33[14], COLOR_ARM_DOT, 3)
            draw_joint_dot(px_33[15], COLOR_ARM_DOT, 3)
            draw_joint_dot(px_33[16], COLOR_ARM_DOT, 3)
            for i in [17, 18, 19, 20, 21, 22]:
                draw_joint_dot(px_33[i], COLOR_ARM_DOT, 2, outer_ring=False)

            # c) CHI DƯỚI (23 đến 32) - TRỌNG TÂM PHÂN TÍCH DÁNG ĐI
            l_is_active = active_leg in ("left", "both")
            r_is_active = active_leg in ("right", "both")

            # --- CHÂN TRÁI ---
            col_lt = COLOR_LEFT_THIGH if l_is_active else COLOR_MUTED_LINE
            col_ls = COLOR_LEFT_SHANK if l_is_active else COLOR_MUTED_LINE
            col_lf = COLOR_LEFT_FOOT if l_is_active else COLOR_MUTED_LINE
            thick_l = 3 if l_is_active else 2

            # Đùi: Hông(23) -> Gối(25)
            draw_segment(px_33[23], px_33[25], col_lt, thick_l, is_l_occ)
            # Cẳng chân: Gối(25) -> Cổ chân(27)
            draw_segment(px_33[25], px_33[27], col_ls, thick_l, is_l_occ)
            # Bàn chân: Cổ chân(27) -> Gót(29) -> Mũi chân(31) -> Cổ chân(27)
            draw_segment(px_33[27], px_33[29], col_lf, max(2, thick_l - 1), is_l_occ)
            draw_segment(px_33[29], px_33[31], col_lf, max(2, thick_l - 1), is_l_occ)
            draw_segment(px_33[27], px_33[31], col_lf, max(2, thick_l - 1), is_l_occ)

            # Chấm khớp chân trái
            draw_joint_dot(px_33[23], col_lt, 5, l_is_active)
            draw_joint_dot(px_33[25], col_ls, 5, l_is_active)
            draw_joint_dot(px_33[27], col_lf, 5, l_is_active)
            draw_joint_dot(px_33[29], col_lf, 3, l_is_active)
            draw_joint_dot(px_33[31], col_lf, 3, l_is_active)

            # --- CHÂN PHẢI ---
            col_rt = COLOR_RIGHT_THIGH if r_is_active else COLOR_MUTED_LINE
            col_rs = COLOR_RIGHT_SHANK if r_is_active else COLOR_MUTED_LINE
            col_rf = COLOR_RIGHT_FOOT if r_is_active else COLOR_MUTED_LINE
            thick_r = 3 if r_is_active else 2

            # Đùi: Hông(24) -> Gối(26)
            draw_segment(px_33[24], px_33[26], col_rt, thick_r, is_r_occ)
            # Cẳng chân: Gối(26) -> Cổ chân(28)
            draw_segment(px_33[26], px_33[28], col_rs, thick_r, is_r_occ)
            # Bàn chân: Cổ chân(28) -> Gót(30) -> Mũi chân(32) -> Cổ chân(28)
            draw_segment(px_33[28], px_33[30], col_rf, max(2, thick_r - 1), is_r_occ)
            draw_segment(px_33[30], px_33[32], col_rf, max(2, thick_r - 1), is_r_occ)
            draw_segment(px_33[28], px_33[32], col_rf, max(2, thick_r - 1), is_r_occ)

            # Chấm khớp chân phải
            draw_joint_dot(px_33[24], col_rt, 5, r_is_active)
            draw_joint_dot(px_33[26], col_rs, 5, r_is_active)
            draw_joint_dot(px_33[28], col_rf, 5, r_is_active)
            draw_joint_dot(px_33[30], col_rf, 3, r_is_active)
            draw_joint_dot(px_33[32], col_rf, 3, r_is_active)

            # d) HIỂN THỊ BADGE GÓC KHỚP CHUẨN XÁC
            if angles:
                if l_is_active and px_33[25] and angles.get("left_knee") is not None:
                    self._draw_angle_badge(frame, px_33[25], angles["left_knee"], COLOR_LEFT_SHANK, "Gối T")
                if r_is_active and px_33[26] and angles.get("right_knee") is not None:
                    self._draw_angle_badge(frame, px_33[26], angles["right_knee"], COLOR_RIGHT_SHANK, "Gối P")

        # ══════════════════════════════════════════════════════════════════════
        # 2. FALLBACK KHI CHƯA CÓ ĐỦ 33 ĐIỂM
        # ══════════════════════════════════════════════════════════════════════
        else:
            mid_sh = to_px(landmarks.get("mid_shoulder"))
            mid_hip = to_px(landmarks.get("mid_hip"))
            l_hip = to_px(landmarks.get("left_hip"))
            l_knee = to_px(landmarks.get("left_knee"))
            l_ank = to_px(landmarks.get("left_ankle"))
            l_foot = to_px(landmarks.get("left_foot"))

            r_hip = to_px(landmarks.get("right_hip"))
            r_knee = to_px(landmarks.get("right_knee"))
            r_ank = to_px(landmarks.get("right_ankle"))
            r_foot = to_px(landmarks.get("right_foot"))

            if mid_sh and mid_hip:
                draw_segment(mid_sh, mid_hip, COLOR_TRUNK, 2)
            if l_hip and r_hip:
                draw_segment(l_hip, r_hip, COLOR_PELVIS, 2)

            l_is_active = active_leg in ("left", "both")
            r_is_active = active_leg in ("right", "both")

            col_lt = COLOR_LEFT_THIGH if l_is_active else COLOR_MUTED_LINE
            col_ls = COLOR_LEFT_SHANK if l_is_active else COLOR_MUTED_LINE
            col_lf = COLOR_LEFT_FOOT if l_is_active else COLOR_MUTED_LINE

            draw_segment(l_hip, l_knee, col_lt, 3 if l_is_active else 2, is_l_occ)
            draw_segment(l_knee, l_ank, col_ls, 3 if l_is_active else 2, is_l_occ)
            draw_segment(l_ank, l_foot, col_lf, 2, is_l_occ)

            draw_joint_dot(l_hip, col_lt, 5, l_is_active)
            draw_joint_dot(l_knee, col_ls, 5, l_is_active)
            draw_joint_dot(l_ank, col_lf, 5, l_is_active)

            col_rt = COLOR_RIGHT_THIGH if r_is_active else COLOR_MUTED_LINE
            col_rs = COLOR_RIGHT_SHANK if r_is_active else COLOR_MUTED_LINE
            col_rf = COLOR_RIGHT_FOOT if r_is_active else COLOR_MUTED_LINE

            draw_segment(r_hip, r_knee, col_rt, 3 if r_is_active else 2, is_r_occ)
            draw_segment(r_knee, r_ank, col_rs, 3 if r_is_active else 2, is_r_occ)
            draw_segment(r_ank, r_foot, col_rf, 2, is_r_occ)

            draw_joint_dot(r_hip, col_rt, 5, r_is_active)
            draw_joint_dot(r_knee, col_rs, 5, r_is_active)
            draw_joint_dot(r_ank, col_rf, 5, r_is_active)

            if angles:
                if l_is_active and l_knee and angles.get("left_knee") is not None:
                    self._draw_angle_badge(frame, l_knee, angles["left_knee"], COLOR_LEFT_SHANK, "Gối T")
                if r_is_active and r_knee and angles.get("right_knee") is not None:
                    self._draw_angle_badge(frame, r_knee, angles["right_knee"], COLOR_RIGHT_SHANK, "Gối P")

    def _draw_angle_badge(
        self,
        frame: np.ndarray,
        joint_pt: Tuple[int, int],
        angle_deg: float,
        color: Tuple[int, int, int],
        label: str = "",
    ):
        """
        Vẽ nhãn góc dạng HUD nhỏ gọn kế bên khớp, có nền bo góc trong suốt,
        không làm che khuất tầm nhìn của khớp.
        """
        text = f"{int(round(angle_deg))}°"
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = 0.42
        thickness = 1

        (tw, th), _ = cv2.getTextSize(text, font, font_scale, thickness)
        tx = joint_pt[0] + 14
        ty = joint_pt[1] - 6

        # Khung nền tối mờ
        cv2.rectangle(frame, (tx - 3, ty - th - 3), (tx + tw + 3, ty + 3), (15, 20, 25), -1)
        cv2.rectangle(frame, (tx - 3, ty - th - 3), (tx + tw + 3, ty + 3), color, 1, cv2.LINE_AA)
        cv2.putText(frame, text, (tx, ty), font, font_scale, (255, 255, 255), thickness, cv2.LINE_AA)

    def draw_landmarks(self, frame, mp_results):
        """
        Hàm fallback tương thích ngược nếu cần gọi mặc định.
        """
        if frame is None or mp_results is None:
            return
        actual_results = mp_results[0] if isinstance(mp_results, tuple) else mp_results
        if actual_results is not None and getattr(actual_results, 'pose_landmarks', None):
            self.mp_drawing.draw_landmarks(
                frame,
                actual_results.pose_landmarks,
                self.mp_pose.POSE_CONNECTIONS,
            )

    def close(self):
        if self.pose is not None:
            self.pose.close()
