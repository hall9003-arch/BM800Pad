#!/bin/bash
#
# make_all.sh
#
# BMC64 - A bare metal Commodore emulator for Raspberry Pi
# Copyright (C) 2019 Randy Rossi <randy.rossi@gmail.com>
# Copyright (C) 2026 aminch <https://github.com/aminch>
#
# This program is free software: you can redistribute it and/or modify
# it under the terms of the GNU General Public License as published by
# the Free Software Foundation, either version 3 of the License, or
# (at your option) any later version.
#
# This program is distributed in the hope that it will be useful,
# but WITHOUT ANY WARRANTY; without even the implied warranty of
# MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
# GNU General Public License for more details.
#
# You should have received a copy of the GNU General Public License
# along with this program.  If not, see <https://www.gnu.org/licenses/>.
#
# Modified for BMA800XL from BMC64's make_all.sh: rewritten for BMA800XL's
# boards, its patches and the atari800 library.
#
# Builds the third party libraries (circle-stdlib: Circle and newlib, and the
# Circle addons) and then the BMA800XL kernel for the Raspberry Pi 4
# (kernel8-rpi4.img and armstub8-rpi4.bin, 64-bit; see docs/PI4.md):
#
#   ./make_all.sh [pi4] [--skip-patches]
#
# --skip-patches leaves Circle and atari800 as they are instead of resetting
# them and applying src/patches/ again.
# Run clean_all.sh first for a completely fresh build.
#

set -e

SRC_DIR=$(cd "$(dirname "$0")" && pwd)
CIRCLE_STDLIB=$SRC_DIR/third_party/circle-stdlib
CIRCLE_HOME=$CIRCLE_STDLIB/libs/circle

SKIP_PATCHES=0

for arg in "$@"
do
    case "$arg" in
        pi4) ;;
        --skip-patches) SKIP_PATCHES=1 ;;
        *) echo "Usage: $0 [pi4] [--skip-patches] (Raspberry Pi 4 only)" >&2; exit 1 ;;
    esac
done

BOARD=pi4
RASPI=4
KERNEL=kernel8-rpi4.img
export BMA800XL_AARCH=64
CONFIGURE_PREFIX=(-p aarch64-none-elf-)

if [ ! -f "$SRC_DIR/sdcard/config.txt" ]
then
    echo "Must be run from the BMA800XL root directory." >&2
    exit 1
fi

for tool in make patch makeinfo
do
    if ! command -v $tool >/dev/null 2>&1
    then
        echo "Missing $tool. On Debian/Ubuntu: sudo apt-get install build-essential texinfo" >&2
        exit 1
    fi
done

# newlib and the addons would keep objects built for the other board.
# (circle-stdlib's configure writes the board into Circle's Config.mk.)
BUILT_FOR=$(sed -n 's/^RASPPI = //p' "$CIRCLE_HOME/Config.mk" 2>/dev/null || true)
if [ -n "$BUILT_FOR" ] && [ "$BUILT_FOR" != "$RASPI" ]
then
    echo "circle-stdlib is built for the Pi $BUILT_FOR. Run ./clean_all.sh first." >&2
    exit 1
fi

source "$SRC_DIR/get_gnu_toolchain.sh"

# Record any newly published release in the updater's history, so it is
# committed before the next release is built (see
# tools/update/GEN_UPDATE_MANIFEST.md). Skipped on GitHub's release build,
# which must use exactly the committed history.
if [ -z "${GITHUB_ACTIONS:-}" ] &&
   [ "$(python3 "$SRC_DIR/tools/update/updater_cfg.py" kernel)" = "yes" ]
then
    if ! python3 "$SRC_DIR/tools/update/gen_update_manifest.py" sync
    then
        echo "Updating the release history failed." >&2
        exit 1
    fi
fi

if [ ! -f "$CIRCLE_HOME/Rules.mk" ] || [ ! -f "$SRC_DIR/third_party/atari800/src/atari.c" ] || [ ! -f "$SRC_DIR/third_party/libpng/png.h" ]
then
    echo "Fetching submodules..."
    git -C "$SRC_DIR" submodule update --init third_party/atari800 third_party/circle-stdlib third_party/libpng
    git -C "$CIRCLE_STDLIB" submodule update --init libs/circle libs/circle-newlib
    git -C "$CIRCLE_HOME" submodule update --init addon/wlan/hostap
fi

if [ ! -f "$CIRCLE_STDLIB/libs/mbedtls/library/ssl_tls.c" ]
then
    git -C "$CIRCLE_STDLIB" submodule update --init libs/mbedtls
fi

echo "=============================================================="
echo "APPLY PATCHES"
echo "=============================================================="
if [ "$SKIP_PATCHES" = "1" ]
then
    echo "Skipping patches"
else
    cd "$CIRCLE_HOME"
    git reset -q --hard HEAD
    git clean -q -fd
    for p in "$SRC_DIR"/src/patches/circle_*.diff
    do
        echo "  $(basename "$p")"
        patch -s -p1 < "$p"
    done
    "$SRC_DIR/tools/apply_atari800_patches.sh"
fi

echo "=============================================================="
echo "BUILD CIRCLE-STDLIB for Raspberry Pi $RASPI"
echo "=============================================================="
cd "$CIRCLE_STDLIB"
find . -name config.cache -delete
./configure --raspberrypi=$RASPI --kernel-max-size 16 --opt-tls "${CONFIGURE_PREFIX[@]}"
make -C libs/circle clean >/dev/null 2>&1 || true
make -j"$(nproc)"

echo "=============================================================="
echo "BUILD ADDONS"
echo "=============================================================="
ADDONS="fatfs wlan wlan/hostap/wpa_supplicant"
for addon in $ADDONS
do
    if [ "$addon" = "wlan/hostap/wpa_supplicant" ]
    then
        make -C "$CIRCLE_HOME/addon/$addon" -f Makefile.circle -j"$(nproc)"
    else
        make -C "$CIRCLE_HOME/addon/$addon" -j"$(nproc)"
    fi
done

# The ARM stub the Pi 4's firmware starts the 64-bit kernel with; built
# from Circle's source (see Circle's boot/README, "FIQ support on
# Raspberry Pi 4, 400, CM4").
echo "=============================================================="
echo "BUILD ARMSTUB"
echo "=============================================================="
make -C "$CIRCLE_HOME/boot" armstub64

echo "=============================================================="
echo "BUILD KERNEL"
echo "=============================================================="
cd "$SRC_DIR"
make clean >/dev/null
make -j"$(nproc)"
echo
echo "Built $KERNEL for $BOARD"
