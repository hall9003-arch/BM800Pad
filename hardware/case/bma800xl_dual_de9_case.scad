// ============================================================================
// BMA800XL Dual DE-9 Atari Joystick & 4-Paddle RPi 5 Adapter — 2-Piece Case
// ============================================================================
// Designed specifically for the Rev 2.0 standalone PCB (86.0 x 74.0 mm):
//   - 4 symmetric M3 corner mounting screws clamp Top Lid + PCB + Bottom Base
//   - Dual DE-9 Male ports (J1 Port 1 @ X=25, J2 Port 2 @ X=61) exposed on Front
//   - Waveshare RP2040-Zero USB-C port exposed on Left (Y_cad = 45.38 mm)
//   - 40-pin RPi 5 GPIO ribbon cable slot exposed on Back (X = 14.5..71.5 mm)
//   - Status LED viewport above RP2040-Zero WS2812B LED (12.0, 45.38)
//   - Print-ready with ZERO supports (Bottom upright, Top flipped upside-down)
//
// Coordinate frame (right-handed CAD matching PCB top view):
//   X = 0..86.0 mm (left -> right)
//   Y = 0..74.0 mm (front DE-9 edge = 0, back RPi5 ribbon edge = 74.0)
//   Z = 0 at outer bottom surface; PCB bottom at Z = 6.0, PCB top at Z = 7.6
// ============================================================================

$fn = 48;

// --- Select part to render: "both", "bottom", "top", "assembled" ---
part = "both";

// --- Optional top-lid window for JP1 5V jumper access ---
enable_jp1_slot = false;

// --- PCB nominal dimensions (must match hardware/pcb/generate_hat_pcb.py) ---
pcb_w      = 86.0;
pcb_h      = 74.0;
pcb_t      = 1.6;
mount_pts  = [
    [4.5,  4.5],
    [81.5, 4.5],
    [4.5,  69.5],
    [81.5, 69.5],
];

// --- Enclosure parameters ---
pcb_clr    = 0.5;          // Per-side XY clearance around PCB
wall       = 2.4;          // Outer wall thickness
r_out      = 4.5;          // Outer corner radius
r_in       = 2.2;          // Inner cavity corner radius

t_floor    = 2.8;          // Bottom floor thickness (hosts 2.4 mm M3 hex nut trap)
h_standoff = 3.2;          // Under-PCB solder tail clearance (Z = 2.8..6.0)
z_pcb_bot  = t_floor + h_standoff;       // 6.0 mm
z_pcb_top  = z_pcb_bot + pcb_t;          // 7.6 mm
z_split    = 22.4;         // Split plane between bottom shell and top lid
z_inner    = 25.6;         // Internal ceiling (18.0 mm above PCB top; exact M3x25 screw seat!)
t_roof     = 3.2;          // Top lid roof thickness (hosts flush 3.0 mm M3 SHCS head)
z_total    = z_inner + t_roof;           // 28.8 mm

// --- Fastener dimensions (4x M3 x 25 mm SHCS + 4x M3 DIN 934 hex nuts) ---
m3_hole_d      = 3.3;      // M3 clearance hole
m3_head_d      = 6.0;      // M3 socket-head countersink diameter
m3_nut_af      = 5.75;     // M3 hex nut across-flats (+0.25 mm print fit)
m3_nut_depth   = 2.4;      // Captive nut pocket depth from exterior bottom
boss_bot_d     = 6.6;      // Bottom standoff outer diameter
boss_top_d     = 6.4;      // Top clamping pillar outer diameter

// --- Port cutouts (exact PCB-referenced coordinates) ---
// Dual Male DE-9 on Front wall (Y = 0)
de9_x1     = 25.0;
de9_x2     = 61.0;
de9_w      = 32.4;         // 30.8 mm flange + 0.8 mm margin each side
de9_z_bot  = 8.4;          // 0.8 mm below DE-9 flange bottom (9.2 mm)

// Waveshare RP2040-Zero USB-C on Left wall (X = 0, Y_cad = 74.0 - 28.62 = 45.38)
usbc_y     = 45.38;
usbc_w     = 14.0;         // Wide enough for chunky USB-C plug overmolds
usbc_z_bot = 10.6;         // Supports both direct-soldered & 8.5 mm socketed U1

// 40-pin RPi 5 GPIO ribbon cable on Back wall (Y = 74.0)
ribbon_x_c = 43.0;
ribbon_w   = 57.0;         // Fits 55.4 mm IDC connector or 50.8 mm flat ribbon
ribbon_z0  = 18.0;         // Bottom of ribbon exit slot (in bottom shell)
ribbon_z1  = 24.4;         // Top of ribbon exit slot (in top lid, 6.4 mm tall opening)

// Status LED light-pipe hole above RP2040-Zero WS2812B LED
led_x      = 12.0;
led_y      = 45.38;
led_d      = 3.0;

// Derived cavity & outer bounds
in_x0  = -pcb_clr;
in_y0  = -pcb_clr;
in_w   = pcb_w + 2 * pcb_clr;           // 87.0 mm
in_h   = pcb_h + 2 * pcb_clr;           // 75.0 mm
out_x0 = in_x0 - wall;                  // -2.9 mm
out_y0 = in_y0 - wall;                  // -2.9 mm
out_w  = in_w + 2 * wall;               // 91.8 mm
out_h  = in_h + 2 * wall;               // 79.8 mm

