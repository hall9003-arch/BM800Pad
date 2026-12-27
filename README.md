# BM800Pad (`bm800rpi4` & `bm800rpi5`)

BM800Pad is a bare metal Atari 800XL emulator for the Raspberry Pi 4 and
Raspberry Pi 5, based on [aminch/bma800xl](https://github.com/aminch/bma800xl)
with NTSC set as the default, automatic Dual DE-9 joystick/paddle support, and
dedicated GeeekPi DeskPi Lite case support. It runs the
[atari800](https://github.com/atari800/atari800) emulator directly on the
hardware, with no Linux underneath, using the same approach as
[BMC64](https://github.com/randyrossi/bmc64) does for the Commodore 64.

This repository builds **two separate, clean 64-bit SD card images** from a
single codebase:

| Project / Target | Hardware | Output Folder | GeeekPi DeskPi Lite Case & USB Support |
|------------------|----------|---------------|----------------------------------------|
| **`bm800rpi4`** | Raspberry Pi 4 B, Pi 400 (`kernel8-rpi4.img` + `armstub8-rpi4.bin`) | `build/bm800rpi4/` | **DeskPi Lite Pi 4 (`DP-0009`)**: **all 6 USB ports** enabled out of the box — 4 rear USB-A ports (VL805 PCIe xHCI) + **2 front USB 2.0 ports** via BCM2711 internal USB-C xHCI (`otg_mode=1` enabled by default). See [docs/PI4.md](docs/PI4.md). |
| **`bm800rpi5`** | Raspberry Pi 5, Pi 500, Pi 500+ (`kernel_2712.img`) | `build/bm800rpi5/` | **DeskPi Lite Pi 5 (`DP-0038`)**: **all 4 native USB ports** (`2× USB 3.0 + 2× USB 2.0`) via RP1 dual xHCI controllers, plus native front soft power/reset button and Armor Lite V5 active PWM fan control. *(Note: `DP-0038` has no front USB ports; see [docs/PI5.md](docs/PI5.md).)* |

BMA800XL wouldn’t be possible without the hard work behind the open source
projects it builds on. Thanks to their authors and contributors for making
that work available. See [third-party](docs/THIRD_PARTY.md) acknowledgements
for details.

## Features

- Boots straight into Atari BASIC (NTSC 60 Hz default)
- Frames locked to the display's refresh for smooth scrolling (59.92 Hz NTSC,
  49.86 Hz PAL), with sound kept in step
- Low latency between input and picture/sound
- CRT shader and smooth scaling on the V3D GPU (V3D 4.2 on Pi 4, V3D 7.1 on Pi 5)
- No shutdown needed: just switch it off (disk writes are flushed every second)
- Runs without any ROM files using Altirra OS and BASIC; real Atari ROMs can be added
- Emulates the 400/800, 1200XL, 800XL, 130XE, 320XE, XEGS and 5200
- Disk images (ATR, ATX, XFD, DCM, PRO), programs (XEX, COM, EXE, BAS),
  cartridges (CAR, ROM, BIN) and tapes (CAS)
- USB keyboards, gamepads, mice and USB sticks across all board/case USB ports,
  plus real Atari DE-9 joysticks and 4-paddle support via GPIO + RP2040 bridge
  (`hardware/` and `firmware/rp2040_paddles/`)
- BMA800XL menu (**F1**) for network, controllers, video and sound settings,
  with atari800's own menus one item away
- Optional Ethernet or Wi-Fi with Web UI and emulated 850 modem / FujiNet

## Getting started

1. Format an SD card as FAT32.
2. Copy the contents of the matching release zip or GitHub Actions artifact
   (**`bm800rpi4`** for Pi 4, or **`bm800rpi5`** for Pi 5 — or `build/bm800rpi4/`
   / `build/bm800rpi5/` after building locally) to the root of the card.
3. Put your Atari files on the card (`disks/`, `programs/`, `carts/`, `tapes/`,
   or any folder).
4. Boot the Pi with a USB keyboard or gamepad connected. You get the BASIC
   `READY` prompt. Press **F1** for the menu.

NTSC (60 Hz) is the default video system. For a PAL Atari, see the
[User Guide](docs/USER_GUIDE.md#pal-and-ntsc).
[docs/INSTALLATION.md](docs/INSTALLATION.md) has more on preparing the card
and ROMs. All documents are listed in [docs/README.md](docs/README.md).

## Keys

| Key            | Does                                                 |
|----------------|------------------------------------------------------|
| F1             | BMA800XL menu, with atari800's menu one item away    |
| F2 / F3 / F4   | Option / Select / Start                              |
| F5             | Reset (Shift+F5: power off and on)                   |
| F6             | Help                                                 |
| F7, Pause      | Break                                                |
| F10            | Save a PNG screen capture in `screencaptures/` on the SD card |
| F11            | On-screen keyboard                                   |
| F12            | Turbo on/off                                         |
| Alt+D, Alt+C, Alt+R, Alt+S, Alt+L | Disks, Cartridge, Run program, Save state, Load state |
| Numeric keypad | Joystick 1 (8/2/4/6 and diagonals, 0 or 5 to fire)   |
| ` (backtick) or Windows key | Atari (inverse video) key               |

Gamepads are joysticks 1 to 4: the D-pad or left stick moves, **A** fires,
**B** is Space, **Y** is Return, **X** is Option, **Select**/**Start** are the
Atari's Select/Start. **Home**, or **Select+Start** together, opens the menu.

## Building

```bash
./build_sdcard.sh bm800rpi4   # stages Raspberry Pi 4 image in build/bm800rpi4/
./build_sdcard.sh bm800rpi5   # stages Raspberry Pi 5 image in build/bm800rpi5/
./build_sdcard.sh             # builds both bm800rpi4 and bm800rpi5
```

See [docs/BUILDING.md](docs/BUILDING.md) for full prerequisites and steps.

## How it fits together

```
src/main.cpp, kernel.cpp   Circle kernel: USB (dual xHCI on Pi 4, RP1 on Pi 5), GPIO, SD card
src/network.cpp, webui/    Ethernet / Wi-Fi and the web UI, from BMC64
src/host.h                 What the kernel offers the emulator
src/port/                  atari800's platform layer (PLATFORM_* functions)
third_party/atari800       atari800 (submodule)
third_party/circle-stdlib  Circle and newlib (submodule)
src/av/                    Shared Pi 4 / Pi 5 video, ARM scaling / CRT fallback and HDMI/headphone sound
src/v3d/                   Shared Pi 4 (V3D 4.2) & Pi 5 (V3D 7.1) GPU driver and CRT rendering
src/kms/common/            Shared filter kernels and HDMI mode calculations
src/kms/pi4/               Pi 4 direct display driver (docs/PI4.md)
src/kms/pi5/               Pi 5 direct display driver (docs/PI5.md)
src/pi45/                  Pi 5 native power button and active cooler PWM fan control
sdcard/bm800rpi4/          Pi 4 firmware, config.txt (otg_mode=1 enabled), README
sdcard/bm800rpi5/          Pi 5 device trees/overlays, config.txt, README
hardware/                  Dual DE-9 joystick/paddle HAT PCB & 3D-printable case
firmware/rp2040_paddles/   Waveshare RP2040-Zero 4-paddle UART bridge firmware
tools/                     PC test harnesses (hostsim, pi4scaler, pi4kms, update)
```

## Licence

BMA800XL is free software under the GNU General Public License version 3. See
[LICENSE](LICENSE). It includes software from other projects under their own
licences. See [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md).
