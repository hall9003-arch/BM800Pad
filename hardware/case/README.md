# BMA800XL Dual DE-9 Adapter — 3D-Printable 2-Piece Enclosure

Parametric, zero-support 3D-printable enclosure for the **Rev 2.0 standalone PCB** (`86.0 × 74.0 mm`, [`hardware/pcb/`](../pcb/README.md)).

## 1. Ready-to-Print STL Files & Parametric Source

| File | Description | Print Orientation |
| :--- | :--- | :--- |
| [`build/case/bma800xl_dual_de9_case_bottom.stl`](../../build/case/bma800xl_dual_de9_case_bottom.stl) | Bottom shell (`91.8 × 79.8 × 22.4 mm`) with 4 corner M3 PCB standoffs & captive hex nut traps | Upright (flat base on build plate — **no supports**) |
| [`build/case/bma800xl_dual_de9_case_top.stl`](../../build/case/bma800xl_dual_de9_case_top.stl) | Top lid (`91.8 × 79.8 × 21.1 mm`) with 4 countersunk M3 clamping pillars & WS2812B LED viewport | Pre-flipped roof-down on build plate (**no supports**) |
| [`bma800xl_dual_de9_case.scad`](bma800xl_dual_de9_case.scad) | Parametric OpenSCAD source (toggle `enable_jp1_slot`, tolerances, wall thickness, etc.) | Set `part = "bottom"` / `"top"` / `"assembled"` |
| [`generate_case_stl.py`](generate_case_stl.py) | Self-contained watertight STL generator with built-in manifold & volume verification | Regenerates both STLs in `build/case/` |

## 2. Exposed Ports & Mechanical Features

- **4 Symmetric M3 Corner Screw Points (`H1–H4`, `77.0 × 65.0 mm` pitch):**
  - Captive M3 hex nut traps on the exterior underside (`5.75 mm` across-flats, `2.4 mm` deep).
  - Countersunk M3 socket-head pockets on the top lid (`Ø 6.0 mm × 3.2 mm` deep).
  - **4× `M3 × 25 mm` socket-head cap screws + 4× `M3` hex nuts** pass through Top Lid → PCB (`H1–H4`) → Bottom Standoffs → Captive M3 Nuts, clamping the entire assembly rigidly with screw tips recessed `0.6 mm` inside the base (won't scratch desks).
- **Front Wall — Dual Male DE-9 Inputs (`J1` Port 1, `J2` Port 2):**
  - Two `32.4 × 14.0 mm` openings at `36.0 mm` center-to-center spacing (`3.6 mm` center divider pillar), with the DE-9 shells protruding `3.1 mm` past the outer front face for full seating of Atari CX40/CX30 plugs.
- **Left Wall — RP2040-Zero USB-C Port (`U1`):**
  - `14.0 × 11.8 mm` cutout centered on the flush USB-C connector (`Y = 45.38 mm` from front), accommodating chunky USB-C plug overmolds for both `8.5 mm` female sockets and direct-soldered headers.
- **Back Wall — Raspberry Pi 5 40-Pin GPIO Ribbon Cable Slot (`J3`):**
  - `57.0 × 6.4 mm` rear exit slot spanning the split plane (`Z = 18.0 .. 24.4 mm`), wide enough for a `50.8 mm` flat 40-wire ribbon cable or passing a crimped `55.4 mm` female IDC connector directly through.
- **Top Roof — Status LED Viewport:**
  - `Ø 3.0 mm` light-pipe hole positioned directly above the Waveshare RP2040-Zero's onboard WS2812B RGB status LED (`X = 12.0 mm, Y = 45.38 mm` from front-left PCB corner).

## 3. Recommended FDM Print Settings

- **Material:** PLA, PETG, or ABS/ASA
- **Layer Height:** `0.20 mm`
- **Perimeters / Walls:** `3` (`1.2 mm` with `0.4 mm` nozzle)
- **Infill:** `20%` gyroid or cubic
- **Supports:** **None required** (both halves use split-plane open-top cutouts)
- **Hardware Needed:** `4× M3 × 25 mm` DIN 912 socket-head cap screws + `4× M3` DIN 934 hex nuts
