// SPDX-License-Identifier: MIT
#include "finder.h"

volatile uint32_t g_ms = 0;
void SysTick_Handler(void) { g_ms++; }

static void systick_init(uint32_t reload) {
    SYSTICK_LOAD = reload - 1;
    SYSTICK_VAL  = 0;
    SYSTICK_CTRL = 0x7;
}

void board_init(void) {
    RCC_AHB2ENR  |= (1u << 0) | (1u << 1);    // GPIOA + GPIOB
    RCC_APB1ENR1 |= (1u << 17);                // USART2
}

int main(void) {
    board_init();
    systick_init(16000);
    uart_init();
    uart_puts("\r\njtag-finder ready (PINS 4 by default, scan pins PB0..PB3)\r\n");

    while (1) {
        char c;
        if (uart_getc_nonblock(&c)) cmd_feed_char(c);
    }
}
