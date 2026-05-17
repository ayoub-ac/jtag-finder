// SPDX-License-Identifier: MIT
//
// JEP106 manufacturer ID -> name lookup. Used to recognise valid IDCODEs.
// IDCODE format (IEEE 1149.1):
//   [31:28] version
//   [27:12] part number
//   [11: 1] manufacturer ID (continuation × 4 bits + 7-bit JEDEC code)
//   [0]     constant 1
// The 7-bit JEDEC code we care about is in bits [11:5]; bits [4:1] are
// continuation count (0..15). For now we accept any continuation but match
// the JEDEC byte.

#include "finder.h"

typedef struct { uint8_t id; const char *name; } jedec_t;

// JEP106 7-bit codes (with parity). See JEDEC publication JEP106.
static const jedec_t TABLE[] = {
    { 0x3B, "ARM" },
    { 0x20, "STMicroelectronics" },
    { 0x15, "NXP" },
    { 0x1F, "Atmel" },
    { 0x49, "Xilinx" },
    { 0x6B, "Cypress" },
    { 0x09, "Intel" },
    { 0x40, "Microchip" },
    { 0x53, "Texas Instruments" },
    { 0x4E, "ON Semiconductor" },
    { 0x12, "Silicon Labs" },
    { 0x60, "Maxim Integrated" },
    { 0x4D, "Toshiba" },
    { 0,    0 },
};

const char *jedec_name(uint32_t mfg_id) {
    // mfg_id is the 11-bit field from IDCODE[11:1]. Per IEEE 1149.1:
    //   [6:0] = 7-bit JEDEC code (with parity bit)
    //   [10:7] = continuation count (number of preceding 0x7F bytes)
    uint8_t code = mfg_id & 0x7Fu;
    for (const jedec_t *e = TABLE; e->name; e++) {
        if (e->id == code) return e->name;
    }
    return 0;
}
