cmake_minimum_required(VERSION 3.13)

set(PICO_BOARD waveshare_rp2040_zero CACHE STRING "Target RP2040 board")

include($ENV{PICO_SDK_PATH}/external/pico_sdk_import.cmake)

project(bma800xl_rp2040_zero_paddles C CXX ASM)
set(CMAKE_C_STANDARD 11)
set(CMAKE_CXX_STANDARD 17)

pico_sdk_init()

add_executable(bma800xl_rp2040_zero_paddles
    main.c
)

pico_generate_pio_header(bma800xl_rp2040_zero_paddles
    ${CMAKE_CURRENT_LIST_DIR}/ws2812.pio
)

target_compile_options(bma800xl_rp2040_zero_paddles PRIVATE
    -Wall
    -Wextra
)

target_link_libraries(bma800xl_rp2040_zero_paddles
    pico_stdlib
    hardware_adc
    hardware_uart
    hardware_pio
    hardware_clocks
)

# UART0 (GP0/GP1) carries binary paddle frames to the Raspberry Pi 5;
# never send stdio text to UART0. USB-C CDC provides an optional live monitor.
pico_enable_stdio_uart(bma800xl_rp2040_zero_paddles 0)
pico_enable_stdio_usb(bma800xl_rp2040_zero_paddles 1)

pico_add_extra_outputs(bma800xl_rp2040_zero_paddles)
