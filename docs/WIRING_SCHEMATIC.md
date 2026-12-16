# Dual DE-9 Breadboard Wiring Schematic: 2 Joysticks or 4 Paddles → RP2040-Zero → Direct RPi 5 GPIO

This direct-to-GPIO breadboard wiring architecture supports **2 independent Atari DE-9 Male controller ports (`J1` Port 1 and `J2` Port 2)** on a single half-size solderless breadboard with a **Waveshare RP2040-Zero**:

- **Two Independent DE-9 Ports (Mixed or Matched):**
  - **`J1` (Port 1 → RPi 5 GPIO Bank 1):** Plug in either **Joystick 1** OR **2 Paddles (1A & 1B: `POT0`/`POT1`)**.
  - **`J2` (Port 2 → RPi 5 GPIO Bank 2):** Plug in either **Joystick 2** OR **2 Paddles (2A & 2B: `POT2`/`POT3`)**.
  - Mix freely (e.g., 2 Joysticks, 1 Joystick + 2 Paddles, or all 4 Paddles for *Warlords* / *Super Breakout*!) — **Auto-Detection (`joy1_mode=auto`, `joy2_mode=auto`)** automatically switches each port between Joystick and Paddles as you plug them in, with manual *Joystick* / *Paddles* overrides in **F1 → Controllers → Joystick 1 / 2 → Type**.
- **Direct Breadboard-to-GPIO Wiring:** No extra DE-9 output/input connectors or DE-9 extension cables required. *(For earlier single-port schematics, see [`wiring_breadboard_single_db9.svg`](wiring_breadboard_single_db9.svg) and [`wiring_schematic_single_db9.svg`](wiring_schematic_single_db9.svg).)*
- **7 Required Resistors (¼W, 1% Metal Film) + 1 Schottky Diode (`D1`):** Two independent `470 Ω` supply-protection resistors (`R1A`, `R1B`), four `220 kΩ` paddle divider / auto-detect pull-down resistors (`R2–R5`), one `330 Ω` UART3 RX protection resistor (`R6`), and one **`1N5819` (or `1N5817`) Schottky diode (`D1`)** feeding `5V` from RPi 5 Pin 2 to RP2040-Zero `5V`.
- **Direct GPIO 5V Power (No USB-A Cable Needed):** Power the RP2040-Zero directly from **Raspberry Pi 5 Pin 2 (`5V`) → `D1` (`1N5819`, cathode band toward RP2040) → RP2040-Zero `5V` (`g17`)**. Keep `5V` isolated strictly to Columns `14` and `17` — **never** wire `5V` to the breadboard's red `(+)` rail or either DE-9 port (`3.3 V` only!), and **unplug the Pin 2 (`5V`) jumper before plugging USB-C into a PC** for reflashing or diagnostics.
- **Ready Out of the Box on SD Card:** `sdcard/cmdline.txt` enables `gpio_joysticks=1 joy1_mode=auto joy2_mode=auto` automatically on boot for both GPIO Bank 1 & Bank 2 plus the `921,600` baud **UART3** 4-paddle receiver (`GPIO 9 / RXD3`, Pin 21), keeping **UART0 (`GPIO 14/15`, Pins 8 & 10)** completely free for serial console logging.

---

## 1. Graphical Dual DE-9 Breadboard Wiring Diagram

![Dual DE-9 Breadboard Wiring Diagram — Port 1 & Port 2 to RP2040-Zero to Direct RPi 5 GPIO](wiring_breadboard_dual_db9.svg)

*(Open [`docs/wiring_breadboard_dual_db9.svg`](wiring_breadboard_dual_db9.svg) directly in a browser for lossless zoom and printing, or see the full engineering schematic in [`docs/wiring_schematic_dual_db9_hat.svg`](wiring_schematic_dual_db9_hat.svg).)*

---

## 2. Mounting the RP2040-Zero on the Breadboard

