BMA800XL - bare metal Atari 800XL emulator for the Raspberry Pi 5
=================================================================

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
