// SPDX-License-Identifier: MIT
//
// Internal fake JTAG TAP, used for self-test. Observes TCK/TMS/TDI on
// PA8/PA9/PA10 and shifts an IDCODE out of TDO on PA11 in response.
//
// Implementation: EXTI line 8 (PA8) fires on rising TCK; the handler
// reads TMS, advances the TAP state machine, and updates TDO. The
// finder logic (running on PB0..PB3) drives those pins and reads back
// TDO; jumpering PA8..PA11 to PB0..PB3 turns the same MCU into both
// scanner and target.

#include "finder.h"

#define SYSCFG_BASE   0x40010000u
#define SYSCFG_EXTICR3 (*(volatile uint32_t *)(SYSCFG_BASE + 0x10))
#define RCC_APB2ENR    (*(volatile uint32_t *)(0x40021000u + 0x60))

#define EXTI_BASE      0x40010400u
#define EXTI_IMR1      (*(volatile uint32_t *)(EXTI_BASE + 0x00))
#define EXTI_RTSR1     (*(volatile uint32_t *)(EXTI_BASE + 0x08))
#define EXTI_FTSR1     (*(volatile uint32_t *)(EXTI_BASE + 0x0C))
#define EXTI_PR1       (*(volatile uint32_t *)(EXTI_BASE + 0x14))

#define NVIC_ISER0     (*(volatile uint32_t *)0xE000E100)
#define NVIC_ICER0     (*(volatile uint32_t *)0xE000E180)

#define IRQ_EXTI9_5    23

static const pin_t TCK_PIN = PIN(0, 8);
static const pin_t TMS_PIN = PIN(0, 9);
static const pin_t TDI_PIN = PIN(0, 10);
static const pin_t TDO_PIN = PIN(0, 11);

// TAP states (IEEE 1149.1)
#define TLR        0
#define RTI        1
#define SEL_DR     2
#define CAP_DR     3
#define SHIFT_DR   4
#define EXIT1_DR   5
#define PAUSE_DR   6
#define EXIT2_DR   7
#define UPDATE_DR  8
#define SEL_IR     9
#define CAP_IR    10
#define SHIFT_IR  11
#define EXIT1_IR  12
#define PAUSE_IR  13
#define EXIT2_IR  14
#define UPDATE_IR 15

static const uint8_t NEXT[16][2] = {
    /* TLR       */ { RTI,       TLR       },
    /* RTI       */ { RTI,       SEL_DR    },
    /* SEL_DR    */ { CAP_DR,    SEL_IR    },
    /* CAP_DR    */ { SHIFT_DR,  EXIT1_DR  },
    /* SHIFT_DR  */ { SHIFT_DR,  EXIT1_DR  },
    /* EXIT1_DR  */ { PAUSE_DR,  UPDATE_DR },
    /* PAUSE_DR  */ { PAUSE_DR,  EXIT2_DR  },
    /* EXIT2_DR  */ { SHIFT_DR,  UPDATE_DR },
    /* UPDATE_DR */ { RTI,       SEL_DR    },
    /* SEL_IR    */ { CAP_IR,    TLR       },
    /* CAP_IR    */ { SHIFT_IR,  EXIT1_IR  },
    /* SHIFT_IR  */ { SHIFT_IR,  EXIT1_IR  },
    /* EXIT1_IR  */ { PAUSE_IR,  UPDATE_IR },
    /* PAUSE_IR  */ { PAUSE_IR,  EXIT2_IR  },
    /* EXIT2_IR  */ { SHIFT_IR,  UPDATE_IR },
    /* UPDATE_IR */ { RTI,       SEL_DR    },
};

static volatile uint8_t  g_state = TLR;
static volatile uint32_t g_idcode = 0x4BA00477u;   // ARM Cortex-M default
static volatile uint32_t g_dr = 0;
static volatile int      g_active = 0;

void EXTI9_5_IRQHandler(void) {
    // Clear pending bit for line 8 (write 1)
    if (EXTI_PR1 & (1u << 8)) {
        EXTI_PR1 = (1u << 8);
    }
    if (!g_active) return;

    int tms = pin_read(TMS_PIN);
    uint8_t prev = g_state;
    g_state = NEXT[g_state][tms];

    if (g_state == CAP_DR) {
        // Load IDCODE into DR shift register
        g_dr = g_idcode;
    } else if (g_state == SHIFT_DR) {
        if (prev == CAP_DR || prev == EXIT2_DR) {
            // First clock in Shift-DR shifts the LSB out
            pin_write(TDO_PIN, g_dr & 1u);
        } else {
            // Subsequent clocks: shift then output next bit
            g_dr >>= 1;
            pin_write(TDO_PIN, g_dr & 1u);
        }
    } else if (g_state == TLR) {
        g_dr = 0;
    }
}

void fake_set_idcode(uint32_t v) { g_idcode = v; }

void fake_start(uint32_t idcode) {
    g_idcode = idcode;
    g_state = TLR;
    g_dr = 0;

    RCC_APB2ENR |= (1u << 0);   // SYSCFG clock

    pin_mode_input(TCK_PIN, 0);
    pin_mode_input(TMS_PIN, 1);     // pull-up so undriven TMS = 1 (TLR)
    pin_mode_input(TDI_PIN, 1);
    pin_mode_output(TDO_PIN);
    pin_write(TDO_PIN, 0);

    // EXTI line 8 → port A (PA8). EXTICR3 controls lines 8..11; bits [3:0]
    // select port for line 8 (0=PA, 1=PB, ...).
    SYSCFG_EXTICR3 = (SYSCFG_EXTICR3 & ~0xFu) | 0u;

    EXTI_RTSR1 |= (1u << 8);    // rising edge trigger
    EXTI_FTSR1 &= ~(1u << 8);
    EXTI_IMR1  |= (1u << 8);    // unmask
    EXTI_PR1   = (1u << 8);     // clear any pending

    NVIC_ISER0 = (1u << IRQ_EXTI9_5);

    g_active = 1;
}

void fake_stop(void) {
    g_active = 0;
    EXTI_IMR1 &= ~(1u << 8);
    NVIC_ICER0 = (1u << IRQ_EXTI9_5);
    pin_mode_input(TDO_PIN, 0);   // release TDO line
}
