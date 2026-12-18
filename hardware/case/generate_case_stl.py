#!/usr/bin/env python3
"""
generate_case_stl.py - Generates exact, watertight, 2-manifold binary STL files
for the BMA800XL Dual DE-9 Raspberry Pi 5 Adapter 2-piece 3D-printed enclosure:
  - bma800xl_dual_de9_case_bottom.stl  (prints upright, zero supports)
  - bma800xl_dual_de9_case_top.stl     (pre-flipped roof-down, zero supports)

Matches hardware/case/bma800xl_dual_de9_case.scad and
hardware/pcb/generate_hat_pcb.py (Rev 2.0, 86.0 x 74.0 mm PCB) millimeter-for-millimeter.
"""

import math
import os
import struct
import sys

# =============================================================================
# Shared Mechanical Constants (must match bma800xl_dual_de9_case.scad)
# =============================================================================
PCB_W = 86.0
PCB_H = 74.0
PCB_T = 1.6

MOUNT_PTS = [
    (4.5, 4.5),
    (81.5, 4.5),
    (4.5, 69.5),
    (81.5, 69.5),
]

PCB_CLR = 0.5
WALL = 2.4
R_OUT = 4.5
R_IN = 2.2

T_FLOOR = 2.8
H_STANDOFF = 3.2
Z_PCB_BOT = T_FLOOR + H_STANDOFF   # 6.0
Z_PCB_TOP = Z_PCB_BOT + PCB_T      # 7.6
Z_SPLIT = 22.4
Z_INNER = 25.6
T_ROOF = 3.2
Z_TOTAL = Z_INNER + T_ROOF         # 28.8

M3_HOLE_R = 3.3 / 2.0
M3_HEAD_R = 6.0 / 2.0
M3_NUT_AF = 5.75
M3_NUT_DEPTH = 2.4
BOSS_BOT_R = 6.6 / 2.0
BOSS_TOP_R = 6.4 / 2.0

# Cutout intervals along each wall
DE9_1 = (25.0 - 32.4 / 2.0, 25.0 + 32.4 / 2.0)   # (8.8, 41.2) on Front wall
DE9_2 = (61.0 - 32.4 / 2.0, 61.0 + 32.4 / 2.0)   # (44.8, 77.2) on Front wall
DE9_Z_BOT = 8.4

USBC_Y = (45.38 - 14.0 / 2.0, 45.38 + 14.0 / 2.0)  # (38.38, 52.38) on Left wall
USBC_Z_BOT = 10.6

RIBBON_X = (43.0 - 57.0 / 2.0, 43.0 + 57.0 / 2.0)  # (14.5, 71.5) on Back wall
RIBBON_Z0 = 18.0
RIBBON_Z1 = 24.4

LED_POS = (12.0, 45.38)
LED_R = 3.0 / 2.0

IN_X0 = -PCB_CLR                   # -0.5
IN_Y0 = -PCB_CLR                   # -0.5
IN_X1 = PCB_W + PCB_CLR            # 86.5
IN_Y1 = PCB_H + PCB_CLR            # 74.5
OUT_X0 = IN_X0 - WALL              # -2.9
OUT_Y0 = IN_Y0 - WALL              # -2.9
OUT_X1 = IN_X1 + WALL              # 88.9
OUT_Y1 = IN_Y1 + WALL              # 76.9


# =============================================================================
# Exact 2D Polygon-with-Holes Ear-Clipping Triangulator
# =============================================================================
def poly_signed_area(pts):
    a = 0.0
    n = len(pts)
    for i in range(n):
        x1, y1 = pts[i]
        x2, y2 = pts[(i + 1) % n]
        a += x1 * y2 - x2 * y1
    return 0.5 * a


def cross2(a, b, c):
    return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])


def pt_in_tri(p, a, b, c):
    c1 = cross2(a, b, p)
    c2 = cross2(b, c, p)
    c3 = cross2(c, a, p)
    return c1 >= -1e-12 and c2 >= -1e-12 and c3 >= -1e-12


