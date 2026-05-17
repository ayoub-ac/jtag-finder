// SPDX-License-Identifier: MIT
//
// Bit-banged JTAG IDCODE probe. Tries one ordered (TCK, TMS, TDI, TDO) pin
// tuple, drives TAP into Test-Logic-Reset, then Shift-DR, clocks 32 bits
// out of TDO. Returns 1 if the 32 bits look like a valid IDCODE.

#include "finder.h"

static void delay(void) {
    for (volatile int i = 0; i < 5; i++) __asm__ volatile("nop");
}

static void clock_pulse(pin_t tck) {
    pin_write(tck, 0);
    delay();
    pin_write(tck, 1);
    delay();
}

// Send a single TMS/TDI bit, sampled on the rising TCK edge.
static int shift_bit(pin_t tck, pin_t tms, pin_t tdi, pin_t tdo,
                     int tms_val, int tdi_val) {
    pin_write(tms, tms_val);
    pin_write(tdi, tdi_val);
    pin_write(tck, 0);
    delay();
    pin_write(tck, 1);
    delay();
    return pin_read(tdo);
}

// IDCODE has bit 0 = 1 and a recognised JEDEC manufacturer byte
static int looks_like_idcode(uint32_t v) {
    if ((v & 1u) != 1u) return 0;
    if (v == 0xFFFFFFFFu || v == 0x00000000u) return 0;
    uint32_t mfg = (v >> 1) & 0x7FFu;
    return jedec_name(mfg) != 0;
}

int jtag_try(pin_t tck, pin_t tms, pin_t tdi, pin_t tdo, uint32_t *out_idcode) {
    pin_mode_output(tck);
    pin_mode_output(tms);
    pin_mode_output(tdi);
    pin_mode_input (tdo, 1);

    pin_write(tck, 1);
    pin_write(tms, 1);
    pin_write(tdi, 0);

    // Test-Logic-Reset: hold TMS=1 for 5+ TCK cycles
    for (int i = 0; i < 6; i++) clock_pulse(tck);

    // Run-Test/Idle
    shift_bit(tck, tms, tdi, tdo, 0, 0);
    // Select-DR-Scan
    shift_bit(tck, tms, tdi, tdo, 1, 0);
    // Capture-DR
    shift_bit(tck, tms, tdi, tdo, 0, 0);
    // Shift-DR
    shift_bit(tck, tms, tdi, tdo, 0, 0);

    // Shift 32 bits out of TDO, LSB first (IDCODE LSB comes first)
    uint32_t idcode = 0;
    for (int i = 0; i < 32; i++) {
        int bit = shift_bit(tck, tms, tdi, tdo, 0, 0);
        idcode |= ((uint32_t)bit) << i;
    }

    // Return TAP to TLR for cleanliness
    for (int i = 0; i < 5; i++) shift_bit(tck, tms, tdi, tdo, 1, 0);

    if (out_idcode) *out_idcode = idcode;
    return looks_like_idcode(idcode);
}
