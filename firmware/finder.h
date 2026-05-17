// SPDX-License-Identifier: MIT
#ifndef FINDER_H
#define FINDER_H

#include <stdint.h>
#include <stddef.h>

#define RCC_BASE        0x40021000u
#define RCC_AHB2ENR     (*(volatile uint32_t *)(RCC_BASE + 0x4C))
#define RCC_APB1ENR1    (*(volatile uint32_t *)(RCC_BASE + 0x58))

#define GPIOA_BASE      0x48000000u
#define GPIOB_BASE      0x48000400u
#define GPIO_MODER(b)   (*(volatile uint32_t *)((b) + 0x00))
#define GPIO_OTYPER(b)  (*(volatile uint32_t *)((b) + 0x04))
#define GPIO_OSPEEDR(b) (*(volatile uint32_t *)((b) + 0x08))
#define GPIO_PUPDR(b)   (*(volatile uint32_t *)((b) + 0x0C))
#define GPIO_IDR(b)     (*(volatile uint32_t *)((b) + 0x10))
#define GPIO_ODR(b)     (*(volatile uint32_t *)((b) + 0x14))
#define GPIO_BSRR(b)    (*(volatile uint32_t *)((b) + 0x18))
#define GPIO_AFRL(b)    (*(volatile uint32_t *)((b) + 0x20))
#define GPIO_AFRH(b)    (*(volatile uint32_t *)((b) + 0x24))

#define USART2_BASE     0x40004400u
#define USART2_CR1      (*(volatile uint32_t *)(USART2_BASE + 0x00))
#define USART2_BRR      (*(volatile uint32_t *)(USART2_BASE + 0x0C))
#define USART2_ISR      (*(volatile uint32_t *)(USART2_BASE + 0x1C))
#define USART2_ICR      (*(volatile uint32_t *)(USART2_BASE + 0x20))
#define USART2_RDR      (*(volatile uint32_t *)(USART2_BASE + 0x24))
#define USART2_TDR      (*(volatile uint32_t *)(USART2_BASE + 0x28))

#define USART_CR1_UE     (1u << 0)
#define USART_CR1_RE     (1u << 2)
#define USART_CR1_TE     (1u << 3)
#define USART_ISR_RXNE   (1u << 5)
#define USART_ISR_TXE    (1u << 7)
#define USART_ICR_ORECF  (1u << 3)

#define SYSTICK_CTRL    (*(volatile uint32_t *)0xE000E010)
#define SYSTICK_LOAD    (*(volatile uint32_t *)0xE000E014)
#define SYSTICK_VAL     (*(volatile uint32_t *)0xE000E018)

// Pin abstraction: encodes (port, pin) in a single byte. Port: 0=A, 1=B. Pin: 0..15.
typedef uint8_t pin_t;
#define PIN(port, n)    ((pin_t)(((port) << 4) | (n)))
#define PIN_PORT(p)     (((p) >> 4) & 0xFu)
#define PIN_NUM(p)      ((p) & 0xFu)

#define MAX_SCAN_PINS   8

extern volatile uint32_t g_ms;

void board_init(void);
void uart_init(void);
void uart_putc(char c);
void uart_puts(const char *s);
void uart_put_u32_hex(uint32_t v);
int  uart_rx_ready(void);
int  uart_getc_nonblock(char *out);

uint32_t base_of(pin_t p);
void pin_mode_input(pin_t p, int pullup);
void pin_mode_output(pin_t p);
void pin_write(pin_t p, int v);
int  pin_read(pin_t p);

// Lookup table: JEDEC manufacturer ID -> name (or NULL).
const char *jedec_name(uint32_t mfg_id);

// JTAG/SWD scan API
typedef struct {
    int      found;
    uint32_t idcode;
    int      tck, tms, tdi, tdo;   // indices into scan-pin list
} jtag_match_t;

typedef struct {
    int      found;
    uint32_t dpidr;
    int      swclk, swdio;
} swd_match_t;

int jtag_try(pin_t tck, pin_t tms, pin_t tdi, pin_t tdo, uint32_t *out_idcode);
int swd_try (pin_t swclk, pin_t swdio, uint32_t *out_dpidr);

// Fake TAP target. Drives a valid IDCODE response on PA11 (TDO_OUT) while
// observing TCK on PA8, TMS on PA9, TDI on PA10. Used for self-test by
// jumpering PA8..PA11 to the scan pins PB0..PB3.
void fake_start(uint32_t idcode);
void fake_stop(void);
void fake_set_idcode(uint32_t v);

// SLCMD parser
void cmd_feed_char(char c);

#endif