def bridge_hole(outer, hole):
    """Merge a CW hole polygon into a CCW outer polygon via a mutually visible bridge."""
    # Pick rightmost vertex of hole
    h_idx = max(range(len(hole)), key=lambda i: (hole[i][0], hole[i][1]))
    hx, hy = hole[h_idx]

    # Cast +X ray from (hx, hy) to find closest intersection with outer edges
    best_x = float("inf")
    best_edge = -1
    n = len(outer)
    for i in range(n):
        ax, ay = outer[i]
        bx, by = outer[(i + 1) % n]
        if (ay <= hy < by) or (by <= hy < ay):
            ix = ax + (hy - ay) * (bx - ax) / (by - ay)
            if ix >= hx - 1e-12 and ix < best_x:
                best_x = ix
                best_edge = i

    if best_edge < 0:
        raise RuntimeError(f"Ray cast failed for hole vertex ({hx}, {hy})")

    # Candidate visible vertex P on outer: endpoint of best_edge with larger X
    i1 = best_edge
    i2 = (best_edge + 1) % n
    p_idx = i1 if outer[i1][0] >= outer[i2][0] else i2
    px, py = outer[p_idx]

    # Check if any reflex vertex of outer lies strictly inside triangle (H, I, P)
    ix_pt = (best_x, hy)
    if abs(px - best_x) > 1e-12 or abs(py - hy) > 1e-12:
        # Orient triangle CCW for pt_in_tri test
        tri = ((hx, hy), ix_pt, (px, py))
        if cross2(*tri) < 0:
            tri = (tri[0], tri[2], tri[1])
        best_ang = float("inf")
        best_dist = float("inf")
        found = -1
        for i in range(n):
            if i == p_idx:
                continue
            prev_pt = outer[(i - 1) % n]
            cur_pt = outer[i]
            next_pt = outer[(i + 1) % n]
            # Reflex vertex check (for CCW outer, reflex means cross < 0)
            if cross2(prev_pt, cur_pt, next_pt) < 1e-12:
                if pt_in_tri(cur_pt, *tri):
                    dx = cur_pt[0] - hx
                    dy = cur_pt[1] - hy
                    dist = math.hypot(dx, dy)
                    if dist < 1e-12:
                        continue
                    ang = abs(math.atan2(dy, dx))
                    if ang < best_ang - 1e-12 or (abs(ang - best_ang) <= 1e-12 and dist < best_dist):
                        best_ang = ang
                        best_dist = dist
                        found = i
        if found >= 0:
            p_idx = found

    # Splice hole (ordered starting at h_idx, wrapping back to h_idx) into outer at p_idx
    rot_hole = hole[h_idx:] + hole[:h_idx]
    return outer[: p_idx + 1] + rot_hole + [rot_hole[0], outer[p_idx]] + outer[p_idx + 1 :]


def triangulate_polygon_with_holes(outer_ccw, holes_cw):
    """Return list of CCW triangles [(p0, p1, p2), ...] covering outer_ccw \\ union(holes_cw)."""
    poly = list(outer_ccw)
    if poly_signed_area(poly) < 0:
        poly.reverse()

    norm_holes = []
    for h in holes_cw:
        hl = list(h)
        if poly_signed_area(hl) > 0:
            hl.reverse()
        norm_holes.append(hl)

    # Sort holes by rightmost X descending (standard Eberly algorithm)
    norm_holes.sort(key=lambda h: max(p[0] for p in h), reverse=True)
    for h in norm_holes:
        poly = bridge_hole(poly, h)

    # Ear clipping on simple polygon (with zero-width bridges)
    tris = []
    pts = list(poly)
    guard = 0
    max_guard = len(pts) * len(pts) * 2
    while len(pts) > 3:
        guard += 1
        if guard > max_guard:
            raise RuntimeError(f"Ear clipping stalled with {len(pts)} vertices remaining")
        ear_found = False
        n = len(pts)
        for i in range(n):
            a = pts[(i - 1) % n]
            b = pts[i]
            c = pts[(i + 1) % n]
            area2 = cross2(a, b, c)
            if area2 <= 1e-11:
                continue
            # Ensure no other vertex (with distinct coordinates) lies inside triangle (a, b, c)
            ok = True
            for j in range(n):
                if j in ((i - 1) % n, i, (i + 1) % n):
                    continue
                p = pts[j]
                if (abs(p[0] - a[0]) < 1e-10 and abs(p[1] - a[1]) < 1e-10) or \
                   (abs(p[0] - b[0]) < 1e-10 and abs(p[1] - b[1]) < 1e-10) or \
                   (abs(p[0] - c[0]) < 1e-10 and abs(p[1] - c[1]) < 1e-10):
                    continue
                if pt_in_tri(p, a, b, c):
                    ok = False
                    break
            if ok:
                tris.append((a, b, c))
                del pts[i]
                ear_found = True
                break
        if not ear_found:
            # Remove any collinear / degenerate vertex first
            removed = False
            for i in range(n):
                a = pts[(i - 1) % n]
                b = pts[i]
                c = pts[(i + 1) % n]
                if abs(cross2(a, b, c)) <= 1e-11:
                    del pts[i]
                    removed = True
                    break
            if not removed:
                raise RuntimeError(f"No ear found with {len(pts)} vertices")
    if len(pts) == 3 and cross2(pts[0], pts[1], pts[2]) > 1e-11:
        tris.append((pts[0], pts[1], pts[2]))
    return tris


