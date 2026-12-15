/*
 * main.c - 4-Paddle Atari ADC-to-UART0 bridge for Waveshare RP2040-Zero.
 *
 * BMA800XL - A bare metal Atari 800XL emulator for Raspberry Pi 5
 * Copyright (C) 2026 hall9003-arch
 *
 * Reads 4 Atari paddle potentiometers on GP26..GP29 (ADC0..ADC3), filters and
 * scales them to Atari POKEY range (0..228), and streams 6-byte binary frames
 * over UART0 (GP0 TX / GP1 RX) at 921,600 baud (8N1) at 1000 Hz:
 *
 *   [0xAA, 0x55, POT0, POT1, POT2, POT3]
 *     POT0 (GP26 / ADC0): GPIO Port 1, Paddle A (DE-9 Port 1, Pin 9)
 *     POT1 (GP27 / ADC1): GPIO Port 1, Paddle B (DE-9 Port 1, Pin 5)
 *     POT2 (GP28 / ADC2): GPIO Port 2, Paddle A (DE-9 Port 2, Pin 9)
 *     POT3 (GP29 / ADC3): GPIO Port 2, Paddle B (DE-9 Port 2, Pin 5)
 *
 * Optional hardware mode jumpers (internal pull-up; tie pin to GND to select):
 *   Default (open): 2-wire 1 MOhm Atari CX30 paddles + 220 kOhm bottom divider
 *   GP2 -> GND    : 2-wire 1 MOhm Atari CX30 paddles + 100 kOhm bottom divider
 *   GP3 -> GND    : 3-wire linear potentiometers (0 V -> POT 228, 3.3 V -> POT 0)
 *   GP4 -> GND    : Invert sweep direction (228 - POT)
 *
 * Onboard WS2812B LED (GP16, GRB order):
 *   Dim Green = 220 kOhm Atari divider mode (default)
 *   Dim Cyan  = 100 kOhm Atari divider mode
 *   Dim Blue  = 3-wire linear pot mode
 *   Brightens briefly when paddle movement is detected.
 *
 * USB-C CDC Serial (optional, non-blocking):
 *   Connect a terminal to view live ADC/POT values and test modes:
 *     1 = 220 kOhm divider, 2 = 100 kOhm divider, 3 = 3-wire linear,
 *     i = toggle invert, r = follow jumpers, m = toggle live monitor, h = help
 */

#include <stdbool.h>
#include <stdint.h>
#include <stdio.h>
#include <stdlib.h>

#include "hardware/adc.h"
#include "hardware/gpio.h"
#include "hardware/pio.h"
#include "hardware/uart.h"
#include "pico/stdio_usb.h"
#include "pico/stdlib.h"
#include "ws2812.pio.h"

/* UART0 to Raspberry Pi 5 UART3 (GP0 TX -> RPi5 Pin 21 / GPIO9 RXD3 via R6 330 Ohm;
 * optional GP1 RX <- RPi5 Pin 24 / GPIO8 TXD3). Leaves RPi5 UART0 (GPIO14/15) free. */
#define PADDLE_UART          uart0
#define PADDLE_UART_BAUD     921600u
#define PADDLE_UART_TX_PIN   0u
#define PADDLE_UART_RX_PIN   1u

/* Optional mode jumper pins (active-low with internal pull-up) */
#define PIN_MODE_100K        2u
#define PIN_MODE_LINEAR      3u
#define PIN_MODE_INVERT      4u

/* Onboard WS2812B RGB LED on Waveshare RP2040-Zero */
#ifdef PICO_DEFAULT_WS2812_PIN
#define LED_WS2812_PIN       PICO_DEFAULT_WS2812_PIN
#else
#define LED_WS2812_PIN       16u
#endif

/* 4-channel ADC pins on Waveshare RP2040-Zero (GP26..GP29 = ADC0..ADC3) */
#define NUM_PADDLES          4u
#define ADC_FIRST_GPIO       26u

/* Oversampling, high-Z mux settling & rolling average parameters */
#define ADC_SETTLE_US        5u    /* settling delay after mux switch for 220k/1M breadboard pots */
#define ADC_DISCARD_SAMPLES  2u    /* dummy conversions discarded after mux switch */
#define BURST_SAMPLES        8u    /* 8 samples per channel per 1 ms tick */
#define RING_LEN             4u    /* 4 ms rolling window */
#define ADC_HYSTERESIS       4     /* +/-4 counts out of 4095 (~0.1%) */

