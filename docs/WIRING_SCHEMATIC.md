# Complete Verified Wiring Schematic (Option A): DE-9 ↔ Waveshare RP2040-Zero (USB-C) ↔ Raspberry Pi 5

This wiring architecture eliminates all loose jumper wires between the RP2040-Zero adapter box and the Raspberry Pi 5 GPIO header while keeping **zero 5V on any DE-9 connector**:
- **Power:** RP2040-Zero is powered via a standard **USB-A → USB-C cable** from any Raspberry Pi 5 USB port.
- **UART3 Data (`921,600` baud):** RP2040-Zero `UART0` (`GP0`/`GP1`) is routed through the unused **Port 1 DE-9 Pins 9 & 5** to Raspberry Pi 5 **UART3 (`GPIO 9 / RXD3` Pin 21 & optional `GPIO 8 / TXD3` Pin 24)**, protected by `330 Ω` series resistors (`R6`/`R7`). This leaves **RPi 5 UART0 (`GPIO 14` / `GPIO 15`, Pins 8 & 10)** completely free for serial console logging (`115200` baud).
- **Digital Joysticks & Paddle Fire Buttons:** Pass straight through DE-9 **Pins 1, 2, 3, 4, 6, and 8 (`GND`)** on both ports.

Every pin is verified against:
- **Raspberry Pi 5 BMA800XL kernel:** `src/kernel.cpp` (`kJoyGpio`, `CSerialDevice` UART3 device 3 for paddles, and UART0 device 0 for console logging)
- **Waveshare RP2040-Zero 4-paddle firmware:** `firmware/rp2040_paddles/main.c`
- **Atari CX30 / CX40 DE-9 hardware pinout**

---

## 1. Electrical Safety Guarantees (Option A)

1. **Zero 5V on either DE-9 cable:** Do **not** connect Raspberry Pi 5 Pin 2 (`5V`) to any DE-9 pin. Both downstream DE-9 Pin 7 lines (`Port 1 Out Pin 7` and `Port 2 Out Pin 7`) are **NC (unconnected)**.
2. **Controller-side DE-9 Pin 7 is strictly 3.3V:** Inside the RP2040 adapter box, Controller Port 1 Pin 7 and Controller Port 2 Pin 7 are powered **only** from RP2040-Zero **`3V3`** through `R1A` (`470 Ω`) and `R1B` (`470 Ω`).
3. **Separate internal vs. external Pin 5 & Pin 9 on Port 1:** Inside the RP2040 adapter box, **Controller Port 1 Input Pins 9 & 5** go *only* to `GP26`/`GP27` (and `R2`/`R3` to GND). They do **not** connect to **Output Port 1 Pins 9 & 5**, which instead carry `GP0 (UART0 TX)` and optional `GP1 (UART0 RX)` to the Raspberry Pi 5.
4. **Swap-proof & direct-controller safe:**
   - Plugging a standard Atari joystick or bare Atari paddle directly into Pi 5 Port 1 or Port 2 is 100% safe (zero voltage on Pin 7; `R6`/`R7 = 330 Ω` limits GPIO fault current to `< 10 mA`).
   - Accidentally swapping Port 1 and Port 2 DB9 cables between the adapter box and Pi 5 connects `UART0` pins to `NC` pins on Port 2 — nothing can be damaged.
5. **No external pull-ups needed on digital lines:** `src/kernel.cpp` enables internal pull-ups (`GPIOModeInputPullUp`) on all 10 RPi 5 joystick/fire GPIOs.

---

## 2. Full End-to-End Schematic (Option A)

