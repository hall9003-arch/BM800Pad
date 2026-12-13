#
# Builds the PC tests for the Pi 5 direct display driver: shared filter
# kernels and mode calculations (src/kms/common/, test.cpp + test_modes.cpp)
# and the Pi 5's display lists and PHY settings (src/kms/pi5/, test_pi5.cpp).
#
#   tools/pi4kms/run_tests.sh
#

ROOT := ../..
CXX ?= c++
CXXFLAGS = -O2 -g -Wall -Wextra -std=c++17
SRCS := test.cpp test_modes.cpp $(ROOT)/src/kms/common/filter.cpp \
        $(ROOT)/src/kms/common/modes.cpp

OUT := build

all: $(OUT)/kms_common_test $(OUT)/pi5kms_test

$(OUT)/kms_common_test: $(SRCS) tests.h $(wildcard $(ROOT)/src/kms/common/*.h)
	@mkdir -p $(OUT)
	$(CXX) $(CXXFLAGS) -o $@ $(SRCS) -lm

$(OUT)/pi5kms_test: test_pi5.cpp $(ROOT)/src/kms/pi5/dlist.cpp $(ROOT)/src/kms/pi5/phy.cpp \
                   $(wildcard $(ROOT)/src/kms/pi5/*.h)
	@mkdir -p $(OUT)
	$(CXX) $(CXXFLAGS) -o $@ test_pi5.cpp $(ROOT)/src/kms/pi5/dlist.cpp $(ROOT)/src/kms/pi5/phy.cpp

clean:
	rm -rf $(OUT)
