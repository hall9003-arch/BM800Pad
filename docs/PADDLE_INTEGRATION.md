# Project Specification: Atari Paddles & Joysticks on Raspberry Pi 5 (`BMA800XL`)

## 1. System Architecture Overview
* **Target Platform:** Raspberry Pi 5 running bare-metal **BMA800XL** (`aminch/bma800xl` via the **Circle** C++ framework + `atari800` core).
* **Input Strategy:**
  * **Digital Atari Joysticks (Ports 1 & 2):** Wired directly to the Raspberry Pi 5 40-pin GPIO header using BMA800XL's native BMC64-derived GPIO pinout (~0 µs bridge latency; works standalone even when the ADC microcontroller is disconnected).
  * **Analog Atari Paddles (2-Paddle Prototype or 4-Paddle Full Build):** Read via a 3.3V RP2040 microcontroller's 12-bit ADCs, smoothed/scaled to Atari POKEY range (`0–228`), and streamed over **RP2040 UART0 → Raspberry Pi 5 UART3 (`GPIO 8` TX / `GPIO 9` RX, Pins 24/21) at 921,600 baud** (`< 0.5 ms` latency), leaving **RPi 5 UART0 (`GPIO 14` / `GPIO 15`)** free for serial console logging.

---

## 2. Microcontroller Selection (2-Paddle vs. 4-Paddle)
* **2-Paddle Prototype:** Standard **Raspberry Pi Pico / Pico H / Pico W** (`GP26/ADC0` and `GP27/ADC1`).
  * *Note on Pico W vs. Pico H:* Pin-compatible across all 40 edge pins; onboard LED moves from `GP25` (Pico H) to `WL_GPIO0` (Pico W).
* **4-Paddle Production Build (All 4 Pots `POT0–POT3`):** Official Pi Pico only exposes 3 external ADCs (`GP26–GP28`, as `GP29` monitors `VSYS`). Use a 4-ADC RP2040 board that breaks out `GP26–GP29` (`A0–A3`) directly:
  * **Waveshare RP2040-Zero** — ultra-compact, USB-C, exposes `GP26–GP29` (`ADC0–ADC3`), `UART0` (`GP0`/`GP1`), and onboard WS2812 status LED (`GP16`). Flashable firmware is in `firmware/rp2040_paddles/`.
  * **Pimoroni Tiny 2040 (8MB w/ pre-soldered headers)** — compact, USB-C, exposes `A0–A3` (`GP26–GP29`).
  * **Adafruit Feather RP2040** or **SparkFun Pro Micro RP2040** — standard through-hole edge pins (`A0–A3`).

---

## 3. Electrical Safety & Component Specifications
* **Strict 3.3V ADC Limit:** RP2040 ADC inputs (`GP26–GP29`) are **3.3V max** (not 5V tolerant). Power paddle potentiometers exclusively from the RP2040's **3.3V (`3V3_OUT`)** rail—never from the Pi 5's 5V rail.
* **Resistors (1% ¼W Metal-Film Recommended):**
  * **High-Side Supply Protection:** `470 Ω` (or `330 Ω–1 kΩ`) series resistor between RP2040 `3V3_OUT` and the paddle pot supply to prevent regulator short-circuits if a non-standard controller shorts Pin 7 to GND.
  * **Bottom-Side Divider (if wiring 2-wire 1 MΩ Atari pots as voltage dividers):** `100 kΩ–220 kΩ` (`1%` tolerance) from ADC pin to `GND` so Paddle A and Paddle B sweeps match closely.
  * **Fire Buttons:** Use RP2040/Pi 5 internal pull-ups (`~50 kΩ–80 kΩ`); no external resistors required.

---

## 4. Complete Wiring & Pin Mapping

### A. Raspberry Pi 5 40-Pin GPIO & DE-9 Joystick/Paddle Mapping
| RPi 5 Physical Pin | RPi 5 BCM GPIO | Connected To | Joystick Mode (Active-Low) | Paddle Mode (Shared DE-9) |
| :--- | :--- | :--- | :--- | :--- |
| **Pin 2** | `5V` | RP2040 `VSYS` (or power via USB) | — | Powers RP2040 board |
| **Pin 6** | `GND` | RP2040 `GND` + DE-9 Pin 8 | Common Ground | Common Ground |
| **Pin 8 / 10** | `GPIO 14/15` (`UART0`) | Serial console adapter *(optional)* | Console logging (`115200` baud) | Free for console logging (`115200` baud) |
| **Pin 24** | `GPIO 8` (`TXD3`) | RP2040 `GP1` (`UART0_RX`) | — | Optional Pi 5 → RP2040 sync/cmd |
| **Pin 21** | `GPIO 9` (`RXD3`) | RP2040 `GP0` (`UART0_TX`) | — | Receives binary paddle packets (`921,600` baud) |
| **Pin 11** | `GPIO 17` | DE-9 Port 1 — Pin 1 | **Joystick 1 Up** | Unused in Paddle mode |
| **Pin 12** | `GPIO 18` | DE-9 Port 1 — Pin 2 | **Joystick 1 Down** | Unused in Paddle mode |
| **Pin 13** | `GPIO 27` | DE-9 Port 1 — Pin 3 | **Joystick 1 Left** | **Paddle 1A Fire Button** |
| **Pin 15** | `GPIO 22` | DE-9 Port 1 — Pin 4 | **Joystick 1 Right** | **Paddle 1B Fire Button** |
| **Pin 16** | `GPIO 23` | DE-9 Port 1 — Pin 6 | **Joystick 1 Fire** | Unused in Paddle mode |
| **Pin 29** | `GPIO 5` | DE-9 Port 2 — Pin 1 | **Joystick 2 Up** | Unused in Paddle mode |
| **Pin 31** | `GPIO 6` | DE-9 Port 2 — Pin 2 | **Joystick 2 Down** | Unused in Paddle mode |
| **Pin 32** | `GPIO 12` | DE-9 Port 2 — Pin 3 | **Joystick 2 Left** | **Paddle 2A Fire Button** |
| **Pin 33** | `GPIO 13` | DE-9 Port 2 — Pin 4 | **Joystick 2 Right** | **Paddle 2B Fire Button** |
| **Pin 35** | `GPIO 19` | DE-9 Port 2 — Pin 6 | **Joystick 2 Fire** | Unused in Paddle mode |