# =============================================================================
# 2D Primitives & Conformal Perimeter Ring Builder
# =============================================================================
def circle_loop(cx, cy, r, n=36, ccw=True):
    pts = []
    for i in range(n):
        ang = 2.0 * math.pi * i / n
        if not ccw:
            ang = -ang
        pts.append((round(cx + r * math.cos(ang), 6), round(cy + r * math.sin(ang), 6)))
    return pts


def hex_loop(cx, cy, af, ccw=True):
    r_circ = af / math.sqrt(3.0)
    return circle_loop(cx, cy, r_circ, n=6, ccw=ccw)


def build_matched_perimeter_loops(arc_segs=10):
    """Build 1-to-1 matched CCW outer & inner rounded-rect loops with exact cutout split vertices.

    Returns (outer_pts, inner_pts, seg_tags) where seg_tags[i] identifies the wall segment
    from vertex i to (i+1)%N: 'solid', 'de9_1', 'de9_2', 'usbc', or 'ribbon'.
    """
    outer = []
    inner = []
    tags = []

    def add_pt(ox, oy, ix, iy, tag_of_prev=None):
        if outer and abs(outer[-1][0] - ox) < 1e-7 and abs(outer[-1][1] - oy) < 1e-7:
            return
        if outer:
            tags.append(tag_of_prev)
        outer.append((round(ox, 6), round(oy, 6)))
        inner.append((round(ix, 6), round(iy, 6)))

    def add_corner(ocx, ocy, icx, icy, a0, a1):
        for k in range(arc_segs + 1):
            a = a0 + (a1 - a0) * k / arc_segs
            ox = ocx + R_OUT * math.cos(a)
            oy = ocy + R_OUT * math.sin(a)
            ix = icx + R_IN * math.cos(a)
            iy = icy + R_IN * math.sin(a)
            add_pt(ox, oy, ix, iy, "solid")

    # 1. Bottom-left corner (-pi -> -pi/2)
    add_corner(OUT_X0 + R_OUT, OUT_Y0 + R_OUT, IN_X0 + R_IN, IN_Y0 + R_IN, -math.pi, -0.5 * math.pi)
    # Front wall (left -> right) with DE9_1 and DE9_2 cutouts
    add_pt(DE9_1[0], OUT_Y0, DE9_1[0], IN_Y0, "solid")
    add_pt(DE9_1[1], OUT_Y0, DE9_1[1], IN_Y0, "de9_1")
    add_pt(DE9_2[0], OUT_Y0, DE9_2[0], IN_Y0, "solid")
    add_pt(DE9_2[1], OUT_Y0, DE9_2[1], IN_Y0, "de9_2")

    # 2. Bottom-right corner (-pi/2 -> 0)
    add_corner(OUT_X1 - R_OUT, OUT_Y0 + R_OUT, IN_X1 - R_IN, IN_Y0 + R_IN, -0.5 * math.pi, 0.0)
    # Right wall (bottom -> top): completely solid

    # 3. Top-right corner (0 -> +pi/2)
    add_corner(OUT_X1 - R_OUT, OUT_Y1 - R_OUT, IN_X1 - R_IN, IN_Y1 - R_IN, 0.0, 0.5 * math.pi)
    # Back wall (right -> left) with 40-pin ribbon cutout
    add_pt(RIBBON_X[1], OUT_Y1, RIBBON_X[1], IN_Y1, "solid")
    add_pt(RIBBON_X[0], OUT_Y1, RIBBON_X[0], IN_Y1, "ribbon")

    # 4. Top-left corner (+pi/2 -> pi)
    add_corner(OUT_X0 + R_OUT, OUT_Y1 - R_OUT, IN_X0 + R_IN, IN_Y1 - R_IN, 0.5 * math.pi, math.pi)
    # Left wall (top -> bottom) with USB-C cutout
    add_pt(OUT_X0, USBC_Y[1], IN_X0, USBC_Y[1], "solid")
    add_pt(OUT_X0, USBC_Y[0], IN_X0, USBC_Y[0], "usbc")

    # Closing segment back to vertex 0 (solid left-wall stub)
    tags.append("solid")
    assert len(outer) == len(inner) == len(tags)
    return outer, inner, tags


