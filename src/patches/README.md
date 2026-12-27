# BMA800XL Patches

## Circle

The following patches are applied by `make_all.sh`, in this order, while
preparing the Circle dependency. They carry changes that are not part of the
checked-out upstream revision. `make_all.sh --skip-patches` (and
`build_sdcard.sh --skip-patches`) leave Circle as it is.

Patches are applied to the submodule revisions pinned by circle-stdlib v21
(Circle 51.1.1, tag `Step51.1.1`), the same revisions BMC64 uses.

| Patch | Description |
| --- | --- |
| `circle_bolt_keyboard_patch.diff` | Adds Logitech Bolt keyboard receiver support (from BMC64). |
| `circle_pi4_dual_xhci_patch.diff` | Applied on `bm800rpi4` (Raspberry Pi 4) only. Allows Circle on Raspberry Pi 4 to run both the external PCIe/VL805 xHCI controller (`nDevice = 0`, 32-byte contexts) and the BCM2711 internal USB-C xHCI controller (`nDevice = 1`, 64-byte contexts, direct DMA) simultaneously, enabling the GeeekPi DeskPi Lite (`DP-0009`) case's 2 front USB 2.0 ports alongside the 4 rear USB-A ports when `otg_mode=1` is set in `config.txt`. |
| `circle_sysconfig_patch.diff` | Enables multi-core support and the USB FIQ in `sysconfig.h`, and saves floating point registers on interrupts. From BMC64's `circle_patch.diff`. |
| `circle_tcp_receive_window_patch.diff` | Adds `CTCPConnection::SetReceiveWindow()`, which sets the TCP receive window, in segments, for connections opened after it (1 to 44; Circle's default is 10). BMA800XL uses 10 on Ethernet and 44 (64,240 bytes, the largest that fits without window scaling) on Wi-Fi, for faster web UI uploads. From BMC64. |

## atari800

atari800 is changed only when there is no other way. Its patches are plain
diffs against the pinned tag, described in the table below.
`tools/apply_atari800_patches.sh` resets the
`third_party/atari800` submodule and applies them in it, like the Circle
patches; `make_all.sh` and `tools/hostsim/run_tests.sh` run it, and with
`--skip-patches` leave the submodule as it is, so changes made there by hand
are kept. `git -C third_party/atari800 diff` shows what is patched.

| Patch | Description |
| --- | --- |
| `atari800_fujinet.diff` | Routes patched SIOV requests for `$71`, unit 1, to the port's FujiNet network device. Adds the Emulator Settings checkbox and closes the session on reset or exit. |
| `atari800_sio_framing_error.diff` | A reply from an emulated drive that POKEY receives at a speed the drive doesn't use arrives garbled with a framing error, as on a real Atari. atari800 only checked the speed of command frames, so a loader probing for a faster drive always found one: MyPicoDos 4.05 took the drive for a 1050 Turbo, read the wrong sectors and crashed (CIM at `$174D`). Now its probe fails and it uses XF551 high speed. |
| `atari800_paddles.diff` | Declares `Atari_POT()` and `BMA_PadPaddles()` for BMA800XL so GPIO/UART3 and USB paddles reach POKEY's POT inputs, and skips opposite-direction blocking on paddle-mode ports so both paddles on a port can fire simultaneously. |
| `atari800_trakball_motion.diff` | CX22 movement retains fractional pulses between frames and clocks each axis evenly across the scanlines. ST and Amiga mouse emulation is unchanged. Based on atari800's `src/input.c`. |
| `atari800_ui_basic_drives.diff` | The file browser's folders have a `[..]` entry (FatFs lists no `..`), and the title names the drive (`SD:/games`). While a USB stick is in, a `[Drives]` entry at the top, and `[..]` at a drive's root, open a page listing `[SD:]`, `[USB:]`, `[USB2:]` and `[USB3:]`. The browsing is in `BMA_File*()` in `src/port/platform.c`. `Util_splitpath()` treats a volume root such as `USB:/` as a root, as it does `C:\`. |
| `atari800_ui_basic_utf8.diff` | The menus show UTF-8 text, so Wi-Fi network and file names like "café" no longer come out as "cafC)". Adds a Latin-1 font (U+00A0-U+00FF) in the Atari style, with the accented letters of AltirraOS's international character set; other characters show as `?`, and bytes that aren't valid UTF-8 are taken as Latin-1. Widths, list columns and the line editor count characters, not bytes. |
| `atari800_ui_basic_utf8_typing.diff` | Characters with no Atari key (å, ø, æ on a Norwegian keyboard) can be typed in the menus: `PLATFORM_Keyboard()` returns `UI_BASIC_KEY_CHAR(c)` for them and the line editor inserts them as UTF-8. Needs the patch above. |