/* Frame timing & POKEY scaling constants */
#define FRAME_PERIOD_US      1000u /* 1000 Hz packet rate */
#define POKEY_MAX            228u
#define ATARI_POT_MAX_OHM    1000000u
#define SUPPLY_PROT_OHM      470u
#define DIVIDER_220K_OHM     220000u
#define DIVIDER_100K_OHM     100000u

enum paddle_scale_mode {
    MODE_DIVIDER_220K = 0,
    MODE_DIVIDER_100K = 1,
    MODE_LINEAR_3WIRE = 2
};

static PIO led_pio = pio0;
static uint led_sm = 0;

static void ws2812_set_rgb(uint8_t r, uint8_t g, uint8_t b)
{
    /* Waveshare RP2040-Zero onboard WS2812B expects GRB order in bits [31:8]. */
    uint32_t grb = ((uint32_t)g << 24) | ((uint32_t)r << 16) | ((uint32_t)b << 8);
    pio_sm_put_blocking(led_pio, led_sm, grb);
}

static void init_status_led(void)
{
    uint offset = pio_add_program(led_pio, &ws2812_program);
    led_sm = pio_claim_unused_sm(led_pio, true);
    ws2812_program_init(led_pio, led_sm, offset, LED_WS2812_PIN, 800000.0f);
    ws2812_set_rgb(0, 8, 0);
}

static void init_jumper_pin(uint pin)
{
    gpio_init(pin);
    gpio_set_dir(pin, GPIO_IN);
    gpio_pull_up(pin);
}

static enum paddle_scale_mode read_jumper_mode(void)
{
    if (!gpio_get(PIN_MODE_LINEAR)) {
        return MODE_LINEAR_3WIRE;
    }
    if (!gpio_get(PIN_MODE_100K)) {
        return MODE_DIVIDER_100K;
    }
    return MODE_DIVIDER_220K;
}

static bool read_jumper_invert(void)
{
    return !gpio_get(PIN_MODE_INVERT);
}

static const char *mode_name(enum paddle_scale_mode mode)
{
    switch (mode) {
    case MODE_DIVIDER_100K: return "2-wire 1M + 100k divider";
    case MODE_LINEAR_3WIRE: return "3-wire linear (0-3.3V)";
    case MODE_DIVIDER_220K:
    default:                return "2-wire 1M + 220k divider";
    }
}

/*
 * Convert a 12-bit ADC sample (0..4095) from a 2-wire 1 MOhm Atari paddle
 * wired as a high-side variable resistor with a bottom divider resistor R_bot
 * to GND (and 470 Ohm supply protection resistor) into a linear Atari POKEY
 * POT value (0..228):
 *   V_adc / 3.3V = R_bot / (R_prot + R_pot + R_bot)
 *   R_pot = R_bot * 4095 / adc - R_bot - R_prot
 *   R_pot = 0 Ohm (full CW / right)   -> POT = 0
 *   R_pot = 1 MOhm (full CCW / left)  -> POT = 228
 *   Open circuit (unplugged, adc = 0) -> POT = 228
 */
static uint8_t adc_to_pot_divider(uint32_t adc, uint32_t r_bot_ohm)
{
    if (adc == 0u) {
        return POKEY_MAX;
    }
    int64_t r_total = ((int64_t)r_bot_ohm * 4095 + (int64_t)(adc / 2u)) / (int64_t)adc;
    int64_t r_pot = r_total - (int64_t)r_bot_ohm - (int64_t)SUPPLY_PROT_OHM;
    if (r_pot <= 0) {
        return 0u;
    }
    if (r_pot >= (int64_t)ATARI_POT_MAX_OHM) {
        return POKEY_MAX;
    }
    return (uint8_t)((r_pot * POKEY_MAX + (ATARI_POT_MAX_OHM / 2u)) / ATARI_POT_MAX_OHM);
}

/*
 * Convert a 12-bit ADC sample (0..4095) from a 3-wire linear potentiometer:
 *   0 V (adc = 0, full CCW / left)     -> POT = 228
 *   3.3 V (adc = 4095, full CW / right)-> POT = 0
 */
static uint8_t adc_to_pot_linear(uint32_t adc)
{
    if (adc >= 4095u) {
        return 0u;
    }
    return (uint8_t)(POKEY_MAX - ((adc * POKEY_MAX + 2047u) / 4095u));
}

