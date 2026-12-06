"""
orthotics_service.py - DỊCH VỤ THIẾT KẾ DỤNG CỤ CHỈNH HÌNH 3D & TÍCH HỢP OPENSCAD
══════════════════════════════════════════════════════════════════════════════════
1. Tự động phát hiện và gọi trình biên dịch OpenSCAD Headless (CLI).
2. Sinh mã nguồn tham số hóa (.scad) cho:
   - Nẹp cổ bàn chân cá nhân hóa (Custom Ankle-Foot Orthosis - AFO).
   - Đế lót giày chỉnh hình & bù chiều dài chi (Orthotic Insole / Heel Lift).
   - Khóa cơ khí giới hạn góc gập gối (Knee ROM Limiter).
3. Tích hợp bộ sinh lưới 3D STL (Mesh Generator) chuẩn Manifold in 3D FDM/SLA.
4. Trả về cấu trúc đa giác 3D (Vertices & Normals) để hiển thị mượt mà trên WebGL.
══════════════════════════════════════════════════════════════════════════════════
"""

import os
import sys
import subprocess
import shutil
import math
import struct
from typing import Dict, Any, List, Optional, Tuple


def find_openscad_binary() -> Optional[str]:
    """
    Tìm kiếm đường dẫn thực thi của OpenSCAD trên hệ thống (Windows, Linux, macOS).
    """
    # 1. Kiểm tra trong PATH
    which_path = shutil.which("openscad") or shutil.which("openscad.exe")
    if which_path:
        return which_path

    # 2. Kiểm tra các thư mục cài đặt tiêu chuẩn trên Windows
    standard_paths = [
        r"C:\Program Files\OpenSCAD\openscad.exe",
        r"C:\Program Files (x86)\OpenSCAD\openscad.exe",
        os.path.expanduser(r"~\AppData\Local\Programs\OpenSCAD\openscad.exe"),
    ]
    for p in standard_paths:
        if os.path.exists(p):
            return p

    return None


def get_openscad_status() -> Dict[str, Any]:
    """
    Kiểm tra trạng thái cài đặt của OpenSCAD.
    """
    bin_path = find_openscad_binary()
    if bin_path:
        version = "Unknown"
        try:
            res = subprocess.run([bin_path, "-v"], capture_output=True, text=True, timeout=5)
            version = (res.stderr or res.stdout).strip()
        except Exception:
            version = "OpenSCAD Installed"
        return {
            "installed": True,
            "path": bin_path,
            "version": version,
            "message": "Đã kết nối thành công OpenSCAD CLI",
        }
    else:
        return {
            "installed": False,
            "path": None,
            "version": None,
            "message": "OpenSCAD chưa có trong PATH. Hệ thống sử dụng Bộ dựng hình 3D Tương thích tích hợp sẵn.",
        }


# ══════════════════════════════════════════════════════════════════════════════════
# 1. SINH MÃ NGUỒN THAM SỐ OPENSCAD (.SCAD)
# ══════════════════════════════════════════════════════════════════════════════════

