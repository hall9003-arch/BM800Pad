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
# Checks that a staged SD card for bm800rpi4 (build/bm800rpi4) or bm800rpi5
# (build/bm800rpi5) has everything a release needs and no stray files from the
# other board. --release also refuses a kernel built with uncommitted changes.
#
#   ./check_release_files.sh [--release] <bm800rpi4|bm800rpi5> [RELEASE_DIRECTORY]
#

SRC_DIR=$(cd "$(dirname "$0")" && pwd)

RELEASE=0
if [ "${1:-}" = "--release" ]
then
    RELEASE=1
    shift
fi

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]
then
    echo "Usage: $0 [--release] <bm800rpi4|bm800rpi5> [RELEASE_DIRECTORY]" >&2
    exit 2
fi

case "$1" in
    bm800rpi4|pi4) TARGET=bm800rpi4 ;;
    bm800rpi5|pi5) TARGET=bm800rpi5 ;;
    *) echo "Usage: $0 [--release] <bm800rpi4|bm800rpi5> [RELEASE_DIRECTORY]" >&2; exit 2 ;;
esac
shift

RELEASE_DIRECTORY=${1:-$SRC_DIR/build/$TARGET}
RELEASE_DIRECTORY=${RELEASE_DIRECTORY%/}

COMMON_FILES=(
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

    # Wi-Fi firmware licences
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

if [ "$TARGET" = "bm800rpi4" ]
then
    KERNELS=("kernel8-rpi4.img")
    BOARD_FILES=(
        "start4.elf"
        "fixup4.dat"
        "bcm2711-rpi-4-b.dtb"
        "bcm2711-rpi-400.dtb"
        "armstub8-rpi4.bin"
        "LICENCE.broadcom"
        "firmware/brcmfmac43455-sdio.bin"
        "firmware/brcmfmac43455-sdio.clm_blob"
        "firmware/brcmfmac43455-sdio.txt"
        "firmware/brcmfmac43456-sdio.bin"
        "firmware/brcmfmac43456-sdio.clm_blob"
        "firmware/brcmfmac43456-sdio.txt"
    )
    FORBIDDEN_FILES=(
        "kernel_2712.img"
        "bcm2712-rpi-5-b.dtb"
        "bcm2712d0-rpi-5-b.dtb"
        "bcm2712-rpi-500.dtb"
        "overlays/bcm2712d0.dtbo"
    )
else
    KERNELS=("kernel_2712.img")
    BOARD_FILES=(
        "bcm2712-rpi-5-b.dtb"
        "bcm2712d0-rpi-5-b.dtb"
        "bcm2712-rpi-500.dtb"
        "overlays/bcm2712d0.dtbo"
        "firmware/brcmfmac43455-sdio.raspberrypi,5-model-b.bin"
        "firmware/brcmfmac43455-sdio.raspberrypi,5-model-b.clm_blob"
        "firmware/brcmfmac43455-sdio.raspberrypi,5-model-b.txt"
    )
    FORBIDDEN_FILES=(
        "kernel8-rpi4.img"
        "armstub8-rpi4.bin"
        "start4.elf"
        "fixup4.dat"
        "bcm2711-rpi-4-b.dtb"
        "bcm2711-rpi-400.dtb"
    )
fi

REQUIRED_FILES=("${COMMON_FILES[@]}" "${BOARD_FILES[@]}")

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

for forbidden_file in "${FORBIDDEN_FILES[@]}"
do
    if [ -e "$RELEASE_DIRECTORY/$forbidden_file" ]
    then
        echo "Unexpected file from another board: $forbidden_file"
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
    echo "Release files for $TARGET in $RELEASE_DIRECTORY are not complete." >&2
    exit 1
fi

echo "Release files for $TARGET in $RELEASE_DIRECTORY are complete."
