// ═════════════════════════════════════════════════════════════════
// CLINICAL GAIT ANALYSIS - PARAMETRIC ANKLE-FOOT ORTHOSIS (AFO)
// Tự động sinh từ dữ liệu đo Dáng đi (Bệnh nhân: Bên LEFT)
// ═════════════════════════════════════════════════════════════════

// --- THAM SỐ GIẢI PHẪU TỪ GAIT ANALYSIS ---
shank_height = 341.0;     // Chiều cao cẳng chân (mm)
foot_length  = 225.0;     // Chiều dài bàn chân (mm)
calf_radius  = 46.0;      // Bán kính bắp chân (mm)
ankle_angle  = 5.0;      // Góc nắn chỉnh gập mu bàn chân (độ)
wall_thick   = 3.5;       // Độ dày vỏ nẹp (mm)
side_factor  = 1;         // Chân Trái (1) hoặc Chân Phải (-1)

$fn = 80;

module calf_cuff() {
    difference() {
        // Vỏ ngoài ôm bắp chân
        cylinder(h=shank_height, r1=calf_radius * 0.85 + wall_thick, r2=calf_radius + wall_thick);
        // Lòng trong rỗng
        translate([0, 0, -1])
            cylinder(h=shank_height + 2, r1=calf_radius * 0.85, r2=calf_radius);
        // Cắt mở 120 độ mặt trước để người bệnh xỏ chân vào dễ dàng
        rotate([0, 0, -60])
            translate([0, 0, -2])
            cube([calf_radius * 3, calf_radius * 3, shank_height + 4]);
    }
}

module ankle_strut() {
    // Trụ trợ lực cổ chân chống gãy uốn
    translate([0, -calf_radius * 0.8, shank_height * 0.25])
        cube([wall_thick * 3, wall_thick * 2, shank_height * 0.5], center=true);
}

module foot_plate() {
    // Đế nâng đỡ bàn chân
    translate([0, foot_length * 0.45, wall_thick * 0.5])
        rotate([ankle_angle, 0, 0])
        difference() {
            // Tấm đế
            cube([calf_radius * 1.5, foot_length, wall_thick], center=true);
            // Bo tròn mũi chân giải phẫu
            translate([0, foot_length * 0.5, 0])
                cylinder(h=wall_thick + 2, r=calf_radius * 0.35, center=true);
        }
}

module afo_assembly() {
    union() {
        calf_cuff();
        ankle_strut();
        foot_plate();
    }
}

scale([side_factor, 1, 1]) afo_assembly();