def generate_afo_scad(
    shank_h_mm: float = 340.0,
    foot_l_mm: float = 230.0,
    calf_r_mm: float = 46.0,
    ankle_angle_deg: float = 5.0,
    wall_th_mm: float = 3.5,
    side: str = "left",
) -> str:
    """
    Tạo kịch bản OpenSCAD cho nẹp nắn chỉnh cổ bàn chân (AFO).
    """
    mirror_x = 1 if side.lower() == "left" else -1
    return f"""// ═════════════════════════════════════════════════════════════════
// CLINICAL GAIT ANALYSIS - PARAMETRIC ANKLE-FOOT ORTHOSIS (AFO)
// Tự động sinh từ dữ liệu đo Dáng đi (Bệnh nhân: Bên {side.upper()})
// ═════════════════════════════════════════════════════════════════

// --- THAM SỐ GIẢI PHẪU TỪ GAIT ANALYSIS ---
shank_height = {shank_h_mm:.1f};     // Chiều cao cẳng chân (mm)
foot_length  = {foot_l_mm:.1f};     // Chiều dài bàn chân (mm)
calf_radius  = {calf_r_mm:.1f};      // Bán kính bắp chân (mm)
ankle_angle  = {ankle_angle_deg:.1f};      // Góc nắn chỉnh gập mu bàn chân (độ)
wall_thick   = {wall_th_mm:.1f};       // Độ dày vỏ nẹp (mm)
side_factor  = {mirror_x};         // Chân Trái (1) hoặc Chân Phải (-1)

$fn = 80;

module calf_cuff() {{
    difference() {{
        // Vỏ ngoài ôm bắp chân
        cylinder(h=shank_height, r1=calf_radius * 0.85 + wall_thick, r2=calf_radius + wall_thick);
        // Lòng trong rỗng
        translate([0, 0, -1])
            cylinder(h=shank_height + 2, r1=calf_radius * 0.85, r2=calf_radius);
        // Cắt mở 120 độ mặt trước để người bệnh xỏ chân vào dễ dàng
        rotate([0, 0, -60])
            translate([0, 0, -2])
            cube([calf_radius * 3, calf_radius * 3, shank_height + 4]);
    }}
}}

module ankle_strut() {{
    // Trụ trợ lực cổ chân chống gãy uốn
    translate([0, -calf_radius * 0.8, shank_height * 0.25])
        cube([wall_thick * 3, wall_thick * 2, shank_height * 0.5], center=true);
}}

module foot_plate() {{
    // Đế nâng đỡ bàn chân
    translate([0, foot_length * 0.45, wall_thick * 0.5])
        rotate([ankle_angle, 0, 0])
        difference() {{
            // Tấm đế
            cube([calf_radius * 1.5, foot_length, wall_thick], center=true);
            // Bo tròn mũi chân giải phẫu
            translate([0, foot_length * 0.5, 0])
                cylinder(h=wall_thick + 2, r=calf_radius * 0.35, center=true);
        }}
}}

module afo_assembly() {{
    union() {{
        calf_cuff();
        ankle_strut();
        foot_plate();
    }}
}}

scale([side_factor, 1, 1]) afo_assembly();
"""


def generate_insole_scad(
    foot_l_mm: float = 240.0,
    foot_w_mm: float = 85.0,
    arch_h_mm: float = 18.0,
    heel_lift_mm: float = 6.0,
    side: str = "left",
) -> str:
    """
    Tạo kịch bản OpenSCAD cho đế lót giày chỉnh hình & bù chiều cao chân.
    """
    mirror_x = 1 if side.lower() == "left" else -1
    return f"""// ═════════════════════════════════════════════════════════════════
// CLINICAL GAIT ANALYSIS - ORTHOTIC INSOLE & HEEL LIFT
// Lót giày nâng vòm & Bù chiều dài chi (Bên {side.upper()})
// ═════════════════════════════════════════════════════════════════

foot_length = {foot_l_mm:.1f};      // Chiều dài bàn chân (mm)
foot_width  = {foot_w_mm:.1f};       // Độ rộng ngang bàn chân (mm)
arch_height = {arch_h_mm:.1f};       // Chiều cao nâng vòm bàn chân (mm)
heel_lift   = {heel_lift_mm:.1f};        // Độ dày nâng gót bù chân ngắn (mm)
side_factor = {mirror_x};          // Chân Trái / Chân Phải

$fn = 60;

module insole_body() {{
    // Đế cơ bản
    hull() {{
        // Vùng gót (dày hơn do có heel lift)
        translate([0, -foot_length * 0.35, 0])
            cylinder(h=3.0 + heel_lift, r=foot_width * 0.38);
        // Vùng vòm trong
        translate([-foot_width * 0.15, 0, 0])
            cylinder(h=3.0 + arch_height, r=foot_width * 0.32);
        // Vùng ngón chân
        translate([0, foot_length * 0.38, 0])
            cylinder(h=2.5, r=foot_width * 0.42);
    }}
}}

scale([side_factor, 1, 1]) insole_body();
"""


