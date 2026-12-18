#!/usr/bin/env python3
"""
generate_hat_pcb.py - Generates the BMA800XL Dual DE-9 Raspberry Pi 5 Adapter
KiCad PCB (.kicad_pcb) with complete 2-layer routing, crisp DRC-clean silkscreen,
4 symmetric M3 enclosure mounting holes, dedicated GND test pad (TP1), bottom
GND copper pour, and built-in geometric clearance verification.

Board specifications (Standalone 3D-Printed Enclosure Edition, Rev 2.0):
  - Form factor : 86.0 mm x 74.0 mm rectangular PCB (3.0 mm rounded corners)
  - Mounting    : 4x symmetric M3 NPTH corner holes (3.20 mm drill) at
                  (4.5, 4.5), (81.5, 4.5), (4.5, 69.5), (81.5, 69.5)
  - GPIO Header : Top-mounted 2x20 IDC shrouded box header / pin header (J3)
                  along the back edge for a straight-through 40-pin Raspberry Pi 5
                  GPIO ribbon cable (Pin 1 = (18.87, 7.77), Pin 2 = (18.87, 5.23),
                  keying notch on Pin 1 inner side)
  - DE-9 Ports  : Dual right-angle Male DE-9 (J1 Port 1 @ X=25.00, J2 Port 2 @
                  X=61.00, 36.0 mm center-to-center pitch for vintage CX40/CX30
                  plugs), standard 0.318" (8.08 mm) footprint matching TE
                  5747840-4 / Amphenol L717SDE09P1ACH4R / NorComp 182-009-113R531
  - MCU Socket  : Waveshare RP2040-Zero (U1, 2x9 2.54 mm female headers, 15.24 mm
                  row pitch, component-side UP, USB-C flush with left edge X=0.0)
  - Ground Test : TP1 dedicated through-hole GND test pad (2.0 mm pad / 1.0 mm
                  drill) directly stitched to U1 GND on F.Cu + B.Cu GND plane
  - Power       : RPi 5 Pin 2 (+5V) -> JP1 (2-pin disconnect jumper) -> D1
                  (1N5819 Schottky diode) -> RP2040-Zero 5V
  - Passives    : All through-hole (R1A, R1B = 470 Ohm; R2-R5 = 220 kOhm;
                  R6 = 330 Ohm; optional C1-C4 = 0.01 uF ceramic disc)
"""

import math
import os
import sys
import uuid

NS_UUID = uuid.UUID("7f39b08e-2f44-4d62-9c31-8a5c21f0b800")


def uid(key: str) -> str:
    return str(uuid.uuid5(NS_UUID, key))


NETS = [
    "",
    "GND",
    "+5V_PI",
    "+5V_SW",
    "+5V_RP2040",
    "+3V3_RP2040",
    "P1_3V3_PROT",
    "P2_3V3_PROT",
    "POT0",
    "POT1",
    "POT2",
    "POT3",
    "UART_TX_RAW",
    "UART3_RX",
    "P1_UP",
    "P1_DOWN",
    "P1_LEFT",
    "P1_RIGHT",
    "P1_FIRE",
    "P2_UP",
    "P2_DOWN",
    "P2_LEFT",
    "P2_RIGHT",
    "P2_FIRE",
]
NET_ID = {name: idx for idx, name in enumerate(NETS)}


def net_clause(name: str) -> str:
    if not name:
        return '(net 0 "")'
    return f'(net {NET_ID[name]} "{name}")'


def fmt(v: float) -> str:
    s = f"{v:.4f}".rstrip("0").rstrip(".")
    return "0" if s == "-0" else s


def point_seg_dist(px: float, py: float, x1: float, y1: float, x2: float, y2: float) -> float:
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def seg_seg_dist(a1, a2, b1, b2) -> float:
    def ccw(p, q, r):
        return (r[1] - p[1]) * (q[0] - p[0]) - (q[1] - p[1]) * (r[0] - p[0])

    c1, c2 = ccw(a1, a2, b1), ccw(a1, a2, b2)
    c3, c4 = ccw(b1, b2, a1), ccw(b1, b2, a2)
    if (c1 * c2 < 0) and (c3 * c4 < 0):
        return 0.0
    return min(
        point_seg_dist(a1[0], a1[1], b1[0], b1[1], b2[0], b2[1]),
        point_seg_dist(a2[0], a2[1], b1[0], b1[1], b2[0], b2[1]),
        point_seg_dist(b1[0], b1[1], a1[0], a1[1], a2[0], a2[1]),
        point_seg_dist(b2[0], b2[1], a1[0], a1[1], a2[0], a2[1]),
    )


