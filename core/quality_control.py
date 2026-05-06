import config


def get_visibility(landmarks, idx):
    lm = landmarks[idx.value if hasattr(idx, "value") else idx]
    return getattr(lm, "visibility", 1.0)


def compute_lower_body_quality_score(landmarks, mp_pose):
    """
    Tính quality score cho nửa thân dưới dựa trên visibility
    của các landmark quan trọng.
    Trả về giá trị từ 0.0 đến 1.0.
    """
    required_points = [
        mp_pose.PoseLandmark.LEFT_HIP,
        mp_pose.PoseLandmark.RIGHT_HIP,
        mp_pose.PoseLandmark.LEFT_KNEE,
        mp_pose.PoseLandmark.RIGHT_KNEE,
        mp_pose.PoseLandmark.LEFT_ANKLE,
        mp_pose.PoseLandmark.RIGHT_ANKLE,
        mp_pose.PoseLandmark.LEFT_FOOT_INDEX,
        mp_pose.PoseLandmark.RIGHT_FOOT_INDEX,
    ]

    visibilities = [get_visibility(landmarks, p) for p in required_points]
    if not visibilities:
        return 0.0

    return sum(visibilities) / len(visibilities)


def landmarks_valid_for_metrics(landmarks, mp_pose):
    """
    Kiểm tra các điểm xương khớp chính có đủ rõ để tính toán không.
    """
    joint_points = [
        mp_pose.PoseLandmark.LEFT_HIP,
        mp_pose.PoseLandmark.RIGHT_HIP,
        mp_pose.PoseLandmark.LEFT_KNEE,
        mp_pose.PoseLandmark.RIGHT_KNEE,
        mp_pose.PoseLandmark.LEFT_ANKLE,
        mp_pose.PoseLandmark.RIGHT_ANKLE,
    ]

    foot_points = [
        mp_pose.PoseLandmark.LEFT_FOOT_INDEX,
        mp_pose.PoseLandmark.RIGHT_FOOT_INDEX,
    ]

    joint_vis = [get_visibility(landmarks, p) for p in joint_points]
    foot_vis = [get_visibility(landmarks, p) for p in foot_points]

    joints_ok = min(joint_vis) >= config.MIN_VALID_VISIBILITY_FOR_METRICS
    feet_ok = min(foot_vis) >= config.MIN_VALID_VISIBILITY_FOR_FEET

    return joints_ok and feet_ok


def is_frame_valid_for_logging(landmarks, mp_pose):
    """
    Điều kiện cuối cùng để cho phép ghi log.
    """
    metrics_ok = landmarks_valid_for_metrics(landmarks, mp_pose)
    quality_score = compute_lower_body_quality_score(landmarks, mp_pose)

    return metrics_ok and (quality_score >= config.MIN_QUALITY_SCORE_FOR_LOG), quality_score