def generate_knee_brace_scad(
    thigh_len_mm: float = 360.0,
    shank_len_mm: float = 340.0,
    max_flexion_deg: float = 60.0,
    stop_angle_deg: float = 15.0,
    side: str = "left",
) -> str:
    """
    Tạo kịch bản OpenSCAD cho nẹp giới hạn góc khớp gối sau phẫu thuật.
    """
    return f"""// ═════════════════════════════════════════════════════════════════
// CLINICAL GAIT ANALYSIS - KNEE RANGE-OF-MOTION (ROM) LIMITER
// Nẹp khóa góc gập duỗi gối sau phẫu thuật (Chân: {side.upper()})
// ═════════════════════════════════════════════════════════════════

thigh_len = {thigh_len_mm * 0.4:.1f};    // Chiều dài thanh đùi (mm)
shank_len = {shank_len_mm * 0.4:.1f};    // Chiều dài thanh cẳng chân (mm)
max_flex  = {max_flexion_deg:.1f};       // Góc gập gối tối đa cho phép
stop_ext  = {stop_angle_deg:.1f};        // Chốt chặn duỗi quá mức

$fn = 60;

module hinge_joint() {{
    difference() {{
        // Ổ đĩa bản lề
        cylinder(h=8, r=26, center=true);
        // Lỗ trục quay
        cylinder(h=10, r=4.5, center=true);
        // Rãnh trượt khống chế biên độ gập duỗi
        rotate([0, 0, stop_ext])
            rotate_extrude(angle=max_flex)
                translate([16, 0, 0])
                    circle(r=3.2);
    }}
}}

module upper_strut() {{
    translate([0, thigh_len * 0.5, 0])
        cube([14, thigh_len, 4], center=true);
}}

module lower_strut() {{
    translate([0, -shank_len * 0.5, 0])
        cube([14, shank_len, 4], center=true);
}}

union() {{
    hinge_joint();
    upper_strut();
    lower_strut();
}}
"""


# ══════════════════════════════════════════════════════════════════════════════════
# 2. BỘ DỰNG HÌNH 3D STL & MESH NATIVE (KHÔNG CẦN CÀI OPENSCAD VẪN CÓ 3D)
# ══════════════════════════════════════════════════════════════════════════════════

class STLMeshBuilder:
    """
    Tạo tệp lưới 3D STL nhị phân (Binary STL) và danh sách đỉnh/pháp tuyến
    để hiển thị tức thì trên WebGL mà không cần phụ thuộc thư viện ngoài.
    """

    def __init__(self):
        self.triangles: List[Tuple[Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float], Tuple[float, float, float]]] = []

    def add_triangle(self, p1, p2, p3):
        # Tính vector pháp tuyến (Normal)
        ux, uy, uz = p2[0] - p1[0], p2[1] - p1[1], p2[2] - p1[2]
        vx, vy, vz = p3[0] - p1[0], p3[1] - p1[1], p3[2] - p1[2]
        nx = uy * vz - uz * vy
        ny = uz * vx - ux * vz
        nz = ux * vy - uy * vx
        l = math.hypot(nx, ny, nz)
        if l > 1e-6:
            normal = (nx / l, ny / l, nz / l)
        else:
            normal = (0.0, 0.0, 1.0)
        self.triangles.append((normal, p1, p2, p3))

    def add_quad(self, p1, p2, p3, p4):
        self.add_triangle(p1, p2, p3)
        self.add_triangle(p1, p3, p4)

    def to_binary_stl(self) -> bytes:
        """Xuất chuỗi nhị phân chuẩn định dạng STL."""
        header = b"GaitAnalysis Clinical 3D Orthotics Model" + b" " * 41
        data = bytearray(header[:80])
        data.extend(struct.pack("<I", len(self.triangles)))
        for norm, p1, p2, p3 in self.triangles:
            data.extend(struct.pack("<3f", *norm))
            data.extend(struct.pack("<3f", *p1))
            data.extend(struct.pack("<3f", *p2))
            data.extend(struct.pack("<3f", *p3))
            data.extend(struct.pack("<H", 0))
        return bytes(data)

    def to_webgl_payload(self) -> Dict[str, Any]:
        """Xuất danh sách mảng phẳng để WebGL render trực tiếp."""
        positions: List[float] = []
        normals: List[float] = []
        for norm, p1, p2, p3 in self.triangles:
            for pt in (p1, p2, p3):
                positions.extend([round(pt[0], 2), round(pt[1], 2), round(pt[2], 2)])
                normals.extend([round(norm[0], 3), round(norm[1], 3), round(norm[2], 3)])
        return {
            "triangle_count": len(self.triangles),
            "positions": positions,
            "normals": normals,
        }