```text
  +===========================================================================================+
  |                       RP2040-ZERO INLINE PADDLE ADAPTER BOX                               |
  |                                                                                           |
  |   DE-9 PORT 1 IN (Controllers)                           PORT 1 DB9 OUT ---> RPi5 DB9 IN  |
  |   +-----------------+                                    +---------------------+          |
  |   | Pin 1 (Up)      |----------------------------------->| Pin 1               |----------+--> RPi5 Pin 11 (GPIO 17)
  |   | Pin 2 (Down)    |----------------------------------->| Pin 2               |----------+--> RPi5 Pin 12 (GPIO 18)
  |   | Pin 3 (Lt/1A F) |----------------------------------->| Pin 3               |----------+--> RPi5 Pin 13 (GPIO 27)
  |   | Pin 4 (Rt/1B F) |----------------------------------->| Pin 4               |----------+--> RPi5 Pin 15 (GPIO 22)
  |   | Pin 6 (Fire)    |----------------------------------->| Pin 6               |----------+--> RPi5 Pin 16 (GPIO 23)
  |   | Pin 8 (GND)     |----+------------------------------>| Pin 8 (GND)         |----------+--> RPi5 Pin 6  (GND)
  |   |                 |    |                               |                     |          |
  |   | Pin 7 (+3.3V)   |<---+----[ R1A: 470 Ω ]----+        | Pin 7 = NC (0V!)    |          |
  |   | Pin 9 (POT0 1A) |----+-----+                |        | Pin 9 (UART TX->RX3)|--[R6 330Ω]--> RPi5 Pin 21 (GPIO 9 RXD3)
  |   | Pin 5 (POT1 1B) |----+--+  |                |        | Pin 5 (UART RX<-TX3)*|<-[R7 330Ω]--- RPi5 Pin 24 (GPIO 8 TXD3)
  |   +-----------------+    |  |  |                |        +---------------------+          |      (UART0 Pin 8/10 = Free for Logging!)
  |                          |  |  |                |             ^           |               |
  |                          |  |  |   +------------+-----+       |           |               |
  |                          |  |  |   |   RP2040-ZERO    |       |           |               |
  |                          |  |  |   |   (USB-C Up)     |       |           |               |
  |   DE-9 PORT 2 IN         |  |  |   | [USB-C] <========|=======+===========+===============+=== Standard USB-A -> USB-C Cable
  |   +-----------------+    |  |  |   |                  |       |           |               |    from any Raspberry Pi 5 USB Port
  |   | Pin 7 (+3.3V)   |<---+--+--+---| 3V3   (via R1B   |       |           |               |
  |   |  (via R1B 470Ω) |    |  |  |   |        470 Ω)    |       |           |               |
  |   | Pin 9 (POT2 2A) |----+--+--+-->| GP28 (ADC2)  GP0 |-------+           |               |
  |   | Pin 5 (POT3 2B) |----+--+--+-->| GP29 (ADC3)  GP1 |<--(optional)------+               |
  |   | Pin 8 (GND)     |----+  |  +-->| GP26 (ADC0)      |                                   |
  |   |                 |    |  +----->| GP27 (ADC1)      |   Optional Jumpers (tie to GND):  |
  |   |                 |    +-------->| GND   5V (NC)    |     GP2 -> GND: 100 kΩ divider    |
  |   |                 |    |         +------------------+     GP3 -> GND: 3-wire linear     |
  |   |                 |    |                                  GP4 -> GND: invert sweep      |
  |   |                 |    |   Bottom-Side 220 kΩ (1%) Divider Bank (to Common GND):        |
  |   |                 |    |     GP26 (POT0) ---[ R2: 220 kΩ ]--- GND  (+ opt C1 0.01 µF)   |
  |   |                 |    |     GP27 (POT1) ---[ R3: 220 kΩ ]--- GND  (+ opt C2 0.01 µF)   |
  |   |                 |    |     GP28 (POT2) ---[ R4: 220 kΩ ]--- GND  (+ opt C3 0.01 µF)   |
  |   |                 |    |     GP29 (POT3) ---[ R5: 220 kΩ ]--- GND  (+ opt C4 0.01 µF)   |
  |   |                 |    |                                                                |
  |   |                 |    |                               PORT 2 DB9 OUT ---> RPi5 DB9 IN  |
  |   |                 |    |                               +---------------------+          |
  |   | Pin 1 (Up)      |----+------------------------------>| Pin 1               |----------+--> RPi5 Pin 29 (GPIO 5)
  |   | Pin 2 (Down)    |----+------------------------------>| Pin 2               |----------+--> RPi5 Pin 31 (GPIO 6)
  |   | Pin 3 (Lt/2A F) |----+------------------------------>| Pin 3               |----------+--> RPi5 Pin 32 (GPIO 12)
  |   | Pin 4 (Rt/2B F) |----+------------------------------>| Pin 4               |----------+--> RPi5 Pin 33 (GPIO 13)
  |   | Pin 6 (Fire)    |----+------------------------------>| Pin 6               |----------+--> RPi5 Pin 35 (GPIO 19)
  |   |                 |    +------------------------------>| Pin 8 (GND)         |----------+--> RPi5 Pin 34 (GND)
  |   +-----------------+                                    | Pins 5, 7, 9 = NC!  |          |
  |                                                          +---------------------+          |
  +===========================================================================================+
```

---

## 3. Exact Resistor & Component Schedule

