#!/usr/bin/env python3
"""
generate_nextpcb_files.py - Generates NextPCB-compliant Bill of Materials (BOM)
and Centroid (Pick-and-Place / CPL) CSV files directly from the KiCad PCB file
for the BMA800XL Dual DE-9 Raspberry Pi 5 Adapter (Rev 2.0).

NextPCB specifications followed (www.nextpcb.com):
  1. BOM (nextpcb_bom.csv):
     - Single header row, RFC-4180 CSV, UTF-8 (no BOM), no merged cells.
     - Identical parts grouped by MPN with comma-separated Designators (no ranges).
     - Includes: Item #, Designator, Qty, Manufacturer, MPN, Package,
       Mount Type, Description, DNP, Customer Notes.
     - Non-populated optional components (C1-C4, TP1) explicitly marked "DNP"
       in the DNP column; mechanical NPTH mounting holes (H1-H4) excluded.
  2. Centroid / Pick-and-Place (nextpcb_centroid.csv):
     - Exact NextPCB headers: Designator, Mid X, Mid Y, Layer, Rotation.
     - Units: millimeters (mm), matching the RS-274X Gerber and Excellon drill
       coordinate system (X right, Y up; origin at top-left board corner
       X=[0, 86], Y=[-74, 0]).
     - Mid X / Mid Y computed as the true geometric center (pad bounding-box
       centroid) of each footprint directly from the .kicad_pcb file.
     - Rotation normalized to [0, 360) degrees counter-clockwise.
     - Layer formatted as "Top" / "Bottom".
     - Synchronized 1-to-1 with populated BOM designators (DNP items and NPTH
       mounting holes excluded unless --include-optional-caps is passed).
"""

import argparse
import csv
import math
import os
import re
import shutil
import sys