def build_afo_mesh(
    shank_h: float = 340.0,
    foot_l: float = 230.0,
    calf_r: float = 46.0,
    ankle_angle: float = 5.0,
    wall_th: float = 3.5,
    side: str = "left",
) -> STLMeshBuilder:
    """Dựng mô hình nẹp AFO cơ sinh học chuẩn dạng 3D khối."""
    builder = STLMeshBuilder()
    sign = 1.0 if side.lower() == "left" else -1.0

    # 1. Thân cẳng chân (Cuff ôm nửa sau cẳng chân)
    steps = 18
    z_steps = 10
    start_deg = -30.0
    end_deg = 210.0
    deg_step = (end_deg - start_deg) / steps

    for zi in range(z_steps):
        z1 = (zi / z_steps) * shank_h
        z2 = ((zi + 1) / z_steps) * shank_h
        r1_in = calf_r * 0.88 + (zi / z_steps) * (calf_r * 0.12)
        r1_out = r1_in + wall_th
        r2_in = calf_r * 0.88 + ((zi + 1) / z_steps) * (calf_r * 0.12)
        r2_out = r2_in + wall_th

        for i in range(steps):
            a1 = math.radians(start_deg + i * deg_step)
            a2 = math.radians(start_deg + (i + 1) * deg_step)

            # Mặt ngoài
            p1_o = (sign * r1_out * math.cos(a1), r1_out * math.sin(a1), z1)
            p2_o = (sign * r1_out * math.cos(a2), r1_out * math.sin(a2), z1)
            p3_o = (sign * r2_out * math.cos(a2), r2_out * math.sin(a2), z2)
            p4_o = (sign * r2_out * math.cos(a1), r2_out * math.sin(a1), z2)
            builder.add_quad(p1_o, p2_o, p3_o, p4_o)

            # Mặt trong
            p1_i = (sign * r1_in * math.cos(a1), r1_in * math.sin(a1), z1)
            p2_i = (sign * r1_in * math.cos(a2), r1_in * math.sin(a2), z1)
            p3_i = (sign * r2_in * math.cos(a2), r2_in * math.sin(a2), z2)
            p4_i = (sign * r2_in * math.cos(a1), r2_in * math.sin(a1), z2)
            builder.add_quad(p2_i, p1_i, p4_i, p3_i)

    # 2. Đế bàn chân (Footplate)
    fp_w = calf_r * 1.5
    fp_l = foot_l
    ang_rad = math.radians(ankle_angle)
    # 8 đỉnh của tấm đế bàn chân
    hw = fp_w * 0.5
    for (x1, x2, y1, y2, z1, z2) in [
        (-hw, hw, 0, fp_l, 0, wall_th),
    ]:
        def rot_y(x, y, z):
            # Xoay theo góc cổ chân nắn chỉnh
            ry = y * math.cos(ang_rad) - z * math.sin(ang_rad)
            rz = y * math.sin(ang_rad) + z * math.cos(ang_rad)
            return (sign * x, ry, rz)

        c1 = rot_y(x1, y1, z1)
        c2 = rot_y(x2, y1, z1)
        c3 = rot_y(x2, y2, z1)
        c4 = rot_y(x1, y2, z1)
        c5 = rot_y(x1, y1, z2)
        c6 = rot_y(x2, y1, z2)
        c7 = rot_y(x2, y2, z2)
        c8 = rot_y(x1, y2, z2)

        builder.add_quad(c1, c2, c3, c4)  # Đáy
        builder.add_quad(c8, c7, c6, c5)  # Mặt trên
        builder.add_quad(c1, c5, c6, c2)  # Sau
        builder.add_quad(c2, c6, c7, c3)  # Phải
        builder.add_quad(c3, c7, c8, c4)  # Trước
        builder.add_quad(c4, c8, c5, c1)  # Trái

    # 3. Gân trợ lực khớp cổ chân (Connecting Ankle Heel Bridge)
    b_w = wall_th * 3.0
    b_d = wall_th * 2.5
    b_h = shank_h * 0.25
    b_y = -calf_r * 0.75
    builder.add_quad(
        (-b_w, b_y, 0), (b_w, b_y, 0),
        (b_w, b_y + b_d, 0), (-b_w, b_y + b_d, 0)
    )
    builder.add_quad(
        (-b_w, b_y, b_h), (b_w, b_y, b_h),
        (b_w, b_y + b_d, b_h), (-b_w, b_y + b_d, b_h)
    )
    builder.add_quad(
        (-b_w, b_y, 0), (b_w, b_y, 0),
        (b_w, b_y, b_h), (-b_w, b_y, b_h)
    )
    builder.add_quad(
        (b_w, b_y, 0), (b_w, b_y + b_d, 0),
        (b_w, b_y + b_d, b_h), (b_w, b_y, b_h)
    )

    return builder


