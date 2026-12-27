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
# Builds clean, board-specific FAT32 SD card images:
#   - bm800rpi4 -> build/bm800rpi4/ (Raspberry Pi 4 B / Pi 400 + GeeekPi DeskPi Lite DP-0009)
#   - bm800rpi5 -> build/bm800rpi5/ (Raspberry Pi 5 / Pi 500 / Pi 500+ + GeeekPi DeskPi Lite DP-0038)
#
#   ./build_sdcard.sh [bm800rpi4|bm800rpi5|all] [--skip-patches] [--skip-tests]
#
# Shorthand aliases "pi4" and "pi5" are also accepted. Omitting the target
# builds both bm800rpi4 and bm800rpi5 into their separate folders.
#
# Copy the contents of build/bm800rpi4/ (for Pi 4) or build/bm800rpi5/ (for
# Pi 5) to the root of a FAT32 formatted SD card.
#
# The PC tests (tools/hostsim, tools/pi4kms, tools/pi4scaler, and
# tools/update/test when the updater is built in) run first, and the build
# stops if any of them fails. --skip-tests leaves them out.
#

set -euo pipefail

SRC_DIR=$(cd "$(dirname "$0")" && pwd)
BUILD_DIR="$SRC_DIR/build"
# circle-stdlib's configure writes the board (RASPPI) into Circle's Config.mk.
CIRCLE_CONFIG="$SRC_DIR/third_party/circle-stdlib/libs/circle/Config.mk"
# The BMA800XL Updater is built in when updater.cfg enables it (docs/BUILDING.md).
UPDATER_KERNEL=$(python3 "$SRC_DIR/tools/update/updater_cfg.py" kernel)

TARGETS=()
SKIP_PATCHES=0
SKIP_TESTS=0

for arg in "$@"
do
    case "$arg" in
        bm800rpi4|pi4) TARGETS+=("bm800rpi4") ;;
        bm800rpi5|pi5) TARGETS+=("bm800rpi5") ;;
        all) TARGETS=("bm800rpi4" "bm800rpi5") ;;
        --skip-patches) SKIP_PATCHES=1 ;;
        --skip-tests) SKIP_TESTS=1 ;;
        *) echo "Usage: $0 [bm800rpi4|bm800rpi5|all] [--skip-patches] [--skip-tests]" >&2; exit 1 ;;
    esac
done

if [ "${#TARGETS[@]}" -eq 0 ]
then
    TARGETS=("bm800rpi4" "bm800rpi5")
fi

cd "$SRC_DIR"

built_target() {
    local raspi
    raspi=$(sed -n 's/^RASPPI = //p' "$CIRCLE_CONFIG" 2>/dev/null || true)
    case "$raspi" in
        4) echo "bm800rpi4" ;;
        5) echo "bm800rpi5" ;;
    esac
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
    if [ "$SKIP_PATCHES" -eq 1 ] && [ -n "$(built_target)" ]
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

build_target() {
    local target=$1
    local staging_dir="$BUILD_DIR/$target"
    local kernel
    local armstub=""

    if [ "$target" = "bm800rpi4" ]
    then
        kernel="kernel8-rpi4.img"
        armstub="$SRC_DIR/third_party/circle-stdlib/libs/circle/boot/armstub8-rpi4.bin"
    else
        kernel="kernel_2712.img"
    fi

    echo "=============================================================="
    echo "BUILDING $target ($kernel)"
    echo "=============================================================="
    if [ "$SKIP_PATCHES" -eq 1 ] && [ "$(built_target)" = "$target" ]
    then
        export BMA800XL_AARCH=64
        source "$SRC_DIR/get_gnu_toolchain.sh"
        if [ -n "$armstub" ] && [ ! -f "$armstub" ]
        then
            make -C "$SRC_DIR/third_party/circle-stdlib/libs/circle/boot" armstub64
        fi
        make -j"$(nproc)"
    else
        ./clean_all.sh --keep-sdcard
        ./make_all.sh "$target"
    fi

    if [ ! -f "$SRC_DIR/$kernel" ]
    then
        echo "Expected kernel was not created: $kernel" >&2
        exit 1
    fi
    if [ -n "$armstub" ] && [ ! -f "$armstub" ]
    then
        echo "Expected ARM stub was not created: $armstub" >&2
        exit 1
    fi

    rm -rf "$staging_dir"
    mkdir -p "$staging_dir"

    # Board-specific firmware, device trees, Wi-Fi firmware and settings.
    cp -r "$SRC_DIR/sdcard/$target/firmware"/* "$staging_dir/"
    if ! "$SRC_DIR/make_wifi_firmware.sh" "$target" "$staging_dir"
    then
        echo "Wi-Fi firmware could not be fetched (it is cached once it has been)." >&2
        exit 1
    fi
    cp "$SRC_DIR/sdcard/$target/config.txt" \
       "$SRC_DIR/sdcard/cmdline.txt" \
       "$SRC_DIR/sdcard/wpa_supplicant.conf.example" \
       "$staging_dir/"
    cp "$SRC_DIR/$kernel" "$staging_dir/"
    if [ -n "$armstub" ]
    then
        cp "$armstub" "$staging_dir/"
    fi
    cp "$SRC_DIR/LICENSE" "$staging_dir/LICENSE.txt"
    # The notices and licences of other projects' code in the kernel
    # (docs/THIRD_PARTY.md).
    cp -r "$SRC_DIR/sdcard/licenses" "$staging_dir/"
    cp "$SRC_DIR/third_party/libpng/LICENSE" "$staging_dir/licenses/libpng.txt"
    cp "$SRC_DIR/sdcard/$target/README.txt" "$staging_dir/README.txt"

    # Folders for the user's files. The file browser starts at the root. Each
    # gets a README, which also keeps it in zip files and CI artifacts (GitHub
    # drops empty folders).
    folder_readme() {
        mkdir -p "$staging_dir/$1"
        printf '%s\r\n' "$2" > "$staging_dir/$1/README.txt"
    }
    folder_readme disks    "Disk images: .atr .atx .xfd .dcm .pro"
    folder_readme programs "Programs: .xex .com .exe .obx, and BASIC programs: .bas .lst"
    folder_readme carts    "Cartridge images: .car .rom .bin (and .a52 for the 5200)"
    folder_readme tapes    "Cassette images: .cas"
    folder_readme states   "Saved states: .a8s (Save State in the menu, Alt+S)"
    mkdir -p "$staging_dir/ROM"
    cp "$SRC_DIR/docs/ROM_README.txt" "$staging_dir/ROM/README.txt"

    # The updater's manifest, if the updater is enabled in updater.cfg.
    if [ "$UPDATER_KERNEL" = "yes" ] &&
       ! python3 "$SRC_DIR/tools/update/gen_update_manifest.py" release \
           --stage "$staging_dir" --version "v$("$SRC_DIR/tools/version.sh" --semver)"
    then
        echo "BUILD FAILED: could not create bma800xl-manifest.txt." >&2
        exit 1
    fi

    if ! "$SRC_DIR/check_release_files.sh" "$target" "$staging_dir"
    then
        echo "BUILD FAILED: the SD card files in $staging_dir are not complete." >&2
        exit 1
    fi

    echo "Staged boot partition files for $target in $staging_dir ($(tools/version.sh))"
}

for target in "${TARGETS[@]}"
do
    build_target "$target"
done
