# jtag-finder design

Open-source firmware that turns an STM32G431RB Nucleo into a JTAG/SWD pinout
discoverer — equivalent in scope to Joe Grand's JTAGulator (€199) but free.

## Goal

Given N unknown PCB pads, find any combinations that are valid JTAG (TCK / TMS
/ TDI / TDO / nTRST optional) or SWD (SWCLK / SWDIO) signals, and report the
IDCODE / DPIDR of the device behind them.

## Use case

PCB reverse engineering, IoT security research, retro hardware repair. The
target board exposes a row of unlabelled pads; the user wires them to N input
pins on the Nucleo and runs `SCAN`. The firmware tries every permutation,
applies the relevant protocol reset, and reads back any IDCODE that matches a
known JEDEC manufacturer pattern.

## Pin assignment

- Scan inputs: PB0..PB7 (8 channels). User picks N pins on target, wires
  Nucleo PB0..PBn-1 to them. Nucleo GND to target GND.
- Reset output (optional): PA10. Active-low pulse to reset the target before
  each scan attempt.
- UART: PA2/PA3 → ST-Link VCP (`/dev/ttyACM0`).
- Status LED: PA5 (LD2).

## Algorithms

### JTAG IDCODE scan

For each ordered tuple (TCK, TMS, TDI, TDO) of distinct pins from the scan
set:

1. Drive TMS high for 5 TCK cycles → Test-Logic-Reset state.
2. Drop TMS → Run-Test/Idle.
3. Pulse TMS to enter Select-DR-Scan → Capture-DR → Shift-DR.
4. Clock 32 bits out of TDO while holding TDI low. After TAP reset, IDCODE is
   loaded into IR by default; the data we capture is the IDCODE.
5. Validate the captured 32 bits:
   - bit 0 must be 1 (IDCODE has a leading 1).
   - bits 11:1 (manufacturer ID + continuation) must match a known JEP106
     manufacturer.
   - bits 31:28 (version) and bits 27:12 (part number) are reported but not
     validated.

### SWD DPIDR scan

For each ordered tuple (SWCLK, SWDIO) of distinct pins:

1. ≥50 SWCLK cycles with SWDIO high → reset.
2. Send JTAG-to-SWD switching sequence: 0xE79E (LSB first, 16 bits).
3. ≥50 SWCLK cycles with SWDIO high → reset again.
4. Issue SWD read request to DP register 0 (DPIDR): start=1 APnDP=0 RnW=1
   addr[2:3]=00 parity=1 stop=0 park=1 → bits 0xA5 (LSB first 8 bits).
5. Turnaround cycle, read 3-bit ACK. Expect 0b001 (OK).
6. Read 32-bit DPIDR LSB first, then parity bit. Validate.

## Output

```
SCAN
JTAG TCK=PB3 TMS=PB1 TDI=PB2 TDO=PB0 IDCODE=0x4BA00477  ARM Cortex-M
SWD  SWCLK=PB1 SWDIO=PB0          DPIDR=0x2BA01477  ARM ADIv5.2 DP
DONE
```

## Tests

- `test_jtag_state_machine.py` — verify TMS sequences put TAP into expected
  states by reading back state via fake TAP firmware loaded on a 2nd Nucleo (or
  a software TAP simulator in the firmware itself).
- `test_swd_handshake.py` — verify reset + JTAG-to-SWD + DPIDR read sequence.
- `test_permutation_scan.py` — given 4 pins, scanner tries all 24 orderings.
- `test_idcode_validation.py` — known-good IDCODEs accepted, known-bad
  rejected.
- `test_self_loopback.py` — firmware can act as a fake JTAG target on PA9..PA12
  outputs, and as a finder on PB0..PB3 inputs, with PA→PB jumpered. End-to-end
  in a single Nucleo + 4 wires.

## Limitations

- Slow (bit-banged GPIO): ~50 kbps SWD, ~10 kHz TCK. Not for production
  programming, but plenty for IDCODE/DPIDR discovery.
- 8 scan pins maximum (8! = 40320 perms; still tractable in ~1 minute).
- No real-time pull-up sensing — user must wire target Vcc to a separate pin
  if level shifting is required.