def build_insole_mesh(
    foot_l: float = 240.0,
    foot_w: float = 85.0,
    arch_h: float = 18.0,
    heel_lift: float = 6.0,
    side: str = "left",
) -> STLMeshBuilder:
    """Dựng mô hình lót giày nâng vòm & nâng gót 3D."""
    builder = STLMeshBuilder()
    sign = 1.0 if side.lower() == "left" else -1.0

    # Lưới điểm mô phỏng vòm bàn chân
    nx, ny = 12, 20
    grid_top = []
    grid_bot = []

    for iy in range(ny + 1):
        v = iy / ny
        y = (v - 0.35) * foot_l

        # Bán kính chiều rộng theo vị trí dọc bàn chân
        if v < 0.25:
            w = foot_w * 0.38  # Gót
            h_lift = heel_lift * (1.0 - v / 0.25)
        elif v < 0.65:
            w = foot_w * 0.32  # Eo bàn chân
            h_lift = 0.0
        else:
            w = foot_w * 0.45 * (1.0 - (v - 0.65) * 0.6)  # Búp ngón chân
            h_lift = 0.0

        row_top = []
        row_bot = []
        for ix in range(nx + 1):
            u = (ix / nx) * 2.0 - 1.0  # [-1, 1]
            x = sign * u * w

            # Tính độ cao vòm (Medial Longitudinal Arch)
            arch_effect = 0.0
            if (0.25 < v < 0.70) and (u * sign < 0):  # Vòm phía trong
                arch_factor = math.sin((v - 0.25) / 0.45 * math.pi)
                arch_effect = arch_h * arch_factor * abs(u)

            z_top = 3.0 + h_lift + arch_effect
            z_bot = 0.0

            row_top.append((x, y, z_top))
            row_bot.append((x, y, z_bot))

        grid_top.append(row_top)
        grid_bot.append(row_bot)

    # Nối các ô lưới thành tam giác
    for iy in range(ny):
        for ix in range(nx):
            t1 = grid_top[iy][ix]
            t2 = grid_top[iy][ix + 1]
            t3 = grid_top[iy + 1][ix + 1]
            t4 = grid_top[iy + 1][ix]
            builder.add_quad(t1, t2, t3, t4)

            b1 = grid_bot[iy][ix]
            b2 = grid_bot[iy][ix + 1]
            b3 = grid_bot[iy + 1][ix + 1]
            b4 = grid_bot[iy + 1][ix]
            builder.add_quad(b2, b1, b4, b3)

    # Khép viền xung quanh đế
    for iy in range(ny):
        # Cạnh trái
        builder.add_quad(
            grid_bot[iy][0], grid_top[iy][0],
            grid_top[iy + 1][0], grid_bot[iy + 1][0]
        )
        # Cạnh phải
        builder.add_quad(
            grid_top[iy][nx], grid_bot[iy][nx],
            grid_bot[iy + 1][nx], grid_top[iy + 1][nx]
        )

    return builder


