
from pathlib import Path

# =========================
# Paths
# =========================
PROJECT_ROOT = Path(__file__).resolve().parent
DATA_DIR = PROJECT_ROOT / "data"
RAW_DIR = DATA_DIR / "raw"
PROCESSED_DIR = DATA_DIR / "processed"
REPORTS_DIR = DATA_DIR / "reports"

# =========================
# Camera
# =========================
CAMERA_INDEX = 1
FRAME_WIDTH = 1280
FRAME_HEIGHT = 720
DISPLAY_WIDTH = 1600
DISPLAY_HEIGHT = 900
WINDOW_NAME = "Gait Analysis Project"

# =========================
# MediaPipe
# =========================
POSE_STATIC_IMAGE_MODE = False
POSE_MODEL_COMPLEXITY = 1          # Model Complexity 1: Tối ưu cho thời gian thực (real-time 30-40 FPS, latency ~20ms trên CPU)
POSE_SMOOTH_LANDMARKS = True       # MediaPipe landmark smoothing nội bộ
POSE_ENABLE_SEGMENTATION = False
POSE_MIN_DETECTION_CONFIDENCE = 0.65 # Tăng lên 0.65 để chỉ phát hiện khi chắc chắn là dáng người
POSE_MIN_TRACKING_CONFIDENCE = 0.65  # Tăng lên 0.65 để bám dính chính xác người, không nhận nhầm vật thể

# =========================
# Quality thresholds
# =========================
VISIBILITY_THRESHOLD = 0.5
MIN_VALID_VISIBILITY_FOR_LOG = 0.5

# =========================
# Realtime processing
# =========================
MAX_HISTORY_SIGNAL = 300
MAX_HISTORY_ANGLE = 120
SMOOTH_WINDOW = 5
PEAK_MIN_INTERVAL = 0.4
LOG_INTERVAL = 0.5
ROM_WINDOW_SECONDS = 3.0
# =========================
# Logging / Session
# =========================
SESSION_PREFIX = "session"
FRAME_LOG_FILENAME = "frame_metrics.csv"
SUMMARY_LOG_FILENAME = "session_summary.csv"
# =========================
# Quality control
# =========================
MIN_VALID_VISIBILITY_FOR_METRICS = 0.5
MIN_VALID_VISIBILITY_FOR_FEET = 0.4
MIN_QUALITY_SCORE_FOR_LOG = 0.5
SPEED_WINDOW_SECONDS = 5.0  # cửa sổ thời gian để tính tốc độ bước