> **Mounting Tip (Verified Physical Pinout):** Solder **only the two 9-pin side headers** on the Waveshare RP2040-Zero — leave the 5-pin end edge (`GP9–GP13`) unpopulated. Mount it across the center trench with **component side UP (USB-C, RP2040 chip, LED, BOOT/RST facing up) and USB-C facing LEFT** across **Columns `17–25`**:
> - **Top row (`row c`, Cols `17–25` left → right):** `GP0, GP1, GP2, GP3, GP4, GP5, GP6, GP7, GP8` (`a`, `b` open above).
> - **Bottom row (`row g`, Cols `17–25` left → right):** `5V, GND, 3V3, GP29, GP28, GP27, GP26, GP15, GP14` (`h`, `i`, `j` open below).
> - *(Always double-check against the white silkscreen pin numbers printed on the flat underside of your RP2040-Zero — Waveshare's own pinout graphic shows the underside view, which is mirrored left-to-right compared to component-side up!)*

---

## 3. Component Identification & Breadboard Placement (7 Resistors + 1 Diode)

| Ref | Value / Part | Identification | 4-Band Equiv. (5%) | Breadboard Holes | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- |
| **`R1A`** | **`470 Ω`** | Yellow – Violet – Black – Black – Brown | Yellow – Violet – Brown – Gold | **`i19`** (`3V3`) → **Bottom `(+)` Rail** *(feeds `J1` Pin 7)* | Independent 3.3V short-circuit protection for **Port 1** |
| **`R1B`** | **`470 Ω`** | Yellow – Violet – Black – Black – Brown | Yellow – Violet – Brown – Gold | **`h19`** (`3V3`) → **`h13`** *(feeds `J2` Pin 7 at `j13`)* | Independent 3.3V short-circuit protection for **Port 2** |
| **`R2`** | **`220 kΩ`** | Red – Red – Black – Orange – Brown | Red – Red – Yellow – Gold | **`j23`** (`GP26 / ADC0`) → **Bottom `(−)` GND Rail** | Bottom divider + auto-detect pull-down for **Port 1 Paddle A (`POT0`)** |
| **`R3`** | **`220 kΩ`** | Red – Red – Black – Orange – Brown | Red – Red – Yellow – Gold | **`j22`** (`GP27 / ADC1`) → **Bottom `(−)` GND Rail** | Bottom divider + auto-detect pull-down for **Port 1 Paddle B (`POT1`)** |
| **`R4`** | **`220 kΩ`** | Red – Red – Black – Orange – Brown | Red – Red – Yellow – Gold | **`j21`** (`GP28 / ADC2`) → **Bottom `(−)` GND Rail** | Bottom divider + auto-detect pull-down for **Port 2 Paddle A (`POT2`)** |
| **`R5`** | **`220 kΩ`** | Red – Red – Black – Orange – Brown | Red – Red – Yellow – Gold | **`j20`** (`GP29 / ADC3`) → **Bottom `(−)` GND Rail** | Bottom divider + auto-detect pull-down for **Port 2 Paddle B (`POT3`)** |
| **`R6`** | **`330 Ω`** | Orange – Orange – Black – Black – Brown | Orange – Orange – Brown – Gold | **`b17`** (`GP0 TX`) → **`b21`** *(jumper `a21` → RPi 5 Pin 21)* | Series ESD & fault protection (`< 10 mA`) for UART3 RX |
| **`D1`** | **`1N5819`** *(or `1N5817`)* | Black DO-41 body w/ **silver cathode band** | — | **`j14`** *(Anode ← RPi 5 Pin 2 at `f14`)* → **`j17`** *(Band → `5V` at `g17`)* | 5V reverse-backfeed blocking Schottky diode (~0.3V drop) |
| **`C1–C4`** *(opt.)* | **`0.01 µF`** (`10 nF`) | Ceramic disc (`103`) | — | Across **`R2–R5`** (`GP26–GP29` → `(−)` GND) | Optional ~72 Hz RC filter for scratchy vintage pots |

> **No pull-up resistors needed on digital lines, and no extra resistors needed for Auto-Detection:** `src/kernel.cpp` enables internal pull-ups (`GPIOModeInputPullUp`) on all 10 Bank 1 & Bank 2 GPIOs. The existing `220 kΩ` resistors `R2–R5` already pull open DE-9 Pins 5/9 to `0 V` (`ADC ≈ 0`) when a standard Atari joystick (or nothing) is plugged in, vs. `≥ 0.55 V` (`ADC ≥ 600`) when CX30 paddles are connected — so the RP2040-Zero automatically reports absent channels as `0xFF` and BMA800XL hot-switches each port between Joystick and Paddles in `Auto (GPIO)` mode. *(If using an Atari 7800 ProLine or Sega Genesis controller that drives Pin 5/9, select manual `Joystick` in **F1 → Controllers**.)* `GP1` / RPi 5 `Pin 24 (GPIO 8 TXD3)` is unused and omitted.

---

## 4. Complete Hole-by-Hole Netlist (Port 1 Bank 1 + Port 2 Bank 2)

### A. Port 1 (`J1` DE-9 Male → RPi 5 GPIO Bank 1 + `GP26`/`GP27`)

| Signal | Joystick Mode | Paddle Mode | `J1` Pin | Breadboard | RP2040-Zero | Raspberry Pi 5 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Port 1 Up** | Joystick 1 Up | Unused (masked) | **Pin 1** | `e2` ↔ `a2` | — | **Pin 11 (`GPIO 17`)** |
| **Port 1 Down** | Joystick 1 Down | Unused (masked) | **Pin 2** | `e4` ↔ `a4` | — | **Pin 12 (`GPIO 18`)** |
| **Port 1 Left** | Joystick 1 Left | **Paddle 1A Fire** | **Pin 3** | `e6` ↔ `a6` | — | **Pin 13 (`GPIO 27`)** |
| **Port 1 Right** | Joystick 1 Right | **Paddle 1B Fire** | **Pin 4** | `e8` ↔ `a8` | — | **Pin 15 (`GPIO 22`)** |
| **Port 1 Fire** | Joystick 1 Fire | Unused (masked) | **Pin 6** | `e10` ↔ `a10` | — | **Pin 16 (`GPIO 23`)** |
| **Paddle 1A (`POT0`)** | — | Analog `0–228` | **Pin 9** | `h23` + **`R2`** (`j23`→`−`) | **`GP26` (`ADC0`, `g23`)** | *(via UART3)* |
| **Paddle 1B (`POT1`)** | — | Analog `0–228` | **Pin 5** | `i22` + **`R3`** (`j22`→`−`) | **`GP27` (`ADC1`, `g22`)** | *(via UART3)* |
| **+3.3V Pot Supply** | — | 3.3V ref | **Pin 7** | **Bottom `(+)` Rail** ← **`R1A`** (`i19`) | **`3V3` (`g19`)** | *(NOT connected to 5V!)* |
| **Common GND** | Ground | Ground | **Pin 8** | **Bottom `(−)` Rail** | **`GND` (`g18`→`i18`→`−`)** | **Pin 6 (`GND`)** |

### B. Port 2 (`J2` DE-9 Male → RPi 5 GPIO Bank 2 + `GP28`/`GP29`)

| Signal | Joystick Mode | Paddle Mode | `J2` Pin | Breadboard | RP2040-Zero | Raspberry Pi 5 |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **Port 2 Up** | Joystick 2 Up | Unused (masked) | **Pin 1** | `f2` ↔ `j2` | — | **Pin 29 (`GPIO 5`)** |
| **Port 2 Down** | Joystick 2 Down | Unused (masked) | **Pin 2** | `f4` ↔ `j4` | — | **Pin 31 (`GPIO 6`)** |
| **Port 2 Left** | Joystick 2 Left | **Paddle 2A Fire** | **Pin 3** | `f6` ↔ `j6` | — | **Pin 32 (`GPIO 12`)** |
| **Port 2 Right** | Joystick 2 Right | **Paddle 2B Fire** | **Pin 4** | `f8` ↔ `j8` | — | **Pin 33 (`GPIO 13`)** |
| **Port 2 Fire** | Joystick 2 Fire | Unused (masked) | **Pin 6** | `f10` ↔ `j10` | — | **Pin 35 (`GPIO 19`)** |
| **Paddle 2A (`POT2`)** | — | Analog `0–228` | **Pin 9** | `h21` + **`R4`** (`j21`→`−`) | **`GP28` (`ADC2`, `g21`)** | *(via UART3)* |
| **Paddle 2B (`POT3`)** | — | Analog `0–228` | **Pin 5** | `i20` + **`R5`** (`j20`→`−`) | **`GP29` (`ADC3`, `g20`)** | *(via UART3)* |
| **+3.3V Pot Supply** | — | 3.3V ref | **Pin 7** | `j13` ← **`R1B`** (`h19`→`h13`) | **`3V3` (`g19`)** | *(3.3V only — NOT 5V!)* |
| **Common GND** | Ground | Ground | **Pin 8** | **Bottom `(−)` Rail** | **`GND` (`g18`→`i18`→`−`)** | **Pin 6 (`GND`)** *(opt. Pin 34)* |

### C. Shared UART3 Data, GPIO 5V Diode Power & Free UART0 Console

| Signal | Breadboard | RP2040-Zero | Raspberry Pi 5 |
| :--- | :--- | :--- | :--- |
| **4-Paddle UART3 Data (`921,600` 8N1)** | **`R6` (`330 Ω`, `b17`→`b21`)**, jumper `a21` | **`GP0` (`UART0 TX`, `c17`)** | **Pin 21 (`GPIO 9 / RXD3`)** |
| **RP2040 +5V Power (via `D1`)** | `f14` → **`D1` (`1N5819`, `j14`→`j17`, band → `17`)** | **`5V` (`g17`)** | **Pin 2 (`5V`)** *(unplug before PC USB-C!)* |
| **Console UART0 (Log, `115200`)** | — | — | **Pin 8 (`GPIO 14`) & Pin 10 (`GPIO 15`) — FREE** |

---

## 5. Pre-Power-On Multimeter Checklist

Test with power **OFF** and no controllers plugged into `J1` or `J2`:

1. **Common Ground (`0 Ω`):** Continuity between RPi 5 **Pin 6 (`GND`)**, **Bottom `(−)` Rail**, `J1` Pin 8, `J2` Pin 8, RP2040 **`GND` (`g18`)**, and bottom leads of `R2–R5`.
2. **5V Diode Polarity & Isolation (`D1` `1N5819`):** In diode-test mode, measure **`~0.20–0.35 V`** forward from RPi 5 **Pin 2 (`5V`)** / `f14` (red probe) to RP2040 **`5V` (`g17`)** (black probe), and **`OL` / open** in reverse. Confirm **`∞ Ω`** between `5V` (`f14`/`g17`) and both the **Bottom `(+)` `3.3 V` rail** and `J1`/`J2` Pin 7.
3. **USB-C Reflash Safety:** Never plug a PC USB-C cable into the RP2040-Zero while the RPi 5 Pin 2 (`5V`) jumper is connected — unplug the Pin 2 jumper (or pop the RP2040-Zero off the breadboard) first.
4. **Independent `470 Ω` Supply Protection (`R1A`, `R1B`):** Measure **`470 Ω`** from RP2040 `3V3` (`g19`) to **`J1` Pin 7**, **`470 Ω`** from `3V3` to **`J2` Pin 7**, and **`~940 Ω`** between `J1` Pin 7 and `J2` Pin 7 (proving they are isolated via separate resistors).
5. **4× Divider Resistors (`220 kΩ`):** Measure **`~220 kΩ`** from each of `GP26` (`J1` Pin 9), `GP27` (`J1` Pin 5), `GP28` (`J2` Pin 9), and `GP29` (`J2` Pin 5) to `GND`.
6. **UART3 Series Protection (`330 Ω`):** Measure **`330 Ω`** (`R6`) from RP2040 **`GP0` (`c17`)** to RPi 5 **Pin 21 (`GPIO 9 / RXD3`)**.
7. **Bank 1 & Bank 2 Pass-Through (`0 Ω`):** Confirm continuity from `J1` Pins `1, 2, 3, 4, 6` → RPi 5 **Pins `11, 12, 13, 15, 16`** (`GPIO 17, 18, 27, 22, 23`) and from `J2` Pins `1, 2, 3, 4, 6` → RPi 5 **Pins `29, 31, 32, 33, 35`** (`GPIO 5, 6, 12, 13, 19`).