module rrect(x0, y0, w, h, r) {
    translate([x0 + r, y0 + r])
        minkowski() {
            square([w - 2 * r, h - 2 * r]);
            circle(r = r);
        }
}

module hex_prism(af, h) {
    // Regular hexagon with across-flats = af
    r_circ = af / sqrt(3);
    cylinder(r = r_circ, h = h, $fn = 6);
}

module bottom_case() {
    difference() {
        union() {
            // Solid floor
            linear_extrude(height = t_floor)
                rrect(out_x0, out_y0, out_w, out_h, r_out);

            // Outer walls up to split plane
            translate([0, 0, t_floor])
                linear_extrude(height = z_split - t_floor)
                    difference() {
                        rrect(out_x0, out_y0, out_w, out_h, r_out);
                        rrect(in_x0, in_y0, in_w, in_h, r_in);
                    }

            // 4 corner M3 PCB standoffs (Z = t_floor .. z_pcb_bot)
            for (p = mount_pts) {
                translate([p[0], p[1], t_floor])
                    cylinder(d = boss_bot_d, h = h_standoff);
            }
        }

        // 4 corner M3 through-holes + bottom captive hex nut traps
        for (p = mount_pts) {
            translate([p[0], p[1], -0.1])
                cylinder(d = m3_hole_d, h = z_pcb_bot + 0.5);
            translate([p[0], p[1], -0.1])
                hex_prism(m3_nut_af, m3_nut_depth + 0.1);
        }

        // Front wall: Dual DE-9 Male cutouts (open-top U-slots -> zero supports!)
        for (dx = [de9_x1, de9_x2]) {
            translate([dx - de9_w / 2, out_y0 - 0.5, de9_z_bot])
                cube([de9_w, wall + 1.0, z_split - de9_z_bot + 0.5]);
        }

        // Left wall: RP2040-Zero USB-C cutout (open-top U-slot -> zero supports!)
        translate([out_x0 - 0.5, usbc_y - usbc_w / 2, usbc_z_bot])
            cube([wall + 1.0, usbc_w, z_split - usbc_z_bot + 0.5]);

        // Back wall: 40-pin RPi 5 GPIO ribbon cable lower cutout
        translate([ribbon_x_c - ribbon_w / 2, in_y0 + in_h - 0.5, ribbon_z0])
            cube([ribbon_w, wall + 1.0, z_split - ribbon_z0 + 0.5]);
    }
}

module top_lid() {
    difference() {
        union() {
            // Solid roof (Z = z_inner .. z_total)
            translate([0, 0, z_inner])
                linear_extrude(height = t_roof)
                    rrect(out_x0, out_y0, out_w, out_h, r_out);

            // Outer skirt walls (Z = z_split .. z_inner)
            translate([0, 0, z_split])
                linear_extrude(height = z_inner - z_split)
                    difference() {
                        rrect(out_x0, out_y0, out_w, out_h, r_out);
                        rrect(in_x0, in_y0, in_w, in_h, r_in);
                    }

            // 4 corner M3 clamping pillars reaching down to PCB top (+0.1 mm clearance)
            for (p = mount_pts) {
                translate([p[0], p[1], z_pcb_top + 0.1])
                    cylinder(d = boss_top_d, h = z_inner - (z_pcb_top + 0.1) + 0.1);
            }

            // Internal alignment lip segments on right wall (registers lid to base)
            translate([in_x0 + in_w - 1.2, 12.0, z_split - 1.6])
                cube([1.2, 50.0, 1.8]);
        }

        // 4 corner M3 screw clearance holes + flush socket-head countersinks
        for (p = mount_pts) {
            translate([p[0], p[1], z_pcb_top - 0.5])
                cylinder(d = m3_hole_d, h = z_total - z_pcb_top + 1.0);
            translate([p[0], p[1], z_inner])
                cylinder(d = m3_head_d, h = t_roof + 0.5);
        }

        // Back wall: 40-pin RPi 5 GPIO ribbon cable upper cutout
        translate([ribbon_x_c - ribbon_w / 2, in_y0 + in_h - 0.5, z_split - 0.5])
            cube([ribbon_w, wall + 1.0, ribbon_z1 - z_split + 0.5]);

        // Status LED light-pipe hole above RP2040-Zero WS2812B
        translate([led_x, led_y, z_inner - 0.5])
            cylinder(d = led_d, h = t_roof + 1.0);

        // Optional JP1 5V jumper access slot
        if (enable_jp1_slot) {
            translate([13.5, 55.8, z_inner - 0.5])
                cube([8.5, 6.0, t_roof + 1.0]);
        }
    }
}

// --- Render selection ---
if (part == "bottom") {
    bottom_case();
} else if (part == "top") {
    // Flip upside-down so flat roof sits on print bed (zero supports)
    translate([0, out_h + 2 * out_y0, z_total])
        rotate([180, 0, 0])
            top_lid();
} else if (part == "assembled") {
    color("SlateGray") bottom_case();
    color("SteelBlue", 0.85) top_lid();
} else {
    // Side-by-side print plate layout (both zero-support orientations)
    bottom_case();
    translate([out_w + 10, out_h + 2 * out_y0, z_total])
        rotate([180, 0, 0])
            top_lid();
}
