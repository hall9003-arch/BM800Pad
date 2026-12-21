#!/bin/bash
#
# build_sdcard.sh
#
# BMC64 - A bare metal Commodore emulator for Raspberry Pi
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
# Modified for BMA800XL from BMC64's build_sdcard.sh: rewritten for
# BMA800XL's boards, the PC tests and BMA800XL's SD card files.
#
# Builds BMA800XL for the Raspberry Pi 4 (kernel8-rpi4.img and
# armstub8-rpi4.bin) and stages the files for the SD card's boot partition
# in build/sdcard. Copy the contents of that folder to the root of a FAT32
# formatted SD card.
#
#   ./build_sdcard.sh [pi4] [--skip-patches] [--skip-tests]
#
# The PC tests (tools/hostsim, tools/pi4kms, tools/pi4scaler, and
# tools/update/test when the updater is built in) run first, and the build
# stops if any of them fails. --skip-tests leaves them out.
#
# Without --skip-patches the build starts from clean_all.sh. With it, the
# third party libraries already built for Pi 4 are kept and only the kernel
# is rebuilt, which is much quicker while developing.
#

set -euo pipefail

SRC_DIR=$(cd "$(dirname "$0")" && pwd)
BUILD_DIR="$SRC_DIR/build"
STAGING_DIR="$BUILD_DIR/sdcard"
# circle-stdlib's configure writes the board (RASPPI) into Circle's Config.mk.
CIRCLE_CONFIG="$SRC_DIR/third_party/circle-stdlib/libs/circle/Config.mk"
# The BMA800XL Updater is built in when updater.cfg enables it (docs/BUILDING.md).
UPDATER_KERNEL=$(python3 "$SRC_DIR/tools/update/updater_cfg.py" kernel)
SKIP_PATCHES=0
SKIP_TESTS=0

for arg in "$@"
do
    case "$arg" in
        pi4) ;;
        --skip-patches) SKIP_PATCHES=1 ;;
        --skip-tests) SKIP_TESTS=1 ;;
        *) echo "Usage: $0 [pi4] [--skip-patches] [--skip-tests] (Raspberry Pi 4 only)" >&2; exit 1 ;;
    esac
done

cd "$SRC_DIR"

built_board() {
    local raspi
    raspi=$(sed -n 's/^RASPPI = //p' "$CIRCLE_CONFIG" 2>/dev/null || true)
    if [ "$raspi" = "4" ]
    then
        echo "pi4"
    fi
}

# The PC tests. With --skip-patches the hostsim tests use atari800 as it is
# (patched by the last build) rather than resetting it.
if [ "$SKIP_TESTS" -eq 0 ]
then
    echo "=============================================================="
    echo "RUNNING TESTS"
    echo "=============================================================="
    run_tests() {
        if ! "$@"
        then
            echo "BUILD FAILED: $1 failed." >&2
            exit 1
        fi
    }
    if [ "$SKIP_PATCHES" -eq 1 ] && [ -n "$(built_board)" ]
    then
        run_tests "$SRC_DIR/tools/hostsim/run_tests.sh" --skip-patches
    else
        run_tests "$SRC_DIR/tools/hostsim/run_tests.sh"
    fi
    run_tests "$SRC_DIR/tools/pi4kms/run_tests.sh"
    run_tests "$SRC_DIR/tools/pi4scaler/run_tests.sh"
    if [ "$UPDATER_KERNEL" = "yes" ]
    then
        run_tests python3 "$SRC_DIR/tools/update/test/run_tests.py"
    fi
fi

