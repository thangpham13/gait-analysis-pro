from core.kinematics import (
    compute_knee_angles,
    compute_hip_angles,
    compute_ankle_angles,
    compute_ankle_x_signal,
    AngleSmoother,
    ROMWindow
)


class AnalysisService:
    """
    Service xử lý phân tích gait mỗi frame.
    """

    def __init__(self):
        # -------------------------
        # Angle Smoothers
        # -------------------------
        self.left_knee_smoother = AngleSmoother(5)
        self.right_knee_smoother = AngleSmoother(5)

        self.left_hip_smoother = AngleSmoother(5)
        self.right_hip_smoother = AngleSmoother(5)

        self.left_ankle_smoother = AngleSmoother(5)
        self.right_ankle_smoother = AngleSmoother(5)

        # -------------------------
        # ROM Windows (5 giây)
        # -------------------------
        self.left_knee_rom = ROMWindow(5.0)
        self.right_knee_rom = ROMWindow(5.0)

        self.left_hip_rom = ROMWindow(5.0)
        self.right_hip_rom = ROMWindow(5.0)

        self.left_ankle_rom = ROMWindow(5.0)
        self.right_ankle_rom = ROMWindow(5.0)

    # =====================================================
    # ---------------- MAIN PROCESS FRAME -----------------
    # =====================================================

    def process_frame(self, frame, results, mp_pose):
        """
        Xử lý 1 frame:
        - Tính góc
        - Smooth
        - Update ROM
        - Trả kết quả
        """

        if frame is None:
            return None

        h, w, _ = frame.shape

        # ----------------------------------
        # Compute raw angles
        # ----------------------------------

        left_knee, right_knee = compute_knee_angles(
            results, mp_pose, w, h
        )

        left_hip, right_hip = compute_hip_angles(
            results, mp_pose, w, h
        )

        left_ankle, right_ankle = compute_ankle_angles(
            results, mp_pose, w, h
        )

        # ----------------------------------
        # Smooth angles
        # ----------------------------------

        left_knee = self.left_knee_smoother.update(left_knee)
        right_knee = self.right_knee_smoother.update(right_knee)

        left_hip = self.left_hip_smoother.update(left_hip)
        right_hip = self.right_hip_smoother.update(right_hip)

        left_ankle = self.left_ankle_smoother.update(left_ankle)
        right_ankle = self.right_ankle_smoother.update(right_ankle)

        # ----------------------------------
        # Update ROM windows
        # ----------------------------------

        self.left_knee_rom.update(left_knee)
        self.right_knee_rom.update(right_knee)

        self.left_hip_rom.update(left_hip)
        self.right_hip_rom.update(right_hip)

        self.left_ankle_rom.update(left_ankle)
        self.right_ankle_rom.update(right_ankle)

        # ----------------------------------
        # Compute ROM
        # ----------------------------------

        results_dict = {
            "angles": {
                "left_knee": left_knee,
                "right_knee": right_knee,
                "left_hip": left_hip,
                "right_hip": right_hip,
                "left_ankle": left_ankle,
                "right_ankle": right_ankle,
            },
            "rom": {
                "left_knee": self.left_knee_rom.compute_rom(),
                "right_knee": self.right_knee_rom.compute_rom(),
                "left_hip": self.left_hip_rom.compute_rom(),
                "right_hip": self.right_hip_rom.compute_rom(),
                "left_ankle": self.left_ankle_rom.compute_rom(),
                "right_ankle": self.right_ankle_rom.compute_rom(),
            }
        }

        return results_dict