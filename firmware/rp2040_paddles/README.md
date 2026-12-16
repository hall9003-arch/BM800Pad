# Waveshare RP2040-Zero 4-Paddle Firmware for BMA800XL

Flashable firmware for the [Waveshare RP2040-Zero](https://www.waveshare.com/wiki/RP2040-Zero)
that reads **4 Atari paddle potentiometers** (`GP26–GP29` / `ADC0–ADC3`), automatically
detects whether paddles or a joystick are plugged into each DE-9 port (using the existing
`220 kΩ` pull-down resistors `R2–R5`, no extra parts required), and streams 6-byte binary
frames (`[0xAA, 0x55, POT0, POT1, POT2, POT3]`, `0–228` when present or `0xFF` when absent)
at **921,600 baud** (1000 Hz) over **UART0 (`GP0`/`GP1`)** to the Raspberry Pi 5 running BMA800XL.

---

## 1. Flashing the `.uf2` Binary

1. Hold the **BOOT** button on the Waveshare RP2040-Zero.
2. Plug the board into your PC via **USB-C** (or press **RESET** while holding **BOOT**).
3. Release **BOOT** — a USB drive named **`RPI-RP2`** appears.
4. Drag and drop **`bma800xl_rp2040_zero_paddles.uf2`** onto `RPI-RP2`.
5. The board automatically reboots and the onboard WS2812 RGB LED (`GP16`) lights **dim green**.

---

## 2. Wiring (Waveshare RP2040-Zero ↔ DE-9 Ports 1 & 2 ↔ Raspberry Pi 5)

> **3.3V ADC Safety:** RP2040 ADC inputs (`GP26–GP29`) are **3.3V max** (not 5V tolerant).
> Always power the paddle potentiometers from the RP2040-Zero's **`3V3`** pin through a
> **`470 Ω`** protection resistor — **never** from `5V`.

### RP2040-Zero Pinout

> **Physical Orientation Check:** Waveshare's official pinout graphic shows the **underside** of the board (where the white pin numbers are printed). When mounted **component-side UP (USB-C, RP2040 chip, LED, BOOT/RST facing up) with USB-C pointing LEFT**:
> - **Top row (left → right):** `GP0, GP1, GP2, GP3, GP4, GP5, GP6, GP7, GP8`
> - **Bottom row (left → right):** `5V, GND, 3V3, GP29, GP28, GP27, GP26, GP15, GP14`
>
> Always verify against the white silkscreen labels on the underside of your RP2040-Zero before applying power.

| RP2040-Zero Pin | Signal / Role | Connects To |
| :--- | :--- | :--- |
| **`5V`** | Board Power In | RPi 5 Pin 2 (`5V`) → **`D1` (`1N5819` Schottky diode, band → RP2040 `5V`)**. **Unplug `5V` jumper before plugging USB-C into a PC!** |
| **`GND`** | Common Ground | Breadboard `(−)` rail ↔ RPi 5 Pin 6 (`GND`) + DE-9 Port 1 & 2 Pin 8 |
| **`3V3`** | 3.3V Analog Supply | **`R1A = 470 Ω`** → DE-9 Port 1 Pin 7; **`R1B = 470 Ω`** → DE-9 Port 2 Pin 7 |
| **`GP0`** | `UART0 TX` (921,600 8N1) | **`R6 = 330 Ω`** → Raspberry Pi 5 Pin 21 (`GPIO 9 / RXD3`) |
| **`GP1`** | `UART0 RX` *(unused)* | Optional / leave unconnected in direct breadboard build |
| **`GP26`** (`ADC0`) | **POT0** — Port 1 Paddle A | DE-9 Port 1 Pin 9 (+ **`R2 = 220 kΩ`** 1% resistor to `GND`) |
| **`GP27`** (`ADC1`) | **POT1** — Port 1 Paddle B | DE-9 Port 1 Pin 5 (+ **`R3 = 220 kΩ`** 1% resistor to `GND`) |
| **`GP28`** (`ADC2`) | **POT2** — Port 2 Paddle A | DE-9 Port 2 Pin 9 (+ **`R4 = 220 kΩ`** 1% resistor to `GND`) |
| **`GP29`** (`ADC3`) | **POT3** — Port 2 Paddle B | DE-9 Port 2 Pin 5 (+ **`R5 = 220 kΩ`** 1% resistor to `GND`) |
| **`GP16`** *(internal)* | Onboard WS2812B LED | Status LED (Green = 220 kΩ mode, Cyan = 100 kΩ, Blue = 3-wire linear) |

*(Optional: adding a `0.01 µF` ceramic capacitor from each ADC pin `GP26–GP29` to `GND` further suppresses wiper noise on vintage Atari paddles.)*

### Paddle Fire Buttons (Direct to Raspberry Pi 5 GPIO)

Paddle fire buttons share the DE-9 Left/Right lines already wired to the Pi 5 header:

| Paddle | DE-9 Pin | Raspberry Pi 5 GPIO (Physical Pin) |
| :--- | :--- | :--- |
| Port 1 Paddle A Fire | Port 1 Pin 3 | `GPIO 27` (Pin 13) |
| Port 1 Paddle B Fire | Port 1 Pin 4 | `GPIO 22` (Pin 15) |
| Port 2 Paddle A Fire | Port 2 Pin 3 | `GPIO 12` (Pin 32) |
| Port 2 Paddle B Fire | Port 2 Pin 4 | `GPIO 13` (Pin 33) |

---

## 3. Scaling Modes & Optional Jumpers

All mode pins use internal pull-ups. Leave them unconnected for standard 2-wire 1 MΩ Atari CX30 paddles with `220 kΩ` bottom divider resistors, or tie a pin to `GND`:

| Jumper | Mode | Status LED (`GP16`) | Notes |
| :--- | :--- | :--- | :--- |
| *(none)* | **2-wire CX30 + `220 kΩ` divider** *(default)* | Dim Green | Linearizes `R_pot = 220 kΩ × (4095/ADC − 1)` across `0–228` (`850 kΩ` full-scale) + auto-detect (`0xFF` when unplugged) |
| `GP2` → `GND` | **2-wire CX30 + `100 kΩ` divider** | Dim Cyan | Linearizes `R_pot = 100 kΩ × (4095/ADC − 1)` across `0–228` (`850 kΩ` full-scale) + auto-detect (`0xFF` when unplugged) |
| `GP3` → `GND` | **3-wire linear pot (0–3.3 V)** | Dim Blue | Direct linear scaling (`0 V` → `228`, `3.3 V` → `0`; always reported present) |
| `GP4` → `GND` | **Invert sweep direction** | *(any)* | Reverses output (`228 − POT`) |

---

## 4. USB-C Live Diagnostics

Plug the RP2040-Zero into a PC over USB-C and open its serial port (any baud rate) to view live readings at 5 Hz without affecting the 921,600 baud UART0 stream:

```text
POT[114 205 | --- ---]  ADC[1250  740 |    0    0]  (2-wire 1M + 220k divider)
```

Channels showing `---` have no paddle detected (`ADC < 60`, transmitting `0xFF` so BMA800XL treats that DE-9 port as a joystick in `Auto (GPIO)` mode).

Interactive commands: `1` (220 kΩ divider), `2` (100 kΩ divider), `3` (3-wire linear), `i` (invert), `c` (toggle RGB/GRB LED order), `r` (follow jumpers), `m` (toggle monitor), `h` (help).

---

## 5. Building from Source

Requires the Raspberry Pi Pico SDK (`1.5.1` or newer) and `arm-none-eabi-gcc`:

```bash
export PICO_SDK_PATH=/path/to/pico-sdk
cmake -S firmware/rp2040_paddles -B build/rp2040 -DPICO_BOARD=waveshare_rp2040_zero
cmake --build build/rp2040 -j
```

Output: `build/rp2040/bma800xl_rp2040_zero_paddles.uf2`.