class PCBBuilder:
    def __init__(self) -> None:
        self.footprints = []
        self.segments = []
        self.vias = []
        self.graphics = []
        self.zones = []
        self._seq = 0
        # Geometry tracking for built-in self-DRC
        self.geo_pads = []  # (x, y, radius, net, label, is_npth)
        self.geo_segs = []  # (x1, y1, x2, y2, width, layer, net)
        self.geo_vias = []  # (x, y, radius, net)

    def _next_id(self, prefix: str) -> str:
        self._seq += 1
        return uid(f"{prefix}-{self._seq}")

    def _rec_pad(self, x: float, y: float, size: float, net: str, label: str, is_npth: bool = False) -> None:
        self.geo_pads.append((x, y, size / 2.0, net, label, is_npth))

    def add_track(self, net: str, pts, width: float = 0.30, layer: str = "F.Cu") -> None:
        nid = NET_ID[net]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            if abs(x1 - x2) < 1e-5 and abs(y1 - y2) < 1e-5:
                continue
            self.geo_segs.append((x1, y1, x2, y2, width, layer, net))
            self.segments.append(
                f'  (segment (start {fmt(x1)} {fmt(y1)}) (end {fmt(x2)} {fmt(y2)}) '
                f'(width {fmt(width)}) (layer "{layer}") (net {nid}) (uuid "{self._next_id("seg")}"))'
            )

    def add_via(self, net: str, x: float, y: float, size: float = 0.80, drill: float = 0.40) -> None:
        nid = NET_ID[net]
        self.geo_vias.append((x, y, size / 2.0, net))
        self.vias.append(
            f'  (via (at {fmt(x)} {fmt(y)}) (size {fmt(size)}) (drill {fmt(drill)}) '
            f'(layers "F.Cu" "B.Cu") (net {nid}) (uuid "{self._next_id("via")}"))'
        )

    def add_edge_line(self, x1: float, y1: float, x2: float, y2: float) -> None:
        self.graphics.append(
            f'  (gr_line (start {fmt(x1)} {fmt(y1)}) (end {fmt(x2)} {fmt(y2)}) '
            f'(stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{self._next_id("edge")}"))'
        )

    def add_edge_arc(self, x1: float, y1: float, xm: float, ym: float, x2: float, y2: float) -> None:
        self.graphics.append(
            f'  (gr_arc (start {fmt(x1)} {fmt(y1)}) (mid {fmt(xm)} {fmt(ym)}) (end {fmt(x2)} {fmt(y2)}) '
            f'(stroke (width 0.15) (type solid)) (layer "Edge.Cuts") (uuid "{self._next_id("arc")}"))'
        )

    def add_silk_text(
        self,
        text: str,
        x: float,
        y: float,
        size: float = 1.0,
        thickness: float = 0.15,
        layer: str = "F.SilkS",
        rot: float = 0.0,
    ) -> None:
        just = "(justify mirror)" if layer == "B.SilkS" else ""
        self.graphics.append(
            f'  (gr_text "{text}" (at {fmt(x)} {fmt(y)} {fmt(rot)}) (layer "{layer}") '
            f'(uuid "{self._next_id("txt")}") '
            f'(effects (font (size {fmt(size)} {fmt(size)}) (thickness {fmt(thickness)})) {just}))'
        )

    def add_rounded_rect_outline(self, w: float, h: float, r: float) -> None:
        d = r * (1.0 - math.sqrt(0.5))
        self.add_edge_line(r, 0, w - r, 0)
        self.add_edge_arc(w - r, 0, w - d, d, w, r)
        self.add_edge_line(w, r, w, h - r)
        self.add_edge_arc(w, h - r, w - d, h - d, w - r, h)
        self.add_edge_line(w - r, h, r, h)
        self.add_edge_arc(r, h, d, h - d, 0, h - r)
        self.add_edge_line(0, h - r, 0, r)
        self.add_edge_arc(0, r, d, d, r, 0)

    def add_mounting_hole_m3(self, ref: str, x: float, y: float) -> None:
        """M3 NPTH enclosure mounting hole (3.20 mm drill, 6.40 mm boss courtyard)."""
        self._rec_pad(x, y, 3.20, "", f"{ref}", is_npth=True)
        fp = f"""  (footprint "MountingHole:MountingHole_3.2mm_M3"
    (layer "F.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(x)} {fmt(y)})
    (property "Reference" "{ref}" (at 0 -4.2) (layer "F.Fab") (hide yes) (uuid "{uid('ref-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.15))))
    (property "Value" "M3" (at 0 4.2) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.15))))
    (fp_circle (center 0 0) (end 3.3 0) (stroke (width 0.12) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid('cy-' + ref)}"))
    (fp_circle (center 0 0) (end 3.1 0) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid('sk-' + ref)}"))
    (pad "" np_thru_hole circle (at 0 0) (size 3.20 3.20) (drill 3.20) (layers "*.Cu" "*.Mask") (uuid "{uid('pad-' + ref)}"))
  )"""
        self.footprints.append(fp)

    def add_test_point_gnd(self, ref: str, x: float, y: float) -> tuple:
        """Dedicated through-hole GND test pad (2.00 mm pad, 1.00 mm drill)."""
        self._rec_pad(x, y, 2.00, "GND", f"{ref}.1")
        fp = f"""  (footprint "TestPoint:TestPoint_THTPad_D2.0mm_Drill1.0mm"
    (layer "F.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(x)} {fmt(y)})
    (property "Reference" "{ref}" (at 0 2.2) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (property "Value" "GND_TP" (at 0 -2.2) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.15))))
    (fp_text user "GND" (at 0 3.4) (layer "F.SilkS") (uuid "{uid('lbl-' + ref)}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_circle (center 0 0) (end 1.35 0) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid('sk-' + ref)}"))
    (fp_circle (center 0 0) (end 1.55 0) (stroke (width 0.12) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid('cy-' + ref)}"))
    (pad "1" thru_hole circle (at 0 0) (size 2.00 2.00) (drill 1.00) (layers "*.Cu" "*.Mask") {net_clause("GND")} (uuid "{uid('pad-' + ref)}"))
  )"""
        self.footprints.append(fp)
        return (x, y)

    def add_rpi_ribbon_header(self, ref: str, ox: float, oy: float) -> dict:
        """Top-mounted 2x20 shrouded IDC box header / male pin header for 40-pin RPi 5 ribbon cable.

        Pin 1 (3V3, square pad) is at (ox, oy) = bottom-left (ODD row, inner side).
        Pin 2 (+5V_PI) is at (ox, oy - 2.54) = top-left (EVEN row, back-edge side).
        Matches the exact top-view pinout of the Raspberry Pi 5 40-pin header so a
        straight-through 40-pin IDC ribbon cable (red stripe on Pin 1 at both ends)
        maps Pin 1..40 1-to-1 without mirroring.
        """
        pin_nets = {
            2: "+5V_PI",
            6: "GND",
            9: "GND",
            11: "P1_UP",
            12: "P1_DOWN",
            13: "P1_LEFT",
            14: "GND",
            15: "P1_RIGHT",
            16: "P1_FIRE",
            20: "GND",
            21: "UART3_RX",
            25: "GND",
            29: "P2_UP",
            30: "GND",
            31: "P2_DOWN",
            32: "P2_LEFT",
            33: "P2_RIGHT",
            34: "GND",
            35: "P2_FIRE",
            39: "GND",
        }
        pads = []
        coords = {}
        for p in range(1, 41):
            col = (p - 1) // 2
            dx = col * 2.54
            dy = 0.0 if (p % 2 == 1) else -2.54
            px, py = ox + dx, oy + dy
            coords[p] = (px, py)
            shape = "rect" if p == 1 else "circle"
            net = pin_nets.get(p, "")
            self._rec_pad(px, py, 1.65, net, f"J3.{p}")
            pads.append(
                f'    (pad "{p}" thru_hole {shape} (at {fmt(dx)} {fmt(dy)}) (size 1.65 1.65) (drill 1.00) '
                f'(layers "*.Cu" "*.Mask") {net_clause(net)} (uuid "{uid(f"j3-p{p}")}"))'
            )
        # DIN 41651 / IEC 60603-13 2x20 vertical shrouded IDC box header outline (58.68 x 9.12 mm)
        # Keying notch (4.10 mm wide) centered on the ODD-pin (Pin 1) inner wall (dy = +3.29)
        x0, x1 = -5.21, 19 * 2.54 + 5.21
        y0, y1 = -2.54 - 3.29, 3.29
        xi0, xi1 = -3.91, 19 * 2.54 + 3.91
        yi0, yi1 = -2.54 - 1.98, 1.98
        nx0, nx1 = 24.13 - 2.05, 24.13 + 2.05
        fp = f"""  (footprint "Connector_IDC:IDC-Header_2x20_P2.54mm_Vertical"
    (layer "F.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(ox)} {fmt(oy)})
    (property "Reference" "{ref}" (at 24.13 4.8) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 0.95 0.95) (thickness 0.15))))
    (property "Value" "RPi5_IDC_2x20" (at 24.13 -4.5) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (fp_rect (start {fmt(x0)} {fmt(y0)}) (end {fmt(x1)} {fmt(y1)}) (stroke (width 0.15) (type solid)) (fill none) (layer "F.Fab") (uuid "{uid('j3-ffab')}"))
    (fp_rect (start {fmt(x0 - 0.5)} {fmt(y0 - 0.5)}) (end {fmt(x1 + 0.5)} {fmt(y1 + 0.5)}) (stroke (width 0.12) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid('j3-fcy')}"))
    (fp_line (start {fmt(x0)} {fmt(y0)}) (end {fmt(x1)} {fmt(y0)}) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-sk1')}"))
    (fp_line (start {fmt(x0)} {fmt(y0)}) (end {fmt(x0)} {fmt(y1)}) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-sk2')}"))
    (fp_line (start {fmt(x1)} {fmt(y0)}) (end {fmt(x1)} {fmt(y1)}) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-sk3')}"))
    (fp_line (start {fmt(x0)} {fmt(y1)}) (end {fmt(nx0)} {fmt(y1)}) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-sk4')}"))
    (fp_line (start {fmt(nx1)} {fmt(y1)}) (end {fmt(x1)} {fmt(y1)}) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-sk5')}"))
    (fp_line (start {fmt(nx0)} {fmt(y1)}) (end {fmt(nx0)} {fmt(yi1)}) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-sk6')}"))
    (fp_line (start {fmt(nx1)} {fmt(y1)}) (end {fmt(nx1)} {fmt(yi1)}) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-sk7')}"))
    (fp_line (start {fmt(xi0)} {fmt(yi0)}) (end {fmt(xi1)} {fmt(yi0)}) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-sk8')}"))
    (fp_line (start {fmt(xi0)} {fmt(yi0)}) (end {fmt(xi0)} {fmt(yi1)}) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-sk9')}"))
    (fp_line (start {fmt(xi1)} {fmt(yi0)}) (end {fmt(xi1)} {fmt(yi1)}) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-sk10')}"))
    (fp_line (start {fmt(xi0)} {fmt(yi1)}) (end {fmt(nx0)} {fmt(yi1)}) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-sk11')}"))
    (fp_line (start {fmt(nx1)} {fmt(yi1)}) (end {fmt(xi1)} {fmt(yi1)}) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-sk12')}"))
    (fp_line (start -6.5 -0.6) (end -6.5 0.6) (stroke (width 0.18) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-p1a')}"))
    (fp_line (start -6.5 0.6) (end -5.6 0.0) (stroke (width 0.18) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-p1b')}"))
    (fp_line (start -5.6 0.0) (end -6.5 -0.6) (stroke (width 0.18) (type solid)) (layer "F.SilkS") (uuid "{uid('j3-p1c')}"))
    (fp_text user "1" (at -7.5 0.0) (layer "F.SilkS") (uuid "{uid('j3-p1t')}") (effects (font (size 0.9 0.9) (thickness 0.15))))
{chr(10).join(pads)}
  )"""
        self.footprints.append(fp)
        return coords

    def add_rp2040_zero(self, ref: str, x0: float, y_top: float) -> dict:
        top_defs = [
            ("GP0", "UART_TX_RAW"),
            ("GP1", ""),
            ("GP2", ""),
            ("GP3", ""),
            ("GP4", ""),
            ("GP5", ""),
            ("GP6", ""),
            ("GP7", ""),
            ("GP8", ""),
        ]
        bot_defs = [
            ("5V", "+5V_RP2040"),
            ("GND", "GND"),
            ("3V3", "+3V3_RP2040"),
            ("GP29", "POT3"),
            ("GP28", "POT2"),
            ("GP27", "POT1"),
            ("GP26", "POT0"),
            ("GP15", ""),
            ("GP14", ""),
        ]
        pads = []
        coords = {}
        for i, (name, net) in enumerate(top_defs):
            dx, dy = i * 2.54, 0.0
            px, py = x0 + dx, y_top + dy
            coords[name] = (px, py)
            shape = "rect" if i == 0 else "circle"
            self._rec_pad(px, py, 1.65, net, f"U1.{name}")
            pads.append(
                f'    (pad "{i + 1}" thru_hole {shape} (at {fmt(dx)} {fmt(dy)}) (size 1.65 1.65) (drill 1.00) '
                f'(layers "*.Cu" "*.Mask") {net_clause(net)} (uuid "{uid(f"u1-t{i}")}"))'
            )
        for i, (name, net) in enumerate(bot_defs):
            dx, dy = i * 2.54, 15.24
            px, py = x0 + dx, y_top + dy
            coords[name] = (px, py)
            shape = "rect" if i == 0 else "circle"
            self._rec_pad(px, py, 1.65, net, f"U1.{name}")
            pads.append(
                f'    (pad "{i + 10}" thru_hole {shape} (at {fmt(dx)} {fmt(dy)}) (size 1.65 1.65) (drill 1.00) '
                f'(layers "*.Cu" "*.Mask") {net_clause(net)} (uuid "{uid(f"u1-b{i}")}"))'
            )
        bx0, bx1 = -1.60, 8 * 2.54 + 1.60
        by0, by1 = -1.40, 15.24 + 1.40
        # USB-C extends ~1.5 mm past RP2040-Zero left PCB edge (bx0 = -1.60 -> -3.10 = X=0.0 flush!)
        fp = f"""  (footprint "BMA800XL:Waveshare_RP2040_Zero_2x9"
    (layer "F.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(x0)} {fmt(y_top)})
    (property "Reference" "{ref}" (at 11.5 4.2) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 1.0 1.0) (thickness 0.16))))
    (property "Value" "RP2040-Zero" (at 11.5 6.4) (layer "F.SilkS") (uuid "{uid('val-' + ref)}") (effects (font (size 0.95 0.95) (thickness 0.15))))
    (fp_rect (start {fmt(bx0)} {fmt(by0)}) (end {fmt(bx1)} {fmt(by1)}) (stroke (width 0.15) (type solid)) (fill none) (layer "F.Fab") (uuid "{uid('u1-fab')}"))
    (fp_rect (start {fmt(bx0 - 0.3)} {fmt(by0 - 0.3)}) (end {fmt(bx1 + 0.3)} {fmt(by1 + 0.3)}) (stroke (width 0.12) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid('u1-cy')}"))
    (fp_line (start {fmt(bx0)} 2.0) (end {fmt(bx0)} 13.24) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('u1-skl')}"))
    (fp_line (start {fmt(bx1)} 2.0) (end {fmt(bx1)} 13.24) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('u1-skr')}"))
    (fp_rect (start {fmt(bx0 - 1.5)} 3.12) (end {fmt(bx0)} 12.12) (stroke (width 0.15) (type solid)) (fill none) (layer "F.Fab") (uuid "{uid('u1-usb-fab')}"))
    (fp_line (start {fmt(bx0 - 1.0)} 3.12) (end {fmt(bx0)} 3.12) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('u1-usb1')}"))
    (fp_line (start {fmt(bx0 - 1.0)} 12.12) (end {fmt(bx0)} 12.12) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('u1-usb2')}"))
    (fp_text user "<-- USB-C" (at 11.5 8.5) (layer "F.SilkS") (uuid "{uid('u1-usbt')}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (fp_text user "GP0" (at 0.0 2.5) (layer "F.SilkS") (uuid "{uid('u1-lgp0')}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (fp_text user "5V" (at 0.0 12.4 90) (layer "F.SilkS") (uuid "{uid('u1-l5v')}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (fp_text user "GND" (at 2.54 12.1 90) (layer "F.SilkS") (uuid "{uid('u1-lgnd')}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (fp_text user "3V3" (at 5.08 12.1 90) (layer "F.SilkS") (uuid "{uid('u1-l3v3')}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (fp_text user "29" (at 7.62 12.4 90) (layer "F.SilkS") (uuid "{uid('u1-l29')}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (fp_text user "28" (at 10.16 12.4 90) (layer "F.SilkS") (uuid "{uid('u1-l28')}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (fp_text user "27" (at 12.70 12.4 90) (layer "F.SilkS") (uuid "{uid('u1-l27')}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (fp_text user "26" (at 15.24 12.4 90) (layer "F.SilkS") (uuid "{uid('u1-l26')}") (effects (font (size 0.8 0.8) (thickness 0.14))))
{chr(10).join(pads)}
  )"""
        self.footprints.append(fp)
        return coords

    def add_de9_male_ra(self, ref: str, label: str, xc: float, y_edge: float, pin_nets: dict) -> dict:
        y_mount = y_edge - 9.12
        y_back = y_edge - 10.54
        y_front = y_edge - 7.70
        coords = {}
        pads = []
        for idx, p in enumerate(range(1, 6)):
            dx = (idx - 2) * 2.77
            dy = y_back - y_mount
            px, py = xc + dx, y_back
            coords[p] = (px, py)
            shape = "rect" if p == 1 else "circle"
            self._rec_pad(px, py, 1.80, pin_nets[p], f"{ref}.{p}")
            pads.append(
                f'    (pad "{p}" thru_hole {shape} (at {fmt(dx)} {fmt(dy)}) (size 1.80 1.80) (drill 1.05) '
                f'(layers "*.Cu" "*.Mask") {net_clause(pin_nets[p])} (uuid "{uid(f"{ref}-p{p}")}"))'
            )
        for idx, p in enumerate(range(6, 10)):
            dx = (idx - 1.5) * 2.77
            dy = y_front - y_mount
            px, py = xc + dx, y_front
            coords[p] = (px, py)
            self._rec_pad(px, py, 1.80, pin_nets[p], f"{ref}.{p}")
            pads.append(
                f'    (pad "{p}" thru_hole circle (at {fmt(dx)} {fmt(dy)}) (size 1.80 1.80) (drill 1.05) '
                f'(layers "*.Cu" "*.Mask") {net_clause(pin_nets[p])} (uuid "{uid(f"{ref}-p{p}")}"))'
            )
        for side, dx in (("L", -12.495), ("R", 12.495)):
            self._rec_pad(xc + dx, y_mount, 4.60, "GND", f"{ref}.SH{side}")
            pads.append(
                f'    (pad "SH" thru_hole circle (at {fmt(dx)} 0) (size 4.60 4.60) (drill 3.20) '
                f'(layers "*.Cu" "*.Mask") {net_clause("GND")} (uuid "{uid(f"{ref}-sh{side}")}"))'
            )
        fp = f"""  (footprint "Connector_Dsub:DSUB-9_Pins_Horizontal_P2.77x2.84mm_EdgePinOffset7.70mm_Housed_MountingHolesOffset9.12mm"
    (layer "F.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(xc)} {fmt(y_mount)})
    (property "Reference" "{ref}" (at 0 5.0) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 1.1 1.1) (thickness 0.16))))
    (property "Value" "DE9_Male_RA" (at 0 7.4) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.9 0.9) (thickness 0.15))))
    (fp_text user "{label}" (at 0 7.1) (layer "F.SilkS") (uuid "{uid(ref + '-lbl')}") (effects (font (size 0.95 0.95) (thickness 0.15))))
    (fp_rect (start -15.40 -3.20) (end 15.40 9.12) (stroke (width 0.12) (type solid)) (fill none) (layer "F.Fab") (uuid "{uid(ref + '-fab')}"))
    (fp_rect (start -15.60 -3.40) (end 15.60 9.12) (stroke (width 0.12) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(ref + '-cy')}"))
    (fp_line (start -15.40 3.40) (end 15.40 3.40) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(ref + '-sk1')}"))
    (fp_line (start -15.40 3.40) (end -15.40 8.20) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(ref + '-sk2')}"))
    (fp_line (start 15.40 3.40) (end 15.40 8.20) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(ref + '-sk3')}"))
    (fp_line (start -9.80 -3.20) (end 9.80 -3.20) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(ref + '-sk4')}"))
{chr(10).join(pads)}
  )"""
        self.footprints.append(fp)
        return coords

    def add_axial_resistor(
        self,
        ref: str,
        value: str,
        x1: float,
        y1: float,
        x2: float,
        y2: float,
        net1: str,
        net2: str,
        ref_x: float = None,
        ref_y: float = None,
    ) -> None:
        self._rec_pad(x1, y1, 1.65, net1, f"{ref}.1")
        self._rec_pad(x2, y2, 1.65, net2, f"{ref}.2")
        cx, cy = (x1 + x2) / 2.0, (y1 + y2) / 2.0
        ang = math.degrees(math.atan2(y2 - y1, x2 - x1))
        half = math.hypot(x2 - x1, y2 - y1) / 2.0
        if ref_x is None:
            rx, ry = 0.0, -2.3
        else:
            dx, dy = ref_x - cx, ref_y - cy
            rad = math.radians(-ang)
            rx = dx * math.cos(rad) - dy * math.sin(rad)
            ry = dx * math.sin(rad) + dy * math.cos(rad)
        fp = f"""  (footprint "Resistor_THT:R_Axial_DIN0207_L6.3mm_D2.5mm_P10.16mm_Horizontal"
    (layer "F.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(cx)} {fmt(cy)} {fmt(-ang)})
    (property "Reference" "{ref}" (at {fmt(rx)} {fmt(ry)} {fmt(ang)}) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (property "Value" "{value}" (at 0 2.3 {fmt(ang)}) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (fp_rect (start -3.15 -1.25) (end 3.15 1.25) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(ref + '-sk')}"))
    (fp_line (start {fmt(-half + 1.05)} 0) (end -3.15 0) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(ref + '-l1')}"))
    (fp_line (start 3.15 0) (end {fmt(half - 1.05)} 0) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(ref + '-l2')}"))
    (fp_rect (start {fmt(-half - 1.0)} -1.55) (end {fmt(half + 1.0)} 1.55) (stroke (width 0.12) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(ref + '-cy')}"))
    (pad "1" thru_hole circle (at {fmt(-half)} 0) (size 1.65 1.65) (drill 0.85) (layers "*.Cu" "*.Mask") {net_clause(net1)} (uuid "{uid(ref + '-p1')}"))
    (pad "2" thru_hole circle (at {fmt(half)} 0) (size 1.65 1.65) (drill 0.85) (layers "*.Cu" "*.Mask") {net_clause(net2)} (uuid "{uid(ref + '-p2')}"))
  )"""
        self.footprints.append(fp)

    def add_diode_do41(
        self,
        ref: str,
        value: str,
        xa: float,
        ya: float,
        xk: float,
        yk: float,
        net_a: str,
        net_k: str,
    ) -> None:
        self._rec_pad(xa, ya, 1.85, net_a, f"{ref}.A")
        self._rec_pad(xk, yk, 1.85, net_k, f"{ref}.K")
        cx, cy = (xa + xk) / 2.0, (ya + yk) / 2.0
        ang = math.degrees(math.atan2(yk - ya, xk - xa))
        half = math.hypot(xk - xa, yk - ya) / 2.0
        fp = f"""  (footprint "Diode_THT:D_DO-41_SOD81_P10.16mm_Horizontal"
    (layer "F.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(cx)} {fmt(cy)} {fmt(-ang)})
    (property "Reference" "{ref}" (at 0 2.4 {fmt(ang)}) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (property "Value" "{value}" (at 0 -2.5 {fmt(ang)}) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (fp_rect (start -2.60 -1.35) (end 2.60 1.35) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(ref + '-sk')}"))
    (fp_line (start 1.70 -1.30) (end 1.70 1.30) (stroke (width 0.45) (type solid)) (layer "F.SilkS") (uuid "{uid(ref + '-band')}"))
    (fp_line (start {fmt(-half + 1.15)} 0) (end -2.60 0) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(ref + '-l1')}"))
    (fp_line (start 2.60 0) (end {fmt(half - 1.15)} 0) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(ref + '-l2')}"))
    (fp_rect (start {fmt(-half - 1.1)} -1.65) (end {fmt(half + 1.1)} 1.65) (stroke (width 0.12) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(ref + '-cy')}"))
    (pad "1" thru_hole circle (at {fmt(-half)} 0) (size 1.85 1.85) (drill 1.00) (layers "*.Cu" "*.Mask") {net_clause(net_a)} (uuid "{uid(ref + '-p1')}"))
    (pad "2" thru_hole rect (at {fmt(half)} 0) (size 1.85 1.85) (drill 1.00) (layers "*.Cu" "*.Mask") {net_clause(net_k)} (uuid "{uid(ref + '-p2')}"))
  )"""
        self.footprints.append(fp)

    def add_jumper_2pin(self, ref: str, x1: float, y1: float, net1: str, net2: str) -> tuple:
        x2, y2 = x1 + 2.54, y1
        self._rec_pad(x1, y1, 1.70, net1, f"{ref}.1")
        self._rec_pad(x2, y2, 1.70, net2, f"{ref}.2")
        fp = f"""  (footprint "Connector_PinHeader_2.54mm:PinHeader_1x02_P2.54mm_Vertical"
    (layer "F.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(x1)} {fmt(y1)})
    (property "Reference" "{ref}" (at 1.27 -2.3) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (property "Value" "5V_Jumper" (at 1.27 2.4) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (fp_rect (start -1.35 -1.35) (end 3.89 1.35) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(ref + '-sk')}"))
    (fp_rect (start -1.55 -1.55) (end 4.09 1.55) (stroke (width 0.12) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(ref + '-cy')}"))
    (pad "1" thru_hole rect (at 0 0) (size 1.70 1.70) (drill 1.00) (layers "*.Cu" "*.Mask") {net_clause(net1)} (uuid "{uid(ref + '-p1')}"))
    (pad "2" thru_hole circle (at 2.54 0) (size 1.70 1.70) (drill 1.00) (layers "*.Cu" "*.Mask") {net_clause(net2)} (uuid "{uid(ref + '-p2')}"))
  )"""
        self.footprints.append(fp)
        return (x1, y1), (x2, y2)

    def add_ceramic_cap(self, ref: str, x: float, y1: float, y2: float, net1: str, net2: str) -> None:
        self._rec_pad(x, y1, 1.60, net1, f"{ref}.1")
        self._rec_pad(x, y2, 1.60, net2, f"{ref}.2")
        cy = (y1 + y2) / 2.0
        half = abs(y2 - y1) / 2.0
        fp = f"""  (footprint "Capacitor_THT:C_Disc_D5.0mm_W2.5mm_P5.00mm"
    (layer "F.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(x)} {fmt(cy)})
    (property "Reference" "{ref}" (at 0 -4.2) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 0.85 0.85) (thickness 0.15))))
    (property "Value" "10nF_OPT" (at 0 4.2) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (fp_rect (start -1.25 -1.35) (end 1.25 1.35) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid(ref + '-sk')}"))
    (fp_rect (start -1.45 {fmt(-half - 1.0)}) (end 1.45 {fmt(half + 1.0)}) (stroke (width 0.12) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(ref + '-cy')}"))
    (pad "1" thru_hole circle (at 0 {fmt(-half)}) (size 1.60 1.60) (drill 0.80) (layers "*.Cu" "*.Mask") {net_clause(net1)} (uuid "{uid(ref + '-p1')}"))
    (pad "2" thru_hole circle (at 0 {fmt(half)}) (size 1.60 1.60) (drill 0.80) (layers "*.Cu" "*.Mask") {net_clause(net2)} (uuid "{uid(ref + '-p2')}"))
  )"""
        self.footprints.append(fp)

    def add_gnd_zone(self, w: float, h: float) -> None:
        m = 0.50
        self.zones.append(
            f"""  (zone
    (net {NET_ID["GND"]})
    (net_name "GND")
    (layer "B.Cu")
    (uuid "{uid('zone-gnd-b')}")
    (hatch edge 0.5)
    (connect_pads (clearance 0.30))
    (min_thickness 0.25)
    (filled_areas_thickness no)
    (fill yes (thermal_gap 0.35) (thermal_bridge_width 0.45))
    (polygon
      (pts
        (xy {fmt(m)} {fmt(m)})
        (xy {fmt(w - m)} {fmt(m)})
        (xy {fmt(w - m)} {fmt(h - m)})
        (xy {fmt(m)} {fmt(h - m)})
      )
    )
  )"""
        )

    def self_drc(self, w: float, h: float, min_clr: float = 0.22) -> list:
        """Geometric clearance and connectivity pre-check before KiCad DRC."""
        errs = []
        n = len(self.geo_segs)
        for i in range(n):
            a = self.geo_segs[i]
            for j in range(i + 1, n):
                b = self.geo_segs[j]
                if a[5] != b[5] or a[6] == b[6]:
                    continue
                d = seg_seg_dist((a[0], a[1]), (a[2], a[3]), (b[0], b[1]), (b[2], b[3]))
                clr = d - (a[4] + b[4]) / 2.0
                if clr < min_clr:
                    errs.append(f"SEG-SEG {a[5]} {a[6]} vs {b[6]}: clr={clr:.3f} mm")
        for s in self.geo_segs:
            for p in self.geo_pads:
                if p[3] and p[3] == s[6]:
                    continue
                d = point_seg_dist(p[0], p[1], s[0], s[1], s[2], s[3])
                clr = d - p[2] - s[4] / 2.0
                if clr < min_clr:
                    errs.append(f"SEG-PAD {s[5]} {s[6]} vs {p[4]}({p[3]}): clr={clr:.3f} mm")
        for i, v in enumerate(self.geo_vias):
            for p in self.geo_pads:
                if p[3] and p[3] == v[3]:
                    continue
                d = math.hypot(v[0] - p[0], v[1] - p[1])
                clr = d - v[2] - p[2]
                if clr < min_clr:
                    errs.append(f"VIA-PAD {v[3]} vs {p[4]}({p[3]}): clr={clr:.3f} mm")
            for j in range(i + 1, len(self.geo_vias)):
                v2 = self.geo_vias[j]
                if v[3] == v2[3]:
                    continue
                d = math.hypot(v[0] - v2[0], v[1] - v2[1])
                clr = d - v[2] - v2[2]
                if clr < min_clr:
                    errs.append(f"VIA-VIA {v[3]} vs {v2[3]}: clr={clr:.3f} mm")
            for s in self.geo_segs:
                if s[6] == v[3]:
                    continue
                d = point_seg_dist(v[0], v[1], s[0], s[1], s[2], s[3])
                clr = d - v[2] - s[4] / 2.0
                if clr < min_clr:
                    errs.append(f"VIA-SEG {v[3]} vs {s[6]}({s[5]}): clr={clr:.3f} mm")
        for s in self.geo_segs:
            for x, y in ((s[0], s[1]), (s[2], s[3])):
                if x < 0.6 or x > w - 0.6 or y < 0.6 or y > h - 0.6:
                    errs.append(f"EDGE {s[6]} at ({x:.2f},{y:.2f})")
        for net in NETS:
            if not net or net == "GND":
                continue
            nodes = []
            for p in self.geo_pads:
                if p[3] == net:
                    nodes.append((round(p[0], 3), round(p[1], 3), "THT"))
            if len(nodes) < 2:
                continue
            adj = {}

            def add_edge(u, v):
                adj.setdefault(u, set()).add(v)
                adj.setdefault(v, set()).add(u)

            for p in self.geo_pads:
                if p[3] == net:
                    k = (round(p[0], 3), round(p[1], 3))
                    add_edge((k, "F.Cu"), (k, "B.Cu"))
            for v in self.geo_vias:
                if v[3] == net:
                    k = (round(v[0], 3), round(v[1], 3))
                    add_edge((k, "F.Cu"), (k, "B.Cu"))
            for s in self.geo_segs:
                if s[6] == net:
                    k1 = (round(s[0], 3), round(s[1], 3))
                    k2 = (round(s[2], 3), round(s[3], 3))
                    add_edge((k1, s[5]), (k2, s[5]))
            start = ((nodes[0][0], nodes[0][1]), "F.Cu")
            seen = {start}
            stack = [start]
            while stack:
                cur = stack.pop()
                for nxt in adj.get(cur, ()):
                    if nxt not in seen:
                        seen.add(nxt)
                        stack.append(nxt)
            for nx, ny, _ in nodes[1:]:
                if ((nx, ny), "F.Cu") not in seen:
                    errs.append(f"UNCONNECTED net {net}: pad ({nx},{ny}) not reached from ({nodes[0][0]},{nodes[0][1]})")
        return errs

    def render(self) -> str:
        net_lines = "\n".join(f'  (net {i} "{name}")' for i, name in enumerate(NETS))
        parts = [
            """(kicad_pcb
  (version 20240108)
  (generator "bma800xl_hat_gen")
  (generator_version "2.0")
  (general
    (thickness 1.6)
    (legacy_teardrops no)
  )
  (paper "A4")
  (title_block
    (title "BMA800XL Dual DE-9 Atari Joystick & 4-Paddle RPi 5 Adapter (Enclosed Box)")
    (rev "2.0")
    (company "hall9003-arch / BM800Pad")
  )
  (layers
    (0 "F.Cu" signal)
    (31 "B.Cu" signal)
    (32 "B.Adhes" user "B.Adhesive")
    (33 "F.Adhes" user "F.Adhesive")
    (34 "B.Paste" user)
    (35 "F.Paste" user)
    (36 "B.SilkS" user "B.Silkscreen")
    (37 "F.SilkS" user "F.Silkscreen")
    (38 "B.Mask" user)
    (39 "F.Mask" user)
    (40 "Dwgs.User" user "User.Drawings")
    (41 "Cmts.User" user "User.Comments")
    (42 "Eco1.User" user "User.Eco1")
    (43 "Eco2.User" user "User.Eco2")
    (44 "Edge.Cuts" user)
    (45 "Margin" user)
    (46 "B.CrtYd" user "B.Courtyard")
    (47 "F.CrtYd" user "F.Courtyard")
    (48 "B.Fab" user)
    (49 "F.Fab" user)
  )
  (setup
    (pad_to_mask_clearance 0.05)
    (allow_soldermask_bridges_in_footprints no)
    (pcbplotparams
      (layerselection 0x00010fc_ffffffff)
      (plot_on_all_layers_selection 0x0000000_00000000)
      (disableapertmacros no)
      (usegerberextensions yes)
      (usegerberattributes yes)
      (usegerberadvancedattributes yes)
      (creategerberjobfile yes)
      (svgprecision 4)
      (plotframeref no)
      (viasonmask no)
      (mode 1)
      (useauxorigin no)
      (hpglpennumber 1)
      (hpglpenspeed 20)
      (hpglpendiameter 15.000000)
      (dxfpolygonmode yes)
      (dxfimperialunits yes)
      (dxfusepcbnewfont yes)
      (psnegative no)
      (psa4output no)
      (plotreference yes)
      (plotvalue no)
      (plotinvisibletext no)
      (sketchpadsonfab no)
      (subtractmaskfromsilk yes)
      (outputformat 1)
      (mirror no)
      (drillshape 1)
      (scaleselection 1)
      (outputdirectory "gerbers/")
    )
  )""",
            net_lines,
            *self.footprints,
            *self.graphics,
            *self.segments,
            *self.vias,
            *self.zones,
            ")",
        ]
        return "\n".join(parts) + "\n"


