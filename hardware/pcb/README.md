# BMA800XL Dual DE-9 Raspberry Pi 5 Adapter — PCB & Gerber Manufacturing Package (Rev 2.0)

All-through-hole 2-layer standalone adapter PCB (`86.0 mm × 74.0 mm`) designed for a **3D-printed 2-piece enclosure** ([`hardware/case/`](../case/README.md)) that connects to the Raspberry Pi 5 via a standard **40-pin GPIO ribbon cable** and provides **two Atari DE-9 Male controller ports** (supporting **2 Joysticks, 1 Joystick + 2 Paddles, or 4 Paddles** with automatic Joystick/Paddle detection).

- **Electrical Wiring Schematic:** [`docs/wiring_schematic_dual_db9_hat.svg`](../../docs/wiring_schematic_dual_db9_hat.svg)
- **Matching 3D-Printed Enclosure (OpenSCAD + STLs):** [`hardware/case/README.md`](../case/README.md) & [`build/case/`](../../build/case/)

---

## 1. Rev 2.0 Highlights (3D-Printed Enclosure & Ground Test Pad)

- **4 Symmetric M3 Corner Mounting Holes (`H1–H4`):** `Ø 3.20 mm` NPTH holes at `(4.5, 4.5)`, `(81.5, 4.5)`, `(4.5, 69.5)`, and `(81.5, 69.5) mm` (`77.0 × 65.0 mm` pitch) with generous keepout margins for the 3D-printed enclosure's 4 corner screw bosses.
- **Top-Mounted 40-Pin RPi 5 Ribbon Cable Header (`J3`):** Standard `2×20` vertical shrouded IDC box header (also accepts an unshrouded `2×20` male pin header) centered on the back edge with Pin 1 (`RED STRIPE`) clearly marked and inner keying notch facing the Pin 1 row.
- **Dual Male DE-9 Ports (`J1`, `J2`) at `36.0 mm` Pitch:** Widened spacing (`5.2 mm` between metal flanges) so chunky vintage Atari CX40/CX30 molded plugs fit comfortably side by side.
- **Flush Left-Edge USB-C (`U1`):** Waveshare RP2040-Zero positioned so its USB-C receptacle sits flush with the left board edge (`X = 0.0 mm`) for effortless access through the 3D-printed case side port.
- **Dedicated Ground Test Pad (`TP1`):** Exposed `Ø 2.0 mm` through-hole `GND` test pad (`Ø 1.0 mm` drill) directly below `U1`, stitched on **`F.Cu`** straight to `U1` Pin 11 (`GND`) *and* tied on **`B.Cu`** to the solid single-island `GND` copper pour.
- **DRC-Clean Silkscreen:** All labels `≥ 0.80 mm` height, zero silkscreen over pads/solder mask on either side, and zero board-edge clipping (**0 errors, 0 unconnected items, 0 layout/silkscreen warnings** in KiCad DRC).

---

## 2. Ready-to-Order Gerber Archive

Upload **`build/pcb/bma800xl-rpi5-dual-de9-hat-gerbers.zip`** directly to **JLCPCB**, **PCBWay**, **OSH Park**, or **Seeed Fusion** — it contains every required RS-274X Gerber layer, Excellon drill file, and Gerber job file:

| File inside ZIP | Layer / Purpose |
| :--- | :--- |
| `*-F_Cu.gtl` | Top Copper (`F.Cu`) |
| `*-B_Cu.gbl` | Bottom Copper (`B.Cu` + single contiguous solid `GND` plane) |
| `*-F_Mask.gts` | Top Solder Mask |
| `*-B_Mask.gbs` | Bottom Solder Mask |
| `*-F_Silkscreen.gto` | Top Silkscreen |
| `*-B_Silkscreen.gbo` | Bottom Silkscreen |
| `*-Edge_Cuts.gm1` | Board Outline (`86.0 × 74.0 mm`, `3.0 mm` rounded corners) |
| `bma800xl_dual_de9_hat.drl` | Excellon Drill File (all PTH pads/vias + `4× Ø 3.20 mm` NPTH M3 mounting holes) |
| `*-drl_map.pdf` | Drill Map PDF (human-readable hole size table & locations) |
| `*-job.gbrjob` | Gerber Job Metadata (layer stackup, trace/clearance rules & dimensions) |

### Recommended Fab Settings (Default at JLCPCB / PCBWay)
- **Layers:** 2 Layers
- **Dimensions:** `86.0 mm × 74.0 mm` (auto-detected from `Edge_Cuts`)
- **Material:** FR-4 TG135–150
- **Thickness:** `1.6 mm`
- **Copper Weight:** `1 oz` (`35 µm`)
- **Surface Finish:** Lead-Free HASL (budget) or ENIG (gold, easiest hand-soldering)
- **Solder Mask Color:** Any (Green, Black, Blue, Red, Purple — white silkscreen)
- **Minimum Track / Clearance Used:** `0.30 mm` traces / `≥ 0.20 mm` clearance / `0.40 mm` min via drill (zero surcharge)

---

## 3. Bill of Materials

See [`BOM.csv`](BOM.csv) for full component details and DigiKey / Mouser / LCSC part numbers.

