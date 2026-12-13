#!/bin/bash
#
# check_release_files.sh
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
# Modified for BMA800XL from BMC64's check_release_files.sh: BMA800XL's
# release files, and --release, which also refuses a kernel built with
# uncommitted changes.
#
# Checks that a staged SD card (build_sdcard.sh's build/sdcard by default)
# has everything a release needs, as BMC64's check_release_files.sh does.
# build_sdcard.sh runs it at the end; the release workflow runs it with
# --release, which also refuses a kernel built with uncommitted changes.
#
#   ./check_release_files.sh [--release] [RELEASE_DIRECTORY]
#

SRC_DIR=$(cd "$(dirname "$0")" && pwd)

# Raspberry Pi 5, Pi 500 and Pi 500+ (64-bit) kernel.
KERNELS=(
    "kernel_2712.img"
)

# Files that must be there and not empty.
REQUIRED_FILES=(
    # Raspberry Pi 5 device trees and settings (Pi 5 firmware is in EEPROM)
    "bcm2712-rpi-5-b.dtb"
    "bcm2712d0-rpi-5-b.dtb"
    "bcm2712-rpi-500.dtb"
    "overlays/bcm2712d0.dtbo"
    "COPYING.linux"
    "config.txt"
    "cmdline.txt"

    # Documents and settings examples
    "LICENSE.txt"
    "README.txt"
    "licenses/README.txt"
    "licenses/atari800.txt"
    "licenses/Altirra.txt"
    "licenses/Apache-2.0.txt"
    "licenses/crt-pi.txt"
    "licenses/GPL-2.0.txt"
    "licenses/Linux-V3D.txt"
    "licenses/Mesa-MIT.txt"
    "licenses/newlib.txt"
    "licenses/libgloss.txt"
    "licenses/libpng.txt"
    "licenses/zlib.txt"
    "licenses/GCC-Runtime.txt"
    "wpa_supplicant.conf.example"

    # Pi 5 Wi-Fi firmware and redistribution licences
    "firmware/brcmfmac43455-sdio.raspberrypi,5-model-b.bin"
    "firmware/brcmfmac43455-sdio.raspberrypi,5-model-b.clm_blob"
    "firmware/brcmfmac43455-sdio.raspberrypi,5-model-b.txt"
    "firmware/LICENCE.broadcom_bcm43xx"
    "firmware/LICENCE.cypress"
    "firmware/LICENCE.synaptics"

    # User folders: the READMEs keep them in zip files
    "disks/README.txt"
    "programs/README.txt"
    "carts/README.txt"
    "tapes/README.txt"
    "states/README.txt"
    "ROM/README.txt"
)

RELEASE=0
if [ "${1:-}" = "--release" ]
then
    RELEASE=1
    shift
fi

if [ "$#" -gt 1 ]
then
    echo "Usage: $0 [--release] [RELEASE_DIRECTORY]" >&2
    exit 2
fi

RELEASE_DIRECTORY=${1:-$SRC_DIR/build/sdcard}
RELEASE_DIRECTORY=${RELEASE_DIRECTORY%/}

# The updater's manifest when the updater is built in (updater.cfg).
if [ "$(python3 "$SRC_DIR/tools/update/updater_cfg.py" kernel)" = "yes" ]
then
    REQUIRED_FILES+=("bma800xl-manifest.txt")
fi

if [ ! -d "$RELEASE_DIRECTORY" ]
then
    echo "Release directory does not exist: $RELEASE_DIRECTORY" >&2
    exit 2
fi

problems=0

for required_file in "${REQUIRED_FILES[@]}"
do
    if [ ! -f "$RELEASE_DIRECTORY/$required_file" ]
    then
        echo "Missing: $required_file"
        problems=1
    elif [ ! -s "$RELEASE_DIRECTORY/$required_file" ]
    then
        echo "Empty: $required_file"
        problems=1
    fi
done

# Every notice in licenses/ must have text, and the copied ones must be those
# from the dependency sources the kernels are built with.
for notice in "$RELEASE_DIRECTORY"/licenses/*.txt
do
    if [ ! -s "$notice" ]
    then
        echo "Empty: licenses/$(basename "$notice")"
        problems=1
    fi
done
for notice in \
    "newlib.txt:third_party/circle-stdlib/libs/circle-newlib/COPYING.NEWLIB" \
    "libgloss.txt:third_party/circle-stdlib/libs/circle-newlib/COPYING.LIBGLOSS" \
    "libpng.txt:third_party/libpng/LICENSE"
do
    if [ -f "$SRC_DIR/${notice#*:}" ] &&
       [ -f "$RELEASE_DIRECTORY/licenses/${notice%%:*}" ] &&
       ! cmp -s "$RELEASE_DIRECTORY/licenses/${notice%%:*}" "$SRC_DIR/${notice#*:}"
    then
        echo "licenses/${notice%%:*} differs from ${notice#*:}"
        problems=1
    fi
done

# The kernels must be this version (and for a release, built from committed
# files).
version="BMA800XL $("$SRC_DIR/tools/version.sh" --semver) ($("$SRC_DIR/tools/version.sh" --git),"
kernels_found=0
for kernel in "${KERNELS[@]}"
do
    path="$RELEASE_DIRECTORY/$kernel"
    if [ ! -s "$path" ]
    then
        if [ "$RELEASE" -eq 1 ]
        then
            echo "Missing or empty: $kernel"
            problems=1
        fi
        continue
    fi
    kernels_found=$((kernels_found + 1))
    if ! grep -qaF "$version" "$path"
    then
        echo "$kernel is not \"$version ...\": rebuild it"
        problems=1
    fi
    if [ "$RELEASE" -eq 1 ] && grep -qaE "BMA800XL [^ ]+ \([0-9a-f]+-dirty," "$path"
    then
        echo "$kernel was built with uncommitted changes (-dirty)"
        problems=1
    fi
done

if [ "$kernels_found" -eq 0 ]
then
    echo "Missing: a kernel (${KERNELS[*]})"
    problems=1
fi

if [ "$problems" -ne 0 ]
then
    echo "Release files in $RELEASE_DIRECTORY are not complete." >&2
    exit 1
fi

echo "Release files in $RELEASE_DIRECTORY are complete."
