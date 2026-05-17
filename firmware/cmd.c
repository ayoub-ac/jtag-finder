// SPDX-License-Identifier: MIT
//
// Line-based command parser. Each command is `\r`-terminated.
//
// Commands:
//   PINS <n>            set number of active scan pins (1..8). Default 4.
//   SCAN JTAG           try every (TCK,TMS,TDI,TDO) permutation of scan pins.
//   SCAN SWD            try every (SWCLK,SWDIO) ordered pair.
//   SCAN ALL            both, JTAG first.
//   TRY JTAG a b c d    try a single (tck,tms,tdi,tdo) order (zero-indexed
//                       into scan pin list).
//   TRY SWD c d         try a single (swclk,swdio) pair.
//   V                   firmware version.

#include "finder.h"

// Active scan pin list. Default: PB0..PB3 (4 pins).
static const pin_t SCAN_PINS_FULL[MAX_SCAN_PINS] = {
    PIN(1, 0), PIN(1, 1), PIN(1, 2), PIN(1, 3),
    PIN(1, 4), PIN(1, 5), PIN(1, 6), PIN(1, 7),
};
static int g_n_pins = 4;

#define LINE_MAX 48
static char g_line[LINE_MAX];
static int  g_n = 0;

static void put_pin_label(int idx) {
    pin_t p = SCAN_PINS_FULL[idx];
    char port = 'A' + PIN_PORT(p);
    int  n    = PIN_NUM(p);
    uart_putc('P'); uart_putc(port);
    if (n >= 10) { uart_putc('0' + n/10); uart_putc('0' + n%10); }
    else { uart_putc('0' + n); }
}

static void emit_jtag_hit(uint32_t code, int a, int b, int c, int d) {
    uart_puts("JTAG TCK=");
    put_pin_label(a);
    uart_puts(" TMS=");
    put_pin_label(b);
    uart_puts(" TDI=");
    put_pin_label(c);
    uart_puts(" TDO=");
    put_pin_label(d);
    uart_puts(" IDCODE=");
    uart_put_u32_hex(code);
    uart_puts(" MFG=");
    const char *name = jedec_name((code >> 1) & 0x7FFu);
    uart_puts(name ? name : "?");
    uart_puts("\r\n");
}

static void emit_swd_hit(uint32_t dpidr, int c, int d) {
    uart_puts("SWD  SWCLK=");
    put_pin_label(c);
    uart_puts(" SWDIO=");
    put_pin_label(d);
    uart_puts(" DPIDR=");
    uart_put_u32_hex(dpidr);
    uart_puts(" MFG=");
    const char *name = jedec_name((dpidr >> 1) & 0x7FFu);
    uart_puts(name ? name : "?");
    uart_puts("\r\n");
}

static void scan_jtag(void) {
    int hits = 0;
    for (int a = 0; a < g_n_pins; a++)
    for (int b = 0; b < g_n_pins; b++) {
        if (a == b) continue;
        for (int c = 0; c < g_n_pins; c++) {
            if (c == a || c == b) continue;
            for (int d = 0; d < g_n_pins; d++) {
                if (d == a || d == b || d == c) continue;
                uint32_t code;
                if (jtag_try(SCAN_PINS_FULL[a], SCAN_PINS_FULL[b],
                             SCAN_PINS_FULL[c], SCAN_PINS_FULL[d], &code)) {
                    emit_jtag_hit(code, a, b, c, d);
                    hits++;
                }
            }
        }
    }
    uart_puts("JTAG_DONE hits="); uart_putc('0' + (hits & 0xF)); uart_puts("\r\n");
}

static void scan_swd(void) {
    int hits = 0;
    for (int c = 0; c < g_n_pins; c++)
    for (int d = 0; d < g_n_pins; d++) {
        if (c == d) continue;
        uint32_t dpidr;
        if (swd_try(SCAN_PINS_FULL[c], SCAN_PINS_FULL[d], &dpidr)) {
            emit_swd_hit(dpidr, c, d);
            hits++;
        }
    }
    uart_puts("SWD_DONE hits="); uart_putc('0' + (hits & 0xF)); uart_puts("\r\n");
}

static int parse_int(const char **pp, int *out) {
    const char *p = *pp;
    while (*p == ' ') p++;
    if (!*p) return -1;
    int v = 0, any = 0;
    while (*p >= '0' && *p <= '9') { v = v * 10 + (*p - '0'); p++; any = 1; }
    if (!any) return -1;
    *out = v;
    *pp = p;
    return 0;
}

static int starts_with(const char *s, const char *prefix) {
    while (*prefix) { if (*s++ != *prefix++) return 0; }
    return 1;
}