| Ref | Value & Rating | Exact Placement | Function |
| :--- | :--- | :--- | :--- |
| **`R1A`** | **`470 Ω`**, ¼W, 1% metal film | Series: RP2040-Zero **`3V3`** → **Controller DE-9 Port 1 Pin 7** | Short-circuit protection for Port 1 pot supply (matches `SUPPLY_PROT_OHM = 470` in `main.c`) |
| **`R1B`** | **`470 Ω`**, ¼W, 1% metal film | Series: RP2040-Zero **`3V3`** → **Controller DE-9 Port 2 Pin 7** | Independent short-circuit protection for Port 2 pot supply |
| **`R2`** | **`220 kΩ`**, ¼W, 1% metal film | **`GP26 (ADC0)` / Ctrl Port 1 Pin 9** → **`GND`** | Bottom voltage divider for 2-wire 1 MΩ **Paddle 1A (`POT0`)**; pulls open-circuit to `POT = 228` |
| **`R3`** | **`220 kΩ`**, ¼W, 1% metal film | **`GP27 (ADC1)` / Ctrl Port 1 Pin 5** → **`GND`** | Bottom voltage divider for 2-wire 1 MΩ **Paddle 1B (`POT1`)** |
| **`R4`** | **`220 kΩ`**, ¼W, 1% metal film | **`GP28 (ADC2)` / Ctrl Port 2 Pin 9** → **`GND`** | Bottom voltage divider for 2-wire 1 MΩ **Paddle 2A (`POT2`)** |
| **`R5`** | **`220 kΩ`**, ¼W, 1% metal film | **`GP29 (ADC3)` / Ctrl Port 2 Pin 5** → **`GND`** | Bottom voltage divider for 2-wire 1 MΩ **Paddle 2B (`POT3`)** |
| **`R6`** | **`330 Ω`**, ¼W, 1% metal film | Series: **RPi 5 Port 1 DB9 Pin 9** → **RPi 5 Pin 21 (`GPIO 9 / RXD3`)** | Current-limiting & ESD protection for UART3 RX over the external DE-9 cable (`< 10 mA` fault limit; clean 921,600 baud edges) |
| **`R7`** *(optional)* | **`330 Ω`**, ¼W, 1% metal film | Series: **RPi 5 Pin 24 (`GPIO 8 / TXD3`)** → **RPi 5 Port 1 DB9 Pin 5** | Optional protection for UART3 TX return line (omit if `GP1` / Pin 5 is not wired) |
| **`C1–C4`** *(optional)* | **`0.01 µF` (`10 nF`)** ceramic | Across each **`R2–R5`** (`GP26–GP29` to `GND`) | Hardware RC low-pass filter (~72 Hz cutoff) to eliminate wiper noise on vintage Atari pots |

> **Alternative divider values:** If you install **`100 kΩ` (1%)** resistors for `R2–R5`, tie **`GP2` → `GND`** on the RP2040-Zero (LED turns dim cyan). If using **3-wire linear pots**, omit `R2–R5` and tie **`GP3` → `GND`** (LED turns dim blue).

---

## 4. Complete Verified Pin-to-Pin Netlist

### A. Power, Ground, Paddle UART3 & Console UART0 (No Direct RP2040-to-RPi5 GPIO Jumpers)

| Signal | Controller DE-9 In | Waveshare RP2040-Zero | DB9 Out → RPi 5 DB9 In | Raspberry Pi 5 |
| :--- | :--- | :--- | :--- | :--- |
| **RP2040 Power** | — | **USB-C Port** (`5V` pin left NC) | *(Standard USB-A → USB-C cable)* | **Any USB-A Port** |
| **Common Ground** | **Port 1 & 2 Pin 8** | **`GND`** | **Port 1 & 2 Pin 8** | **Pin 6 (`GND`)** & **Pin 34 (`GND`)** |
| **3.3V Pot Supply (P1)** | **Port 1 Pin 7** | **`3V3`** via **`R1A (470 Ω)`** | **Port 1 Pin 7 = NC (0V)** | *(Not connected)* |
| **3.3V Pot Supply (P2)** | **Port 2 Pin 7** | **`3V3`** via **`R1B (470 Ω)`** | **Port 2 Pin 7 = NC (0V)** | *(Not connected)* |
| **Paddle UART TX→RX3** | *(Not connected)* | **`GP0` (`UART0 TX`)** | **Port 1 Pin 9** | **`R6 (330 Ω)` → Pin 21 (`GPIO 9 / RXD3`)** |
| **Paddle UART RX←TX3** | *(Not connected)* | **`GP1` (`UART0 RX`, opt.)** | **Port 1 Pin 5** | **`R7 (330 Ω)` ← Pin 24 (`GPIO 8 / TXD3`)** |
| **Console UART0 (Log)** | — | — | — | **Pin 8 (`GPIO 14 / TXD0`) & Pin 10 (`GPIO 15 / RXD0`) — FREE (`115200` baud)** |

### B. Analog Paddle Channels (Isolated Inside the RP2040 Adapter Box)