def build_knee_brace_mesh(
    thigh_len: float = 360.0,
    shank_len: float = 340.0,
    max_flex: float = 60.0,
    stop_ext: float = 15.0,
    side: str = "left",
) -> STLMeshBuilder:
    """Dựng mô hình nẹp khóa bản lề góc gối."""
    builder = STLMeshBuilder()
    r_hinge = 26.0
    h_hinge = 8.0

    # Ổ đĩa tròn bản lề
    n_pts = 24
    for i in range(n_pts):
        a1 = math.radians(i * (360.0 / n_pts))
        a2 = math.radians((i + 1) * (360.0 / n_pts))
        p1_b = (r_hinge * math.cos(a1), r_hinge * math.sin(a1), -h_hinge * 0.5)
        p2_b = (r_hinge * math.cos(a2), r_hinge * math.sin(a2), -h_hinge * 0.5)
        p1_t = (r_hinge * math.cos(a1), r_hinge * math.sin(a1), h_hinge * 0.5)
        p2_t = (r_hinge * math.cos(a2), r_hinge * math.sin(a2), h_hinge * 0.5)

        builder.add_triangle((0, 0, h_hinge * 0.5), p1_t, p2_t)
        builder.add_triangle((0, 0, -h_hinge * 0.5), p2_b, p1_b)
        builder.add_quad(p1_b, p2_b, p2_t, p1_t)

    # Thanh đùi phía trên
    th_l = thigh_len * 0.35
    w_strut = 14.0
    th_strut = 4.0
    builder.add_quad(
        (-w_strut * 0.5, 0, -th_strut * 0.5), (w_strut * 0.5, 0, -th_strut * 0.5),
        (w_strut * 0.5, th_l, -th_strut * 0.5), (-w_strut * 0.5, th_l, -th_strut * 0.5)
    )
    builder.add_quad(
        (-w_strut * 0.5, 0, th_strut * 0.5), (w_strut * 0.5, 0, th_strut * 0.5),
        (w_strut * 0.5, th_l, th_strut * 0.5), (-w_strut * 0.5, th_l, th_strut * 0.5)
    )

    # Thanh cẳng chân phía dưới
    sh_l = shank_len * 0.35
    builder.add_quad(
        (-w_strut * 0.5, -sh_l, -th_strut * 0.5), (w_strut * 0.5, -sh_l, -th_strut * 0.5),
        (w_strut * 0.5, 0, -th_strut * 0.5), (-w_strut * 0.5, 0, -th_strut * 0.5)
    )
    builder.add_quad(
        (-w_strut * 0.5, -sh_l, th_strut * 0.5), (w_strut * 0.5, -sh_l, th_strut * 0.5),
        (w_strut * 0.5, 0, th_strut * 0.5), (-w_strut * 0.5, 0, th_strut * 0.5)
    )

    return builder


# ══════════════════════════════════════════════════════════════════════════════════
# 3. QUẢN LÝ DỊCH VỤ CHÍNH (ORTHOTICS MANAGER)
# ══════════════════════════════════════════════════════════════════════════════════

OUTPUT_DIR = os.path.join(os.path.dirname(__file__), "..", "static", "orthotics")
os.makedirs(OUTPUT_DIR, exist_ok=True)