# Authoritative component catalog keyed by reference designator.
# All MPNs are verified active manufacturer part numbers suitable for NextPCB
# automated BOM quoting (HQ Online / DigiKey / Mouser).
PART_CATALOG = {
    "J1": {
        "group": "DE9_RA",
        "manufacturer": "TE Connectivity",
        "mpn": "5747840-4",
        "mount_type": "THT",
        "description": 'DE-9 Male Right-Angle PCB Mount D-Sub Connector, 0.318" (8.08 mm) setback',
        "dnp": "",
        "notes": "Alt: Amphenol L717SDE09P1ACH4R / NorComp 182-009-113R531 / LCSC C31656",
    },
    "J2": {
        "group": "DE9_RA",
        "manufacturer": "TE Connectivity",
        "mpn": "5747840-4",
        "mount_type": "THT",
        "description": 'DE-9 Male Right-Angle PCB Mount D-Sub Connector, 0.318" (8.08 mm) setback',
        "dnp": "",
        "notes": "Alt: Amphenol L717SDE09P1ACH4R / NorComp 182-009-113R531 / LCSC C31656",
    },
    "J3": {
        "group": "IDC_2X20",
        "manufacturer": "Wurth Elektronik",
        "mpn": "61204021621",
        "mount_type": "THT",
        "description": "2x20 (40-Pin) Vertical Shrouded IDC Box Header, 2.54 mm pitch",
        "dnp": "",
        "notes": "Align keying notch to inner Pin 1 silkscreen notch; Alt: Amphenol T821140A1S100CEU / LCSC C91417",
    },
    "U1": {
        "group": "RP2040_SOCKETS",
        "manufacturer": "Wurth Elektronik",
        "mpn": "61300911821",
        "mount_type": "THT",
        "description": "1x9 Female Socket Header, 2.54 mm pitch, Vertical (2 pcs per U1 footprint)",
        "qty_per_designator": 2,
        "dnp": "",
        "notes": "Solder 2x 1x9 female sockets across the two 9-pin rows of U1 (15.24 mm row pitch); Waveshare RP2040-Zero module is customer-installed after flashing",
    },
    "JP1": {
        "group": "HDR_1X2",
        "manufacturer": "Wurth Elektronik",
        "mpn": "61300211121",
        "mount_type": "THT",
        "description": "1x2 Male Pin Header, 2.54 mm pitch, Vertical",
        "dnp": "",
        "notes": "5V disconnect jumper; fit removable 2.54 mm jumper shunt (e.g. Wurth 60900213421) post-assembly",
    },
    "D1": {
        "group": "SCHOTTKY_1N5819",
        "manufacturer": "onsemi",
        "mpn": "1N5819RLG",
        "mount_type": "THT",
        "description": "1N5819 40V 1A Schottky Barrier Diode, DO-41 Axial",
        "dnp": "",
        "notes": "POLARIZED: align cathode band to square pad and thick silkscreen band on LEFT; Alt: Vishay 1N5819-E3/54 / LCSC C8598",
    },
    "R1A": {
        "group": "RES_470R",
        "manufacturer": "Yageo",
        "mpn": "MFR-25FBF52-470R",
        "mount_type": "THT",
        "description": "470 Ohm 1/4W 1% Axial Metal Film Resistor",
        "dnp": "",
        "notes": "Port 1/2 +3.3V short-circuit protection; Alt: Vishay MF0207FTE52-470R",
    },
    "R1B": {
        "group": "RES_470R",
        "manufacturer": "Yageo",
        "mpn": "MFR-25FBF52-470R",
        "mount_type": "THT",
        "description": "470 Ohm 1/4W 1% Axial Metal Film Resistor",
        "dnp": "",
        "notes": "Port 1/2 +3.3V short-circuit protection; Alt: Vishay MF0207FTE52-470R",
    },
    "R2": {
        "group": "RES_220K",
        "manufacturer": "Yageo",
        "mpn": "MFR-25FBF52-220K",
        "mount_type": "THT",
        "description": "220 kOhm 1/4W 1% Axial Metal Film Resistor",
        "dnp": "",
        "notes": "POT0-POT3 divider and auto-detect pull-down; Alt: Vishay MF0207FTE52-220K",
    },
    "R3": {
        "group": "RES_220K",
        "manufacturer": "Yageo",
        "mpn": "MFR-25FBF52-220K",
        "mount_type": "THT",
        "description": "220 kOhm 1/4W 1% Axial Metal Film Resistor",
        "dnp": "",
        "notes": "POT0-POT3 divider and auto-detect pull-down; Alt: Vishay MF0207FTE52-220K",
    },
    "R4": {
        "group": "RES_220K",
        "manufacturer": "Yageo",
        "mpn": "MFR-25FBF52-220K",
        "mount_type": "THT",
        "description": "220 kOhm 1/4W 1% Axial Metal Film Resistor",
        "dnp": "",
        "notes": "POT0-POT3 divider and auto-detect pull-down; Alt: Vishay MF0207FTE52-220K",
    },
    "R5": {
        "group": "RES_220K",
        "manufacturer": "Yageo",
        "mpn": "MFR-25FBF52-220K",
        "mount_type": "THT",
        "description": "220 kOhm 1/4W 1% Axial Metal Film Resistor",
        "dnp": "",
        "notes": "POT0-POT3 divider and auto-detect pull-down; Alt: Vishay MF0207FTE52-220K",
    },
    "R6": {
        "group": "RES_330R",
        "manufacturer": "Yageo",
        "mpn": "MFR-25FBF52-330R",
        "mount_type": "THT",
        "description": "330 Ohm 1/4W 1% Axial Metal Film Resistor",
        "dnp": "",
        "notes": "UART3 RX series ESD/fault protection; Alt: Vishay MF0207FTE52-330R",
    },
    "C1": {
        "group": "CAP_10NF",
        "manufacturer": "Murata Electronics",
        "mpn": "RDE5C1H103J0K1H03B",
        "mount_type": "THT",
        "description": "10 nF (0.01 uF) 50V 5% C0G/NP0 Radial Ceramic Capacitor, 5.0 mm pitch",
        "dnp": "DNP",
        "notes": "Optional POT0-POT3 wiper noise filter; remove DNP to populate",
    },
    "C2": {
        "group": "CAP_10NF",
        "manufacturer": "Murata Electronics",
        "mpn": "RDE5C1H103J0K1H03B",
        "mount_type": "THT",
        "description": "10 nF (0.01 uF) 50V 5% C0G/NP0 Radial Ceramic Capacitor, 5.0 mm pitch",
        "dnp": "DNP",
        "notes": "Optional POT0-POT3 wiper noise filter; remove DNP to populate",
    },
    "C3": {
        "group": "CAP_10NF",
        "manufacturer": "Murata Electronics",
        "mpn": "RDE5C1H103J0K1H03B",
        "mount_type": "THT",
        "description": "10 nF (0.01 uF) 50V 5% C0G/NP0 Radial Ceramic Capacitor, 5.0 mm pitch",
        "dnp": "DNP",
        "notes": "Optional POT0-POT3 wiper noise filter; remove DNP to populate",
    },
    "C4": {
        "group": "CAP_10NF",
        "manufacturer": "Murata Electronics",
        "mpn": "RDE5C1H103J0K1H03B",
        "mount_type": "THT",
        "description": "10 nF (0.01 uF) 50V 5% C0G/NP0 Radial Ceramic Capacitor, 5.0 mm pitch",
        "dnp": "DNP",
        "notes": "Optional POT0-POT3 wiper noise filter; remove DNP to populate",
    },
    "TP1": {
        "group": "TEST_POINT",
        "manufacturer": "Keystone Electronics",
        "mpn": "5000",
        "mount_type": "THT",
        "description": "GND Test Point Pad (2.0 mm PTH / 1.0 mm drill)",
        "dnp": "DNP",
        "notes": "Leave open as bare PTH test pad for probing; remove DNP to populate optional Keystone 5000 test loop",
    },
}