static void process_line(void) {
    g_line[g_n] = 0;
    const char *p = g_line;
    while (*p == ' ') p++;

    if (*p == 'V' && (p[1] == 0 || p[1] == ' ' || p[1] == '\r' || p[1] == '\n')) {
        uart_puts("V jtag-finder 0100\r\n");
    } else if (starts_with(p, "VALIDATE")) {
        // VALIDATE IDCODE <hex>  or  VALIDATE DPIDR <hex>
        // Lets host-side tests verify pattern matcher without real target.
        p += 8;
        int is_dpidr = 0;
        while (*p == ' ') p++;
        if (starts_with(p, "DPIDR"))  { is_dpidr = 1; p += 5; }
        else if (starts_with(p, "IDCODE")) { p += 6; }
        else { uart_puts("ERR validate\r\n"); return; }
        while (*p == ' ') p++;
        if (*p == '0' && (p[1] == 'x' || p[1] == 'X')) p += 2;
        if (!*p) { uart_puts("ERR validate\r\n"); return; }
        uint32_t v = 0;
        int any = 0;
        while (*p) {
            int d;
            char c = *p++;
            if      (c >= '0' && c <= '9') d = c - '0';
            else if (c >= 'a' && c <= 'f') d = c - 'a' + 10;
            else if (c >= 'A' && c <= 'F') d = c - 'A' + 10;
            else if (c == ' ' || c == '\t') break;
            else { uart_puts("ERR validate\r\n"); return; }
            v = (v << 4) | (uint32_t)d;
            any = 1;
        }
        if (!any) { uart_puts("ERR validate\r\n"); return; }
        const char *name = jedec_name((v >> 1) & 0x7FFu);
        int valid = (v & 1u) && v != 0xFFFFFFFFu && v != 0u && name != 0;
        uart_puts(valid ? "MATCH " : "NO    ");
        uart_put_u32_hex(v);
        if (valid) { uart_puts(" "); uart_puts(name); }
        uart_puts(is_dpidr ? " DPIDR\r\n" : " IDCODE\r\n");
    } else if (starts_with(p, "PINS")) {
        p += 4;
        int n;
        if (parse_int(&p, &n) == 0 && n >= 1 && n <= MAX_SCAN_PINS) {
            g_n_pins = n;
            uart_puts("OK pins="); uart_putc('0' + n); uart_puts("\r\n");
        } else {
            uart_puts("ERR pins\r\n");
        }
    } else if (starts_with(p, "SCAN JTAG")) {
        scan_jtag();
    } else if (starts_with(p, "SCAN SWD")) {
        scan_swd();
    } else if (starts_with(p, "SCAN ALL")) {
        scan_jtag(); scan_swd();
    } else if (starts_with(p, "TRY JTAG")) {
        p += 8;
        int a, b, c, d;
        if (parse_int(&p, &a) || parse_int(&p, &b) ||
            parse_int(&p, &c) || parse_int(&p, &d)) {
            uart_puts("ERR try\r\n"); return;
        }
        if (a >= g_n_pins || b >= g_n_pins || c >= g_n_pins || d >= g_n_pins ||
            a == b || a == c || a == d || b == c || b == d || c == d) {
            uart_puts("ERR pins\r\n"); return;
        }
        uint32_t code;
        int ok = jtag_try(SCAN_PINS_FULL[a], SCAN_PINS_FULL[b],
                          SCAN_PINS_FULL[c], SCAN_PINS_FULL[d], &code);
        uart_puts(ok ? "MATCH " : "NO    ");
        uart_put_u32_hex(code);
        uart_puts("\r\n");
    } else if (starts_with(p, "TRY SWD")) {
        p += 7;
        int c, d;
        if (parse_int(&p, &c) || parse_int(&p, &d)) {
            uart_puts("ERR try\r\n"); return;
        }
        if (c >= g_n_pins || d >= g_n_pins || c == d) {
            uart_puts("ERR pins\r\n"); return;
        }
        uint32_t dpidr;
        int ok = swd_try(SCAN_PINS_FULL[c], SCAN_PINS_FULL[d], &dpidr);
        uart_puts(ok ? "MATCH " : "NO    ");
        uart_put_u32_hex(dpidr);
        uart_puts("\r\n");
    } else if (starts_with(p, "FAKE START")) {
        p += 10;
        uint32_t code = 0x4BA00477u;
        while (*p == ' ') p++;
        if (*p == '0' && (p[1] == 'x' || p[1] == 'X')) p += 2;
        if (*p) {
            uint32_t v = 0; int any = 0;
            while (*p) {
                int d; char c = *p++;
                if      (c >= '0' && c <= '9') d = c - '0';
                else if (c >= 'a' && c <= 'f') d = c - 'a' + 10;
                else if (c >= 'A' && c <= 'F') d = c - 'A' + 10;
                else break;
                v = (v << 4) | (uint32_t)d; any = 1;
            }
            if (any) code = v;
        }
        fake_start(code);
        uart_puts("FAKE_STARTED idcode=");
        uart_put_u32_hex(code);
        uart_puts("\r\n");
    } else if (starts_with(p, "FAKE STOP")) {
        fake_stop();
        uart_puts("FAKE_STOPPED\r\n");
    } else if (*p) {
        uart_puts("ERR unknown\r\n");
    }
}

void cmd_feed_char(char c) {
    if (c == '\r' || c == '\n') {
        if (g_n > 0) process_line();
        g_n = 0;
    } else if (g_n < LINE_MAX - 1) {
        g_line[g_n++] = c;
    } else {
        g_n = 0;
        uart_puts("ERR overflow\r\n");
    }
}