| Atari POKEY Channel | Controller DE-9 In | Bottom Divider to GND | Waveshare RP2040-Zero | Downstream DB9 Pin |
| :--- | :--- | :--- | :--- | :--- |
| **`POT0` (Port 1 Paddle A)** | **Port 1 Pin 9** | **`R2 = 220 kΩ (1%)`** | **`GP26` (`ADC0`)** | *(Isolated — Out P1 Pin 9 is UART0 TX)* |
| **`POT1` (Port 1 Paddle B)** | **Port 1 Pin 5** | **`R3 = 220 kΩ (1%)`** | **`GP27` (`ADC1`)** | *(Isolated — Out P1 Pin 5 is UART0 RX)* |
| **`POT2` (Port 2 Paddle A)** | **Port 2 Pin 9** | **`R4 = 220 kΩ (1%)`** | **`GP28` (`ADC2`)** | **Out P2 Pin 9 = NC** |
| **`POT3` (Port 2 Paddle B)** | **Port 2 Pin 5** | **`R5 = 220 kΩ (1%)`** | **`GP29` (`ADC3`)** | **Out P2 Pin 5 = NC** |

### C. Digital Joystick & Paddle Fire Lines (Straight-Through DE-9 Pass-Through)

| Port & Signal | Joystick Role | Paddle Role | Controller DE-9 In & DB9 Out→In | Raspberry Pi 5 Header (BCM GPIO) |
| :--- | :--- | :--- | :--- | :--- |
| **Port 1 Up** | Joystick 1 Up | Unused (masked) | **Port 1 Pin 1** | **Pin 11 (`GPIO 17`)** |
| **Port 1 Down** | Joystick 1 Down | Unused (masked) | **Port 1 Pin 2** | **Pin 12 (`GPIO 18`)** |
| **Port 1 Left** | Joystick 1 Left | **Paddle 1A Fire** | **Port 1 Pin 3** | **Pin 13 (`GPIO 27`)** |
| **Port 1 Right** | Joystick 1 Right | **Paddle 1B Fire** | **Port 1 Pin 4** | **Pin 15 (`GPIO 22`)** |
| **Port 1 Fire** | Joystick 1 Fire | Unused (masked) | **Port 1 Pin 6** | **Pin 16 (`GPIO 23`)** |
| **Port 2 Up** | Joystick 2 Up | Unused (masked) | **Port 2 Pin 1** | **Pin 29 (`GPIO 5`)** |
| **Port 2 Down** | Joystick 2 Down | Unused (masked) | **Port 2 Pin 2** | **Pin 31 (`GPIO 6`)** |
| **Port 2 Left** | Joystick 2 Left | **Paddle 2A Fire** | **Port 2 Pin 3** | **Pin 32 (`GPIO 12`)** |
| **Port 2 Right** | Joystick 2 Right | **Paddle 2B Fire** | **Port 2 Pin 4** | **Pin 33 (`GPIO 13`)** |
| **Port 2 Fire** | Joystick 2 Fire | Unused (masked) | **Port 2 Pin 6** | **Pin 35 (`GPIO 19`)** |

---

## 5. Pre-Power-On Continuity Checklist

1. **Ground bus (`0 Ω`):** Verify continuity between RPi 5 Pin 6 (`GND`), RP2040-Zero `GND`, Controller DE-9 Port 1 & 2 Pin 8, Output DE-9 Port 1 & 2 Pin 8, and the ground side of `R2–R5`.
2. **Zero 5V on DE-9 (`∞ Ω`):** Verify open circuit between RPi 5 Pin 2 (`5V`) and *every* pin on both DE-9 connectors.
3. **Internal isolation on Port 1 (`∞ Ω`):** Verify open circuit between **Controller Port 1 Pin 9** (`GP26`) and **Output Port 1 Pin 9** (`GP0`), between **Controller Port 1 Pin 5** (`GP27`) and **Output Port 1 Pin 5** (`GP1`), and between **Controller Pin 7** and **Output Pin 7** on both ports.
4. **3.3V protection resistors (`470 Ω`):** Measure `470 Ω` from RP2040-Zero `3V3` to Controller Port 1 Pin 7, and `470 Ω` to Controller Port 2 Pin 7.
5. **Divider resistors (`220 kΩ`):** With no paddles plugged in, measure `~220 kΩ` from each of `GP26`, `GP27`, `GP28`, and `GP29` to `GND`.
6. **UART3 crossover (`330 Ω`):** With the Port 1 DE-9 cable connected, measure `330 Ω` from RP2040-Zero **`GP0`** to RPi 5 **Pin 21 (`GPIO 9 / RXD3`)** (and `330 Ω` from **`GP1`** to **Pin 24 (`GPIO 8 / TXD3`)** if wired). Confirm RPi 5 **Pins 8 & 10 (`GPIO 14 / 15`)** remain completely open to your DE-9 cables so UART0 console logging stays isolated.
