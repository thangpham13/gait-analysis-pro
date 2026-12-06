import config


def get_visibility(landmarks, idx):
    """
    Lấy giá trị visibility của landmark.
    """
    try:
        lm = landmarks[idx.value if hasattr(idx, "value") else idx]
        return getattr(lm, "visibility", 1.0)
    except Exception:
        return 0.0


def compute_lower_body_quality_score(landmarks, mp_pose, active_leg="both"):
    """
    Tính quality score cho nửa thân dưới dựa trên visibility của các landmark.
    Hỗ trợ xét theo active_leg ("left", "right", "both") để tránh việc chân này bị che khuất
    làm giảm oan điểm chất lượng của chân kia.
    """
    if active_leg == "left":
        points = [
            mp_pose.PoseLandmark.LEFT_HIP,
            mp_pose.PoseLandmark.LEFT_KNEE,
            mp_pose.PoseLandmark.LEFT_ANKLE,
            mp_pose.PoseLandmark.LEFT_FOOT_INDEX,
        ]
    elif active_leg == "right":
        points = [
            mp_pose.PoseLandmark.RIGHT_HIP,
            mp_pose.PoseLandmark.RIGHT_KNEE,
            mp_pose.PoseLandmark.RIGHT_ANKLE,
            mp_pose.PoseLandmark.RIGHT_FOOT_INDEX,
        ]
    else:
        points = [
            mp_pose.PoseLandmark.LEFT_HIP,
            mp_pose.PoseLandmark.RIGHT_HIP,
            mp_pose.PoseLandmark.LEFT_KNEE,
            mp_pose.PoseLandmark.RIGHT_KNEE,
            mp_pose.PoseLandmark.LEFT_ANKLE,
            mp_pose.PoseLandmark.RIGHT_ANKLE,
            mp_pose.PoseLandmark.LEFT_FOOT_INDEX,
            mp_pose.PoseLandmark.RIGHT_FOOT_INDEX,
        ]

    visibilities = [get_visibility(landmarks, p) for p in points]
    if not visibilities:
        return 0.0

    return sum(visibilities) / len(visibilities)


def landmarks_valid_for_metrics(landmarks, mp_pose, active_leg="both"):
    """
    Kiểm tra các điểm xương khớp chính có đủ điều kiện để tính toán góc không.
    Có cơ chế dung sai khi chân bị che khuất tạm thời (occlusion-aware tolerance)
    thay vì bắt buộc cả 2 chân phải nhìn rõ 100% trong mọi khung hình.
    """
    if active_leg == "left":
        pts = [
            mp_pose.PoseLandmark.LEFT_HIP,
            mp_pose.PoseLandmark.LEFT_KNEE,
            mp_pose.PoseLandmark.LEFT_ANKLE,
        ]
        vis = [get_visibility(landmarks, p) for p in pts]
        # Chân trái chỉ cần visibility trung bình >= 0.20 để cho phép thuật toán bù khuất hoạt động
        return (sum(vis) / len(vis)) >= 0.25 and min(vis) >= 0.12

    elif active_leg == "right":
        pts = [
            mp_pose.PoseLandmark.RIGHT_HIP,
            mp_pose.PoseLandmark.RIGHT_KNEE,
            mp_pose.PoseLandmark.RIGHT_ANKLE,
        ]
        vis = [get_visibility(landmarks, p) for p in pts]
        return (sum(vis) / len(vis)) >= 0.25 and min(vis) >= 0.12

    else:
        # Chế độ cả hai chân ("both"):
        # Trong góc nhìn nghiêng (sagittal), khi một chân bước vượt qua chân kia,
        # chân phía xa chắc chắn sẽ bị che khuất trong 5-10 frames.
        # Điều kiện: Hông được nhận diện, và ít nhất một chân rõ ràng (>= 0.40),
        # chân còn lại có tín hiệu theo dõi (>= 0.15) hoặc đang trong cửa sổ bù khuất.
        l_vis = [
            get_visibility(landmarks, mp_pose.PoseLandmark.LEFT_HIP),
            get_visibility(landmarks, mp_pose.PoseLandmark.LEFT_KNEE),
            get_visibility(landmarks, mp_pose.PoseLandmark.LEFT_ANKLE),
        ]
        r_vis = [
            get_visibility(landmarks, mp_pose.PoseLandmark.RIGHT_HIP),
            get_visibility(landmarks, mp_pose.PoseLandmark.RIGHT_KNEE),
            get_visibility(landmarks, mp_pose.PoseLandmark.RIGHT_ANKLE),
        ]
        
        l_mean = sum(l_vis) / len(l_vis)
        r_mean = sum(r_vis) / len(r_vis)

        # Hợp lệ nếu một chân nhìn rõ và chân kia không bị mất tích hoàn toàn
        return (max(l_mean, r_mean) >= 0.35) and (min(l_mean, r_mean) >= 0.12)


