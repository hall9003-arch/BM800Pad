#
# Makefile for the BM800Pad kernel images:
#   - bm800rpi4 (Raspberry Pi 4 B and Pi 400 -> kernel8-rpi4.img + armstub8-rpi4.bin)
#   - bm800rpi5 (Raspberry Pi 5, Pi 500 and Pi 500+ -> kernel_2712.img)
#
# Run ./make_all.sh bm800rpi4 or ./make_all.sh bm800rpi5 once first; it builds
# circle-stdlib and the kernel. After that "make" rebuilds the configured kernel.
# ./build_sdcard.sh stages bm800rpi4 in build/bm800rpi4 and bm800rpi5 in build/bm800rpi5.
#

ROOT := $(CURDIR)

ifeq ($(wildcard third_party/circle-stdlib/Config.mk),)
$(error circle-stdlib is not configured. Run ./make_all.sh first)
endif

include third_party/circle-stdlib/Config.mk
include $(CIRCLEHOME)/Config.mk

ifeq ($(filter 4 5,$(RASPPI)),)
$(error Supported targets are bm800rpi4 (RASPPI=4) and bm800rpi5 (RASPPI=5), got RASPPI=$(RASPPI). Run ./clean_all.sh && ./make_all.sh bm800rpi4|bm800rpi5)
endif

BMA800XL_VERSION ?= $(shell tools/version.sh --semver)
BMA800XL_GIT ?= $(shell tools/version.sh --git)
A8_DIR := third_party/atari800/src
A8_VERSION := $(shell grep -m1 '^AC_INIT' third_party/atari800/configure.ac | cut -d, -f2 | tr -d ' []')

include src/port/atari800.mk

BUILD := build
A8_OBJS := $(addprefix $(BUILD)/atari800/,$(A8_SRCS:.c=.o))
A8_LIB := $(BUILD)/libatari800.a
THIRD_PARTY := third_party
ZLIB_BUILD := $(THIRD_PARTY)/zlib
include src/port/screen_capture.mk
.DEFAULT_GOAL :=

OBJS = src/main.o src/kernel.o src/logging.o src/options.o src/gamepad_profiles.o \
       src/port/platform.o src/port/keyboard.o src/port/gamepad.o src/port/menu.o \
       src/port/menu_controllers.o src/port/fswrap.o src/port/screen_capture_name.o \
       src/port/modem.o src/port/fujinet.o src/network.o src/network_time_sync.o src/modem.o \
       src/fujinet/network.o src/fujinet/protocol.o src/fujinet/tls.o \
       src/webui/webui.o src/webui/webui_http.o src/webui/webui_fs.o \
       src/webui/webui_machine.o src/webui/webui_assets.o \
       src/sdcard/sd_fs_fatfs.o src/sdcard/sd_fs_file.o \
       $(PNG_OBJS) $(ZLIB_COMMON) $(ZLIB_DEFLATE)

# The BMA800XL Updater (src/update/, with zlib inflate) is built in when updater.cfg
# says updater = on or kernel_only; otherwise a stub whose two entry points
# do nothing (see docs/BUILDING.md).
UPDATER_KERNEL := $(shell python3 tools/update/updater_cfg.py kernel 2>/dev/null)
UPDATER_OBJS = src/update/update_boot.o src/update/update_view.o src/update/update_host.o \
               src/update/update_apply.o src/update/update_plan.o src/update/update_manifest.o \
               src/update/update_zip.o src/update/update_hash.o $(ZLIB_INFLATE)
ifeq ($(UPDATER_KERNEL),yes)
OBJS += $(UPDATER_OBJS)
else
OBJS += src/update/update_stub.o
endif

# Shared Pi 4 / Pi 5 display, sound, V3D GPU, and board-specific HVS/KMS drivers.
OBJS += src/av/video.o src/av/sound.o src/av/hdmisound.o src/av/scaler.o \
        src/kms/common/filter.o src/kms/common/modes.o \
        src/v3d/gpu.o src/v3d/draw.o src/v3d/crt.o src/v3d/shaders.o
ifeq ($(RASPPI),4)
OBJS += src/kms/pi4/dlist.o src/kms/pi4/hvs.o src/kms/pi4/display.o \
        src/kms/pi4/phy.o src/kms/pi4/modeset.o
else
OBJS += src/kms/pi5/dlist.o src/kms/pi5/hvs.o src/kms/pi5/display.o \
        src/kms/pi5/phy.o src/kms/pi5/modeset.o \
        src/pi45/board.o src/pi45/fan.o
endif

# Smooth scaling and the CRT shader fallback are drawn by the ARM: -O3 lets
# GCC turn their per-pixel loops into NEON code (tools/pi4scaler tests the same).
src/av/scaler.o: OPTIMIZE = -O3

include $(CIRCLEHOME)/Rules.mk

INCLUDE := $(CIRCLE_STDLIB_INCLUDES) $(INCLUDE) -I $(CIRCLEHOME)/addon/fatfs
MBEDTLS_DIR := third_party/circle-stdlib/libs/mbedtls
src/fujinet/tls.o src/fujinet/tls.d: CFLAGS += -I $(MBEDTLS_DIR)/include \
    -DMBEDTLS_CONFIG_FILE='<circle-mbedtls/config-circle-mbedtls.h>'

