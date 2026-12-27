# Raspberry Pi 5, Pi 500 and Pi 500+

BMA800XL runs on the Pi 5, Pi 500 and Pi 500+ as a 64-bit kernel,
`kernel_2712.img`. It uses the direct HVS/KMS display driver (`src/kms/pi5/`),
audio/video layer (`src/av/`), V3D 7.1 GPU driver (`src/v3d/`), and display
calculations (`src/kms/common/`).

The Pi 5's firmware is in its EEPROM, so the card only adds the Pi 5's
device trees, `overlays/bcm2712d0.dtbo`, and the Wi-Fi firmware under the
name Circle looks for on the Pi 5
(`firmware/brcmfmac43455-sdio.raspberrypi,5-model-b.*`).

## Picture

BMA800XL shows the picture through the Pi 5's HVS with its own display
driver (`src/kms/pi5/`), and runs the display at the Atari's exact frame rate
(59.92 Hz for NTSC by default, or 49.86 Hz for PAL). The Pi 5's firmware
ignores `hdmi_mode` and picks the display's own preferred resolution, so the
*Resolution* setting (Video menu, or `resolution` in `cmdline.txt`) chooses
it instead: *Auto* (the firmware's), 1920x1080 or 1280x720. Sharp pixels
fill more of a 720p screen. `video_driver=firmware` uses the firmware's
framebuffer instead, and it is the fall back if the driver can't take over. The CRT shader, and smooth
scaling on the framebuffer, are drawn by the Pi 5's 3D GPU (V3D 7.1)
(`crt_gpu`, `crt_gpu_test`); if the GPU doesn't start, the ARM cores draw them.

The firmware's framebuffer on the Pi 5 is 32-bit (`framebuffer_depth` in
`config.txt`) and has a single page, so with `video_driver=firmware` fast
movement can tear.

## Sound

Sound goes out over HDMI, on the port the display is plugged into (HDMI0
if both are). The Pi 5 and Pi 500 have no headphone jack. The sound
runs about 24 ms later than on the Pi 4, which keeps it clean on the Pi 5.

## GeeekPi DeskPi Lite (Pi 5, DP-0038) and USB ports

The GeeekPi DeskPi Lite case for the Raspberry Pi 5 (`DP-0038`) differs
significantly from the Raspberry Pi 4 DeskPi Lite (`DP-0009`):

- **USB ports (all 4 native RP1 ports):** Unlike the Pi 4 `DP-0009` case, the
  actual `DP-0038` Pi 5 case has **no front USB ports** (its front panel holds
  the MicroSD slot, native power/reset button, and status LEDs; the `2× USB 2.0`
  front I/O entry in DeskPi's wiki table is a copy-paste error from `DP-0009`).
  All 4 USB ports (`2× USB 3.0 + 2× USB 2.0`) are the Raspberry Pi 5's native
  rear ports, driven by the RP1 southbridge's dual xHCI controllers
  (`usb@200000` and `usb@300000`). Circle's `CUSBSubSystem` initializes both
  controllers out of the box in `bm800rpi5`, so all 4 USB ports work with full
  hot-plug support.
- **No `otg_mode=1` or `dtoverlay=dwc2` needed:** The `DP-0038` daughterboard
  passes the Pi 5's USB-C port through to the rear for power only. On BCM2712,
  `otg_mode=1` is ignored (there is no internal USB-C xHCI controller as on
  BCM2711) and `dtoverlay=dwc2,dr_mode=host` is Linux-only and unnecessary.
- **Front soft power/reset button:** Wired directly to the Pi 5's native power
  button (`gio 20`) and handled directly by `src/pi45/board.cpp`.
- **Armor Lite V5 active cooler fan:** Connects to the Pi 5's native 4-pin PWM
  fan header (RP1 PWM1 channel 4, GPIO45) and is controlled automatically by
  `src/pi45/fan.cpp` (silent below 50 °C, ramping cleanly with SoC temperature).

## Shut Down

*Shut Down* (menu, web UI, a keyboard's power key, or a short press of the
Pi 5's power button, the DeskPi Lite Pi 5 front button, or the Pi 500's power
key) halts the Pi; the power button or key starts it again.
