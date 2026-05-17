// SPDX-License-Identifier: MIT
#include "finder.h"

#define RX_BUF_SIZE 256
static volatile uint8_t rx_buf[RX_BUF_SIZE];
static volatile uint16_t rx_head, rx_tail;

#define NVIC_ISER1 (*(volatile uint32_t *)0xE000E104)
#define USART_CR1_RXNEIE (1u << 5)

void USART2_IRQHandler(void) {
    // Clear ORE if set (bytes are still recoverable from RDR; ISR drains rapidly)
    if (USART2_ISR & (1u << 3)) USART2_ICR = USART_ICR_ORECF;
    while (USART2_ISR & USART_ISR_RXNE) {
        uint8_t b = (uint8_t)(USART2_RDR & 0xFFu);
        uint16_t next = (rx_head + 1) % RX_BUF_SIZE;
        if (next != rx_tail) {
            rx_buf[rx_head] = b;
            rx_head = next;
        }
        // else: ring full — drop. Caller is too slow.
    }
}

void uart_init(void) {
    GPIO_MODER(GPIOA_BASE) = (GPIO_MODER(GPIOA_BASE) & ~(3u << 4)) | (2u << 4);
    GPIO_MODER(GPIOA_BASE) = (GPIO_MODER(GPIOA_BASE) & ~(3u << 6)) | (2u << 6);
    GPIO_AFRL(GPIOA_BASE)  = (GPIO_AFRL(GPIOA_BASE)  & ~(0xFu << 8)) | (7u << 8);
    GPIO_AFRL(GPIOA_BASE)  = (GPIO_AFRL(GPIOA_BASE)  & ~(0xFu << 12)) | (7u << 12);
    USART2_BRR = 139;
    USART2_CR1 = USART_CR1_TE | USART_CR1_RE | USART_CR1_UE | USART_CR1_RXNEIE;

    // USART2 IRQ number = 38. NVIC ISER1 controls IRQs 32..63, bit = 38-32 = 6.
    NVIC_ISER1 = (1u << 6);
}

void uart_putc(char c) {
    while ((USART2_ISR & USART_ISR_TXE) == 0) {}
    USART2_TDR = (uint8_t)c;
}

void uart_puts(const char *s) {
    while (*s) uart_putc(*s++);
}

void uart_put_u32_hex(uint32_t v) {
    static const char H[] = "0123456789ABCDEF";
    uart_putc('0'); uart_putc('x');
    for (int i = 28; i >= 0; i -= 4) uart_putc(H[(v >> i) & 0xFu]);
}

int uart_rx_ready(void) {
    return rx_head != rx_tail;
}

int uart_getc_nonblock(char *out) {
    if (rx_head == rx_tail) return 0;
    *out = (char)rx_buf[rx_tail];
    rx_tail = (rx_tail + 1) % RX_BUF_SIZE;
    return 1;
}
