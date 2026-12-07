import base64
import json
import time
import cv2
import numpy as np
import sys
import os
import copy

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse

# --- IMPORT TỪ MODULE MEDIAPIPE CỦA BẠN ---
from core.pose_estimator import PoseEstimator
from core.kinematics import (
    GaitKinematicsTracker,
    compute_knee_angles,
    compute_hip_angles,
    compute_ankle_angles
)
from core.quality_control import is_frame_valid_for_logging, is_valid_human_pose

# --- IMPORT TỪ MODULE MARKER CỦA BẠN ---
from marker_processor3 import (
    MarkerTracker, 
    AngleSmoother, 
    angle_three_points, 
    GaitPhaseDetector,
    LegMetricsTracker,
    DEFAULT_CONFIG,
    ALL_MARKERS,
    draw_skeleton,    # Để vẽ đường nối giữa các điểm
    draw_markers,     # Để vẽ vòng tròn marker
    draw_angle_arc,   # Để vẽ cung hiển thị độ
    DRAW_COLORS       # Màu sắc cho 3 marker
)

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# =====================================================================
# 1. ENGINE MEDIAPIPE (OCCLUSION-RESILIENT GAIT TRACKING)
# =====================================================================
class MediaPipeWebEngine:
    def __init__(self):
        self.pose_estimator = PoseEstimator()
        self.tracker = GaitKinematicsTracker()

    def process(self, frame, active_leg="both", timestamp=None):
        """timestamp: thời điểm CAMERA CHỤP khung (giây). Nếu không có thì dùng giờ lúc
        backend nhận khung (như trước) — giờ này lệch theo độ trễ mạng/xử lý, mà bộ lọc
        One Euro lại phụ thuộc khoảng thời gian giữa các khung."""
        h, w, _ = frame.shape
        aspect_ratio = (w / h) if h > 0 else 1.0
        now = float(timestamp) if timestamp is not None else time.time()

        results = self.pose_estimator.process_frame(frame)
        
        has_human_pose = False
        measurement_valid = False
        quality_score = 0.0

        if results and results.pose_landmarks:
            # 1. BẮT BUỘC XÁC THỰC DÁNG NGƯỜI CHUẨN XÁC
            # Loại bỏ hoàn toàn việc nhận dạng nhầm đồ vật (ghế, rèm cửa, tranh, quần áo...)
            has_human_pose = is_valid_human_pose(
                results.pose_landmarks.landmark,
                self.pose_estimator.mp_pose,
                active_leg=active_leg,
            )

        if has_human_pose:
            measurement_valid, quality_score = is_frame_valid_for_logging(
                results.pose_landmarks.landmark,
                self.pose_estimator.mp_pose,
                active_leg=active_leg,
            )

            # 2. XỬ LÝ ĐỘNG HỌC CƠ SINH HỌC & BẢO TOÀN CHIỀU DÀI XƯƠNG
            # Lọc One Euro trên tọa độ điểm (Point-level) + Bù khuất góc nghiêng (Sagittal Occlusion)
            tracker_res = self.tracker.update(
                results, self.pose_estimator.mp_pose, timestamp=now, aspect_ratio=aspect_ratio
            )
            angles = tracker_res["angles"]
            clean_landmarks = tracker_res["landmarks"]
            occlusion = tracker_res["occlusion"]

            # 3. VẼ KHUNG XƯƠNG DÁNG ĐI Y KHOA TỐI GIẢN (MINIMALIST CLINICAL SKELETON)
            # Chỉ vẽ trục thân, khung chậu và chi dưới trên tọa độ đã làm mượt (0 rung giật, 0 trễ)
            self.pose_estimator.draw_clinical_gait_skeleton(
                frame,
                clean_landmarks,
                active_leg=active_leg,
                angles=angles,
                occlusion=occlusion
            )
        else:
            # Không phải dáng người (đồ vật trong phòng) -> Reset và không xuất góc giả
            self.tracker.reset()
            angles = {
                "left_knee": None, "right_knee": None,
                "left_hip": None, "right_hip": None,
                "left_ankle": None, "right_ankle": None,
            }

        left_knee_angle = angles["left_knee"]
        right_knee_angle = angles["right_knee"]
        left_hip_angle = angles["left_hip"]
        right_hip_angle = angles["right_hip"]
        left_ankle_angle = angles["left_ankle"]
        right_ankle_angle = angles["right_ankle"]

        # Phát hiện pha bước đi theo góc gập đầu gối
        phase_l = "swing" if (left_knee_angle is not None and left_knee_angle < 155) else "stance"
        phase_r = "swing" if (right_knee_angle is not None and right_knee_angle < 155) else "stance"

        # Nén JPEG chất lượng 60% để gửi realtime mượt mà, giảm latency truyền
        _, buffer = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 60])
        base64_img = base64.b64encode(buffer).decode('utf-8')

        return {
            "type": "result",
            "timestamp": time.time(),
            "quality_score": round(quality_score, 2) if measurement_valid else 0,
            "image": base64_img,
            "gait_phase": { "left": phase_l, "right": phase_r }, 
            "joint_angles": {
                "left_knee": left_knee_angle,
                "right_knee": right_knee_angle,
                "left_hip": left_hip_angle,
                "right_hip": right_hip_angle,
                "left_ankle": left_ankle_angle,
                "right_ankle": right_ankle_angle
            }
        }