# Preferred BOM row ordering for clean manufacturing review.
GROUP_ORDER = [
    "DE9_RA",
    "IDC_2X20",
    "RP2040_SOCKETS",
    "HDR_1X2",
    "SCHOTTKY_1N5819",
    "RES_470R",
    "RES_220K",
    "RES_330R",
    "CAP_10NF",
    "TEST_POINT",
]


def natural_sort_key(ref: str):
    return [int(tok) if tok.isdigit() else tok for tok in re.split(r"(\d+)", ref)]


def _parse_sexpr_blocks(text: str, keyword: str) -> list:
    """Extract top-level or nested S-expression blocks starting with `(keyword `."""
    blocks = []
    token = f"({keyword} "
    idx = 0
    n = len(text)
    while True:
        start = text.find(token, idx)
        if start == -1:
            break
        depth = 0
        in_str = False
        esc = False
        i = start
        while i < n:
            ch = text[i]
            if in_str:
                if esc:
                    esc = False
                elif ch == "\\":
                    esc = True
                elif ch == '"':
                    in_str = False
            else:
                if ch == '"':
                    in_str = True
                elif ch == "(":
                    depth += 1
                elif ch == ")":
                    depth -= 1
                    if depth == 0:
                        blocks.append(text[start : i + 1])
                        idx = i + 1
                        break
            i += 1
        else:
            break
    return blocks