**Quick Parts Summary:**
- **2×** Right-Angle PCB-Mount DE-9 Male Connectors (`0.318"` / `8.08 mm` standard setback, e.g., TE `5747840-4`, Amphenol `L717SDE09P1ACH4R`, NorComp `182-009-113R531`, LCSC `C31656`)
- **1×** `2×20` Vertical Shrouded IDC Box Header (`2.54 mm` pitch, e.g., Amphenol `T821140A1S100CEU`, Wurth `61204021621`, LCSC `C91417`) + standard **40-pin Raspberry Pi GPIO Female-to-Female Ribbon Cable** (e.g., Adafruit `1988`)
- **1×** Waveshare RP2040-Zero + **2×** `1×9` Female Header Sockets (`2.54 mm` pitch, `8.5 mm` height)
- **1×** `1×2` Male Pin Header + `2.54 mm` Jumper Shunt Cap (`JP1`, 5V disconnect for USB-C flashing)
- **1×** `1N5819` (or `1N5817`) DO-41 Schottky Diode (`D1`)
- **2×** `470 Ω` ¼W 1% axial resistors (`R1A`, `R1B`)
- **4×** `220 kΩ` ¼W 1% axial resistors (`R2`, `R3`, `R4`, `R5`)
- **1×** `330 Ω` ¼W 1% axial resistor (`R6`)
- **4×** *(Optional)* `0.01 µF` (`10 nF`, `103`) ceramic disc capacitors, `5.0 mm` pitch (`C1–C4`)
- **4×** `M3 × 25 mm` socket-head cap screws + **4×** `M3` hex nuts (clamps the 3D-printed enclosure + PCB together)

---

## 4. Soldering & Assembly Order

1. **Low-profile passives on TOP side first:** Solder `R1A`, `R1B`, `R2–R5`, `R6`, and `D1` (**align `D1`'s silver cathode band with the thick white band and square pad on the LEFT!**), plus optional `C1–C4`.
2. **Headers on TOP side:**
   - Solder `JP1` (`1×2` male pin header) and the two `1×9` female sockets for `U1` (Waveshare RP2040-Zero).
   - Solder `J3` (`2×20` shrouded IDC box header) on the **TOP** side with its **keying notch aligned to the inner (Pin 1) silkscreen notch**.
   - Leave `TP1` (`GND`) open for multimeter probing (or solder a single test loop/pin).
3. **Dual DE-9 Male Connectors (`J1`, `J2`) on TOP side:** Snap the metal boardlocks firmly into the `Ø 3.2 mm` mounting holes, verify both connectors sit flush and square to the front edge, then solder the 2×2 shield boardlocks and all 18 signal pins. Trim all bottom leads flush (`≤ 2.5 mm`).
4. **Pre-Power-On Check (before installing RP2040-Zero or connecting the Pi 5 ribbon):**
   - Put the jumper shunt on `JP1`.
   - Continuity (`0 Ω`) from **`TP1` (`GND`)** to `U1` `GND` (Pin 11), `J3` Pins `6/9/14/20/25/30/34/39`, `J1` Pin 8 & shields, `J2` Pin 8 & shields, and bottom leads of `R2–R5`.
   - Diode test from `J3` Pin 2 (`5V`) to `U1` `5V` socket: **`~0.20–0.35 V`** forward, **`OL`** reverse.
   - Resistance from `U1` `5V` to `U1` `3V3` and `J1`/`J2` Pin 7: **`∞ Ω`**.
   - Resistance from `U1` `3V3` to `J1` Pin 7 and `J2` Pin 7: **`470 Ω`** each (`~940 Ω` between `J1` Pin 7 and `J2` Pin 7).
   - Resistance from `U1` `GP26..GP29` to `TP1` (`GND`): **`~220 kΩ`** each.
   - Resistance from `U1` `GP0` to `J3` Pin 21 (`GPIO 9`): **`330 Ω`**.
5. **Install Waveshare RP2040-Zero & Mount in 3D-Printed Case:**
   - Flash [`build/rp2040/bma800xl_rp2040_zero_paddles.uf2`](../../build/rp2040/bma800xl_rp2040_zero_paddles.uf2) first, then plug into `U1` **component-side UP with the USB-C port flush on the LEFT edge** (`<-- USB-C`).
   - Connect the 40-pin ribbon cable to `J3` (**red stripe on Pin 1 / LEFT**) and mount the PCB inside the 3D-printed enclosure using 4× `M3 × 25 mm` screws and 4× `M3` hex nuts (see [`hardware/case/README.md`](../case/README.md)).
6. **Reflashing Later:** Always **pull the `JP1` shunt cap OFF** (or unplug the 40-pin Pi 5 ribbon cable) before connecting a PC USB-C cable to the RP2040-Zero while the Raspberry Pi 5 is powered!

---

## 5. Regenerating & Running KiCad DRC

The editable KiCad PCB source (`bma800xl_dual_de9_hat.kicad_pcb`) is generated by [`generate_hat_pcb.py`](generate_hat_pcb.py) and automatically verified with `kicad-cli pcb drc` in [`.github/workflows/pcb_gerbers.yml`](../../.github/workflows/pcb_gerbers.yml).
