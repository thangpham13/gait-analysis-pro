---
name: clinical-reporting
description: >-
  Quy chuẩn thiết kế và sinh báo cáo dáng đi y khoa (Clinical Gait Report) 1 trang chuẩn bệnh viện,
  biểu đồ chu kỳ dáng đi 0-100%, bảo mật che mờ mặt bệnh nhân (Anonymization) và tích hợp EMR.
---

# Clinical Gait Reporting & Medical Compliance Skill

Skill này quy chuẩn hóa định dạng báo cáo y khoa, bảo mật hình ảnh người bệnh và tiêu chuẩn xuất dữ liệu phục hồi chức năng.

---

## 1. Bố cục Chuẩn Báo cáo Dáng đi Lâm sàng 1 Trang (A4 Single-Page Report)

Một bản báo cáo gửi bác sĩ chuyên khoa Chấn thương chỉnh hình hoặc Phục hồi chức năng phải gói gọn trong 1 trang A4, gồm 4 phần:

### Phần 1: Tiêu đề & Thông tin Hành chính (Header)
- Logo bệnh viện / phòng khám.
- Tên bệnh nhân, Mã hồ sơ (PID), Giới tính, Tuổi, Chẩn đoán lâm sàng (ví dụ: *Đột quỵ bán cầu não phải di chứng liệt nửa người T*).
- Ngày đo, Giờ đo, Bác sĩ chỉ định / Kỹ thuật viên thực hiện.

### Phần 2: Bảng Chỉ số Không - Thời gian Tóm tắt (Spatio-Temporal Summary Table)
Hiển thị dạng bảng so sánh đối đầu kèm màu sắc cảnh báo:
- **Xanh lục**: Bình thường.
- **Vàng**: Lệch mức nhẹ ($\pm 1\text{SD}$).
- **Đỏ**: Bất thường nghiêm trọng.

| Chỉ số | Chân Trái | Chân Phải | Dải Bình thường | Đánh giá |
| :--- | :--- | :--- | :--- | :--- |
| **Cadence** | 88 bước/phút | 88 bước/phút | 100 - 120 | Chậm |
| **Gait Speed** | 0.72 m/s | 0.72 m/s | 1.2 - 1.4 m/s | Nguy cơ ngã |
| **Stance Time (%)** | 68% | 52% | 58% - 62% | Chân P yếu lực |
| **Double Support (%)** | 32% | 32% | 20% - 24% | Thăng bằng kém |
| **Max Knee Flexion** | $42^\circ$ | $62^\circ$ | $60^\circ - 65^\circ$ | Hạn chế gập gối T |
| **Asymmetry Index (GAI)** | **24.5%** | — | $< 5\%$ | Bất đối xứng cao |

### Phần 3: Biểu đồ Góc Khớp Chuẩn hóa 0 - 100% Gait Cycle
- Vẽ 3 biểu đồ đường nhỏ gọn (Háng, Gối, Cổ chân).
- Trục hoành: % Chu kỳ dáng đi (0% Initial Contact $\to$ 100% Next IC).
- Vùng xám nhạt: Dải chuẩn người bình thường ($\pm 1\text{SD}$).
- Đường nét liền màu xanh: Chân Trái.
- Đường nét đứt màu cam: Chân Phải.

### Phần 4: Đánh giá & Khuyến nghị Điều trị (Impression & Recommendations)
- Đoạn tóm tắt tự động từ dữ liệu: *"Dáng đi liệt nửa người bên trái điển hình với thời gian tựa chân lành kéo dài, suy giảm biên độ gập gối pha vung bên liệt ($42^\circ$)."*
- Khuyến nghị: *"Chỉ định tập luyện tăng cường gập gối chủ động, xem xét hỗ trợ nẹp cổ bàn chân (AFO) nâng mũi chân $5^\circ$."*
- Chữ ký bác sĩ chuyên khoa.

---

## 2. Bảo mật Danh tính Bệnh nhân (Face Anonymization)

Theo luật khám chữa bệnh và bảo mật dữ liệu y tế (HIPAA / GDPR), hình ảnh trích xuất video bắt buộc phải làm mờ khuôn mặt người bệnh trước khi xuất báo cáo hoặc lưu trữ:

```python
import cv2

def anonymize_patient_face(frame, mp_landmarks, mp_pose):
    """
    Tự động xác định vùng mặt từ landmark mũi/tai của MediaPipe và làm mờ Gaussian.
    """
    h, w, _ = frame.shape
    try:
        nose = mp_landmarks[mp_pose.PoseLandmark.NOSE.value]
        l_ear = mp_landmarks[mp_pose.PoseLandmark.LEFT_EAR.value]
        r_ear = mp_landmarks[mp_pose.PoseLandmark.RIGHT_EAR.value]
        
        # Bounding box vùng mặt
        face_center_x = int(nose.x * w)
        face_center_y = int(nose.y * h)
        face_radius = int(abs(l_ear.x - r_ear.x) * w * 1.2)
        face_radius = max(25, face_radius)
        
        x1 = max(0, face_center_x - face_radius)
        y1 = max(0, face_center_y - face_radius)
        x2 = min(w, face_center_x + face_radius)
        y2 = min(h, face_center_y + face_radius)
        
        face_roi = frame[y1:y2, x1:x2]
        blurred_roi = cv2.GaussianBlur(face_roi, (51, 51), 30)
        frame[y1:y2, x1:x2] = blurred_roi
    except Exception:
        pass
    return frame
```