def parse_kicad_pcb_footprints(pcb_path: str) -> list:
    """Parse footprints and compute true pad geometric centroids from a .kicad_pcb file."""
    with open(pcb_path, "r", encoding="utf-8") as f:
        text = f.read()

    footprints = []
    for block in _parse_sexpr_blocks(text, "footprint"):
        m_fp = re.match(r'\(footprint\s+"([^"]+)"', block)
        if not m_fp:
            continue
        full_fp = m_fp.group(1)
        package = full_fp.split(":", 1)[-1]

        m_layer = re.search(r'\n\s+\(layer\s+"([^"]+)"\)', block)
        layer_raw = m_layer.group(1) if m_layer else "F.Cu"
        layer = "Bottom" if layer_raw.startswith("B.") else "Top"

        m_at = re.search(
            r'\n\s+\(at\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)(?:\s+([-+]?\d*\.?\d+))?\)',
            block,
        )
        if not m_at:
            continue
        fx = float(m_at.group(1))
        fy = float(m_at.group(2))
        frot = float(m_at.group(3)) if m_at.group(3) is not None else 0.0

        # KiCad 8+ uses (property "Reference" "..."), older uses (fp_text reference "...")
        m_ref = re.search(r'\(property\s+"Reference"\s+"([^"]+)"', block)
        if not m_ref:
            m_ref = re.search(r'\(fp_text\s+reference\s+"([^"]+)"', block)
        if not m_ref:
            continue
        ref = m_ref.group(1)

        # Compute board-space positions of all pads to determine the true geometric centroid.
        # In KiCad board coordinates (X right, Y down), a footprint rotated by frot degrees CCW
        # (positive frot rotates local +X toward -Y in KiCad Y-down coordinates):
        #   board_x = fx + lx * cos(frot) + ly * sin(frot)
        #   board_y = fy - lx * sin(frot) + ly * cos(frot)
        rad = math.radians(frot)
        cos_a, sin_a = math.cos(rad), math.sin(rad)

        pad_xs = []
        pad_ys = []
        pad_types = set()
        for pad_blk in _parse_sexpr_blocks(block, "pad"):
            m_pt = re.match(r'\(pad\s+"[^"]*"\s+(\S+)', pad_blk)
            if m_pt:
                pad_types.add(m_pt.group(1))
            m_pat = re.search(
                r'\(at\s+([-+]?\d*\.?\d+)\s+([-+]?\d*\.?\d+)',
                pad_blk,
            )
            if m_pat:
                lx = float(m_pat.group(1))
                ly = float(m_pat.group(2))
                bx = fx + lx * cos_a + ly * sin_a
                by = fy - lx * sin_a + ly * cos_a
                pad_xs.append(bx)
                pad_ys.append(by)

        if pad_xs:
            cx = (min(pad_xs) + max(pad_xs)) / 2.0
            cy = (min(pad_ys) + max(pad_ys)) / 2.0
        else:
            cx, cy = fx, fy

        # Convert KiCad Y-down board coordinates into the RS-274X Gerber / Excellon
        # coordinate system (X_gerber = X_kicad, Y_gerber = -Y_kicad).
        mid_x = cx
        mid_y = -cy

        # Normalize rotation to [0, 360) degrees CCW.
        rot_norm = frot % 360.0
        if abs(rot_norm - 360.0) < 1e-6 or abs(rot_norm) < 1e-6:
            rot_norm = 0.0

        is_npth_only = bool(pad_types) and pad_types == {"np_thru_hole"}
        footprints.append(
            {
                "ref": ref,
                "package": package,
                "layer": layer,
                "origin_x": fx,
                "origin_y": -fy,
                "mid_x": mid_x,
                "mid_y": mid_y,
                "rotation": rot_norm,
                "is_npth_only": is_npth_only,
            }
        )

    footprints.sort(key=lambda item: natural_sort_key(item["ref"]))
    return footprints


def format_angle(deg: float) -> str:
    if abs(deg - round(deg)) < 1e-4:
        return str(int(round(deg)) % 360)
    return f"{deg:.2f}"