def is_valid_human_pose(landmarks, mp_pose, active_leg="both") -> bool:
    """
    Xác thực dáng người chuẩn xác (Anatomical Human Body Validation).
    Ngăn chặn việc nhận diện nhầm các vật thể không phải người (ghế, rèm cửa, đồ vật, sàn nhà).
    Đồng thời đủ linh hoạt để không bị từ chối khi góc quay chỉ lấy nửa dưới thân hoặc khi bước đi.
    """
    if landmarks is None or len(landmarks) < 33:
        return False

    try:
        l_sh = landmarks[mp_pose.PoseLandmark.LEFT_SHOULDER.value]
        r_sh = landmarks[mp_pose.PoseLandmark.RIGHT_SHOULDER.value]
        l_hip = landmarks[mp_pose.PoseLandmark.LEFT_HIP.value]
        r_hip = landmarks[mp_pose.PoseLandmark.RIGHT_HIP.value]
        l_knee = landmarks[mp_pose.PoseLandmark.LEFT_KNEE.value]
        r_knee = landmarks[mp_pose.PoseLandmark.RIGHT_KNEE.value]
        l_ankle = landmarks[mp_pose.PoseLandmark.LEFT_ANKLE.value]
        r_ankle = landmarks[mp_pose.PoseLandmark.RIGHT_ANKLE.value]

        v_l_sh = getattr(l_sh, 'visibility', 0.0)
        v_r_sh = getattr(r_sh, 'visibility', 0.0)
        v_l_hip = getattr(l_hip, 'visibility', 0.0)
        v_r_hip = getattr(r_hip, 'visibility', 0.0)
        v_l_knee = getattr(l_knee, 'visibility', 0.0)
        v_r_knee = getattr(r_knee, 'visibility', 0.0)
        v_l_ank = getattr(l_ankle, 'visibility', 0.0)
        v_r_ank = getattr(r_ankle, 'visibility', 0.0)

        # 1. Ít nhất 1 bên hông phải được nhận diện (đảm bảo có trọng tâm cơ thể)
        max_hip_vis = max(v_l_hip, v_r_hip)
        if max_hip_vis < 0.25:
            return False

        # 2. Nếu thân trên (vai) có trong khung hình (vis >= 0.30), kiểm tra trục đứng: Vai phải ở trên Hông
        max_sh_vis = max(v_l_sh, v_r_sh)
        if max_sh_vis >= 0.30:
            # Lấy y-coordinate của vai (ưu tiên bên nào rõ hơn)
            if v_l_sh >= 0.25 and v_r_sh >= 0.25:
                avg_sh_y = (l_sh.y + r_sh.y) / 2.0
            elif v_l_sh >= 0.25:
                avg_sh_y = l_sh.y
            else:
                avg_sh_y = r_sh.y
            avg_hip_y = (l_hip.y + r_hip.y) / 2.0
            if avg_sh_y >= avg_hip_y:
                return False

        # 3. Kiểm tra cấu trúc chân người theo chiều dọc
        # Hông phải nằm phía trên Cổ chân và Đầu gối
        left_valid = (
            v_l_hip >= 0.25 and (v_l_knee >= 0.20 or v_l_ank >= 0.20) and
            (l_hip.y < l_ankle.y if v_l_ank >= 0.20 else l_hip.y < l_knee.y)
        )
        right_valid = (
            v_r_hip >= 0.25 and (v_r_knee >= 0.20 or v_r_ank >= 0.20) and
            (r_hip.y < r_ankle.y if v_r_ank >= 0.20 else r_hip.y < r_knee.y)
        )

        if active_leg == "left":
            if not left_valid:
                return False
        elif active_leg == "right":
            if not right_valid:
                return False
        else:
            # Chế độ cả 2 chân: ít nhất 1 chân tuân thủ dáng cơ thể người
            if not (left_valid or right_valid):
                return False

        # 4. Chiều dài tối thiểu từ hông đến mắt cá chân phải đạt ít nhất 8% chiều cao khung hình
        hip_y = min(l_hip.y if v_l_hip >= 0.25 else 1.0, r_hip.y if v_r_hip >= 0.25 else 1.0)
        ank_y = max(l_ankle.y if v_l_ank >= 0.20 else 0.0, r_ankle.y if v_r_ank >= 0.20 else 0.0)
        if (ank_y - hip_y) < 0.08:
            return False

        return True

    except Exception:
        return False


def is_frame_valid_for_logging(landmarks, mp_pose, active_leg="both"):
    """
    Điều kiện đánh giá khung hình hợp lệ để tính toán và ghi log.
    """
    if not is_valid_human_pose(landmarks, mp_pose, active_leg):
        return False, 0.0

    metrics_ok = landmarks_valid_for_metrics(landmarks, mp_pose, active_leg)
    quality_score = compute_lower_body_quality_score(landmarks, mp_pose, active_leg)

    min_score = getattr(config, "MIN_QUALITY_SCORE_FOR_LOG", 0.30)
    if min_score > 0.35:
        min_score = 0.30

    return metrics_ok and (quality_score >= min_score), quality_score
