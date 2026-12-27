bm800rpi5 - bare metal Atari 800XL emulator for Raspberry Pi 5
==============================================================

Copy everything here to the root of a FAT32 SD card and boot a Raspberry
Pi 5, Pi 500 or Pi 500+ from it, with a USB keyboard or gamepad connected.

It starts in Atari BASIC (NTSC by default). Press F1 for the BMA800XL menu:
network, controllers, video and sound settings, and the Emulator Menu
(atari800's), where you load disks, programs, cartridges and tapes, change
the machine and save states.

  F1            Menu                F5 / Shift+F5   Reset / power cycle
  F2 F3 F4      Option Select Start F6 / F7         Help / Break
  F11           On-screen keyboard  F12             Turbo
  Keypad        Joystick 1 (8 2 4 6 to move, 0 or 5 to fire)

Gamepads: D-pad and A to fire, Home (or Select+Start) for the menu.

GeeekPi DeskPi Lite (Pi 5, DP-0038) & USB ports:
All 4 native USB ports (2x USB 3.0 + 2x USB 2.0) work out of the box via the
RP1 southbridge's dual xHCI controllers. The DeskPi Lite Pi 5's front soft
power/reset button and Armor Lite V5 active PWM cooling fan are supported
natively (no extra overlays or scripts needed).

Real Atari DE-9 controllers (GPIO): gpio_joysticks=1, joy1_mode=auto and
joy2_mode=auto are enabled in cmdline.txt for GPIO Port 1 (Bank 1: GPIO
17/18/27/22/23) and Port 2 (Bank 2: GPIO 5/6/12/13/19), plus 4-paddle RP2040
UART3 input on GPIO 9 (RXD3, 921600 baud). Each port automatically switches
between Joystick and Paddles as you plug them in; you can also override per
port under F1 -> Controllers -> Joystick 1 / 2 -> Type.

Put your files in the disks, programs, carts and tapes folders (or
anywhere). Real Atari ROMs can go in the ROM folder; they are optional.

Video defaults to NTSC (60 Hz) and locks automatically to the Atari's exact
refresh rate over HDMI. For PAL, choose PAL in the Emulator Menu's System
Settings (and save configuration) or add tv=pal to cmdline.txt.

Networking: choose Ethernet or Wi-Fi under Network in the menu (or add
network=ethernet or network=wifi to cmdline.txt), then open the address
shown on screen in a browser to manage the files on this card.

Licences: BMA800XL is under the GPL version 3 (LICENSE.txt); the licenses
folder has the notices for other projects' code it includes, and the
firmware folder the Wi-Fi firmware's licences.

Emulator options are in cmdline.txt.