static uint8_t scale_adc_to_pot(uint32_t adc, enum paddle_scale_mode mode, bool invert)
{
    uint8_t pot;
    switch (mode) {
    case MODE_DIVIDER_100K:
        pot = adc_to_pot_divider(adc, DIVIDER_100K_OHM);
        break;
    case MODE_LINEAR_3WIRE:
        pot = adc_to_pot_linear(adc);
        break;
    case MODE_DIVIDER_220K:
    default:
        pot = adc_to_pot_divider(adc, DIVIDER_220K_OHM);
        break;
    }
    return invert ? (uint8_t)(POKEY_MAX - pot) : pot;
}

static uint16_t read_adc_channel_burst(uint channel)
{
    adc_select_input(channel);
    /* Allow S&H capacitance to settle on high-impedance (220 kOhm / 1 MOhm)
     * dual-port breadboard paddle lines before sampling. */
    sleep_us(ADC_SETTLE_US);
    for (uint d = 0; d < ADC_DISCARD_SAMPLES; d++) {
        (void)adc_read();
    }

    uint32_t sum = 0;
    for (uint i = 0; i < BURST_SAMPLES; i++) {
        sum += adc_read();
    }
    return (uint16_t)((sum + (BURST_SAMPLES / 2u)) / BURST_SAMPLES);
}

static void update_status_led(enum paddle_scale_mode mode, bool active)
{
    uint8_t level = active ? 24u : 6u;
    switch (mode) {
    case MODE_DIVIDER_100K:
        ws2812_set_rgb(0u, level, level); /* Cyan */
        break;
    case MODE_LINEAR_3WIRE:
        ws2812_set_rgb(0u, 0u, level); /* Blue */
        break;
    case MODE_DIVIDER_220K:
    default:
        ws2812_set_rgb(0u, level, 0u); /* Green */
        break;
    }
}

static void print_usb_help(void)
{
    printf("\r\nBMA800XL Waveshare RP2040-Zero Dual-Port 4-Paddle Bridge (UART0 -> RPi5 UART3 @ %u baud)\r\n",
           (unsigned)PADDLE_UART_BAUD);
    printf("Port 1: POT0=GP26 (J1 Pin 9), POT1=GP27 (J1 Pin 5) | Port 2: POT2=GP28 (J2 Pin 9), POT3=GP29 (J2 Pin 5)\r\n");
    printf("Commands: [1] 220k divider  [2] 100k divider  [3] 3-wire linear\r\n");
    printf("          [i] toggle invert [r] use jumpers   [m] toggle monitor  [h] help\r\n");
}