from pydantic import BaseModel
from typing import Dict, Any, List, Optional

def get_marker_config():
    cfg = copy.deepcopy(DEFAULT_CONFIG)
    if os.path.exists("gait_config_3marker.json"):
        try:
            with open("gait_config_3marker.json", "r", encoding="utf-8") as f:
                saved = json.load(f)
                if "hsv_ranges" in saved:
                    cfg["hsv_ranges"].update(saved["hsv_ranges"])
                if "min_marker_area" in saved:
                    cfg["min_marker_area"] = saved["min_marker_area"]
        except Exception as e:
            print("Lỗi đọc cấu hình gait_config_3marker.json:", e)
    return cfg

# =====================================================================
# 2. ENGINE PHYSICAL MARKER (KALMAN FILTER + ANATOMICAL CONSTRAINT)
# =====================================================================
class MarkerWebEngine:
    def __init__(self):
        self.reload_config()
        self.angle_smoother = AngleSmoother(
            window_size=self.cfg.get("angle_smoothing_window", 7), 
            alpha=self.cfg.get("angle_smoothing_alpha", 0.25)
        )
        self.metrics_left = LegMetricsTracker("left")
        self.metrics_right = LegMetricsTracker("right")
        self.trial_duration_s = 0.0
        self.start_time = None  # đặt ở khung đầu tiên, cùng "đồng hồ" với timestamp của khung

    def reload_config(self):
        self.cfg = get_marker_config()
        self.trackers = {name: MarkerTracker(name, self.cfg) for name in ALL_MARKERS}
        print("🎯 Đã nạp cấu hình màu marker:", list(self.cfg.get("hsv_ranges", {}).keys()))

    def process(self, frame, active_leg, timestamp=None):
        # timestamp: thời điểm camera chụp khung (giây); không có thì dùng giờ backend nhận khung.
        now = float(timestamp) if timestamp is not None else time.time()
        if self.start_time is None or now < self.start_time:
            # now < start_time: giao diện vừa đổi từ "không gửi" sang "có gửi" capture_ts
            # (2 đồng hồ khác nhau) -> bắt đầu đếm lại từ khung này.
            self.start_time = now
        self.trial_duration_s = now - self.start_time
        
        blurred = cv2.GaussianBlur(frame, (5, 5), 0)
        hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)

        centers = {}
        confs = []
        det_flags = {} # Lưu trạng thái marker nào phát hiện được
        
        for name, tracker in self.trackers.items():
            pos, conf, is_det = tracker.update(hsv)
            centers[name] = pos
            confs.append(conf)
            det_flags[name] = is_det

        avg_conf = float(np.mean(confs)) if confs else 0.0
        
        hip = centers.get("red")
        knee = centers.get("yellow")
        ankle = centers.get("blue")

        # Ràng buộc hình học dáng chân người thực tế (Anatomical Leg Constraints):
        # Loại bỏ hoàn toàn việc bắt nhầm các đồ vật màu đỏ, vàng, xanh trong phòng
        is_valid_leg = False
        if hip is not None and knee is not None and ankle is not None:
            h_frame, _, _ = frame.shape
            # 1. Trục đứng: Hông trên Gối ít nhất 10px, Gối trên Cổ chân ít nhất 10px
            vert_ok = (hip[1] < knee[1] - 10) and (knee[1] < ankle[1] - 10)
            # 2. Chiều dài chân tối thiểu đạt 15% khung hình
            total_h = ankle[1] - hip[1]
            height_ok = total_h >= (h_frame * 0.15)
            # 3. Tỷ lệ chiều dài đùi (Hip-Knee) và cẳng chân (Knee-Ankle) tương đương nhau (0.45 - 2.2)
            thigh = np.hypot(knee[0] - hip[0], knee[1] - hip[1])
            shank = np.hypot(ankle[0] - knee[0], ankle[1] - knee[1])
            ratio_ok = (shank > 1e-4) and (0.45 <= (thigh / shank) <= 2.2)
            # 4. Độ nghiêng ngang không vượt quá mức cho phép của chân người
            total_w = abs(ankle[0] - hip[0])
            width_ok = total_w <= total_h * 1.5

            is_valid_leg = vert_ok and height_ok and ratio_ok and width_ok

        raw_centers = centers.copy()
        raw_det_flags = det_flags.copy()

        if not is_valid_leg:
            # Không phải dáng chân người (vật thể ngẫu nhiên trong phòng) -> Bỏ qua tính toán góc
            hip, knee, ankle = None, None, None

        # Tính góc thô và làm mượt bằng IQR + EMA
        knee_angle_raw = angle_three_points(hip, knee, ankle) if is_valid_leg else None
        knee_angle = self.angle_smoother.update(knee_angle_raw) if knee_angle_raw is not None else None
        
        # Lấy trạng thái pha bước đi
        phase = GaitPhaseDetector.detect(knee_angle) if knee_angle is not None else "unknown"

        # Cập nhật số liệu nhịp độ
        metrics_trk = self.metrics_left if active_leg == "left" else self.metrics_right
        metrics = metrics_trk.update(knee_angle, phase, avg_conf if is_valid_leg else 0.0, self.trial_duration_s)

        # Trả đúng góc theo chân đang được phân tích
        left_knee, right_knee = None, None
        phase_left, phase_right = "unknown", "unknown"
        if active_leg == "left":
            left_knee = knee_angle
            phase_left = phase
        else:
            right_knee = knee_angle
            phase_right = phase

        # ==========================================
        # VẼ VÒNG TRÒN VÀ KHUNG XƯƠNG MARKER VÀO FRAME
        # (Không vẽ chữ che khuất khớp)
        # ==========================================
        if is_valid_leg:
            draw_skeleton(frame, centers)
            draw_markers(frame, centers, det_flags)
            if knee_angle is not None:
                draw_angle_arc(frame, knee, hip, ankle, knee_angle, DRAW_COLORS["yellow"])
        else:
            # Vẫn hiển thị các marker đã tìm thấy để người dùng dễ căn chỉnh
            draw_markers(frame, raw_centers, raw_det_flags)

        # Nén ảnh đã vẽ thành Base64
        _, buffer = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 65])
        base64_img = base64.b64encode(buffer).decode('utf-8')

        return {
            "type": "result",
            "timestamp": time.time(),
            "quality_score": metrics.get("quality_score", 0),
            "image": base64_img,
            "gait_phase": { "left": phase_left, "right": phase_right },
            "joint_angles": {
                "left_knee": left_knee,
                "right_knee": right_knee,
                "left_hip": None,
                "right_hip": None,
                "left_ankle": None,
                "right_ankle": None
            }
        }


