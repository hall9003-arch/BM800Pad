# BM800Pad (BMA800XL for Raspberry Pi 5)

BM800Pad is a bare metal Atari 800XL emulator for the Raspberry Pi 5 (Pi 5, Pi 500 and Pi 500+),
based on [aminch/bma800xl](https://github.com/aminch/bma800xl) with NTSC set as the default. It runs
the [atari800](https://github.com/atari800/atari800) emulator directly on the
hardware, with no Linux underneath, using the same approach as
[BMC64](https://github.com/randyrossi/bmc64) does for the Commodore 64.

BMA800XL wouldn’t be possible without the hard work behind the open source projects 
it builds on. Thanks to their authors and contributors for making that work available. 
See [third-party](docs/THIRD_PARTY.md) acknowledgements for details.

- Boots straight into Atari BASIC
- Frames locked to the display's refresh for perfectly smooth scrolling (50 Hz
  for PAL, 60 Hz for NTSC), with the sound kept in step
- Low latency between input and picture/sound
- No shutdown needed: just switch it off (disk writes are flushed every second)
- Runs without any ROM files, using the free Altirra OS and BASIC built into
  atari800; real Atari ROMs can be added
- Emulates the 400/800, 1200XL, 800XL, 130XE, 320XE, XEGS and 5200
- Disk images (ATR, ATX, XFD, DCM, PRO), programs (XEX, COM, EXE, BAS),
  cartridges (CAR, ROM, BIN) and tapes (CAS)
- USB keyboards and gamepads, the numeric keypad as a joystick, and real
  Atari joysticks wired to the GPIO header
    - The [BMC joystick adapter](https://github.com/aminch/bmc-joy-pcb) works to connect original joysticks.
- A BMA800XL menu (F1) for network, controllers, video and sound settings,
  with atari800's own menus one item away for everything else
- Optional Ethernet or Wi-Fi with Web UI: manage the SD card from a
  browser (upload, download, edit config files, start programs, reboot)
- The BMA800XL Updater: install a new release from its zip, with
  the web UI or by copying it to the card, keeping the files you changed and
  backing up the rest (see [docs/UPDATER.md](docs/UPDATER.md))

## Supported hardware

Raspberry Pi 5, Pi 500 and Pi 500+ (`kernel_2712.img`, 64-bit). Support for
earlier Raspberry Pi models has been removed. Video and sound go out over
HDMI, with the display run at the Atari's exact refresh rate (59.92 Hz for
NTSC, 49.86 Hz for PAL) and CRT/smooth scaling rendered by the V3D 7.1 GPU.
See [docs/PI5.md](docs/PI5.md).

## Getting started

1. Format an SD card as FAT32.
2. Copy the contents of a release zip (or of `build/sdcard/` after building) to
   the root of the card.
3. Put your Atari files on the card. The `disks`, `programs`, `carts` and
   `tapes` folders are there for them, but any folder works.
4. Boot the Pi with a USB keyboard connected. You get the BASIC `READY`
   prompt. Press **F1** for the menu, then *Run Atari Program* or *Disk
   Management* to load something.

NTSC (60 Hz) is the default video system. For a PAL Atari, see the
[User Guide](docs/USER_GUIDE.md#pal-and-ntsc).
[docs/INSTALLATION.md](docs/INSTALLATION.md) has more on preparing the card,
ROMs and upgrading. All the documents are listed in
[docs/README.md](docs/README.md).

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
Atari's Select/Start. **Home**, or **Select+Start** together, opens the menu,
where the D-pad moves, **A** chooses and **B** goes back.

See the [User Guide](docs/USER_GUIDE.md) for all the details, including the
options in `cmdline.txt` and the GPIO joystick wiring.

## Networking

Over Ethernet or Wi-Fi (*Network* in the menu), BMA800XL offers:

- **The web UI**: manage the SD card from a browser on your network. See
  [Networking and the web UI](docs/USER_GUIDE.md#networking-and-the-web-ui).
- **Calling BBSes**: an emulated 850 and modem (the R: device) lets terminal
  programs such as Ice-T and BobTerm call telnet BBSes. See
  [Calling BBSes](docs/NETWORKING.md).

## Building

```
./build_sdcard.sh
```

builds `kernel_2712.img` for the Raspberry Pi 5 and stages the SD card files
in `build/sdcard/`. See [docs/BUILDING.md](docs/BUILDING.md).

## Updating atari800

The atari800 sources are used from a git submodule pinned to a
release tag. Everything specific to BMA800XL lives in `src/`, so moving to a
new atari800 release is usually a matter of changing the submodule and
rebuilding. See [docs/UPDATING.md](docs/UPDATING.md).

## How it fits together

```
src/main.cpp, kernel.cpp   Circle kernel: USB, GPIO, SD card; runs atari800 on core 1
src/network.cpp, webui/    Ethernet / Wi-Fi and the web UI, from BMC64
src/update/                The BMA800XL Updater (disabled by default in updater.cfg)
src/host.h                 What the kernel offers the emulator
src/port/                  atari800's platform layer (PLATFORM_* functions),
                           its config.h and the list of atari800 sources
third_party/atari800       atari800 (submodule)
third_party/circle-stdlib  Circle and newlib (submodule)
src/av/                    Pi 5 video, ARM scaling / CRT fallback and HDMI sound
src/v3d/                   Pi 5 V3D 7.1 GPU driver and CRT rendering
src/kms/common/            Filter kernels and HDMI mode calculations
src/kms/pi5/               Pi 5 direct display driver (docs/PI5.md)
src/pi45/                  Pi 5 power button and active cooler fan control
tools/hostsim              Runs the emulator port on a PC for testing
tools/pi4scaler            Tests ARM scaling and CRT rendering on a PC
tools/pi4kms               Tests Pi 5 display driver calculations on a PC
```

## Licence

BMA800XL is free software under the GNU General Public License version 3. See
[LICENSE](LICENSE). 

It includes software from other projects under their own
licences. See [docs/THIRD_PARTY.md](docs/THIRD_PARTY.md).
