// SPDX-License-Identifier: MIT
//
// Bit-banged SWD DPIDR probe. Two pins: SWCLK output, SWDIO bidirectional.

#include "finder.h"

static void delay(void) {
    for (volatile int i = 0; i < 5; i++) __asm__ volatile("nop");
}

static void clk_tick(pin_t swclk) {
    pin_write(swclk, 0);
    delay();
    pin_write(swclk, 1);
    delay();
}

// Drive one bit on SWDIO, then clock SWCLK. SWDIO must be in output mode.
static void swd_write_bit(pin_t swclk, pin_t swdio, int v) {
    pin_write(swdio, v);
    pin_write(swclk, 0);
    delay();
    pin_write(swclk, 1);
    delay();
}

// Sample SWDIO on rising SWCLK. SWDIO must be in input mode.
static int swd_read_bit(pin_t swclk, pin_t swdio) {
    pin_write(swclk, 0);
    delay();
    pin_write(swclk, 1);
    delay();
    return pin_read(swdio);
}

static void swd_reset(pin_t swclk, pin_t swdio) {
    pin_mode_output(swdio);
    pin_write(swdio, 1);
    for (int i = 0; i < 60; i++) clk_tick(swclk);
}

static int dpidr_valid(uint32_t v) {
    if (v == 0xFFFFFFFFu || v == 0x00000000u) return 0;
    // DPIDR bit 0 must be 1 (same IEEE 1149.1-style first-bit-set)
    if ((v & 1u) != 1u) return 0;
    // Designer field is bits [11:1]; check JEDEC byte
    uint32_t designer = (v >> 1) & 0x7FFu;
    return jedec_name(designer) != 0;
}

int swd_try(pin_t swclk, pin_t swdio, uint32_t *out_dpidr) {
    pin_mode_output(swclk);
    pin_write(swclk, 1);

    // 1. JTAG-to-SWD selection
    swd_reset(swclk, swdio);
    pin_mode_output(swdio);
    // Send 16-bit switching sequence 0xE79E, LSB first
    uint16_t seq = 0xE79Eu;
    for (int i = 0; i < 16; i++) {
        swd_write_bit(swclk, swdio, (seq >> i) & 1);
    }
    // 2. Line reset again
    swd_reset(swclk, swdio);
    // Idle cycles
    pin_mode_output(swdio);
    for (int i = 0; i < 4; i++) swd_write_bit(swclk, swdio, 0);

    // 3. Request DPIDR read: 8 bits LSB-first
    //    start=1 APnDP=0 RnW=1 A[2:3]=00 parity=1 stop=0 park=1 -> 0xA5
    uint8_t req = 0xA5u;
    for (int i = 0; i < 8; i++) {
        swd_write_bit(swclk, swdio, (req >> i) & 1);
    }

    // 4. Turnaround
    pin_mode_input(swdio, 1);
    clk_tick(swclk);

    // 5. 3-bit ACK
    int a0 = swd_read_bit(swclk, swdio);
    int a1 = swd_read_bit(swclk, swdio);
    int a2 = swd_read_bit(swclk, swdio);
    int ack = a0 | (a1 << 1) | (a2 << 2);
    if (ack != 0b001) {
        if (out_dpidr) *out_dpidr = (uint32_t)ack;
        // Send some idle clocks to release the line
        pin_mode_output(swdio);
        pin_write(swdio, 0);
        for (int i = 0; i < 8; i++) clk_tick(swclk);
        return 0;
    }

    // 6. 32 data bits + parity
    uint32_t v = 0;
    for (int i = 0; i < 32; i++) {
        v |= ((uint32_t)swd_read_bit(swclk, swdio)) << i;
    }
    (void)swd_read_bit(swclk, swdio); // parity (ignored for now)

    // Turnaround back, idle
    clk_tick(swclk);
    pin_mode_output(swdio);
    pin_write(swdio, 0);
    for (int i = 0; i < 8; i++) clk_tick(swclk);

    if (out_dpidr) *out_dpidr = v;
    return dpidr_valid(v);
}
