// ═════════════════════════════════════════════════════════════════
// CLINICAL GAIT ANALYSIS - KNEE RANGE-OF-MOTION (ROM) LIMITER
// Nẹp khóa góc gập duỗi gối sau phẫu thuật (Chân: RIGHT)
// ═════════════════════════════════════════════════════════════════

thigh_len = 144.0;    // Chiều dài thanh đùi (mm)
shank_len = 136.0;    // Chiều dài thanh cẳng chân (mm)
max_flex  = 70.0;       // Góc gập gối tối đa cho phép
stop_ext  = 15.0;        // Chốt chặn duỗi quá mức

$fn = 60;

module hinge_joint() {
    difference() {
        // Ổ đĩa bản lề
        cylinder(h=8, r=26, center=true);
        // Lỗ trục quay
        cylinder(h=10, r=4.5, center=true);
        // Rãnh trượt khống chế biên độ gập duỗi
        rotate([0, 0, stop_ext])
            rotate_extrude(angle=max_flex)
                translate([16, 0, 0])
                    circle(r=3.2);
    }
}

module upper_strut() {
    translate([0, thigh_len * 0.5, 0])
        cube([14, thigh_len, 4], center=true);
}

module lower_strut() {
    translate([0, -shank_len * 0.5, 0])
        cube([14, shank_len, 4], center=true);
}

union() {
    hinge_joint();
    upper_strut();
    lower_strut();
}