# =====================================================================
# 3. ENGINE CALIBRATION & REST APIS (HIỆU CHỈNH MÀU THÔNG MINH)
# =====================================================================
class CalibrationEngine:
    @staticmethod
    def process(frame, hsv_lower, hsv_upper):
        blurred = cv2.GaussianBlur(frame, (5, 5), 0)
        hsv = cv2.cvtColor(blurred, cv2.COLOR_BGR2HSV)
        
        lower = np.array(hsv_lower, dtype=np.uint8)
        upper = np.array(hsv_upper, dtype=np.uint8)
        
        mask = cv2.inRange(hsv, lower, upper)
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        
        # Cắt nền thành màu đen
        masked_frame = cv2.bitwise_and(frame, frame, mask=mask)
        
        _, buffer = cv2.imencode('.jpg', masked_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
        base64_str = base64.b64encode(buffer).decode('utf-8')
        
        return {
            "type": "calibration_frame",
            "image": base64_str
        }

# --- REST APIS CHO CALIBRATION MÀU TRÊN WEB ---
class SaveCalibrationRequest(BaseModel):
    hsv_ranges: Dict[str, Any]
    min_marker_area: Optional[int] = 150

class SampleColorRequest(BaseModel):
    image: str
    x: int
    y: int
    marker: str # "red", "yellow", "blue"

class PreviewMaskRequest(BaseModel):
    image: str
    hsv_ranges: List[Any]

@app.get("/api/calibration/current")
def get_current_calibration():
    cfg = get_marker_config()
    return {
        "status": "success",
        "hsv_ranges": cfg.get("hsv_ranges"),
        "min_marker_area": cfg.get("min_marker_area", 150)
    }

@app.post("/api/calibration/save")
def save_calibration(req: SaveCalibrationRequest):
    cfg = get_marker_config()
    cfg["hsv_ranges"] = req.hsv_ranges
    if req.min_marker_area is not None:
        cfg["min_marker_area"] = req.min_marker_area
    with open("gait_config_3marker.json", "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
    return {"status": "success", "message": "Đã lưu cấu hình màu marker thành công!"}

@app.post("/api/calibration/sample")
def sample_marker_color(req: SampleColorRequest):
    try:
        img_bytes = base64.b64decode(req.image)
        np_arr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        h, w, _ = frame.shape
        
        # Lấy vùng cửa sổ 15x15 xung quanh điểm nhấp chuột
        x1 = max(0, req.x - 7)
        y1 = max(0, req.y - 7)
        x2 = min(w, req.x + 8)
        y2 = min(h, req.y + 8)
        
        patch = frame[y1:y2, x1:x2]
        if patch.size == 0:
            return {"status": "error", "message": "Tọa độ nằm ngoài khung hình"}
            
        patch_blurred = cv2.GaussianBlur(patch, (3, 3), 0)
        patch_hsv = cv2.cvtColor(patch_blurred, cv2.COLOR_BGR2HSV)
        
        h_vals = patch_hsv[:, :, 0].flatten()
        s_vals = patch_hsv[:, :, 1].flatten()
        v_vals = patch_hsv[:, :, 2].flatten()
        
        med_h = int(np.median(h_vals))
        med_s = int(np.median(s_vals))
        med_v = int(np.median(v_vals))
        
        # Xây dựng dải màu HSV tối ưu thích nghi theo màu sắc thực tế
        if req.marker == "red":
            s_low = max(50, med_s - 45)
            v_low = max(50, med_v - 50)
            if med_h < 25 or med_h > 155:
                hsv_ranges = [
                    [[0, s_low, v_low], [14, 255, 255]],
                    [[166, s_low, v_low], [180, 255, 255]]
                ]
            else:
                hsv_ranges = [
                    [[max(0, med_h - 10), s_low, v_low], [min(180, med_h + 10), 255, 255]]
                ]
        elif req.marker == "yellow":
            s_low = max(50, med_s - 45)
            v_low = max(50, med_v - 50)
            h_low = max(14, med_h - 8)
            h_high = min(42, med_h + 8)
            hsv_ranges = [[[h_low, s_low, v_low], [h_high, 255, 255]]]
        else: # blue
            s_low = max(50, med_s - 45)
            v_low = max(40, med_v - 50)
            h_low = max(85, med_h - 14)
            h_high = min(140, med_h + 14)
            hsv_ranges = [[[h_low, s_low, v_low], [h_high, 255, 255]]]

        # Tạo mask preview tách nền đen
        full_hsv = cv2.cvtColor(cv2.GaussianBlur(frame, (5, 5), 0), cv2.COLOR_BGR2HSV)
        mask = None
        for lo, hi in hsv_ranges:
            m = cv2.inRange(full_hsv, np.array(lo, np.uint8), np.array(hi, np.uint8))
            mask = m if mask is None else cv2.bitwise_or(mask, m)
            
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        
        vis = cv2.bitwise_and(frame, frame, mask=mask)
        _, buf = cv2.imencode('.jpg', vis, [int(cv2.IMWRITE_JPEG_QUALITY), 65])
        preview_b64 = base64.b64encode(buf).decode('utf-8')
        
        return {
            "status": "success",
            "marker": req.marker,
            "sampled_hsv": [med_h, med_s, med_v],
            "hsv_ranges": hsv_ranges,
            "preview_mask": preview_b64
        }
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/calibration/preview")
def preview_hsv_mask(req: PreviewMaskRequest):
    try:
        img_bytes = base64.b64decode(req.image)
        np_arr = np.frombuffer(img_bytes, np.uint8)
        frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
        full_hsv = cv2.cvtColor(cv2.GaussianBlur(frame, (5, 5), 0), cv2.COLOR_BGR2HSV)
        mask = None
        for lo, hi in req.hsv_ranges:
            m = cv2.inRange(full_hsv, np.array(lo, np.uint8), np.array(hi, np.uint8))
            mask = m if mask is None else cv2.bitwise_or(mask, m)
            
        kernel = np.ones((5, 5), np.uint8)
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
        mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, kernel)
        
        vis = cv2.bitwise_and(frame, frame, mask=mask)
        _, buf = cv2.imencode('.jpg', vis, [int(cv2.IMWRITE_JPEG_QUALITY), 65])
        return {"status": "success", "preview_mask": base64.b64encode(buf).decode('utf-8')}
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.post("/api/calibration/reset")
def reset_calibration():
    if os.path.exists("gait_config_3marker.json"):
        os.remove("gait_config_3marker.json")
    return {"status": "success", "hsv_ranges": DEFAULT_CONFIG["hsv_ranges"]}


# =====================================================================
# 4. ENGINE OPENSCAD & DỤNG CỤ CHỈNH HÌNH 3D (3D ORTHOTICS)
# =====================================================================
from services.orthotics_service import (
    get_openscad_status,
    generate_orthotic_design,
    OUTPUT_DIR,
)

class GenerateOrthoticsRequest(BaseModel):
    model_type: str  # "afo", "insole", "knee_limiter"
    patient_id: str
    params: Dict[str, Any]

@app.get("/api/orthotics/status")
def orthotics_status():
    return get_openscad_status()

@app.post("/api/orthotics/generate")
def orthotics_generate(req: GenerateOrthoticsRequest):
    try:
        res = generate_orthotic_design(req.model_type, req.patient_id, req.params)
        return res
    except Exception as e:
        return {"status": "error", "message": str(e)}

@app.get("/api/orthotics/download/{filename}")
def orthotics_download(filename: str):
    file_path = os.path.join(OUTPUT_DIR, filename)
    if os.path.exists(file_path):
        media_type = "application/sla" if filename.endswith(".stl") else "text/plain"
        return FileResponse(file_path, filename=filename, media_type=media_type)
    return {"status": "error", "message": "File không tồn tại"}


# =====================================================================
# WEBSOCKET ROUTER CHÍNH
# =====================================================================
@app.websocket("/ws/gait")
async def websocket_endpoint(websocket: WebSocket):
    await websocket.accept()
    print("🚀 React UI đã kết nối Web Socket!")
    
    mp_engine = MediaPipeWebEngine()
    marker_engine = MarkerWebEngine()

    try:
        while True:
            data = await websocket.receive_text()
            payload = json.loads(data)
            
            mode = payload.get('method', 'mediapipe')
            
            img_data = base64.b64decode(payload['image'])
            np_arr = np.frombuffer(img_data, np.uint8)
            frame = cv2.imdecode(np_arr, cv2.IMREAD_COLOR)
            
            response = {}

            # Tuỳ chọn: giao diện gửi kèm thời điểm chụp khung, đơn vị GIÂY
            # (vd JS: performance.now() / 1000 lấy ngay lúc chụp). Không gửi thì giữ cách cũ.
            capture_ts = payload.get('capture_ts')
            try:
                capture_ts = float(capture_ts) if capture_ts is not None else None
            except (TypeError, ValueError):
                capture_ts = None

            try:
                if mode == 'mediapipe':
                    active_leg = payload.get('leg', 'both')
                    response = mp_engine.process(frame, active_leg, timestamp=capture_ts)

                elif mode == 'marker':
                    active_leg = payload.get('leg', 'right')
                    response = marker_engine.process(frame, active_leg, timestamp=capture_ts)
                    
                elif mode == 'calibration':
                    low = payload.get('hsv_lower', [0, 0, 0])
                    hi = payload.get('hsv_upper', [180, 255, 255])
                    response = CalibrationEngine.process(frame, low, hi)
            except Exception as e:
                print(f"⚠️ Lỗi xử lý frame ({mode}):", e)
                _, buffer = cv2.imencode('.jpg', frame, [int(cv2.IMWRITE_JPEG_QUALITY), 65])
                response = {
                    "type": "result",
                    "timestamp": time.time(),
                    "quality_score": 0,
                    "image": base64.b64encode(buffer).decode('utf-8'),
                    "gait_phase": { "left": "stance", "right": "stance" },
                    "joint_angles": {
                        "left_knee": None, "right_knee": None,
                        "left_hip": None, "right_hip": None,
                        "left_ankle": None, "right_ankle": None
                    }
                }

            await websocket.send_json(response)

    except WebSocketDisconnect:
        print("🛑 React UI đã ngắt kết nối.")
    except Exception as e:
        print("🛑 WebSocket lỗi ngoại lệ:", e)