# =============================================================================
# Mesh Collector & Topology Verifier
# =============================================================================
class MeshBuilder:
    def __init__(self):
        self.tris = []  # list of ((x0,y0,z0), (x1,y1,z1), (x2,y2,z2))

    @staticmethod
    def _q(p):
        return (round(p[0], 5), round(p[1], 5), round(p[2], 5))

    def add_tri(self, a, b, c):
        qa, qb, qc = self._q(a), self._q(b), self._q(c)
        if qa == qb or qb == qc or qc == qa:
            return
        self.tris.append((qa, qb, qc))

    def add_quad(self, a, b, c, d):
        """Add CCW quad (a, b, c, d) as two triangles."""
        self.add_tri(a, b, c)
        self.add_tri(a, c, d)

    def add_horizontal_face(self, outer_ccw, holes_cw, z, normal_up=True):
        tris_2d = triangulate_polygon_with_holes(outer_ccw, holes_cw)
        for p0, p1, p2 in tris_2d:
            v0 = (p0[0], p0[1], z)
            v1 = (p1[0], p1[1], z)
            v2 = (p2[0], p2[1], z)
            if normal_up:
                self.add_tri(v0, v1, v2)
            else:
                self.add_tri(v0, v2, v1)

    def add_loop_wall(self, loop, z0, z1, outward=True):
        """Extrude a CCW 2D loop vertically from z0 to z1.

        outward=True -> normals point OUTSIDE the CCW loop (for exterior walls / bosses).
        outward=False -> normals point INSIDE the CCW loop (for through-holes / cavities).
        """
        n = len(loop)
        for i in range(n):
            a = loop[i]
            b = loop[(i + 1) % n]
            a0, b0 = (a[0], a[1], z0), (b[0], b[1], z0)
            a1, b1 = (a[0], a[1], z1), (b[0], b[1], z1)
            if outward:
                self.add_quad(a0, b0, b1, a1)
            else:
                self.add_quad(b0, a0, a1, b1)

    def add_wall_bands(self, outer, inner, tags, z_levels, band_cutouts):
        """Emit conformal perimeter walls across Z bands with exact cutout jambs and caps.

        z_levels: [z0, z1, ..., zk]
        band_cutouts: list of sets of cutout tags removed in each band b in 0..k-1
        """
        n = len(outer)
        nb = len(z_levels) - 1
        present = [
            [tags[i] not in band_cutouts[b] for i in range(n)]
            for b in range(nb)
        ]
        for b in range(nb):
            z0, z1 = z_levels[b], z_levels[b + 1]
            for i in range(n):
                if not present[b][i]:
                    continue
                j = (i + 1) % n
                oa, ob = outer[i], outer[j]
                ia, ib = inner[i], inner[j]
                # Outer wall face (normal outward)
                self.add_quad((oa[0], oa[1], z0), (ob[0], ob[1], z0), (ob[0], ob[1], z1), (oa[0], oa[1], z1))
                # Inner wall face (normal inward toward cavity)
                self.add_quad((ib[0], ib[1], z0), (ia[0], ia[1], z0), (ia[0], ia[1], z1), (ib[0], ib[1], z1))
                # Top cap of this segment if band above has a cutout (or this is the top band)
                if b == nb - 1 or not present[b + 1][i]:
                    self.add_quad((oa[0], oa[1], z1), (ob[0], ob[1], z1), (ib[0], ib[1], z1), (ia[0], ia[1], z1))
                # Bottom cap of this segment if band below has a cutout (never for b == 0 attached to floor/roof)
                if b > 0 and not present[b - 1][i]:
                    self.add_quad((ob[0], ob[1], z0), (oa[0], oa[1], z0), (ia[0], ia[1], z0), (ib[0], ib[1], z0))
                # Start jamb at vertex i if previous segment is absent in this band
                if not present[b][(i - 1) % n]:
                    self.add_quad((ia[0], ia[1], z0), (oa[0], oa[1], z0), (oa[0], oa[1], z1), (ia[0], ia[1], z1))
                # End jamb at vertex j if next segment is absent in this band
                if not present[b][j]:
                    self.add_quad((ob[0], ob[1], z0), (ib[0], ib[1], z0), (ib[0], ib[1], z1), (ob[0], ob[1], z1))

    def flip_top_for_printing(self):
        """Rotate 180 deg about X (centered in Y) so flat roof lies on Z = 0."""
        y_sum = OUT_Y0 + OUT_Y1
        flipped = []
        for a, b, c in self.tris:
            fa = self._q((a[0], y_sum - a[1], Z_TOTAL - a[2]))
            fb = self._q((b[0], y_sum - b[1], Z_TOTAL - b[2]))
            fc = self._q((c[0], y_sum - c[1], Z_TOTAL - c[2]))
            flipped.append((fa, fb, fc))
        self.tris = flipped

    def verify_manifold(self, name):
        edge_counts = {}
        undirected = {}
        vol6 = 0.0
        xs, ys, zs = [], [], []
        for a, b, c in self.tris:
            for p in (a, b, c):
                xs.append(p[0])
                ys.append(p[1])
                zs.append(p[2])
            # Signed volume * 6
            vol6 += (
                a[0] * (b[1] * c[2] - b[2] * c[1])
                - a[1] * (b[0] * c[2] - b[2] * c[0])
                + a[2] * (b[0] * c[1] - b[1] * c[0])
            )
            for u, v in ((a, b), (b, c), (c, a)):
                edge_counts[(u, v)] = edge_counts.get((u, v), 0) + 1
                key = (u, v) if u < v else (v, u)
                undirected[key] = undirected.get(key, 0) + 1

        open_edges = [e for e, cnt in edge_counts.items() if edge_counts.get((e[1], e[0]), 0) != cnt]
        non_manifold = [e for e, cnt in undirected.items() if cnt != 2]
        vol = vol6 / 6.0
        print(
            f"[{name}] tris={len(self.tris)}, vol={vol / 1000.0:.2f} cm^3, "
            f"bbox=({min(xs):.2f}..{max(xs):.2f}, {min(ys):.2f}..{max(ys):.2f}, {min(zs):.2f}..{max(zs):.2f}), "
            f"open_edges={len(open_edges)}, non_manifold={len(non_manifold)}"
        )
        assert len(open_edges) == 0, f"{name}: {len(open_edges)} open edges!"
        assert len(non_manifold) == 0, f"{name}: {len(non_manifold)} non-manifold edges!"
        assert vol > 0, f"{name}: inverted normals (volume={vol})!"

    def write_binary_stl(self, path, header_text):
        hdr = header_text.encode("ascii")[:80].ljust(80, b"\x00")
        with open(path, "wb") as f:
            f.write(hdr)
            f.write(struct.pack("<I", len(self.tris)))
            for a, b, c in self.tris:
                ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
                vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
                nx = uy * vz - uz * vy
                ny = uz * vx - ux * vz
                nz = ux * vy - uy * vx
                nl = math.sqrt(nx * nx + ny * ny + nz * nz)
                if nl > 1e-12:
                    nx, ny, nz = nx / nl, ny / nl, nz / nl
                f.write(struct.pack(
                    "<12fH",
                    nx, ny, nz,
                    a[0], a[1], a[2],
                    b[0], b[1], b[2],
                    c[0], c[1], c[2],
                    0,
                ))


