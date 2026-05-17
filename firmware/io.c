// SPDX-License-Identifier: MIT
//
// Pin abstraction: every pin_t encodes (port, pin) and gets configured
// on demand. Slow bit-banged GPIO is fine for the kHz speeds we need.

#include "finder.h"

uint32_t base_of(pin_t p) {
    return (PIN_PORT(p) == 0) ? GPIOA_BASE : GPIOB_BASE;
}

void pin_mode_input(pin_t p, int pullup) {
    uint32_t base = base_of(p);
    uint32_t n = PIN_NUM(p);
    GPIO_MODER(base) = (GPIO_MODER(base) & ~(3u << (n * 2))) | (0u << (n * 2));
    GPIO_PUPDR(base) = (GPIO_PUPDR(base) & ~(3u << (n * 2))) |
                       (pullup ? (1u << (n * 2)) : 0u);
}

void pin_mode_output(pin_t p) {
    uint32_t base = base_of(p);
    uint32_t n = PIN_NUM(p);
    GPIO_MODER(base) = (GPIO_MODER(base) & ~(3u << (n * 2))) | (1u << (n * 2));
    GPIO_OTYPER(base) &= ~(1u << n);          // push-pull
    GPIO_OSPEEDR(base) |= (3u << (n * 2));    // high speed
}

void pin_write(pin_t p, int v) {
    uint32_t base = base_of(p);
    uint32_t n = PIN_NUM(p);
    GPIO_BSRR(base) = v ? (1u << n) : (1u << (n + 16));
}

int pin_read(pin_t p) {
    uint32_t base = base_of(p);
    uint32_t n = PIN_NUM(p);
    return (GPIO_IDR(base) >> n) & 1u;
}
