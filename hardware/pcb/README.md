# BMA800XL Dual DE-9 Raspberry Pi 5 HAT — PCB & Gerber Manufacturing Package

All-through-hole 2-layer Raspberry Pi 5 HAT (`65.0 mm × 70.0 mm`) that plugs directly onto the Raspberry Pi 5's 40-pin GPIO header and provides **two Atari DE-9 Male controller ports** (supporting **2 Joysticks, 1 Joystick + 2 Paddles, or 4 Paddles** with automatic Joystick/Paddle detection).

- **Electrical Wiring Schematic:** [`docs/wiring_schematic_dual_db9_hat.svg`](../../docs/wiring_schematic_dual_db9_hat.svg)

---

## 1. Ready-to-Order Gerber Archive

Upload **`build/pcb/bma800xl-rpi5-dual-de9-hat-gerbers.zip`** directly to **JLCPCB**, **PCBWay**, **OSH Park**, or **Seeed Fusion** — it contains every required RS-274X Gerber layer, Excellon drill file, and Gerber job file:

| File inside ZIP | Layer / Purpose |
| :--- | :--- |
| `*-F_Cu.gtl` | Top Copper (`F.Cu`) |
| `*-B_Cu.gbl` | Bottom Copper (`B.Cu` + solid `GND` plane) |
| `*-F_Mask.gts` | Top Solder Mask |
| `*-B_Mask.gbs` | Bottom Solder Mask |
| `*-F_Silkscreen.gto` | Top Silkscreen |
| `*-B_Silkscreen.gbo` | Bottom Silkscreen |
| `*-Edge_Cuts.gm1` | Board Outline (`65.0 × 70.0 mm`, `3.0 mm` rounded corners) |
| `*-PTH.drl` / `bma800xl_dual_de9_hat.drl` | Excellon Drill File (all Plated Through-Hole vias/pads + `4× Ø 2.75 mm` NPTH M2.5 mounting holes with `MixedPlating` X2 tool attributes) |
| `*-drl_map.pdf` | Drill Map PDF (human-readable hole size table & locations) |
| `*-job.gbrjob` | Gerber Job Metadata (layer stackup, trace/clearance rules & dimensions) |

### Recommended Fab Settings (Default at JLCPCB / PCBWay)
- **Layers:** 2 Layers
- **Dimensions:** `65.0 mm × 70.0 mm` (auto-detected from `Edge_Cuts`)
- **Material:** FR-4 TG135–150
- **Thickness:** `1.6 mm`
- **Copper Weight:** `1 oz` (`35 µm`)
- **Surface Finish:** Lead-Free HASL (budget) or ENIG (gold, easiest hand-soldering)
- **Solder Mask Color:** Any (Green, Black, Blue, Red, Purple — white silkscreen)
- **Minimum Track / Clearance Used:** `0.30 mm` traces / `≥ 0.20 mm` clearance / `0.40 mm` min via drill (well above every fab's standard capabilities; zero surcharge)

---

## 2. Bill of Materials

See [`BOM.csv`](BOM.csv) for full component details and DigiKey / Mouser / LCSC part numbers.

**Quick Parts Summary:**
- **2×** Right-Angle PCB-Mount DE-9 Male Connectors (`0.318"` / `8.08 mm` standard setback, e.g., TE `5747840-4`, Amphenol `L717SDE09P1ACH4R`, NorComp `182-009-113R531`, LCSC `C31656`)
- **1×** `2×20` Female GPIO Header (`2.54 mm` pitch, tall `8.5 mm` or `11 mm` stacking header — solders on the **BOTTOM** side of the PCB!)
- **1×** Waveshare RP2040-Zero + **2×** `1×9` Female Header Sockets (`2.54 mm` pitch)
- **1×** `1×2` Male Pin Header + `2.54 mm` Jumper Shunt Cap (`JP1`, 5V disconnect for USB-C flashing)
- **1×** `1N5819` (or `1N5817`) DO-41 Schottky Diode (`D1`)
- **2×** `470 Ω` ¼W 1% axial resistors (`R1A`, `R1B`)
- **4×** `220 kΩ` ¼W 1% axial resistors (`R2`, `R3`, `R4`, `R5`)
- **1×** `330 Ω` ¼W 1% axial resistor (`R6`)
- **4×** *(Optional)* `0.01 µF` (`10 nF`, `103`) ceramic disc capacitors, `5.0 mm` pitch (`C1–C4`)
- **4×** `M2.5 × 11 mm` standoffs + screws (matches standard Raspberry Pi 5 mounting holes)

---

## 3. Soldering & Assembly Order

1. **Low-profile passives on TOP side first:** Solder `R1A`, `R1B`, `R2–R5`, `R6`, and `D1` (**align `D1`'s silver cathode band with the thick white band and square pad on the PCB!**), plus optional `C1–C4`.
2. **Headers on TOP side:** Solder `JP1` (`1×2` male pin header) and the two `1×9` female sockets for `U1` (Waveshare RP2040-Zero).
3. **2×20 GPIO Female Socket (`J3`) on BOTTOM side:** Insert `J3` from the **underside** (matching the `"Solder 2x20 Socket on THIS Side"` silkscreen on the back) and solder its 40 pins on the top side.
4. **Dual DE-9 Male Connectors (`J1`, `J2`) on TOP side:** Snap the metal boardlocks firmly into the `Ø 3.2 mm` mounting holes, verify both connectors sit flush and square to the front edge, then solder the 2×2 shield boardlocks and all 18 signal pins.
5. **Pre-Power-On Check (before installing RP2040-Zero or mounting on Pi 5):**
   - Put the jumper shunt on `JP1`.
   - Diode test from `J3` Pin 2 (`5V`) to `U1` `5V` socket: **`~0.20–0.35 V`** forward, **`OL`** reverse.
   - Resistance from `U1` `5V` to `U1` `3V3` and `J1`/`J2` Pin 7: **`∞ Ω`**.
   - Resistance from `U1` `3V3` to `J1` Pin 7 and `J2` Pin 7: **`470 Ω`** each (`~940 Ω` between `J1` Pin 7 and `J2` Pin 7).
   - Resistance from `U1` `GP26..GP29` to `GND`: **`~220 kΩ`** each.
   - Resistance from `U1` `GP0` to `J3` Pin 21 (`GPIO 9`): **`330 Ω`**.
6. **Install Waveshare RP2040-Zero:** Flash [`build/rp2040/bma800xl_rp2040_zero_paddles.uf2`](../../build/rp2040/bma800xl_rp2040_zero_paddles.uf2) first, then plug into `U1` **component-side UP with the USB-C port pointing LEFT** (matching the `<-- USB-C` silkscreen arrow).
7. **Reflashing Later:** Always **pull the `JP1` shunt cap OFF** before connecting a PC USB-C cable to the RP2040-Zero while the HAT is mounted on a powered Raspberry Pi 5!

---

## 4. Regenerating & Running KiCad DRC

The editable KiCad 8 source (`bma800xl_dual_de9_hat.kicad_pcb`) is generated by [`generate_hat_pcb.py`](generate_hat_pcb.py) and automatically verified with `kicad-cli pcb drc --severity-all --exit-code-violations` in [`.github/workflows/pcb_gerbers.yml`](../../.github/workflows/pcb_gerbers.yml).