# zlib without its gz* file functions. libpng and the updater supply
# zalloc/zfree. It is built unchanged, without warnings, like atari800.
CFLAGS += -DZ_SOLO
third_party/zlib/%.o third_party/zlib/%.d: CFLAGS += -w
src/update/update_zip.o src/update/update_zip.d: CFLAGS += -I third_party/zlib

# See src/port/fswrap.c
LDFLAGS += --wrap=stat

VERSION_DEFINES = -DBMA800XL_VERSION=\"$(BMA800XL_VERSION)\" \
                  -DBMA800XL_GIT=\"$(BMA800XL_GIT)\" -DA8_VERSION=\"$(A8_VERSION)\"
CFLAGS += $(VERSION_DEFINES)
CPPFLAGS += $(VERSION_DEFINES)

# The port's C files include atari800 headers, and src/port/config.h must be
# found before anything else called config.h.
src/port/%.o src/port/%.d: CFLAGS += -I src/port -I $(A8_DIR)
src/port/platform.o src/port/platform.d: CFLAGS += $(PNG_CFLAGS)
src/port/platform.o src/port/platform.d: $(PNG_CONF)
# The updater draws its view on atari800's screen.
src/update/update_host.o src/update/update_host.d: CFLAGS += -I src/port -I $(A8_DIR)

# atari800 itself: compiled into build/ so the submodule stays clean.
A8_CFLAGS = -I src/port -I $(A8_DIR) -w

$(BUILD)/atari800/%.o: $(A8_DIR)/%.c src/port/config.h
	@mkdir -p $(dir $@)
	@echo "  CC    $<"
	@$(CC) $(CFLAGS) $(A8_CFLAGS) $(C_STANDARD) -c -o $@ $<

$(A8_LIB): $(A8_OBJS)
	@echo "  AR    $@"
	@rm -f $@
	@$(AR) cr $@ $(A8_OBJS)

# The web UI's pages are compiled in. Regenerate them when they change, or
# when the Update page's settings (updater.cfg) or its list of official
# releases (release/release_digests.txt) do.
WEBUI_ASSETS = $(shell find src/webui/assets -type f)
src/webui/webui_assets.c: $(WEBUI_ASSETS) tools/gen_webui_assets.py \
                          release/release_digests.txt $(wildcard updater.cfg)
	@echo "  GEN   $@"
	@python3 tools/gen_webui_assets.py

# atari800's configure writes src/config.h, which would be picked up instead
# of src/port/config.h. It must not exist in the submodule.
check-submodule:
	@if [ -f $(A8_DIR)/config.h ]; then \
		echo "Remove $(A8_DIR)/config.h (generated by atari800's configure)"; \
		exit 1; \
	fi

$(TARGET).img: check-submodule $(A8_LIB)

LIBS := $(A8_LIB) \
	third_party/circle-stdlib/src/circle-mbedtls/libcircle-mbedtls.a \
	$(MBEDTLS_DIR)/library/libmbedtls.a $(MBEDTLS_DIR)/library/libmbedx509.a \
	$(MBEDTLS_DIR)/library/libmbedcrypto.a \
	$(CIRCLE_STDLIB_INSTALL_DIR)/lib/libm.a \
	$(CIRCLE_STDLIB_INSTALL_DIR)/lib/libc.a \
	$(CIRCLE_STDLIB_INSTALL_DIR)/lib/libcirclenewlib.a \
	$(CIRCLEHOME)/addon/SDCard/libsdcard.a \
	$(CIRCLEHOME)/lib/usb/libusb.a \
	$(CIRCLEHOME)/lib/input/libinput.a \
	$(CIRCLEHOME)/addon/fatfs/libfatfs.a \
	$(CIRCLEHOME)/lib/fs/libfs.a \
	$(CIRCLEHOME)/lib/net/libnet.a \
	$(CIRCLEHOME)/addon/wlan/hostap/wpa_supplicant/libwpa_supplicant.a \
	$(CIRCLEHOME)/addon/wlan/libwlan.a \
	$(CIRCLEHOME)/lib/sound/libsound.a \
	$(CIRCLEHOME)/lib/sched/libsched.a \
	$(CIRCLEHOME)/lib/libcircle.a

EXTRACLEAN += $(OBJS) src/*.o src/port/*.d src/*.d src/webui/*.d src/sdcard/*.d \
              src/av/*.o src/av/*.d src/kms/common/*.o src/kms/common/*.d \
              src/kms/pi4/*.o src/kms/pi4/*.d \
              src/kms/pi5/*.o src/kms/pi5/*.d src/v3d/*.o src/v3d/*.d \
              src/pi45/*.o src/pi45/*.d src/fujinet/*.d \
              $(UPDATER_OBJS) src/update/*.d src/update/update_stub.o third_party/zlib/*.d
.PHONY: check-submodule distclean

distclean: clean
	rm -rf $(BUILD)

-include $(DEPS)