def generate_orthotic_design(
    model_type: str,
    patient_id: str,
    params: Dict[str, Any],
) -> Dict[str, Any]:
    """
    Sinh đầy đủ:
    1. File mã nguồn OpenSCAD (.scad).
    2. File lưới in 3D (.stl) - biên dịch qua OpenSCAD CLI hoặc Native Builder.
    3. Payload đỉnh/pháp tuyến để WebGL hiển thị tức thời.
    4. Nhận định lâm sàng và thông số kỹ thuật in 3D.
    """
    os.makedirs(OUTPUT_DIR, exist_ok=True)
    base_name = f"{patient_id}_{model_type}"
    scad_path = os.path.join(OUTPUT_DIR, f"{base_name}.scad")
    stl_path = os.path.join(OUTPUT_DIR, f"{base_name}.stl")

    scad_content = ""
    mesh_builder: STLMeshBuilder

    side = params.get("side", "left")

    if model_type == "afo":
        shank_h = float(params.get("shank_height", 340.0))
        foot_l = float(params.get("foot_length", 230.0))
        calf_r = float(params.get("calf_radius", 46.0))
        ankle_deg = float(params.get("ankle_angle", 5.0))
        wall_th = float(params.get("wall_thickness", 3.5))

        scad_content = generate_afo_scad(shank_h, foot_l, calf_r, ankle_deg, wall_th, side)
        mesh_builder = build_afo_mesh(shank_h, foot_l, calf_r, ankle_deg, wall_th, side)

        clinical_rationale = (
            f"Chỉ định nẹp AFO nâng mu bàn chân {ankle_deg}° bên {side.upper()} "
            f"nhằm phòng ngừa bàn chân rủ (Foot Drop) và hạn chế nguy cơ vấp ngã ở pha vung (Swing phase)."
        )
        spec = {
            "estimated_weight_g": int(shank_h * 0.45 + foot_l * 0.35),
            "recommended_material": "TPU 95A hoặc Nylon PACF (chịu mỏi & uốn dẻo)",
            "print_orientation": "Đặt đứng dọc theo trục cẳng chân (Z-axis)",
            "infill_pct": "80% - 100% (Solid)",
        }

    elif model_type == "insole":
        foot_l = float(params.get("foot_length", 240.0))
        foot_w = float(params.get("foot_width", 85.0))
        arch_h = float(params.get("arch_height", 18.0))
        heel_lift = float(params.get("heel_lift", 6.0))

        scad_content = generate_insole_scad(foot_l, foot_w, arch_h, heel_lift, side)
        mesh_builder = build_insole_mesh(foot_l, foot_w, arch_h, heel_lift, side)

        clinical_rationale = (
            f"Lót giày chỉnh hình với độ nâng vòm {arch_h}mm và nâng gót {heel_lift}mm bên {side.upper()} "
            f"giúp cân bằng chiều dài chi (Leg Length Discrepancy) và giảm tải áp lực xương chậu."
        )
        spec = {
            "estimated_weight_g": int(foot_l * 0.25 + heel_lift * 2.0),
            "recommended_material": "TPU 85A / 90A (độ đàn hồi cao, hấp thụ sốc)",
            "print_orientation": "Nằm phẳng trên bàn in (Flat on Bed)",
            "infill_pct": "20% - 35% Gyroid infill",
        }

    else:  # knee_limiter
        thigh_l = float(params.get("thigh_length", 360.0))
        shank_l = float(params.get("shank_length", 340.0))
        max_flex = float(params.get("max_flexion", 60.0))
        stop_ext = float(params.get("stop_extension", 15.0))

        scad_content = generate_knee_brace_scad(thigh_l, shank_l, max_flex, stop_ext, side)
        mesh_builder = build_knee_brace_mesh(thigh_l, shank_l, max_flex, stop_ext, side)

        clinical_rationale = (
            f"Khóa bản lề khớp gối giới hạn góc gập tối đa {max_flex}° và chống ưỡn gối quá mức {stop_ext}° "
            f"nhằm bảo vệ dây chằng chéo trước (ACL) và sụn chêm sau phẫu thuật."
        )
        spec = {
            "estimated_weight_g": 85,
            "recommended_material": "PETG-CF / Carbon Fiber PLA (cứng vững cơ học cao)",
            "print_orientation": "Nằm phẳng trên mặt phẳng bản lề",
            "infill_pct": "60% - 80%",
        }

    # Ghi file .scad
    with open(scad_path, "w", encoding="utf-8") as f:
        f.write(scad_content)

    # Thử render bằng OpenSCAD CLI nếu có
    compiled_by_openscad = False
    openscad_bin = find_openscad_binary()
    if openscad_bin:
        try:
            cmd = [openscad_bin, "-o", stl_path, scad_path]
            proc = subprocess.run(cmd, capture_output=True, timeout=30)
            if proc.returncode == 0 and os.path.exists(stl_path):
                compiled_by_openscad = True
        except Exception:
            compiled_by_openscad = False

    # Nếu không có OpenSCAD hoặc lỗi, xuất STL trực tiếp từ Native Mesh Builder
    if not compiled_by_openscad:
        with open(stl_path, "wb") as f:
            f.write(mesh_builder.to_binary_stl())

    webgl_data = mesh_builder.to_webgl_payload()

    return {
        "status": "success",
        "model_type": model_type,
        "patient_id": patient_id,
        "side": side,
        "compiled_by_openscad": compiled_by_openscad,
        "clinical_rationale": clinical_rationale,
        "specifications": spec,
        "scad_filename": os.path.basename(scad_path),
        "stl_filename": os.path.basename(stl_path),
        "scad_code": scad_content,
        "mesh_data": webgl_data,
    }