def build_clean_board() -> tuple:
    W, H = 86.0, 74.0
    pcb = PCBBuilder()
    pcb.add_rounded_rect_outline(W, H, 3.0)

    # 1. Four symmetric M3 corner mounting holes for 3D-printed enclosure (77.0 x 65.0 mm pitch)
    for ref, (mx, my) in (
        ("H1", (4.5, 4.5)),
        ("H2", (81.5, 4.5)),
        ("H3", (4.5, 69.5)),
        ("H4", (81.5, 69.5)),
    ):
        pcb.add_mounting_hole_m3(ref, mx, my)

    # 2. Top-mounted 2x20 IDC shrouded box header / pin header (40-pin ribbon cable to RPi 5)
    #    Centered at X = 43.00 mm (Pin 1 = 18.87, Pin 39 = 67.13; shroud X = 13.66..72.34, Y = 1.94..11.06)
    j3 = pcb.add_rpi_ribbon_header("J3", ox=18.87, oy=7.77)

    # 3. Waveshare RP2040-Zero (2x9 female sockets, USB-C flush at left edge X = 0.00 mm)
    u1 = pcb.add_rp2040_zero("U1", x0=3.10, y_top=21.00)

    # 4. Dedicated through-hole GND test pad right below U1 (directly stitched to U1.11 GND!)
    tp1 = pcb.add_test_point_gnd("TP1", x=4.00, y=42.50)

    # 5. Dual Right-Angle Male DE-9 Connectors along front edge (Y = 74.0 mm, 36.0 mm pitch)
    j1 = pcb.add_de9_male_ra(
        "J1",
        "PORT 1 (JOY1/PAD1)",
        xc=25.00,
        y_edge=H,
        pin_nets={
            1: "P1_UP",
            2: "P1_DOWN",
            3: "P1_LEFT",
            4: "P1_RIGHT",
            5: "POT1",
            6: "P1_FIRE",
            7: "P1_3V3_PROT",
            8: "GND",
            9: "POT0",
        },
    )
    j2 = pcb.add_de9_male_ra(
        "J2",
        "PORT 2 (JOY2/PAD2)",
        xc=61.00,
        y_edge=H,
        pin_nets={
            1: "P2_UP",
            2: "P2_DOWN",
            3: "P2_LEFT",
            4: "P2_RIGHT",
            5: "POT3",
            6: "P2_FIRE",
            7: "P2_3V3_PROT",
            8: "GND",
            9: "POT2",
        },
    )

    # 6. 5V Power Protection: JP1 (2-pin disconnect jumper) + D1 (1N5819 Schottky)
    #    JP1.1 = +5V_SW (16.33, 15.20), JP1.2 = +5V_PI (18.87, 15.20)
    #    D1.1 = Anode +5V_SW (13.26, 15.20), D1.2 = Cathode +5V_RP2040 (3.10, 15.20)
    jp1_1, jp1_2 = pcb.add_jumper_2pin("JP1", x1=16.33, y1=15.20, net1="+5V_SW", net2="+5V_PI")
    d1_a, d1_k = (13.26, 15.20), (3.10, 15.20)
    pcb.add_diode_do41("D1", "1N5819", d1_a[0], d1_a[1], d1_k[0], d1_k[1], "+5V_SW", "+5V_RP2040")

    # 7. R6 (330 Ohm UART3 RX Protection, horizontal between X=34.11 and X=44.27 at Y=16.50)
    r6_1, r6_2 = (34.11, 16.50), (44.27, 16.50)
    pcb.add_axial_resistor("R6", "330R", r6_1[0], r6_1[1], r6_2[0], r6_2[1], "UART_TX_RAW", "UART3_RX")

    # 8. Analog Divider & 3.3V Protection Resistors (vertical row below U1)
    r1a_1, r1a_2 = (8.50, 41.50), (8.50, 51.66)
    r5_1, r5_2 = (12.50, 41.50), (12.50, 51.66)
    r4_1, r4_2 = (16.50, 41.50), (16.50, 51.66)
    r3_1, r3_2 = (20.50, 41.50), (20.50, 51.66)
    r2_1, r2_2 = (24.50, 41.50), (24.50, 51.66)

    pcb.add_axial_resistor("R1A", "470R", r1a_1[0], r1a_1[1], r1a_2[0], r1a_2[1], "+3V3_RP2040", "P1_3V3_PROT", ref_x=6.0, ref_y=49.0)
    pcb.add_axial_resistor("R5", "220k", r5_1[0], r5_1[1], r5_2[0], r5_2[1], "POT3", "GND", ref_x=10.5, ref_y=46.6)
    pcb.add_axial_resistor("R4", "220k", r4_1[0], r4_1[1], r4_2[0], r4_2[1], "POT2", "GND", ref_x=14.5, ref_y=46.6)
    pcb.add_axial_resistor("R3", "220k", r3_1[0], r3_1[1], r3_2[0], r3_2[1], "POT1", "GND", ref_x=18.5, ref_y=46.6)
    pcb.add_axial_resistor("R2", "220k", r2_1[0], r2_1[1], r2_2[0], r2_2[1], "POT0", "GND", ref_x=22.5, ref_y=46.6)

    # 9. Upper-Right Bay (Y=23..33): Optional 10 nF ceramic caps (C1..C4) + R1B (470 Ohm Port 2)
    #    Pad 1 (GND) at TOP (Y=23.00), Pad 2 (POT0..3) at BOTTOM (Y=28.08)
    c1_g, c1_s = (46.00, 23.00), (46.00, 28.08)
    c2_g, c2_s = (49.80, 23.00), (49.80, 28.08)
    c3_g, c3_s = (53.60, 23.00), (53.60, 28.08)
    c4_g, c4_s = (57.40, 23.00), (57.40, 28.08)
    pcb.add_ceramic_cap("C1", c1_s[0], c1_g[1], c1_s[1], "GND", "POT0")
    pcb.add_ceramic_cap("C2", c2_s[0], c2_g[1], c2_s[1], "GND", "POT1")
    pcb.add_ceramic_cap("C3", c3_s[0], c3_g[1], c3_s[1], "GND", "POT2")
    pcb.add_ceramic_cap("C4", c4_s[0], c4_g[1], c4_s[1], "GND", "POT3")

    r1b_1, r1b_2 = (62.50, 22.00), (62.50, 32.16)
    pcb.add_axial_resistor("R1B", "470R", r1b_1[0], r1b_1[1], r1b_2[0], r1b_2[1], "+3V3_RP2040", "P2_3V3_PROT", ref_x=65.2, ref_y=27.0)

    # =========================================================================
    # COPPER ROUTING (F.Cu primary + clean non-crossing B.Cu bridges)
    # =========================================================================

    # --- 0. Explicit F.Cu GND stitch: U1.GND (5.64, 36.24) -> TP1 (4.00, 42.50) ---
    #        (In addition to full 4-spoke B.Cu GND plane connection on both pads!)
    pcb.add_track("GND", [u1["GND"], (5.64, 40.86), tp1], width=0.50, layer="F.Cu")

    # --- 1. 5V Power Chain: J3 Pin 2 -> JP1 -> D1 -> U1 5V (all F.Cu!) ---
    pcb.add_track("+5V_PI", [j3[2], (17.00, 5.23), (17.00, 12.60), (18.87, 14.47), jp1_2], width=0.55, layer="F.Cu")
    pcb.add_track("+5V_SW", [jp1_1, d1_a], width=0.55, layer="F.Cu")
    pcb.add_track("+5V_RP2040", [d1_k, (1.50, 16.80), (1.50, 34.64), u1["5V"]], width=0.50, layer="F.Cu")

    # --- 2. UART3 Bridge: U1 GP0 -> R6 -> J3 Pin 21 (all F.Cu!) ---
    pcb.add_track("UART_TX_RAW", [u1["GP0"], (3.10, 18.80), (31.81, 18.80), r6_1], width=0.30, layer="F.Cu")
    pcb.add_track("UART3_RX", [r6_2, j3[21]], width=0.30, layer="F.Cu")

    # --- 3. Port 1 Digital Bus (F.Cu vertical X = 36.2..41.0 -> J1 Pins 1,6,2,3,4) ---
    pcb.add_track("P1_UP", [j3[11], (31.57, 13.80), (36.20, 13.80), (36.20, 54.60), (19.46, 54.60), j1[1]], width=0.30, layer="F.Cu")

    pcb.add_track("P1_FIRE", [j3[16], (37.92, 6.50), (37.92, 9.10)], width=0.30, layer="F.Cu")
    pcb.add_via("P1_FIRE", 37.92, 9.10)
    pcb.add_track("P1_FIRE", [(37.92, 9.10), (37.92, 13.80), (37.40, 14.32)], width=0.30, layer="B.Cu")
    pcb.add_via("P1_FIRE", 37.40, 14.32)
    pcb.add_track("P1_FIRE", [(37.40, 14.32), (37.40, 55.80), (20.845, 55.80), j1[6]], width=0.30, layer="F.Cu")

    pcb.add_track("P1_DOWN", [j3[12], (32.84, 6.50), (32.84, 12.60), (38.60, 12.60), (38.60, 57.00), (22.23, 57.00), j1[2]], width=0.30, layer="F.Cu")
    pcb.add_track("P1_LEFT", [j3[13], (34.11, 11.40), (39.80, 11.40), (39.80, 58.20), (25.00, 58.20), j1[3]], width=0.30, layer="F.Cu")
    pcb.add_track("P1_RIGHT", [j3[15], (36.65, 10.30), (41.00, 10.30), (41.00, 59.40), (27.77, 59.40), j1[4]], width=0.30, layer="F.Cu")

    # --- 4. Port 2 Digital Bus (F.Cu vertical X = 67.2..72.0 -> J2 Pins 1,6,2,3,4) ---
    pcb.add_track("P2_UP", [j3[29], (54.43, 13.80), (67.20, 13.80), (67.20, 47.40), (55.46, 47.40), j2[1]], width=0.30, layer="F.Cu")

    pcb.add_track("P2_FIRE", [j3[35], (62.05, 9.20), (68.40, 9.20)], width=0.30, layer="F.Cu")
    pcb.add_via("P2_FIRE", 68.40, 9.20)
    pcb.add_track("P2_FIRE", [(68.40, 9.20), (68.40, 14.40)], width=0.30, layer="B.Cu")
    pcb.add_via("P2_FIRE", 68.40, 14.40)
    pcb.add_track("P2_FIRE", [(68.40, 14.40), (68.40, 48.60), (56.845, 48.60), j2[6]], width=0.30, layer="F.Cu")

    pcb.add_track("P2_DOWN", [j3[31], (56.97, 12.60), (69.60, 12.60), (69.60, 49.80), (58.23, 49.80), j2[2]], width=0.30, layer="F.Cu")
    pcb.add_track("P2_LEFT", [j3[32], (58.24, 6.50), (58.24, 11.40), (70.80, 11.40), (70.80, 51.00), (61.00, 51.00), j2[3]], width=0.30, layer="F.Cu")
    pcb.add_track("P2_RIGHT", [j3[33], (59.51, 10.20), (72.00, 10.20), (72.00, 52.20), (63.77, 52.20), j2[4]], width=0.30, layer="F.Cu")

    # --- 5. +3.3V Analog Supply (U1 3V3 -> R1A & R1B -> J1.7 & J2.7) ---
    pcb.add_track("+3V3_RP2040", [u1["3V3"], (8.18, 41.18), r1a_1], width=0.45, layer="F.Cu")
    # Route +3V3_RP2040 to R1B.1 (62.50, 22.00) on B.Cu: below U1 top row (Y=23.20), then up at X=32 to Y=20.40 above C1..C4
    pcb.add_track("+3V3_RP2040", [u1["3V3"], (8.18, 23.20), (31.00, 23.20), (33.80, 20.40), (60.90, 20.40), r1b_1], width=0.40, layer="B.Cu")

    # P1_3V3_PROT: R1A.2 (8.50, 51.66) -> outside J1.SHL -> below J1.6 (Y=69.50) -> J1.7 (23.615, 66.30) on B.Cu
    pcb.add_track("P1_3V3_PROT", [r1a_2, (8.50, 66.80), (11.20, 69.50), (23.615, 69.50), j1[7]], width=0.40, layer="B.Cu")

    # P2_3V3_PROT: R1B.2 (62.50, 32.16) -> down B.Cu -> X=59.615 (midway between J2.2 & J2.3) -> J2.7 (59.615, 66.30)
    pcb.add_track("P2_3V3_PROT", [r1b_2, (62.50, 34.40), (59.615, 37.285), j2[7]], width=0.40, layer="B.Cu")

    # --- 6. Analog Paddles POT0..POT3 (U1 -> R2..R5 on F.Cu; nested non-crossing B.Cu bus to C1..C4 & J1/J2) ---
    pcb.add_track("POT3", [u1["GP29"], (10.72, 39.72), r5_1], width=0.30, layer="F.Cu")
    pcb.add_track("POT2", [u1["GP28"], (13.26, 39.20), (16.50, 39.20), r4_1], width=0.30, layer="F.Cu")
    pcb.add_track("POT1", [u1["GP27"], (15.80, 38.70), (17.70, 38.70), (20.50, 41.50)], width=0.30, layer="F.Cu")
    pcb.add_track("POT0", [u1["GP26"], (18.34, 37.80), (22.30, 37.80), (24.50, 40.00), r2_1], width=0.30, layer="F.Cu")

    # Nested B.Cu horizontal bus (Y = 43.30, 44.70, 46.10, 47.50) with explicit T-junction nodes:
    # POT0 (topmost rail Y=43.30): R2.1 -> C1.2, and F.Cu hop at X=44.60 -> B.Cu X=42.80 -> Y=69.20 -> J1.9
    pcb.add_track("POT0", [r2_1, (24.50, 43.30), (44.60, 43.30), (46.00, 43.30), c1_s], width=0.30, layer="B.Cu")
    pcb.add_via("POT0", 44.60, 43.30)
    pcb.add_track("POT0", [(44.60, 43.30), (44.60, 49.20)], width=0.30, layer="F.Cu")
    pcb.add_via("POT0", 44.60, 49.20)
    pcb.add_track("POT0", [(44.60, 49.20), (44.60, 54.00), (42.80, 55.80), (42.80, 69.20), (29.155, 69.20), j1[9]], width=0.30, layer="B.Cu")

    # POT1 (rail Y=44.70): R3.1 -> C2.2, and F.Cu hop at X=43.00 -> B.Cu Y=53.80 -> X=30.54 -> J1.5
    pcb.add_track("POT1", [r3_1, (20.50, 44.70), (43.00, 44.70), (49.80, 44.70), c2_s], width=0.30, layer="B.Cu")
    pcb.add_via("POT1", 43.00, 44.70)
    pcb.add_track("POT1", [(43.00, 44.70), (43.00, 49.20)], width=0.30, layer="F.Cu")
    pcb.add_via("POT1", 43.00, 49.20)
    pcb.add_track("POT1", [(43.00, 49.20), (43.00, 53.80), (30.54, 53.80), j1[5]], width=0.30, layer="B.Cu")

    # POT2 (rail Y=46.10): R4.1 -> C3.2, and F.Cu hop over POT3 at X=51.60 -> B.Cu Y=69.20 -> J2.9
    pcb.add_track("POT2", [r4_1, (16.50, 46.10), (51.60, 46.10), (53.60, 46.10), c3_s], width=0.30, layer="B.Cu")
    pcb.add_via("POT2", 51.60, 46.10)
    pcb.add_track("POT2", [(51.60, 46.10), (51.60, 49.20)], width=0.30, layer="F.Cu")
    pcb.add_via("POT2", 51.60, 49.20)
    pcb.add_track("POT2", [(51.60, 49.20), (51.60, 69.20), (65.155, 69.20), j2[9]], width=0.30, layer="B.Cu")

    # POT3 (bottommost rail Y=47.50): R5.1 -> C4.2, and F.Cu hop over P2_3V3_PROT at Y=45.40 -> B.Cu -> J2.5
    pcb.add_track("POT3", [r5_1, (12.50, 47.50), (57.40, 47.50), (57.40, 45.40), c4_s], width=0.30, layer="B.Cu")
    pcb.add_via("POT3", 57.40, 45.40)
    pcb.add_track("POT3", [(57.40, 45.40), (65.40, 45.40)], width=0.30, layer="F.Cu")
    pcb.add_via("POT3", 65.40, 45.40)
    pcb.add_track("POT3", [(65.40, 45.40), (65.40, 62.30), j2[5]], width=0.30, layer="B.Cu")

    # --- 7. Solid Bottom-Layer GND Plane ---
    pcb.add_gnd_zone(W, H)

    # --- 8. Crisp Front & Back Silkscreen Documentation (all >= 0.80 mm height, zero pad overlaps!) ---
    pcb.add_silk_text("BMA800XL DUAL DE-9 ADAPTER", 61.5, 15.8, size=1.10, thickness=0.18, layer="F.SilkS")
    pcb.add_silk_text("RPi 5 • 2 Joy / 4 Paddles", 61.5, 18.0, size=0.85, thickness=0.15, layer="F.SilkS")
    pcb.add_silk_text("PULL JP1 FOR USB-C", 27.2, 13.0, size=0.80, thickness=0.14, layer="F.SilkS")
    pcb.add_silk_text("OPT 10nF", 51.7, 20.0, size=0.85, thickness=0.15, layer="F.SilkS")

    # Back silkscreen positioned strictly in open copper/mask region (X = 28..58, Y = 53..60)
    pcb.add_silk_text("BMA800XL Dual DE-9 Rev 2.0", 43.0, 54.0, size=1.10, thickness=0.16, layer="B.SilkS")
    pcb.add_silk_text("RPi 5 40-Pin Ribbon • 921.6k UART3", 43.0, 56.5, size=0.85, thickness=0.15, layer="B.SilkS")
    pcb.add_silk_text("Top-Mount 2x20 IDC Header (Pin 1 = Red)", 43.0, 58.8, size=0.85, thickness=0.15, layer="B.SilkS")

    return pcb, W, H


def main() -> int:
    out_path = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "bma800xl_dual_de9_hat.kicad_pcb"
    )
    pcb, w, h = build_clean_board()
    errs = pcb.self_drc(w, h, min_clr=0.20)
    if errs:
        print(f"SELF-DRC FAILED ({len(errs)} issues):", file=sys.stderr)
        for e in errs:
            print(f"  - {e}", file=sys.stderr)
        return 1
    with open(out_path, "w", encoding="utf-8", newline="\n") as f:
        f.write(pcb.render())
    print(f"Generated {out_path} ({len(pcb.footprints)} footprints, {len(pcb.segments)} segments, {len(pcb.vias)} vias) — SELF-DRC PASS (0 errors)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
