// ═════════════════════════════════════════════════════════════════
// CLINICAL GAIT ANALYSIS - ORTHOTIC INSOLE & HEEL LIFT
// Lót giày nâng vòm & Bù chiều dài chi (Bên LEFT)
// ═════════════════════════════════════════════════════════════════

foot_length = 250.0;      // Chiều dài bàn chân (mm)
foot_width  = 85.0;       // Độ rộng ngang bàn chân (mm)
arch_height = 18.0;       // Chiều cao nâng vòm bàn chân (mm)
heel_lift   = 8.0;        // Độ dày nâng gót bù chân ngắn (mm)
side_factor = 1;          // Chân Trái / Chân Phải

$fn = 60;

module insole_body() {
    // Đế cơ bản
    hull() {
        // Vùng gót (dày hơn do có heel lift)
        translate([0, -foot_length * 0.35, 0])
            cylinder(h=3.0 + heel_lift, r=foot_width * 0.38);
        // Vùng vòm trong
        translate([-foot_width * 0.15, 0, 0])
            cylinder(h=3.0 + arch_height, r=foot_width * 0.32);
        // Vùng ngón chân
        translate([0, foot_length * 0.38, 0])
            cylinder(h=2.5, r=foot_width * 0.42);
    }
}

scale([side_factor, 1, 1]) insole_body();