# =============================================================================
# Build Bottom Shell & Top Lid
# =============================================================================
def build_bottom_shell() -> MeshBuilder:
    m = MeshBuilder()
    outer, inner, tags = build_matched_perimeter_loops(arc_segs=10)

    hex_loops = [hex_loop(x, y, M3_NUT_AF, ccw=True) for x, y in MOUNT_PTS]
    hole_loops = [circle_loop(x, y, M3_HOLE_R, n=32, ccw=True) for x, y in MOUNT_PTS]
    boss_loops = [circle_loop(x, y, BOSS_BOT_R, n=32, ccw=True) for x, y in MOUNT_PTS]

    # 1. Floor bottom face (Z = 0.0) with 4 captive M3 hex nut trap openings
    m.add_horizontal_face(outer, hex_loops, 0.0, normal_up=False)

    # 2. Floor outer vertical skirt (Z = 0.0 .. T_FLOOR)
    m.add_loop_wall(outer, 0.0, T_FLOOR, outward=True)

    # 3. Captive M3 hex nut trap walls (Z = 0.0 .. M3_NUT_DEPTH) + ceiling shelf + M3 screw bore (Z = M3_NUT_DEPTH .. Z_PCB_BOT)
    for hl, cl, bl in zip(hex_loops, hole_loops, boss_loops):
        m.add_loop_wall(hl, 0.0, M3_NUT_DEPTH, outward=False)
        m.add_horizontal_face(hl, [cl], M3_NUT_DEPTH, normal_up=False)
        m.add_loop_wall(cl, M3_NUT_DEPTH, Z_PCB_BOT, outward=False)
        # Standoff outer cylinder (Z = T_FLOOR .. Z_PCB_BOT) + flat top landing for PCB
        m.add_loop_wall(bl, T_FLOOR, Z_PCB_BOT, outward=True)
        m.add_horizontal_face(bl, [cl], Z_PCB_BOT, normal_up=True)

    # 4. Inside cavity floor (Z = T_FLOOR) between inner wall and the 4 corner standoffs
    m.add_horizontal_face(inner, boss_loops, T_FLOOR, normal_up=True)

    # 5. Perimeter walls from Z = T_FLOOR up to Z = Z_SPLIT with exact open-top U-cutouts
    z_levels = [T_FLOOR, DE9_Z_BOT, USBC_Z_BOT, RIBBON_Z0, Z_SPLIT]
    band_cutouts = [
        set(),                              # T_FLOOR .. DE9_Z_BOT: solid all 4 walls
        {"de9_1", "de9_2"},                 # DE9_Z_BOT .. USBC_Z_BOT: dual DE-9 openings
        {"de9_1", "de9_2", "usbc"},         # USBC_Z_BOT .. RIBBON_Z0: + left USB-C opening
        {"de9_1", "de9_2", "usbc", "ribbon"},  # RIBBON_Z0 .. Z_SPLIT: + back 40-pin ribbon opening
    ]
    m.add_wall_bands(outer, inner, tags, z_levels, band_cutouts)

    m.verify_manifold("bottom_case")
    return m


