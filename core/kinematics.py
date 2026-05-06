import numpy as np


def get_point_3d(landmarks, idx):
    lm = landmarks[idx.value if hasattr(idx, "value") else idx]
    return np.array([lm.x, lm.y, lm.z], dtype=np.float32)


def calc_angle_3d(a, b, c):
    """
    Tính góc ABC, với B là đỉnh góc.
    Trả về đơn vị độ.
    """
    ba = a - b
    bc = c - b

    norm_ba = np.linalg.norm(ba)
    norm_bc = np.linalg.norm(bc)

    if norm_ba < 1e-6 or norm_bc < 1e-6:
        return None

    cos_angle = np.dot(ba, bc) / (norm_ba * norm_bc)
    cos_angle = np.clip(cos_angle, -1.0, 1.0)
    return float(np.degrees(np.arccos(cos_angle)))


def get_landmark_source(results):
    """
    Ưu tiên dùng world landmarks nếu có.
    Nếu không có thì fallback sang pose landmarks.
    """
    if not results.pose_landmarks:
        return None

    if results.pose_world_landmarks:
        return results.pose_world_landmarks.landmark

    return results.pose_landmarks.landmark


def compute_knee_angles(results, mp_pose):
    if not results.pose_landmarks:
        return None, None

    landmarks = get_landmark_source(results)
    if landmarks is None:
        return None, None

    left_hip = get_point_3d(landmarks, mp_pose.PoseLandmark.LEFT_HIP)
    left_knee = get_point_3d(landmarks, mp_pose.PoseLandmark.LEFT_KNEE)
    left_ankle = get_point_3d(landmarks, mp_pose.PoseLandmark.LEFT_ANKLE)

    right_hip = get_point_3d(landmarks, mp_pose.PoseLandmark.RIGHT_HIP)
    right_knee = get_point_3d(landmarks, mp_pose.PoseLandmark.RIGHT_KNEE)
    right_ankle = get_point_3d(landmarks, mp_pose.PoseLandmark.RIGHT_ANKLE)

    left_knee_angle = calc_angle_3d(left_hip, left_knee, left_ankle)
    right_knee_angle = calc_angle_3d(right_hip, right_knee, right_ankle)

    return left_knee_angle, right_knee_angle


def compute_hip_angles(results, mp_pose):
    if not results.pose_landmarks:
        return None, None

    landmarks = get_landmark_source(results)
    if landmarks is None:
        return None, None

    left_shoulder = get_point_3d(landmarks, mp_pose.PoseLandmark.LEFT_SHOULDER)
    left_hip = get_point_3d(landmarks, mp_pose.PoseLandmark.LEFT_HIP)
    left_knee = get_point_3d(landmarks, mp_pose.PoseLandmark.LEFT_KNEE)

    right_shoulder = get_point_3d(landmarks, mp_pose.PoseLandmark.RIGHT_SHOULDER)
    right_hip = get_point_3d(landmarks, mp_pose.PoseLandmark.RIGHT_HIP)
    right_knee = get_point_3d(landmarks, mp_pose.PoseLandmark.RIGHT_KNEE)

    left_hip_angle = calc_angle_3d(left_shoulder, left_hip, left_knee)
    right_hip_angle = calc_angle_3d(right_shoulder, right_hip, right_knee)

    return left_hip_angle, right_hip_angle


def compute_ankle_angles(results, mp_pose):
    if not results.pose_landmarks:
        return None, None

    landmarks = get_landmark_source(results)
    if landmarks is None:
        return None, None

    left_knee = get_point_3d(landmarks, mp_pose.PoseLandmark.LEFT_KNEE)
    left_ankle = get_point_3d(landmarks, mp_pose.PoseLandmark.LEFT_ANKLE)
    left_foot = get_point_3d(landmarks, mp_pose.PoseLandmark.LEFT_FOOT_INDEX)

    right_knee = get_point_3d(landmarks, mp_pose.PoseLandmark.RIGHT_KNEE)
    right_ankle = get_point_3d(landmarks, mp_pose.PoseLandmark.RIGHT_ANKLE)
    right_foot = get_point_3d(landmarks, mp_pose.PoseLandmark.RIGHT_FOOT_INDEX)

    left_ankle_angle = calc_angle_3d(left_knee, left_ankle, left_foot)
    right_ankle_angle = calc_angle_3d(right_knee, right_ankle, right_foot)

    return left_ankle_angle, right_ankle_angle


def update_angle_history(time_deque, value_deque, current_time, angle_value):
    """
    Thêm góc mới vào lịch sử nếu giá trị hợp lệ.
    """
    if angle_value is not None:
        time_deque.append(current_time)
        value_deque.append(angle_value)


def trim_time_series(time_deque, value_deque, max_age_seconds):
    """
    Chỉ giữ dữ liệu trong cửa sổ thời gian gần nhất.
    """
    while len(time_deque) > 0 and (time_deque[-1] - time_deque[0]) > max_age_seconds:
        time_deque.popleft()
        value_deque.popleft()


def compute_rom_from_window(angle_values):
    """
    ROM = max - min trong cửa sổ hiện tại.
    """
    if len(angle_values) < 5:
        return 0.0
    return float(max(angle_values) - min(angle_values))
def compute_ankle_x_signal(results, mp_pose):
    """
    Lấy tín hiệu x của cổ chân trái/phải để phục vụ phân tích gait theo thời gian.
    Ưu tiên world landmarks nếu có.
    """
    if not results.pose_landmarks:
        return None, None

    landmarks = get_landmark_source(results)
    if landmarks is None:
        return None, None

    left_ankle = get_point_3d(landmarks, mp_pose.PoseLandmark.LEFT_ANKLE)
    right_ankle = get_point_3d(landmarks, mp_pose.PoseLandmark.RIGHT_ANKLE)

    return float(left_ankle[0]), float(right_ankle[0])