*(Note: Verify `src/main.cpp` and `src/port/keyboard.c` in your specific `bma800xl` checkout in case `GPIO 16/20/26` are assigned to Joystick 2 or hotkeys.)*

### B. DE-9 Paddle Input to RP2040 ADC Mapping
| Signal | DE-9 Port & Pin | RP2040 / Pico Pin | POKEY Axis / Role |
| :--- | :--- | :--- | :--- |
| **Paddle 1A Wiper** | Port 1 — Pin 9 | `GP26` (`ADC0`) | `POT0` (`0–228`) |
| **Paddle 1B Wiper** | Port 1 — Pin 5 | `GP27` (`ADC1`) | `POT1` (`0–228`) |
| **Paddle 2A Wiper** | Port 2 — Pin 9 | `GP28` (`ADC2`) | `POT2` (`0–228`) |
| **Paddle 2B Wiper** | Port 2 — Pin 5 | `GP29` (`ADC3`, 4-ADC board) | `POT3` (`0–228`) |
| **Pot Supply (`3.3V`)** | Port 1/2 — Pin 7 | `3V3_OUT` via `470 Ω` resistor | Safe 3.3V analog reference |
| **Ground** | Port 1/2 — Pin 8 | `GND` (tied to RPi 5 `GND`) | Shared ground reference |

### C. Standalone Prototype Wiring (Paddles-Only DE-9 → Pi Pico → RPi 5)
For initial bench testing without shared joystick wiring:
* `DE-9 Pin 9` → `Pico GP26 (ADC0, Pin 31)`
* `DE-9 Pin 5` → `Pico GP27 (ADC1, Pin 32)`
* `DE-9 Pin 3` (Button A) → `Pico GP2 (Pin 4, internal pull-up)`
* `DE-9 Pin 4` (Button B) → `Pico GP3 (Pin 5, internal pull-up)`
* `Pico 3V3(OUT) (Pin 36)` → `470 Ω` resistor → Paddle Pot High Side
* `Pico GP0 / UART0 TX (Pin 1)` → `RPi 5 GPIO 9 / RXD3 (Pin 21)`
* `Pico GP1 / UART0 RX (Pin 2)` ← `RPi 5 GPIO 8 / TXD3 (Pin 24)` *(optional)*
* `DE-9 Pin 8` ↔ `Pico GND` ↔ `RPi 5 GND (Pin 6)`

---

## 5. Serial Protocol & Firmware Behavior (RP2040)
* **Transport:** `UART0` at **921,600 baud**, 8N1 (`~55 µs` transfer time for a 6-byte frame).
* **Packet Format (6 bytes):**
  `[0xAA, 0x55, POT0, POT1, POT2, POT3]`
  * `0xAA, 0x55`: 2-byte frame sync header.
  * `POT0–POT3`: Unsigned 8-bit values scaled/clamped to Atari POKEY range (`0–228`).
* **ADC Filtering:** Use a fast 4-to-8 sample rolling average per channel (`~16–32 µs` total conversion time at 500 kSPS) to suppress potentiometer wiper jitter without adding perceptible input lag.

---

## 6. Required Code Changes in `aminch/bma800xl`
1. **Dedicated UART3 for Paddles (`src/kernel.cpp`):**
   * Keep `UART0` (`GPIO 14/15`, Circle device `0`, `115200` baud) for serial console logging and `serial_monitor`.
   * Initialize Circle's `CSerialDevice` on **UART3** (`GPIO 8/9`, Circle device `3`) at `921600` baud on Core 0 for binary paddle frames.
2. **Non-Blocking UART3 Frame Reader (`src/kernel.cpp`):**
   * Drain incoming bytes on Core 0, validate the `0xAA 0x55` sync header, and publish `POT0–POT3` atomically for Core 1 (`atari800`).
3. **Controller Mode & Input Routing (`src/port/menu.c` & `src/port/keyboard.c`):**
   * Add a **"GPIO / Pico Paddles"** controller option in the per-port menu (`src/port/menu.c`)—avoid unreliable auto-detection since resting joystick switches and unpressed paddle buttons both appear open-circuit.
   * When active, feed `POT0–POT3` into `atari800`'s existing paddle axis inputs (leveraging v1.4.3's USB paddle plumbing) and map active-low states on `GPIO 27 / GPIO 22` (Port 1 Left/Right) and `GPIO 12 / GPIO 13` (Port 2 Left/Right) to **Paddle Fire A/B**.