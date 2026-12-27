#!/bin/bash
#
# build_test_update.sh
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
# Makes build/<target>-update.zip from the card staged by build_sdcard.sh, to
# test the updater.
#
#   ./build_test_update.sh <bm800rpi4|bm800rpi5> [version]
#

set -e

SRC_DIR=$(cd "$(dirname "$0")" && pwd)

case "${1:-}" in
    bm800rpi4|pi4) TARGET=bm800rpi4 ;;
    bm800rpi5|pi5) TARGET=bm800rpi5 ;;
    *) echo "Usage: $0 <bm800rpi4|bm800rpi5> [version]" >&2; exit 1 ;;
esac

STAGING_DIR="$SRC_DIR/build/$TARGET"
OUT="$SRC_DIR/build/$TARGET-update.zip"

if [ ! -d "$STAGING_DIR" ]
then
    echo "No staged card in $STAGING_DIR. Run ./build_sdcard.sh $TARGET first." >&2
    exit 1
fi

VERSION="${2:-}"
if [ -z "$VERSION" ]
then
    SOURCE_VERSION=$("$SRC_DIR/tools/version.sh" --semver)
    if [[ ! "$SOURCE_VERSION" =~ ^([0-9]+\.[0-9]+\.)([0-9]+)$ ]]
    then
        echo "Can't work out the next version from '$SOURCE_VERSION'; give one, e.g. v1.7.2" >&2
        exit 1
    fi
    VERSION="v${BASH_REMATCH[1]}$((BASH_REMATCH[2] + 1))"
fi

python3 "$SRC_DIR/tools/update/gen_update_manifest.py" package \
    --stage "$STAGING_DIR" --version "$VERSION" --out "$OUT"
python3 "$SRC_DIR/tools/update/gen_update_manifest.py" check "$OUT"

echo "Copy $OUT to the top folder of the SD card as bma800xl-update.zip, then boot."