def build_top_lid() -> MeshBuilder:
    m = MeshBuilder()
    outer, inner, tags = build_matched_perimeter_loops(arc_segs=10)

    head_loops = [circle_loop(x, y, M3_HEAD_R, n=32, ccw=True) for x, y in MOUNT_PTS]
    hole_loops = [circle_loop(x, y, M3_HOLE_R, n=32, ccw=True) for x, y in MOUNT_PTS]
    boss_loops = [circle_loop(x, y, BOSS_TOP_R, n=32, ccw=True) for x, y in MOUNT_PTS]
    led_loop = circle_loop(LED_POS[0], LED_POS[1], LED_R, n=24, ccw=True)

    z_pillar_bot = Z_PCB_TOP + 0.1  # 7.7 mm (0.1 mm clearance above PCB top)

    # 1. Roof outer top face (Z = Z_TOTAL) with 4 M3 countersinks + 1 status LED hole
    m.add_horizontal_face(outer, head_loops + [led_loop], Z_TOTAL, normal_up=True)

    # 2. Roof outer vertical skirt (Z = Z_INNER .. Z_TOTAL)
    m.add_loop_wall(outer, Z_INNER, Z_TOTAL, outward=True)

    # 3. Status LED viewport bore (Z = Z_INNER .. Z_TOTAL)
    m.add_loop_wall(led_loop, Z_INNER, Z_TOTAL, outward=False)

    # 4. 4 corner M3 countersinks (Z = Z_INNER .. Z_TOTAL) + clamping pillars (Z = z_pillar_bot .. Z_INNER)
    for csl, cl, bl in zip(head_loops, hole_loops, boss_loops):
        m.add_loop_wall(csl, Z_INNER, Z_TOTAL, outward=False)
        m.add_horizontal_face(csl, [cl], Z_INNER, normal_up=True)
        m.add_loop_wall(cl, z_pillar_bot, Z_INNER, outward=False)
        m.add_loop_wall(bl, z_pillar_bot, Z_INNER, outward=True)
        m.add_horizontal_face(bl, [cl], z_pillar_bot, normal_up=False)

    # 5. Inside roof ceiling (Z = Z_INNER) between inner wall, 4 pillars, and LED hole
    m.add_horizontal_face(inner, boss_loops + [led_loop], Z_INNER, normal_up=False)

    # 6. Top-lid perimeter skirt from Z = Z_SPLIT .. Z_INNER (back ribbon cutout in lower band)
    #    Note: build downward from Z_INNER by passing ordered ascending z_levels where top band
    #    meets roof seamlessly (no top cap emitted at Z_INNER!).
    n = len(outer)
    z_levels = [Z_SPLIT, RIBBON_Z1, Z_INNER]
    band_cutouts = [
        {"ribbon"},   # Z_SPLIT .. RIBBON_Z1: upper half of 40-pin ribbon cable slot
        set(),        # RIBBON_Z1 .. Z_INNER: full solid perimeter skirt
    ]
    nb = len(z_levels) - 1
    present = [[tags[i] not in band_cutouts[b] for i in range(n)] for b in range(nb)]
    for b in range(nb):
        z0, z1 = z_levels[b], z_levels[b + 1]
        for i in range(n):
            if not present[b][i]:
                continue
            j = (i + 1) % n
            oa, ob = outer[i], outer[j]
            ia, ib = inner[i], inner[j]
            # Outer & inner vertical faces
            m.add_quad((oa[0], oa[1], z0), (ob[0], ob[1], z0), (ob[0], ob[1], z1), (oa[0], oa[1], z1))
            m.add_quad((ib[0], ib[1], z0), (ia[0], ia[1], z0), (ia[0], ia[1], z1), (ib[0], ib[1], z1))
            # Bottom rim cap at Z_SPLIT (or where band below is cut out)
            if b == 0 or not present[b - 1][i]:
                m.add_quad((ob[0], ob[1], z0), (oa[0], oa[1], z0), (ia[0], ia[1], z0), (ib[0], ib[1], z0))
            # Top cap only if band above has a cutout (none here; top band joins roof seamlessly)
            if b < nb - 1 and not present[b + 1][i]:
                m.add_quad((oa[0], oa[1], z1), (ob[0], ob[1], z1), (ib[0], ib[1], z1), (ia[0], ia[1], z1))
            # Cutout jambs
            if not present[b][(i - 1) % n]:
                m.add_quad((ia[0], ia[1], z0), (oa[0], oa[1], z0), (oa[0], oa[1], z1), (ia[0], ia[1], z1))
            if not present[b][j]:
                m.add_quad((ob[0], ob[1], z0), (ib[0], ib[1], z0), (ib[0], ib[1], z1), (ob[0], ob[1], z1))

    m.verify_manifold("top_lid_assembled")
    # Flip upside-down so flat roof rests on Z = 0 for support-free 3D printing
    m.flip_top_for_printing()
    m.verify_manifold("top_lid_print_ready")
    return m


def main() -> int:
    out_dir = sys.argv[1] if len(sys.argv) > 1 else os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "..", "..", "build", "case"
    )
    os.makedirs(out_dir, exist_ok=True)

    bot = build_bottom_shell()
    bot_path = os.path.join(out_dir, "bma800xl_dual_de9_case_bottom.stl")
    bot.write_binary_stl(bot_path, "BMA800XL Dual DE-9 Adapter Case Bottom (Rev 2.0, mm)")

    top = build_top_lid()
    top_path = os.path.join(out_dir, "bma800xl_dual_de9_case_top.stl")
    top.write_binary_stl(top_path, "BMA800XL Dual DE-9 Adapter Case Top Lid (Rev 2.0, mm)")

    print(f"Wrote {bot_path} ({os.path.getsize(bot_path)} bytes)")
    print(f"Wrote {top_path} ({os.path.getsize(top_path)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
