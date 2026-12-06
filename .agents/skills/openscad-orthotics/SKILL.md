---
name: openscad-orthotics
description: >-
  Quy chuẩn thiết kế mô hình 3D tham số (Parametric CAD) dụng cụ chỉnh hình chi dưới
  (AFO nẹp cổ bàn chân, đế lót giày chỉnh hình, nẹp giới hạn góc gối) bằng OpenSCAD từ số đo camera và xuất file in 3D (STL).
---

# OpenSCAD Orthotics & Prosthetics (O&P) Skill

Skill này hướng dẫn quy trình trích xuất tham số nhân trắc học từ động học dáng đi (Kinematics), tự động sinh mã nguồn OpenSCAD và biên dịch thành tệp mô hình 3D chuẩn in ấn (STL/3MF).

---

## 1. Bản đồ Tham số Nhân trắc học (Mapping Parameters)

Các giá trị lấy từ module `kinematics.py` sau khi đã hiệu chuẩn:

| Tên biến Python | Đơn vị | Ý nghĩa trong OpenSCAD |
| :--- | :--- | :--- |
| `shank_len_cm` | cm $\to$ mm ($\times 10$) | Chiều cao thân nẹp AFO hoặc chiều dài nẹp cẳng chân |
| `foot_len_cm` | cm $\to$ mm ($\times 10$) | Chiều dài đế nẹp bàn chân (Footplate) |
| `thigh_len_cm` | cm $\to$ mm ($\times 10$) | Chiều dài thanh nẹp khớp gối |
| `ankle_dorsi_offset` | độ (degrees) | Góc nắn chỉnh cố định khớp cổ chân (thường $90^\circ$ hoặc gập mu nhẹ $5^\circ$) |
| `leg_diff_mm` | mm | Độ dày lớp đệm nâng đế giày cho chân ngắn hơn |

---

## 2. Kịch bản Tham số Mẫu cho Nẹp AFO (Parametric AFO Template)

Một tệp mã nguồn OpenSCAD cho nẹp Ankle-Foot Orthosis cơ bản:

```scad
// ==========================================
// PARAMETRIC ANKLE-FOOT ORTHOSIS (AFO)
// ==========================================

// --- Tham số từ Gait Analysis ---
shank_height = 360;    // Chiều cao cẳng chân (mm)
foot_length  = 240;    // Chiều dài bàn chân (mm)
calf_radius  = 48;     // Bán kính bắp chân (mm)
wall_thick   = 3.5;    // Độ dày thành nẹp (mm)
ankle_angle  = 5;      // Góc gập mu nắn chỉnh (độ)

$fn = 80;

module calf_cuff() {
    difference() {
        // Vỏ ngoài
        cylinder(h=shank_height, r=calf_radius + wall_thick);
        // Lòng trong rỗng ôm vừa chân
        cylinder(h=shank_height + 2, r=calf_radius);
        // Cắt hở 120 độ mặt trước để luồn chân vào
        rotate([0, 0, -60])
            translate([0, 0, -1])
            cube([calf_radius * 3, calf_radius * 3, shank_height + 4]);
    }
}

module foot_plate() {
    translate([0, foot_length / 2, wall_thick / 2])
        rotate([ankle_angle, 0, 0])
        difference() {
            cube([calf_radius * 1.6, foot_length, wall_thick], center=true);
            // Vát cong ngón chân
            translate([0, foot_length / 2, 0])
                cylinder(h=wall_thick + 2, r=calf_radius * 0.4, center=true);
        }
}

module afo_assembly() {
    union() {
        calf_cuff();
        // Khớp nối cẳng chân - bàn chân tăng cứng
        translate([0, 0, 0])
            cube([calf_radius * 1.2, calf_radius * 0.8, 15], center=true);
        foot_plate();
    }
}

afo_assembly();
```

---

## 3. Lệnh Biên dịch Headless từ Python (CLI Command)

OpenSCAD hỗ trợ truyền tham số trực tiếp qua cờ `-D`:

```bash
openscad -o "output.stl" \
  -D "shank_height=380" \
  -D "foot_length=250" \
  -D "ankle_angle=5" \
  "templates/afo_base.scad"
```

### Hàm Python thực thi an toàn:
```python
import subprocess
import os

def render_scad_to_stl(scad_file: str, stl_file: str, params: dict):
    cmd = ["openscad", "-o", stl_file]
    for k, v in params.items():
        cmd.extend(["-D", f"{k}={v}"])
    cmd.append(scad_file)
    
    result = subprocess.run(cmd, capture_output=True, text=True)
    if result.returncode != 0:
        raise RuntimeError(f"OpenSCAD Render Error: {result.stderr}")
    return stl_file
```

---

## 4. Tích hợp Hiển thị 3D lên React Web

Sau khi xuất file `.stl`:
- Dùng component Three.js (`STLLoader` từ `three-stdlib`) để render xoay 360 độ trực tiếp trên tab "Chỉnh hình / 3D Orthotics" của React.
- Cung cấp nút tải về `.stl` để gửi trực tiếp tới máy in 3D FDM/SLA (in bằng nhựa TPU hoặc Nylon PACF).