# Build the Raspberry Pi 4 kernel first so submodules (needed by
# make_wifi_firmware.sh) are initialized before staging the SD card.
KERNEL=kernel8-rpi4.img
ARMSTUB="$SRC_DIR/third_party/circle-stdlib/libs/circle/boot/armstub8-rpi4.bin"
echo "=============================================================="
echo "BUILDING pi4 ($KERNEL)"
echo "=============================================================="
if [ "$SKIP_PATCHES" -eq 1 ] && [ "$(built_board)" = "pi4" ]
then
    export BMA800XL_AARCH=64
    source "$SRC_DIR/get_gnu_toolchain.sh"
    if [ ! -f "$ARMSTUB" ]
    then
        make -C "$SRC_DIR/third_party/circle-stdlib/libs/circle/boot" armstub64
    fi
    make -j"$(nproc)"
else
    ./clean_all.sh
    ./make_all.sh pi4
fi

if [ ! -f "$SRC_DIR/$KERNEL" ]
then
    echo "Expected kernel was not created: $KERNEL" >&2
    exit 1
fi
if [ ! -f "$ARMSTUB" ]
then
    echo "Expected ARM stub was not created: $ARMSTUB" >&2
    exit 1
fi

rm -rf "$STAGING_DIR"
mkdir -p "$STAGING_DIR"

# Raspberry Pi 4 firmware, device trees, Wi-Fi firmware and settings.
cp -r "$SRC_DIR"/sdcard/firmware/* "$STAGING_DIR/"
if ! "$SRC_DIR/make_wifi_firmware.sh" "$STAGING_DIR"
then
    echo "Wi-Fi firmware could not be fetched (it is cached once it has been)." >&2
    exit 1
fi
cp "$SRC_DIR/sdcard/config.txt" "$SRC_DIR/sdcard/cmdline.txt" \
   "$SRC_DIR/sdcard/wpa_supplicant.conf.example" "$STAGING_DIR/"
cp "$SRC_DIR/$KERNEL" "$ARMSTUB" "$STAGING_DIR/"
cp "$SRC_DIR/LICENSE" "$STAGING_DIR/LICENSE.txt"
# The notices and licences of other projects' code in the kernel
# (docs/THIRD_PARTY.md).
cp -r "$SRC_DIR/sdcard/licenses" "$STAGING_DIR/"
cp "$SRC_DIR/third_party/libpng/LICENSE" "$STAGING_DIR/licenses/libpng.txt"
cp "$SRC_DIR/docs/SDCARD_README.txt" "$STAGING_DIR/README.txt"

# Folders for the user's files. The file browser starts at the root. Each
# gets a README, which also keeps it in zip files and CI artifacts (GitHub
# drops empty folders).
folder_readme() {
    mkdir -p "$STAGING_DIR/$1"
    printf '%s\r\n' "$2" > "$STAGING_DIR/$1/README.txt"
}
folder_readme disks    "Disk images: .atr .atx .xfd .dcm .pro"
folder_readme programs "Programs: .xex .com .exe .obx, and BASIC programs: .bas .lst"
folder_readme carts    "Cartridge images: .car .rom .bin (and .a52 for the 5200)"
folder_readme tapes    "Cassette images: .cas"
folder_readme states   "Saved states: .a8s (Save State in the menu, Alt+S)"
mkdir -p "$STAGING_DIR/ROM"
cp "$SRC_DIR/docs/ROM_README.txt" "$STAGING_DIR/ROM/README.txt"

# The updater's manifest, if the updater is enabled in updater.cfg.
if [ "$UPDATER_KERNEL" = "yes" ] &&
   ! python3 "$SRC_DIR/tools/update/gen_update_manifest.py" release \
       --stage "$STAGING_DIR" --version "v$("$SRC_DIR/tools/version.sh" --semver)"
then
    echo "BUILD FAILED: could not create bma800xl-manifest.txt." >&2
    exit 1
fi

if ! "$SRC_DIR/check_release_files.sh" "$STAGING_DIR"
then
    echo "BUILD FAILED: the SD card files in $STAGING_DIR are not complete." >&2
    exit 1
fi

echo "Staged boot partition files for pi4 in $STAGING_DIR ($(tools/version.sh))"