int main(void)
{
    stdio_init_all();

    /* Configure UART0 on GP0 (TX) and GP1 (RX) at 921,600 baud, 8N1. */
    uart_init(PADDLE_UART, PADDLE_UART_BAUD);
    gpio_set_function(PADDLE_UART_TX_PIN, GPIO_FUNC_UART);
    gpio_set_function(PADDLE_UART_RX_PIN, GPIO_FUNC_UART);
    uart_set_format(PADDLE_UART, 8, 1, UART_PARITY_NONE);
    uart_set_fifo_enabled(PADDLE_UART, true);

    /* Configure optional mode jumper inputs. */
    init_jumper_pin(PIN_MODE_100K);
    init_jumper_pin(PIN_MODE_LINEAR);
    init_jumper_pin(PIN_MODE_INVERT);

    /* Initialize onboard WS2812B LED on GP16. */
    init_status_led();

    /* Initialize all 4 ADC inputs (GP26..GP29 -> ADC0..ADC3). */
    adc_init();
    for (uint ch = 0; ch < NUM_PADDLES; ch++) {
        adc_gpio_init(ADC_FIRST_GPIO + ch);
    }

    /* Prime rolling average buffers with initial hardware readings. */
    uint16_t ring[NUM_PADDLES][RING_LEN];
    uint32_t ring_sum[NUM_PADDLES];
    int32_t latched_adc[NUM_PADDLES];
    uint8_t prev_pot[NUM_PADDLES];

    for (uint ch = 0; ch < NUM_PADDLES; ch++) {
        uint16_t initial = read_adc_channel_burst(ch);
        ring_sum[ch] = 0;
        for (uint j = 0; j < RING_LEN; j++) {
            ring[ch][j] = initial;
            ring_sum[ch] += initial;
        }
        latched_adc[ch] = (int32_t)initial;
        prev_pot[ch] = POKEY_MAX;
    }

    bool override_mode = false;
    enum paddle_scale_mode manual_mode = MODE_DIVIDER_220K;
    bool override_invert = false;
    bool manual_invert = false;
    bool usb_monitor = true;
    bool usb_was_connected = false;

    uint ring_idx = 0;
    uint activity_ticks = 0;
    uint tick_count = 0;
    absolute_time_t next_tick = make_timeout_time_us(FRAME_PERIOD_US);

    for (;;) {
        enum paddle_scale_mode mode = override_mode ? manual_mode : read_jumper_mode();
        bool invert = override_invert ? manual_invert : read_jumper_invert();

        uint8_t frame[6];
        frame[0] = 0xAAu;
        frame[1] = 0x55u;

        bool moved = false;
        for (uint ch = 0; ch < NUM_PADDLES; ch++) {
            uint16_t sample = read_adc_channel_burst(ch);
            ring_sum[ch] -= ring[ch][ring_idx];
            ring[ch][ring_idx] = sample;
            ring_sum[ch] += sample;

            int32_t avg = (int32_t)((ring_sum[ch] + (RING_LEN / 2u)) / RING_LEN);
            if (avg == 0 || avg >= 4095 || abs(avg - latched_adc[ch]) >= ADC_HYSTERESIS) {
                latched_adc[ch] = avg;
            }

            uint8_t pot = scale_adc_to_pot((uint32_t)latched_adc[ch], mode, invert);
            frame[2u + ch] = pot;
            if (pot != prev_pot[ch]) {
                prev_pot[ch] = pot;
                moved = true;
            }
        }
        ring_idx = (ring_idx + 1u) % RING_LEN;

        /* Stream 6-byte binary frame to Raspberry Pi 5 over UART0. */
        uart_write_blocking(PADDLE_UART, frame, sizeof(frame));

        if (moved) {
            activity_ticks = 120u;
        } else if (activity_ticks > 0u) {
            activity_ticks--;
        }

        /* Update WS2812 status LED at ~20 Hz to keep bus overhead negligible. */
        tick_count++;
        if ((tick_count % 50u) == 0u) {
            update_status_led(mode, activity_ticks > 0u);
        }

        /* Optional non-blocking USB-C diagnostic console when plugged into a PC. */
        bool usb_connected = stdio_usb_connected();
        if (usb_connected) {
            if (!usb_was_connected) {
                usb_was_connected = true;
                print_usb_help();
            }
            int c = getchar_timeout_us(0);
            if (c != PICO_ERROR_TIMEOUT) {
                switch (c) {
                case '1':
                    override_mode = true;
                    manual_mode = MODE_DIVIDER_220K;
                    printf("\r\nMode -> %s\r\n", mode_name(manual_mode));
                    break;
                case '2':
                    override_mode = true;
                    manual_mode = MODE_DIVIDER_100K;
                    printf("\r\nMode -> %s\r\n", mode_name(manual_mode));
                    break;
                case '3':
                    override_mode = true;
                    manual_mode = MODE_LINEAR_3WIRE;
                    printf("\r\nMode -> %s\r\n", mode_name(manual_mode));
                    break;
                case 'i':
                case 'I':
                    override_invert = true;
                    manual_invert = !invert;
                    printf("\r\nInvert -> %s\r\n", manual_invert ? "ON" : "OFF");
                    break;
                case 'r':
                case 'R':
                    override_mode = false;
                    override_invert = false;
                    printf("\r\nFollowing hardware jumper pins (GP2/GP3/GP4)\r\n");
                    break;
                case 'm':
                case 'M':
                    usb_monitor = !usb_monitor;
                    printf("\r\nLive monitor -> %s\r\n", usb_monitor ? "ON" : "OFF");
                    break;
                case 'h':
                case 'H':
                case '?':
                    print_usb_help();
                    break;
                default:
                    break;
                }
            }
            if (usb_monitor && (tick_count % 200u) == 0u) {
                printf("POT[%3u %3u | %3u %3u]  ADC[%4ld %4ld | %4ld %4ld]  (%s%s)\r\n",
                       frame[2], frame[3], frame[4], frame[5],
                       (long)latched_adc[0], (long)latched_adc[1],
                       (long)latched_adc[2], (long)latched_adc[3],
                       mode_name(mode), invert ? ", inv" : "");
            }
        } else {
            usb_was_connected = false;
        }

        sleep_until(next_tick);
        next_tick = delayed_by_us(next_tick, FRAME_PERIOD_US);
        /* Catch up cleanly if sleep_until ever overran. */
        if (absolute_time_diff_us(get_absolute_time(), next_tick) < 0) {
            next_tick = make_timeout_time_us(FRAME_PERIOD_US);
        }
    }
}