def generate_files(pcb_path: str, out_dir: str, include_optional_caps: bool = False) -> tuple:
    footprints = parse_kicad_pcb_footprints(pcb_path)
    fp_by_ref = {fp["ref"]: fp for fp in footprints}

    # Check that every non-NPTH footprint is present in PART_CATALOG.
    missing = [
        fp["ref"]
        for fp in footprints
        if not fp["is_npth_only"] and fp["ref"] not in PART_CATALOG
    ]
    if missing:
        raise ValueError(f"Footprints missing from PART_CATALOG: {', '.join(missing)}")

    # Group BOM entries.
    grouped = {}
    populated_refs = set()
    for fp in footprints:
        if fp["is_npth_only"]:
            continue
        ref = fp["ref"]
        meta = dict(PART_CATALOG[ref])
        if include_optional_caps and meta["group"] == "CAP_10NF":
            meta["dnp"] = ""
            meta["notes"] = "POT0-POT3 wiper noise filter capacitor"
        if not meta["dnp"]:
            populated_refs.add(ref)

        grp = meta["group"]
        if grp not in grouped:
            grouped[grp] = {
                "refs": [],
                "package": fp["package"],
                "meta": meta,
            }
        grouped[grp]["refs"].append(ref)

    os.makedirs(out_dir, exist_ok=True)
    bom_path = os.path.join(out_dir, "nextpcb_bom.csv")
    cpl_path = os.path.join(out_dir, "nextpcb_centroid.csv")

    # 1. Write NextPCB BOM CSV
    bom_headers = [
        "Item #",
        "Designator",
        "Qty",
        "Manufacturer",
        "MPN",
        "Package",
        "Mount Type",
        "Description",
        "DNP",
        "Customer Notes",
    ]
    with open(bom_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(bom_headers)
        item_no = 1
        for grp in GROUP_ORDER:
            if grp not in grouped:
                continue
            entry = grouped[grp]
            refs = sorted(entry["refs"], key=natural_sort_key)
            meta = entry["meta"]
            qty_each = meta.get("qty_per_designator", 1)
            qty = len(refs) * qty_each
            writer.writerow(
                [
                    item_no,
                    ", ".join(refs),
                    qty,
                    meta["manufacturer"],
                    meta["mpn"],
                    entry["package"],
                    meta["mount_type"],
                    meta["description"],
                    meta["dnp"],
                    meta["notes"],
                ]
            )
            item_no += 1

    # 2. Write NextPCB Centroid (Pick-and-Place / CPL) CSV
    # Exact NextPCB column headers: Designator, Mid X, Mid Y, Layer, Rotation
    cpl_headers = ["Designator", "Mid X", "Mid Y", "Layer", "Rotation"]
    with open(cpl_path, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(cpl_headers)
        for ref in sorted(populated_refs, key=natural_sort_key):
            fp = fp_by_ref[ref]
            writer.writerow(
                [
                    ref,
                    f"{fp['mid_x']:.4f}",
                    f"{fp['mid_y']:.4f}",
                    fp["layer"],
                    format_angle(fp["rotation"]),
                ]
            )

    return bom_path, cpl_path


def main() -> int:
    repo_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    default_pcb = os.path.join(repo_root, "build", "pcb", "bma800xl_dual_de9_hat.kicad_pcb")
    default_out = os.path.dirname(os.path.abspath(__file__))

    parser = argparse.ArgumentParser(
        description="Generate NextPCB-compliant BOM and Centroid (Pick & Place) CSV files."
    )
    parser.add_argument(
        "--pcb",
        default=default_pcb,
        help="Path to input .kicad_pcb file (default: build/pcb/bma800xl_dual_de9_hat.kicad_pcb)",
    )
    parser.add_argument(
        "--out-dir",
        default=default_out,
        help="Primary output directory (default: hardware/pcb)",
    )
    parser.add_argument(
        "--mirror-dir",
        default=os.path.join(repo_root, "build", "pcb"),
        help="Optional second directory to copy outputs into if it exists (default: build/pcb)",
    )
    parser.add_argument(
        "--include-optional-caps",
        action="store_true",
        help="Mark optional C1-C4 10 nF capacitors as populated instead of DNP",
    )
    args = parser.parse_args()

    bom_path, cpl_path = generate_files(
        args.pcb, args.out_dir, include_optional_caps=args.include_optional_caps
    )
    print(f"Generated NextPCB BOM     : {bom_path}")
    print(f"Generated NextPCB Centroid: {cpl_path}")

    if args.mirror_dir and os.path.isdir(args.mirror_dir):
        if os.path.abspath(args.mirror_dir) != os.path.abspath(args.out_dir):
            for src in (bom_path, cpl_path):
                dst = os.path.join(args.mirror_dir, os.path.basename(src))
                shutil.copy2(src, dst)
                print(f"Copied to                 : {dst}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
