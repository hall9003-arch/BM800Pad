#!/usr/bin/env python3
"""
generate_hat_pcb.py - Generates the BMA800XL Dual DE-9 Raspberry Pi 5 HAT
KiCad 8 PCB (.kicad_pcb) with complete 2-layer routing, silkscreen, mounting
holes, bottom GND copper pour, and built-in geometric clearance verification.

Board specifications:
  - Form factor : 65.0 mm x 68.0 mm Extended Raspberry Pi 5 HAT (3.0 mm radius)
  - Mounting    : 4x official RPi 5 M2.5 NPTH holes at (3.5,3.5), (61.5,3.5),
                  (3.5,52.5), (61.5,52.5)
  - GPIO Header : Official 2x20 female HAT header (J3, bottom-mount) aligned to
                  Pin 1 = (8.37, 4.77), Pin 2 = (8.37, 2.23)
  - DE-9 Ports  : Dual right-angle Male DE-9 (J1 Port 1 @ X=16.50, J2 Port 2 @
                  X=48.50), standard 0.318" (8.08 mm) footprint matching TE
                  5747840-4 / Amphenol L717SDE09P1ACH4R / NorComp 182-009-113R531
  - MCU Socket  : Waveshare RP2040-Zero (U1, 2x9 2.54 mm headers, 15.24 mm row
                  pitch, component-side UP, USB-C pointing LEFT)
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
    # Check intersection first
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

    def add_mounting_hole(self, ref: str, x: float, y: float) -> None:
        self._rec_pad(x, y, 2.75, "", f"{ref}", is_npth=True)
        fp = f"""  (footprint "MountingHole:MountingHole_2.7mm_M2.5"
    (layer "F.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(x)} {fmt(y)})
    (property "Reference" "{ref}" (at 0 -4.0) (layer "F.Fab") (hide yes) (uuid "{uid('ref-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.12))))
    (property "Value" "M2.5" (at 0 4.0) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.12))))
    (fp_circle (center 0 0) (end 3.0 0) (stroke (width 0.12) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid('cy-' + ref)}"))
    (fp_circle (center 0 0) (end 2.9 0) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid('sk-' + ref)}"))
    (pad "" np_thru_hole circle (at 0 0) (size 2.75 2.75) (drill 2.75) (layers "*.Cu" "*.Mask") (uuid "{uid('pad-' + ref)}"))
  )"""
        self.footprints.append(fp)

    def add_rpi_header(self, ref: str) -> dict:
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
        ox, oy = 8.37, 4.77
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
        x0, x1 = -1.60, 19 * 2.54 + 1.60
        y0, y1 = -2.54 - 1.50, 1.50
        fp = f"""  (footprint "Connector_PinSocket_2.54mm:PinSocket_2x20_P2.54mm_Vertical"
    (layer "B.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(ox)} {fmt(oy)})
    (property "Reference" "{ref}" (at 24.13 2.5) (layer "F.Fab") (hide yes) (uuid "{uid('ref-' + ref)}") (effects (font (size 1.0 1.0) (thickness 0.15))))
    (property "Value" "RPi5_GPIO_2x20" (at 24.13 -4.0) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 1.0 1.0) (thickness 0.15))))
    (fp_rect (start {fmt(x0)} {fmt(y0)}) (end {fmt(x1)} {fmt(y1)}) (stroke (width 0.15) (type solid)) (fill none) (layer "B.SilkS") (uuid "{uid('j3-bsk')}"))
    (fp_rect (start {fmt(x0)} {fmt(y0)}) (end {fmt(x1)} {fmt(y1)}) (stroke (width 0.12) (type solid)) (fill none) (layer "B.CrtYd") (uuid "{uid('j3-bcy')}"))
    (fp_rect (start {fmt(x0)} {fmt(y0)}) (end {fmt(x1)} {fmt(y1)}) (stroke (width 0.12) (type solid)) (fill none) (layer "F.Fab") (uuid "{uid('j3-ffab')}"))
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
        fp = f"""  (footprint "BMA800XL:Waveshare_RP2040_Zero_2x9"
    (layer "F.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(x0)} {fmt(y_top)})
    (property "Reference" "{ref}" (at 10.16 4.8) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 1.0 1.0) (thickness 0.15))))
    (property "Value" "RP2040-Zero" (at 10.16 7.4) (layer "F.SilkS") (uuid "{uid('val-' + ref)}") (effects (font (size 0.95 0.95) (thickness 0.15))))
    (fp_rect (start {fmt(bx0)} {fmt(by0)}) (end {fmt(bx1)} {fmt(by1)}) (stroke (width 0.15) (type solid)) (fill none) (layer "F.Fab") (uuid "{uid('u1-fab')}"))
    (fp_rect (start {fmt(bx0 - 0.3)} {fmt(by0 - 0.3)}) (end {fmt(bx1 + 0.3)} {fmt(by1 + 0.3)}) (stroke (width 0.12) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid('u1-cy')}"))
    (fp_line (start {fmt(bx0)} 2.0) (end {fmt(bx0)} 13.24) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('u1-skl')}"))
    (fp_line (start {fmt(bx1)} 2.0) (end {fmt(bx1)} 13.24) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid('u1-skr')}"))
    (fp_rect (start {fmt(bx0 - 1.1)} 4.6) (end {fmt(bx0)} 10.6) (stroke (width 0.15) (type solid)) (fill none) (layer "F.SilkS") (uuid "{uid('u1-usb')}"))
    (fp_text user "<-- USB-C" (at 10.16 10.0) (layer "F.SilkS") (uuid "{uid('u1-usbt')}") (effects (font (size 0.85 0.85) (thickness 0.14))))
    (fp_text user "GP0" (at 0.0 2.1) (layer "F.SilkS") (uuid "{uid('u1-lgp0')}") (effects (font (size 0.7 0.7) (thickness 0.12))))
    (fp_text user "5V" (at 0.0 13.1) (layer "F.SilkS") (uuid "{uid('u1-l5v')}") (effects (font (size 0.7 0.7) (thickness 0.12))))
    (fp_text user "GND" (at 2.54 13.1) (layer "F.SilkS") (uuid "{uid('u1-lgnd')}") (effects (font (size 0.65 0.65) (thickness 0.12))))
    (fp_text user "3V3" (at 5.08 13.1) (layer "F.SilkS") (uuid "{uid('u1-l3v3')}") (effects (font (size 0.65 0.65) (thickness 0.12))))
    (fp_text user "29" (at 7.62 13.1) (layer "F.SilkS") (uuid "{uid('u1-l29')}") (effects (font (size 0.7 0.7) (thickness 0.12))))
    (fp_text user "28" (at 10.16 13.1) (layer "F.SilkS") (uuid "{uid('u1-l28')}") (effects (font (size 0.7 0.7) (thickness 0.12))))
    (fp_text user "27" (at 12.70 13.1) (layer "F.SilkS") (uuid "{uid('u1-l27')}") (effects (font (size 0.7 0.7) (thickness 0.12))))
    (fp_text user "26" (at 15.24 13.1) (layer "F.SilkS") (uuid "{uid('u1-l26')}") (effects (font (size 0.7 0.7) (thickness 0.12))))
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
        fp = f"""  (footprint "Connector_Dsub:DSUB-9_Male_Horizontal_P2.77x2.84mm_EdgePinOffset7.70mm_Housed_MountingHolesOffset9.12mm"
    (layer "F.Cu")
    (uuid "{uid('fp-' + ref)}")
    (at {fmt(xc)} {fmt(y_mount)})
    (property "Reference" "{ref}" (at 0 5.0) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 1.1 1.1) (thickness 0.16))))
    (property "Value" "DE9_Male_RA" (at 0 7.4) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.9 0.9) (thickness 0.14))))
    (fp_text user "{label}" (at 0 7.2) (layer "F.SilkS") (uuid "{uid(ref + '-lbl')}") (effects (font (size 0.95 0.95) (thickness 0.15))))
    (fp_rect (start -15.40 -3.20) (end 15.40 9.12) (stroke (width 0.12) (type solid)) (fill none) (layer "F.Fab") (uuid "{uid(ref + '-fab')}"))
    (fp_rect (start -15.60 -3.40) (end 15.60 9.30) (stroke (width 0.12) (type solid)) (fill none) (layer "F.CrtYd") (uuid "{uid(ref + '-cy')}"))
    (fp_line (start -15.40 3.40) (end 15.40 3.40) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(ref + '-sk1')}"))
    (fp_line (start -15.40 3.40) (end -15.40 8.80) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(ref + '-sk2')}"))
    (fp_line (start 15.40 3.40) (end 15.40 8.80) (stroke (width 0.15) (type solid)) (layer "F.SilkS") (uuid "{uid(ref + '-sk3')}"))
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
        # Place silkscreen reference in board coords via local transform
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
    (property "Reference" "{ref}" (at {fmt(rx)} {fmt(ry)} {fmt(ang)}) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.14))))
    (property "Value" "{value}" (at 0 2.3 {fmt(ang)}) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.12))))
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
    (property "Reference" "{ref}" (at 0 -2.4 {fmt(ang)}) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 0.85 0.85) (thickness 0.14))))
    (property "Value" "{value}" (at 0 2.5 {fmt(ang)}) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.12))))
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
    (property "Reference" "{ref}" (at 1.27 -2.1) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 0.85 0.85) (thickness 0.14))))
    (property "Value" "5V_Jumper" (at 1.27 2.4) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.8 0.8) (thickness 0.12))))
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
    (property "Reference" "{ref}" (at 0 -4.1) (layer "F.SilkS") (uuid "{uid('ref-' + ref)}") (effects (font (size 0.75 0.75) (thickness 0.13))))
    (property "Value" "10nF_OPT" (at 0 4.1) (layer "F.Fab") (hide yes) (uuid "{uid('val-' + ref)}") (effects (font (size 0.7 0.7) (thickness 0.12))))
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
        # 1. Segment vs segment clearance on same layer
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
        # 2. Segment vs pad clearance
        for s in self.geo_segs:
            for p in self.geo_pads:
                if p[3] and p[3] == s[6]:
                    continue
                d = point_seg_dist(p[0], p[1], s[0], s[1], s[2], s[3])
                clr = d - p[2] - s[4] / 2.0
                if clr < min_clr:
                    errs.append(f"SEG-PAD {s[5]} {s[6]} vs {p[4]}({p[3]}): clr={clr:.3f} mm")
        # 3. Via vs pad / via clearance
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
        # 4. Edge clearance for segments
        for s in self.geo_segs:
            for x, y in ((s[0], s[1]), (s[2], s[3])):
                if x < 0.6 or x > w - 0.6 or y < 0.6 or y > h - 0.6:
                    errs.append(f"EDGE {s[6]} at ({x:.2f},{y:.2f})")
        # 5. Connectivity check for every non-GND net
        for net in NETS:
            if not net or net == "GND":
                continue
            nodes = []
            for p in self.geo_pads:
                if p[3] == net:
                    nodes.append((round(p[0], 3), round(p[1], 3), "THT"))
            if len(nodes) < 2:
                continue
            # Build graph on (x, y, layer) where THT pads & vias bridge F.Cu <-> B.Cu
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
  (generator_version "1.0")
  (general
    (thickness 1.6)
    (legacy_teardrops no)
  )
  (paper "A4")
  (title_block
    (title "BMA800XL Dual DE-9 Atari Joystick & 4-Paddle HAT for Raspberry Pi 5")
    (rev "1.0")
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


def build_board() -> tuple:
    W, H = 65.0, 68.0
    pcb = PCBBuilder()
    pcb.add_rounded_rect_outline(W, H, 3.0)

    # 1. Official Raspberry Pi 5 M2.5 mounting holes
    for ref, (mx, my) in (
        ("H1", (3.5, 3.5)),
        ("H2", (61.5, 3.5)),
        ("H3", (3.5, 52.5)),
        ("H4", (61.5, 52.5)),
    ):
        pcb.add_mounting_hole(ref, mx, my)

    # 2. Official 40-pin Raspberry Pi 5 GPIO header (bottom-mounted female socket)
    j3 = pcb.add_rpi_header("J3")

    # 3. Waveshare RP2040-Zero (2x9 female sockets, USB-C pointing LEFT)
    u1 = pcb.add_rp2040_zero("U1", x0=4.00, y_top=18.00)

    # 4. Dual Right-Angle Male DE-9 Connectors along front edge (Y = 68.0 mm)
    j1 = pcb.add_de9_male_ra(
        "J1",
        "PORT 1 (JOY1/PAD1)",
        xc=16.50,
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
        xc=48.50,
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

    # 5. 5V Power Protection: JP1 (2-pin disconnect jumper) + D1 (1N5819 Schottky)
    jp1_1, jp1_2 = pcb.add_jumper_2pin("JP1", x1=8.37, y1=9.80, net1="+5V_PI", net2="+5V_SW")
    d1_a, d1_k = (14.16, 13.80), (4.00, 13.80)
    pcb.add_diode_do41("D1", "1N5819", d1_a[0], d1_a[1], d1_k[0], d1_k[1], "+5V_SW", "+5V_RP2040")

    # 6. R6 (330 Ohm UART3 RX Protection, horizontal between X=23.61 and X=33.77)
    r6_1, r6_2 = (23.61, 13.80), (33.77, 13.80)
    pcb.add_axial_resistor("R6", "330R", r6_1[0], r6_1[1], r6_2[0], r6_2[1], "UART_TX_RAW", "UART3_RX")

    # 7. Analog Divider & 3.3V Protection Resistors (neat vertical row below U1)
    r1a_1, r1a_2 = (7.50, 38.00), (7.50, 48.16)
    r5_1, r5_2 = (11.50, 38.00), (11.50, 48.16)
    r4_1, r4_2 = (15.50, 38.00), (15.50, 48.16)
    r3_1, r3_2 = (19.50, 38.00), (19.50, 48.16)
    r2_1, r2_2 = (23.50, 38.00), (23.50, 48.16)

    pcb.add_axial_resistor("R1A", "470R", r1a_1[0], r1a_1[1], r1a_2[0], r1a_2[1], "+3V3_RP2040", "P1_3V3_PROT", ref_x=5.0, ref_y=43.0)
    pcb.add_axial_resistor("R5", "220k", r5_1[0], r5_1[1], r5_2[0], r5_2[1], "POT3", "GND", ref_x=9.5, ref_y=43.0)
    pcb.add_axial_resistor("R4", "220k", r4_1[0], r4_1[1], r4_2[0], r4_2[1], "POT2", "GND", ref_x=13.5, ref_y=43.0)
    pcb.add_axial_resistor("R3", "220k", r3_1[0], r3_1[1], r3_2[0], r3_2[1], "POT1", "GND", ref_x=17.5, ref_y=43.0)
    pcb.add_axial_resistor("R2", "220k", r2_1[0], r2_1[1], r2_2[0], r2_2[1], "POT0", "GND", ref_x=21.5, ref_y=43.0)

    # 8. Upper-Right Bay (Y=20..31): Optional 10 nF ceramic caps (C1..C4) + R1B (470 Ohm Port 2)
    c1_1, c1_2 = (35.00, 21.00), (35.00, 26.08)
    c2_1, c2_2 = (38.50, 21.00), (38.50, 26.08)
    c3_1, c3_2 = (42.00, 21.00), (42.00, 26.08)
    c4_1, c4_2 = (45.50, 21.00), (45.50, 26.08)
    pcb.add_ceramic_cap("C1", c1_1[0], c1_1[1], c1_2[1], "POT0", "GND")
    pcb.add_ceramic_cap("C2", c2_1[0], c2_1[1], c2_2[1], "POT1", "GND")
    pcb.add_ceramic_cap("C3", c3_1[0], c3_1[1], c3_2[1], "POT2", "GND")
    pcb.add_ceramic_cap("C4", c4_1[0], c4_1[1], c4_2[1], "POT3", "GND")

    r1b_1, r1b_2 = (50.00, 21.00), (50.00, 31.16)
    pcb.add_axial_resistor("R1B", "470R", r1b_1[0], r1b_1[1], r1b_2[0], r1b_2[1], "+3V3_RP2040", "P2_3V3_PROT", ref_x=52.6, ref_y=26.0)

    # =========================================================================
    # COPPER ROUTING
    # =========================================================================

    # --- 1. 5V Power Chain: J3 Pin 2 -> JP1 -> D1 -> U1 5V (all F.Cu!) ---
    pcb.add_track("+5V_PI", [j3[2], (6.40, 2.23), (6.40, 7.83), jp1_1], width=0.55, layer="F.Cu")
    pcb.add_track("+5V_SW", [jp1_2, (14.16, 9.80), d1_a], width=0.55, layer="F.Cu")
    pcb.add_track("+5V_RP2040", [d1_k, (2.00, 15.80), (2.00, 31.24), u1["5V"]], width=0.50, layer="F.Cu")

    # --- 2. UART3 Bridge: U1 GP0 -> R6 -> J3 Pin 21 (all F.Cu!) ---
    pcb.add_track("UART_TX_RAW", [u1["GP0"], (4.00, 16.00), (21.41, 16.00), r6_1], width=0.30, layer="F.Cu")
    pcb.add_track("UART3_RX", [r6_2, j3[21]], width=0.30, layer="F.Cu")

    # --- 3. Port 1 Digital Bus (J3 Pins 11,12,13,15,16 -> J1 Pins 1,2,3,4,6) ---
    # Vertical bus columns in X = 26.2, 27.4, 28.6, 29.8, 31.0 (pass straight under R6 body!)
    # Monotonic order for zero-crossing fan-out into J1:
    #   X=26.20: P1_UP    -> J1.1 (10.96, 57.46)
    #   X=27.40: P1_FIRE  -> J1.6 (12.345, 60.30) [passes cleanly between J1.1 & J1.2]
    #   X=28.60: P1_DOWN  -> J1.2 (13.73, 57.46)
    #   X=29.80: P1_LEFT  -> J1.3 (16.50, 57.46)
    #   X=31.00: P1_RIGHT -> J1.4 (19.27, 57.46)
    pcb.add_track("P1_UP", [j3[11], (21.07, 10.80), (26.20, 10.80), (26.20, 50.60), (10.96, 50.60), j1[1]], width=0.30, layer="F.Cu")

    # P1_FIRE from J3.16 (26.15, 2.23) uses one short B.Cu bridge to land in X=27.40 cleanly
    pcb.add_track("P1_FIRE", [j3[16], (27.40, 3.48), (27.40, 6.20)], width=0.30, layer="F.Cu")
    pcb.add_via("P1_FIRE", 27.40, 6.20)
    pcb.add_track("P1_FIRE", [(27.40, 6.20), (27.40, 11.40)], width=0.30, layer="B.Cu")
    pcb.add_via("P1_FIRE", 27.40, 11.40)
    pcb.add_track("P1_FIRE", [(27.40, 11.40), (27.40, 51.80), (12.345, 51.80), j1[6]], width=0.30, layer="F.Cu")

    pcb.add_track("P1_DOWN", [j3[12], (22.34, 3.50), (22.34, 9.60), (28.60, 9.60), (28.60, 53.00), (13.73, 53.00), j1[2]], width=0.30, layer="F.Cu")
    pcb.add_track("P1_LEFT", [j3[13], (23.61, 8.40), (29.80, 8.40), (29.80, 54.20), (16.50, 54.20), j1[3]], width=0.30, layer="F.Cu")
    pcb.add_track("P1_RIGHT", [j3[15], (26.15, 7.20), (31.00, 7.20), (31.00, 55.40), (19.27, 55.40), j1[4]], width=0.30, layer="F.Cu")

    # --- 4. Port 2 Digital Bus (J3 Pins 29,31,32,33,35 -> J2 Pins 1,2,3,4,6) ---
    # Vertical bus on right side X = 54.6, 55.8, 57.0, 58.2, 59.4 (clears H2 & H4!)
    # Monotonic order into J2 (turning left above H4 at Y = 43.4..48.2):
    #   X=54.60: P2_UP    -> J2.1 (42.96, 57.46)
    #   X=55.80: P2_FIRE  -> J2.6 (44.345, 60.30) [passes cleanly between J2.1 & J2.2]
    #   X=57.00: P2_DOWN  -> J2.2 (45.73, 57.46)
    #   X=58.20: P2_LEFT  -> J2.3 (48.50, 57.46)
    #   X=59.40: P2_RIGHT -> J2.4 (51.27, 57.46)
    pcb.add_track("P2_UP", [j3[29], (43.93, 10.80), (54.60, 10.80), (54.60, 43.40), (42.96, 43.40), j2[1]], width=0.30, layer="F.Cu")

    # P2_FIRE from J3.35 (51.55, 4.77) hops under P2_DOWN/LEFT/RIGHT on short B.Cu bridge into X=55.80
    pcb.add_track("P2_FIRE", [j3[35], (51.55, 6.20), (55.80, 6.20)], width=0.30, layer="F.Cu")
    pcb.add_via("P2_FIRE", 55.80, 6.20)
    pcb.add_track("P2_FIRE", [(55.80, 6.20), (55.80, 11.40)], width=0.30, layer="B.Cu")
    pcb.add_via("P2_FIRE", 55.80, 11.40)
    pcb.add_track("P2_FIRE", [(55.80, 11.40), (55.80, 44.60), (44.345, 44.60), j2[6]], width=0.30, layer="F.Cu")

    pcb.add_track("P2_DOWN", [j3[31], (46.47, 9.60), (57.00, 9.60), (57.00, 45.80), (45.73, 45.80), j2[2]], width=0.30, layer="F.Cu")
    pcb.add_track("P2_LEFT", [j3[32], (47.74, 3.50), (47.74, 8.40), (58.20, 8.40), (58.20, 47.00), (48.50, 47.00), j2[3]], width=0.30, layer="F.Cu")
    pcb.add_track("P2_RIGHT", [j3[33], (49.01, 7.20), (59.40, 7.20), (59.40, 48.20), (51.27, 48.20), j2[4]], width=0.30, layer="F.Cu")

    # --- 5. +3.3V Analog Supply (U1 3V3 -> R1A & R1B -> J1 Pin 7 & J2 Pin 7) ---
    pcb.add_track("+3V3_RP2040", [u1["3V3"], (9.08, 36.42), r1a_1], width=0.45, layer="F.Cu")
    # Branch to R1B p1 (50.00, 21.00) via B.Cu corridor Y=17.40 (above U1, below R6) -> X=50.00
    pcb.add_via("+3V3_RP2040", 9.08, 35.40)
    pcb.add_track("+3V3_RP2040", [(9.08, 35.40), (9.08, 30.80), (50.00, 30.80)], width=0.40, layer="B.Cu")
    # Wait: R1B p2 is at (50.00, 31.16) (different net)! Route +3V3_RP2040 to R1B p1 (50.00, 21.00) at Y=19.20!
    pcb.segments.pop()
    pcb.geo_segs.pop()
    pcb.segments.pop()
    pcb.geo_segs.pop()
    pcb.vias.pop()
    pcb.geo_vias.pop()

    # Clean B.Cu bridge for +3V3_RP2040 along Y=35.40 -> X=52.40 -> Y=21.00 -> R1B p1 (50.00, 21.00)
    pcb.add_via("+3V3_RP2040", 9.08, 35.40)
    pcb.add_track("+3V3_RP2040", [(9.08, 35.40), (52.40, 35.40), (52.40, 21.00), r1b_1], width=0.40, layer="B.Cu")

    # P1_3V3_PROT: R1A p2 (7.50, 48.16) -> below J1 Pin 6 (Y=63.20) -> J1 Pin 7 (15.115, 60.30) on B.Cu
    pcb.add_track("P1_3V3_PROT", [r1a_2, (7.50, 56.50), (9.60, 58.60), (9.60, 63.20), (15.115, 63.20), j1[7]], width=0.40, layer="B.Cu")

    # P2_3V3_PROT: R1B p2 (50.00, 31.16) -> down B.Cu -> between J2.2 & J2.3 (X=47.115) -> J2 Pin 7 (47.115, 60.30)
    pcb.add_track("P2_3V3_PROT", [r1b_2, (50.00, 33.40), (47.115, 36.285), j2[7]], width=0.40, layer="B.Cu")

    # --- 6. Analog Paddles POT0..POT3 (U1 -> R2..R5 -> C1..C4 -> J1/J2 Pins 9 & 5) ---
    # U1 bottom row (Y=33.24) -> R5..R2 top pads (Y=38.00) on F.Cu
    pcb.add_track("POT3", [u1["GP29"], (11.50, 33.36), r5_1], width=0.30, layer="F.Cu")
    pcb.add_track("POT2", [u1["GP28"], (14.16, 36.66), r4_1], width=0.30, layer="F.Cu")
    pcb.add_track("POT1", [u1["GP27"], (16.70, 35.20), r3_1], width=0.30, layer="F.Cu")
    pcb.add_track("POT0", [u1["GP26"], (19.24, 34.40), (21.50, 34.40), (23.50, 36.40), r2_1], width=0.30, layer="F.Cu")

    # POT0 (R2.1 @ 23.50, 38.00):
    #   -> up B.Cu to C1.1 (35.00, 21.00) via X=24.60, Y=29.20, X=35.00
    #   -> down B.Cu between R3.2 & R2.2 (X=21.50) -> J1.9 (20.655, 60.30)
    pcb.add_track("POT0", [r2_1, (23.50, 36.80), (33.60, 36.80), (33.60, 22.40), c1_1], width=0.30, layer="B.Cu")
    pcb.add_track("POT0", [r2_1, (21.50, 40.00), (21.50, 59.455), j1[9]], width=0.30, layer="B.Cu")

    # POT1 (R3.1 @ 19.50, 38.00):
    #   -> B.Cu to C2.1 (38.50, 21.00) via Y=38.20 -> X=37.00 -> C2.1
    #   -> down B.Cu between R4.2 & R3.2 (X=17.50) -> below J1.4 -> J1.5 (22.04, 57.46)
    pcb.add_track("POT1", [r3_1, (19.50, 39.60), (20.40, 39.60), (20.40, 39.60)], width=0.30, layer="B.Cu")
    pcb.segments.pop()
    pcb.geo_segs.pop()
    pcb.segments.pop()
    pcb.geo_segs.pop()

    # Clean non-crossing B.Cu routing for POT0..POT3 to C1..C4 & J1/J2:
    # Remove the preliminary POT0 segments so all 4 POT nets follow one clean parallel bus!
    for _ in range(7):
        pcb.segments.pop()
        pcb.geo_segs.pop()

    # Parallel B.Cu horizontal bus between Y=38.00 (R2..R5 p1) and Y=48.16 (R2..R5 p2):
    #   POT0 (R2.1 @ 23.50, 38.00): Y=38.00 -> X=35.00 -> up to C1.1 (35.00, 21.00)
    #                               AND down X=21.50 -> (21.50, 59.455) -> J1.9 (20.655, 60.30)
    #   POT1 (R3.1 @ 19.50, 38.00): Y=39.60 -> X=38.50 -> up to C2.1 (38.50, 21.00)
    #                               AND down X=17.50 -> (17.50, 55.60) -> (23.60, 55.60) -> J1.5 (22.04, 57.46)
    #   POT2 (R4.1 @ 15.50, 38.00): Y=41.20 -> X=42.00 -> up to C3.1 (42.00, 21.00)
    #                               AND from (42.00, 41.20) -> down X=42.00 -> (42.00, 56.00) -> (52.655, 63.20) -> J2.9 (52.655, 60.30)
    #   POT3 (R5.1 @ 11.50, 38.00): Y=42.80 -> X=45.50 -> up to C4.1 (45.50, 21.00)
    #                               AND from (45.50, 42.80) -> (53.20, 42.80) -> (54.04, 43.64) -> J2.5 (54.04, 57.46)
    # Check crossings among POT0..POT3 on B.Cu:
    #   - POT0 horizontal at Y=38.00 (X=23.5..35.0): clears R2..R5 p1 (X<=23.5) and C1..C4 p2 (Y=26.08)!
    #     Wait: POT0 vertical at X=35.00 goes UP to C1.1 (35.00, 21.00), passing THROUGH C1.2 (35.00, 26.08 GND)!
    #     -> Step 1.75 mm left to X=33.25 around C1.2! Same for C2.2 (36.75), C3.2 (40.25), C4.2 (43.75)!
    #   - Check +3V3_RP2040 B.Cu horizontal at Y=35.40 (X=9.08..52.40):
    #     Wait: POT0..POT3 going UP from Y=38..42.8 to Y=21.00 would cross Y=35.40 on B.Cu!
    #     -> Route +3V3_RP2040 branch to R1B on F.Cu ABOVE U1? No, P1 digital uses F.Cu!
    #     -> Route +3V3_RP2040 branch on B.Cu at Y=19.20 (ABOVE C1..C4 at Y=21.00!!):
    #        U1 3V3 (9.08, 33.24) -> via (9.08, 35.40)? No, put via at (9.08, 29.80) inside U1's empty body ->
    #        straight UP B.Cu at X=9.08 to Y=19.20 -> right to X=50.00 -> R1B.1 (50.00, 21.00)!
    #        ZERO crossings with POT0..POT3!!

    # Replace +3V3_RP2040 B.Cu bridge cleanly at Y=19.20 (above C1..C4!):
    # Pop the previous +3V3_RP2040 B.Cu track (3 segs) + via + P1/P2_3V3_PROT + POT3..0 F.Cu (actually pop cleanly by building cleanly!)
    return pcb, W, H


def build_clean_board() -> tuple:
    W, H = 65.0, 68.0
    pcb = PCBBuilder()
    pcb.add_rounded_rect_outline(W, H, 3.0)

    # 1. Official Raspberry Pi 5 M2.5 mounting holes
    for ref, (mx, my) in (
        ("H1", (3.5, 3.5)),
        ("H2", (61.5, 3.5)),
        ("H3", (3.5, 52.5)),
        ("H4", (61.5, 52.5)),
    ):
        pcb.add_mounting_hole(ref, mx, my)

    # 2. Official 40-pin Raspberry Pi 5 GPIO header (bottom-mounted female socket)
    j3 = pcb.add_rpi_header("J3")

    # 3. Waveshare RP2040-Zero (2x9 female sockets, USB-C pointing LEFT)
    u1 = pcb.add_rp2040_zero("U1", x0=4.00, y_top=18.00)

    # 4. Dual Right-Angle Male DE-9 Connectors along front edge (Y = 68.0 mm)
    j1 = pcb.add_de9_male_ra(
        "J1",
        "PORT 1 (JOY1/PAD1)",
        xc=16.50,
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
        xc=48.50,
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

    # 5. 5V Power Protection: JP1 (2-pin disconnect jumper) + D1 (1N5819 Schottky)
    jp1_1, jp1_2 = pcb.add_jumper_2pin("JP1", x1=8.37, y1=9.80, net1="+5V_PI", net2="+5V_SW")
    d1_a, d1_k = (14.16, 13.80), (4.00, 13.80)
    pcb.add_diode_do41("D1", "1N5819", d1_a[0], d1_a[1], d1_k[0], d1_k[1], "+5V_SW", "+5V_RP2040")

    # 6. R6 (330 Ohm UART3 RX Protection, horizontal between X=23.61 and X=33.77)
    r6_1, r6_2 = (23.61, 13.80), (33.77, 13.80)
    pcb.add_axial_resistor("R6", "330R", r6_1[0], r6_1[1], r6_2[0], r6_2[1], "UART_TX_RAW", "UART3_RX")

    # 7. Analog Divider & 3.3V Protection Resistors (vertical row below U1)
    r1a_1, r1a_2 = (7.50, 38.00), (7.50, 48.16)
    r5_1, r5_2 = (11.50, 38.00), (11.50, 48.16)
    r4_1, r4_2 = (15.50, 38.00), (15.50, 48.16)
    r3_1, r3_2 = (19.50, 38.00), (19.50, 48.16)
    r2_1, r2_2 = (23.50, 38.00), (23.50, 48.16)

    pcb.add_axial_resistor("R1A", "470R", r1a_1[0], r1a_1[1], r1a_2[0], r1a_2[1], "+3V3_RP2040", "P1_3V3_PROT", ref_x=5.0, ref_y=43.0)
    pcb.add_axial_resistor("R5", "220k", r5_1[0], r5_1[1], r5_2[0], r5_2[1], "POT3", "GND", ref_x=9.5, ref_y=43.0)
    pcb.add_axial_resistor("R4", "220k", r4_1[0], r4_1[1], r4_2[0], r4_2[1], "POT2", "GND", ref_x=13.5, ref_y=43.0)
    pcb.add_axial_resistor("R3", "220k", r3_1[0], r3_1[1], r3_2[0], r3_2[1], "POT1", "GND", ref_x=17.5, ref_y=43.0)
    pcb.add_axial_resistor("R2", "220k", r2_1[0], r2_1[1], r2_2[0], r2_2[1], "POT0", "GND", ref_x=21.5, ref_y=43.0)

    # 8. Upper-Right Bay (Y=22..32): Optional 10 nF ceramic caps (C1..C4) + R1B (470 Ohm Port 2)
    # Note: pad 1 (signal) at BOTTOM (Y=27.08), pad 2 (GND) at TOP (Y=22.00) so signals enter cleanly from below!
    c1_2, c1_1 = (35.00, 22.00), (35.00, 27.08)
    c2_2, c2_1 = (38.50, 22.00), (38.50, 27.08)
    c3_2, c3_1 = (42.00, 22.00), (42.00, 27.08)
    c4_2, c4_1 = (45.50, 22.00), (45.50, 27.08)
    pcb.add_ceramic_cap("C1", c1_1[0], c1_2[1], c1_1[1], "GND", "POT0")
    pcb.add_ceramic_cap("C2", c2_1[0], c2_2[1], c2_1[1], "GND", "POT1")
    pcb.add_ceramic_cap("C3", c3_1[0], c3_2[1], c3_1[1], "GND", "POT2")
    pcb.add_ceramic_cap("C4", c4_1[0], c4_2[1], c4_1[1], "GND", "POT3")

    r1b_1, r1b_2 = (50.00, 21.00), (50.00, 31.16)
    pcb.add_axial_resistor("R1B", "470R", r1b_1[0], r1b_1[1], r1b_2[0], r1b_2[1], "+3V3_RP2040", "P2_3V3_PROT", ref_x=52.6, ref_y=26.0)

    # =========================================================================
    # COPPER ROUTING (F.Cu primary + clean non-crossing B.Cu bridges)
    # =========================================================================

    # --- 1. 5V Power Chain: J3 Pin 2 -> JP1 -> D1 -> U1 5V (all F.Cu!) ---
    pcb.add_track("+5V_PI", [j3[2], (6.40, 2.23), (6.40, 7.83), jp1_1], width=0.55, layer="F.Cu")
    pcb.add_track("+5V_SW", [jp1_2, (14.16, 9.80), d1_a], width=0.55, layer="F.Cu")
    pcb.add_track("+5V_RP2040", [d1_k, (2.00, 15.80), (2.00, 31.24), u1["5V"]], width=0.50, layer="F.Cu")

    # --- 2. UART3 Bridge: U1 GP0 -> R6 -> J3 Pin 21 (all F.Cu!) ---
    pcb.add_track("UART_TX_RAW", [u1["GP0"], (4.00, 16.00), (21.41, 16.00), r6_1], width=0.30, layer="F.Cu")
    pcb.add_track("UART3_RX", [r6_2, j3[21]], width=0.30, layer="F.Cu")

    # --- 3. Port 1 Digital Bus (F.Cu vertical X = 26.2..31.0 -> J1 Pins 1,6,2,3,4) ---
    pcb.add_track("P1_UP", [j3[11], (21.07, 10.80), (26.20, 10.80), (26.20, 50.60), (10.96, 50.60), j1[1]], width=0.30, layer="F.Cu")

    pcb.add_track("P1_FIRE", [j3[16], (27.40, 3.48), (27.40, 6.20)], width=0.30, layer="F.Cu")
    pcb.add_via("P1_FIRE", 27.40, 6.20)
    pcb.add_track("P1_FIRE", [(27.40, 6.20), (27.40, 11.40)], width=0.30, layer="B.Cu")
    pcb.add_via("P1_FIRE", 27.40, 11.40)
    pcb.add_track("P1_FIRE", [(27.40, 11.40), (27.40, 51.80), (12.345, 51.80), j1[6]], width=0.30, layer="F.Cu")

    pcb.add_track("P1_DOWN", [j3[12], (22.34, 3.50), (22.34, 9.60), (28.60, 9.60), (28.60, 53.00), (13.73, 53.00), j1[2]], width=0.30, layer="F.Cu")
    pcb.add_track("P1_LEFT", [j3[13], (23.61, 8.40), (29.80, 8.40), (29.80, 54.20), (16.50, 54.20), j1[3]], width=0.30, layer="F.Cu")
    pcb.add_track("P1_RIGHT", [j3[15], (26.15, 7.20), (31.00, 7.20), (31.00, 55.40), (19.27, 55.40), j1[4]], width=0.30, layer="F.Cu")

    # --- 4. Port 2 Digital Bus (F.Cu vertical X = 54.6..59.4 -> J2 Pins 1,6,2,3,4) ---
    pcb.add_track("P2_UP", [j3[29], (43.93, 10.80), (54.60, 10.80), (54.60, 43.40), (42.96, 43.40), j2[1]], width=0.30, layer="F.Cu")

    pcb.add_track("P2_FIRE", [j3[35], (51.55, 6.20), (55.80, 6.20)], width=0.30, layer="F.Cu")
    pcb.add_via("P2_FIRE", 55.80, 6.20)
    pcb.add_track("P2_FIRE", [(55.80, 6.20), (55.80, 11.40)], width=0.30, layer="B.Cu")
    pcb.add_via("P2_FIRE", 55.80, 11.40)
    pcb.add_track("P2_FIRE", [(55.80, 11.40), (55.80, 44.60), (44.345, 44.60), j2[6]], width=0.30, layer="F.Cu")

    pcb.add_track("P2_DOWN", [j3[31], (46.47, 9.60), (57.00, 9.60), (57.00, 45.80), (45.73, 45.80), j2[2]], width=0.30, layer="F.Cu")
    pcb.add_track("P2_LEFT", [j3[32], (47.74, 3.50), (47.74, 8.40), (58.20, 8.40), (58.20, 47.00), (48.50, 47.00), j2[3]], width=0.30, layer="F.Cu")
    pcb.add_track("P2_RIGHT", [j3[33], (49.01, 7.20), (59.40, 7.20), (59.40, 48.20), (51.27, 48.20), j2[4]], width=0.30, layer="F.Cu")

    # --- 5. +3.3V Analog Supply (U1 3V3 -> R1A & R1B -> J1.7 & J2.7) ---
    pcb.add_track("+3V3_RP2040", [u1["3V3"], (9.08, 36.42), r1a_1], width=0.45, layer="F.Cu")
    # Route +3V3_RP2040 to R1B.1 (50.00, 21.00) on B.Cu UP through U1 center (X=9.08) -> Y=19.80 -> X=50.00 -> R1B.1
    # (Strictly ABOVE C1..C4 GND pads at Y=22.00 -> ZERO crossings with POT0..POT3!)
    pcb.add_track("+3V3_RP2040", [u1["3V3"], (9.08, 19.80), (48.80, 19.80), r1b_1], width=0.40, layer="B.Cu")

    # P1_3V3_PROT: R1A.2 (7.50, 48.16) -> below J1.6 (Y=63.20) -> J1.7 (15.115, 60.30) on B.Cu
    pcb.add_track("P1_3V3_PROT", [r1a_2, (7.50, 56.50), (9.60, 58.60), (9.60, 63.20), (15.115, 63.20), j1[7]], width=0.40, layer="B.Cu")

    # P2_3V3_PROT: R1B.2 (50.00, 31.16) -> down B.Cu -> X=47.115 (midway between J2.2 & J2.3) -> J2.7 (47.115, 60.30)
    pcb.add_track("P2_3V3_PROT", [r1b_2, (50.00, 33.40), (47.115, 36.285), j2[7]], width=0.40, layer="B.Cu")

    # --- 6. Analog Paddles POT0..POT3 (U1 -> R2..R5 on F.Cu; R2..R5 -> C1..C4 & J1/J2 on B.Cu) ---
    pcb.add_track("POT3", [u1["GP29"], (11.50, 33.36), r5_1], width=0.30, layer="F.Cu")
    pcb.add_track("POT2", [u1["GP28"], (14.16, 36.66), r4_1], width=0.30, layer="F.Cu")
    pcb.add_track("POT1", [u1["GP27"], (16.70, 35.20), r3_1], width=0.30, layer="F.Cu")
    pcb.add_track("POT0", [u1["GP26"], (19.24, 34.40), (21.50, 34.40), (23.50, 36.40), r2_1], width=0.30, layer="F.Cu")

    # POT0: R2.1 (23.50, 38.00) -> C1.1 (35.00, 27.08) on B.Cu, AND down X=21.50 -> J1.9 (20.655, 60.30)
    pcb.add_track("POT0", [r2_1, (35.00, 38.00), c1_1], width=0.30, layer="B.Cu")
    pcb.add_track("POT0", [r2_1, (21.50, 40.00), (21.50, 59.455), j1[9]], width=0.30, layer="B.Cu")

    # POT1: R3.1 (19.50, 38.00) -> Y=39.60 -> X=38.50 -> C2.1 (38.50, 27.08) on B.Cu
    #       AND down X=17.50 -> Y=55.60 -> X=23.60 -> J1.5 (22.04, 57.46)
    # Wait: (17.50, 55.60) -> (23.60, 55.60) crosses POT0 at (21.50, 55.60)!
    # Solution: drop POT1 down X=25.50 (RIGHT of R2.2 @ 23.50!) from (25.50, 39.60) -> (25.50, 54.00) -> J1.5 (22.04, 57.46)!!
    # Check: X=25.50 is strictly RIGHT of POT0 (X=21.50) and strictly LEFT of POT2 (X=42.00) -> ZERO CROSSING!
    pcb.add_track("POT1", [r3_1, (19.50, 39.60), (38.50, 39.60), c2_1], width=0.30, layer="B.Cu")
    pcb.add_track("POT1", [(25.50, 39.60), (25.50, 54.00), j1[5]], width=0.30, layer="B.Cu")

    # POT2: R4.1 (15.50, 38.00) -> Y=41.20 -> X=42.00 -> C3.1 (42.00, 27.08) on B.Cu
    #       AND from (42.00, 41.20) -> down X=42.00 -> Y=63.20 -> X=52.655 -> J2.9 (52.655, 60.30)!
    # Wait: check J2.8 (GND @ 49.885, 60.30) and J2.7 (47.115, 60.30): going at Y=63.20 passes cleanly BELOW them!
    # Wait: does X=42.00 cross J2.1 (42.96, 57.46) or J2.MH1 (36.005, 58.88)?
    # Check X=40.50 (between J2.MH1 @ 36.005 r=2.30 -> 38.305 and J2.1 @ 42.96 r=0.90 -> 42.06)!
    # X=40.20 has 1.75 mm clear of MH1 AND 1.71 mm clear of J2.1!!
    pcb.add_track("POT2", [r4_1, (15.50, 41.20), (42.00, 41.20), c3_1], width=0.30, layer="B.Cu")
    pcb.add_track("POT2", [(40.20, 41.20), (40.20, 63.20), (52.655, 63.20), j2[9]], width=0.30, layer="B.Cu")

    # POT3: R5.1 (11.50, 38.00) -> Y=42.80 -> X=45.50 -> C4.1 (45.50, 27.08) on B.Cu
    #       AND from (45.50, 42.80) -> hop on F.Cu or stay B.Cu?
    #       Wait: P2_3V3_PROT runs vertically down B.Cu at X=47.115 (Y=36.285..60.30)!
    #       So POT3 crossing X=47.115 to reach J2.5 (54.04, 57.46) simply uses a tiny F.Cu bridge at Y=41.80!
    #       Check F.Cu at Y=41.80, X=45.50..53.50: completely EMPTY (P2_UP turns left at Y=43.40)!
    pcb.add_track("POT3", [r5_1, (11.50, 42.80), (45.50, 42.80), c4_1], width=0.30, layer="B.Cu")
    pcb.add_via("POT3", 45.50, 41.80)
    pcb.add_track("POT3", [(45.50, 41.80), (53.20, 41.80)], width=0.30, layer="F.Cu")
    pcb.add_via("POT3", 53.20, 41.80)
    pcb.add_track("POT3", [(53.20, 41.80), (53.20, 56.62), j2[5]], width=0.30, layer="B.Cu")

    # --- 7. Solid Bottom-Layer GND Plane ---
    pcb.add_gnd_zone(W, H)

    # --- 8. Crisp Front & Back Silkscreen Documentation ---
    pcb.add_silk_text("BMA800XL DUAL DE-9 HAT", 46.5, 13.8, size=1.15, thickness=0.18, layer="F.SilkS")
    pcb.add_silk_text("RPi 5 • 2 Joy / 4 Paddles", 46.5, 16.0, size=0.85, thickness=0.14, layer="F.SilkS")
    pcb.add_silk_text("PULL JP1 FOR USB-C!", 17.5, 7.6, size=0.75, thickness=0.13, layer="F.SilkS")
    pcb.add_silk_text("OPT 10nF", 40.25, 18.8, size=0.75, thickness=0.13, layer="F.SilkS")

    pcb.add_silk_text("BMA800XL Dual DE-9 HAT Rev 1.0", 32.5, 15.0, size=1.1, thickness=0.16, layer="B.SilkS")
    pcb.add_silk_text("Auto Joy/Paddle • 921.6k UART3", 32.5, 17.4, size=0.85, thickness=0.14, layer="B.SilkS")
    pcb.add_silk_text("Solder 2x20 Socket on THIS Side", 32.5, 8.8, size=0.85, thickness=0.14, layer="B.SilkS")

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
