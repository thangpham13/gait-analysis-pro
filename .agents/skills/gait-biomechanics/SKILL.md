---
name: gait-biomechanics
description: >-
  Chuyên sâu về tính toán cơ sinh học dáng đi lâm sàng (Clinical Gait Analysis):
  Phân kỳ 8 pha chu kỳ dáng đi chuẩn Rancho Los Amigos / Perry, các thông số không - thời gian
  (Cadence, Stride length, Step width, Double Support Time), chỉ số bất đối xứng (GAI) và dải chuẩn góc khớp.
---

# Clinical Gait Biomechanics Skill

Skill này cung cấp các tiêu chuẩn, công thức toán học và quy tắc lâm sàng chuẩn quốc tế để xây dựng hệ thống phân tích dáng đi y khoa.

---

## 1. Phân kỳ 8 Pha Chu kỳ Dáng đi (Gait Cycle Phases - Rancho Los Amigos)

Một chu kỳ dáng đi (Gait Cycle - GC) tính từ lúc gót một chân chạm đất (0%) đến khi chính gót chân đó chạm đất lần tiếp theo (100%).

| STT | Tên Pha (Phase) | Tỷ lệ % GC | Trạng thái Chân | Dấu hiệu Nhận diện Góc / Chuyển động |
| :--- | :--- | :--- | :--- | :--- |
| **1** | **Initial Contact (IC)** | 0% | Stance | Gót chạm đất (Heel Strike). Gối hơi gập ($0^\circ - 5^\circ$), cổ chân gập mu nhẹ ($0^\circ$). |
| **2** | **Loading Response (LR)** | 0% - 12% | Stance (Double Support) | Tiếp nhận tải trọng. Gối gập hấp thụ sốc ($15^\circ - 20^\circ$), bàn chân tiếp xúc mặt đất. |
| **3** | **Mid Stance (MSt)** | 12% - 31% | Stance (Single Support) | Thân người chuyển dịch qua chân đỡ. Gối duỗi thẳng dần, cẳng chân lăn về phía trước. |
| **4** | **Terminal Stance (TSt)** | 31% - 50% | Stance (Single Support) | Gót chân nâng lên khỏi sàn. Háng duỗi tối đa ($-10^\circ$ đến $-15^\circ$), cổ chân gập lòng. |
| **5** | **Pre-Swing (PSw)** | 50% - 62% | Stance (Double Support) | Ngón chân rời sàn (Toe-off). Chân bên kia bắt đầu chạm đất. Gối gập nhanh lên $\approx 40^\circ$. |
| **6** | **Initial Swing (ISw)** | 62% - 75% | Swing | Nhấc chân khỏi sàn. Gối gập tối đa ($\approx 60^\circ$) để bàn chân không quệt sàn. |
| **7** | **Mid Swing (MSw)** | 75% - 87% | Swing | Cẳng chân vung qua chân đối diện. Cổ chân gập mu về $0^\circ$ giữ ngón chân không chạm đất. |
| **8** | **Terminal Swing (TSw)**| 87% - 100%| Swing | Chuẩn bị chạm gót. Gối duỗi hoàn toàn ($0^\circ$), chuẩn bị cho chu kỳ tiếp theo. |

---

## 2. Công thức Tính Thông số Không - Thời gian (Spatio-Temporal Parameters)

### 2.1. Nhịp bước (Cadence)
$$ \text{Cadence (steps/min)} = \frac{\text{Số bước chân}}{\text{Tổng thời gian (giây)}} \times 60 $$
- Giá trị bình thường: $100 - 120\text{ bước/phút}$.

### 2.2. Tốc độ dáng đi (Gait Speed)
$$ \text{Gait Speed (m/s)} = \frac{\text{Tổng quãng đường (m)}}{\text{Tổng thời gian (s)}} $$
- Giá trị bình thường người trưởng thành: $1.2 - 1.4\text{ m/s}$. Nguy cơ suy giảm chức năng nếu $< 0.8\text{ m/s}$.

### 2.3. Thời gian Hai chân Tiếp đất (Double Support Time - DST)
Là tổng thời gian cả 2 chân cùng chạm đất trong một chu kỳ (Pha Loading Response + Pre-Swing):
$$ \text{DST (\%)} = \frac{T_{\text{LoadingResponse}} + T_{\text{PreSwing}}}{T_{\text{TotalGaitCycle}}} \times 100\% $$
- Giá trị bình thường: $\approx 20\% - 24\%$ chu kỳ dáng đi.
- **Ý nghĩa lâm sàng**: Bệnh nhân đột quỵ, thoái hóa khớp gối hoặc người già sợ ngã có $\text{DST} > 30\% - 40\%$ (dấu hiệu giảm thăng bằng trầm trọng).

### 2.4. Chỉ số Bất đối xứng Dáng đi (Gait Asymmetry Index - GAI / Robinson Index)
$$ \text{GAI (\%)} = \frac{|X_{\text{Trái}} - X_{\text{Phải}}|}{0.5 \times (X_{\text{Trái}} + X_{\text{Phải}})} \times 100\% $$
(Trong đó $X$ có thể là Chiều dài bước Step Length, Thời gian pha tựa Stance Time, hoặc Góc gập gối tối đa Peak Knee Flexion).
- Giá trị bình thường: $\text{GAI} < 5\%$.
- Bệnh lý (Liệt nửa người do tai biến): $\text{GAI} > 15\% - 30\%$.

---

## 3. Dải Biên độ Vận động Khớp Bình thường (Sagittal Plane Normative ROM)

Khi hiển thị biểu đồ chuẩn hóa 0 - 100% Gait Cycle, vẽ dải chuẩn ($\pm 1\text{SD}$):

- **Khớp Háng (Hip Flexion/Extension)**:
  - Gập tối đa (Max Flexion): $+30^\circ$ (ở cuối pha Terminal Swing & Initial Contact).
  - Duỗi tối đa (Max Extension): $-10^\circ$ (ở pha Terminal Stance).
- **Khớp Gối (Knee Flexion/Extension)**:
  - Tiếp đất (IC): $0^\circ - 5^\circ$.
  - Hấp thụ lực (LR): $15^\circ - 20^\circ$.
  - Duỗi giữa pha đỡ (MSt): $0^\circ - 5^\circ$.
  - Gập tối đa pha vung (Peak Swing Flexion): $60^\circ - 65^\circ$.
- **Khớp Cổ chân (Ankle Dorsiflexion / Plantarflexion)**:
  - Gập mu (Dorsiflexion) tối đa: $+10^\circ$ (Terminal Stance).
  - Gập lòng (Plantarflexion) tối đa: $-15^\circ$ đến $-20^\circ$ (Pre-Swing / Toe-off).
