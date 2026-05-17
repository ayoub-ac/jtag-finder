#!/usr/bin/env python3
# Exhaustive VALIDATE command tests: every JEDEC entry + hex parsing edge cases.

import subprocess, sys, time, serial

PORT = "/dev/ttyACM0"
PASS = FAIL = 0


def open_uart():
    subprocess.run(["st-flash", "reset"], capture_output=True)
    time.sleep(0.5)
    s = serial.Serial(PORT, 115200, timeout=1.0)
    time.sleep(0.3)
    s.read(s.in_waiting)
    return s


def send(s, cmd, wait=0.2):
    s.write(cmd if isinstance(cmd, bytes) else cmd.encode())
    time.sleep(wait)
    return s.read(s.in_waiting)


def report(label, ok, note=""):
    global PASS, FAIL
    print(f" {'PASS' if ok else 'FAIL'}  {label}  {note}")
    if ok: PASS += 1
    else:  FAIL += 1


# Build a synthetic IDCODE with a given 7-bit JEDEC code.
# IDCODE: [11:1] = continuation(4) + code(7). For tests we use 0 continuations.
# Final value = (code << 1) | 1, then OR in version+part to make a 32-bit value.
def synthetic_idcode(jedec_code, part=0xBA00, version=0x4):
    designer = jedec_code & 0x7F      # 7-bit code, 0 continuation
    body = (version << 28) | (part << 12) | (designer << 1) | 1
    return body & 0xFFFFFFFF


def v1_each_jedec_table_entry():
    """Every entry in firmware JEDEC table must match a synthetic IDCODE."""
    table = [
        (0x3B, "ARM"),
        (0x20, "STMicroelectronics"),
        (0x15, "NXP"),
        (0x1F, "Atmel"),
        (0x49, "Xilinx"),
        (0x6B, "Cypress"),
        (0x09, "Intel"),
        (0x40, "Microchip"),
        (0x53, "Texas Instruments"),
        (0x4E, "ON Semiconductor"),
        (0x12, "Silicon Labs"),
        (0x60, "Maxim Integrated"),
        (0x4D, "Toshiba"),
    ]
    s = open_uart()
    fails = []
    for code, name in table:
        v = synthetic_idcode(code)
        r = send(s, f"VALIDATE IDCODE {v:08X}\r".encode())
        if name.encode() not in r:
            fails.append(f"code={code:#x} ({name}) -> {r!r}")
    s.close()
    report(f"V1 {len(table)} JEDEC entries", not fails, str(fails))


def v2_unknown_jedec_rejected():
    """JEDEC codes not in the table must reject."""
    s = open_uart()
    fails = []
    for code in [0x00, 0x01, 0x55, 0x77]:
        v = synthetic_idcode(code)
        r = send(s, f"VALIDATE IDCODE {v:08X}\r".encode())
        if b"NO" not in r:
            fails.append(f"code={code:#x} {r!r}")
    s.close()
    report("V2 unknown JEDEC rejected", not fails, str(fails))


def v3_bit0_zero_rejected():
    """Bit 0 = 0 invalidates IDCODE per IEEE 1149.1."""
    s = open_uart()
    fails = []
    for v in [0x4BA00476, 0x12345678, 0x00000002]:
        r = send(s, f"VALIDATE IDCODE {v:08X}\r".encode())
        if b"NO" not in r:
            fails.append(f"{v:#x} {r!r}")
    s.close()
    report("V3 bit0=0 rejected", not fails, str(fails))


def v4_all_ones_rejected():
    s = open_uart()
    r = send(s, b"VALIDATE IDCODE FFFFFFFF\r")
    s.close()
    report("V4 0xFFFFFFFF rejected", b"NO" in r, f"{r!r}")


def v5_all_zeros_rejected():
    s = open_uart()
    r = send(s, b"VALIDATE IDCODE 00000000\r")
    s.close()
    report("V5 0 rejected", b"NO" in r, f"{r!r}")


def v6_short_hex_accepted():
    """Hex shorter than 8 digits — parsed as smaller value."""
    s = open_uart()
    r = send(s, b"VALIDATE IDCODE 477\r")
    s.close()
    # 0x477 has bit 0=1, designer = (0x477 >> 1) & 0x7FF = 0x23B, JEDEC=0x3B=ARM
    report("V6 short hex 477", b"ARM" in r and b"MATCH" in r, f"{r!r}")


def v7_extremely_long_hex():
    """More than 8 hex chars — top bits shift out, lower 32 bits remain."""
    s = open_uart()
    r = send(s, b"VALIDATE IDCODE DEADBEEF4BA00477\r")
    s.close()
    # Lower 32 = 0x4BA00477 -> ARM
    report("V7 long hex truncated", b"ARM" in r, f"{r!r}")


def v8_validate_dpidr_each_entry():
    """DPIDR uses the same designer field; ARM DPIDR pattern matches."""
    s = open_uart()
    r = send(s, b"VALIDATE DPIDR 2BA01477\r")
    s.close()
    report("V8 ARM DPIDR", b"MATCH" in r and b"ARM" in r and b"DPIDR" in r, f"{r!r}")


def v9_dpidr_vs_idcode_label():
    """VALIDATE IDCODE and VALIDATE DPIDR for the same value emit different
    trailing labels."""
    s = open_uart()
    a = send(s, b"VALIDATE IDCODE 4BA00477\r")
    b = send(s, b"VALIDATE DPIDR  4BA00477\r")
    s.close()
    report("V9 IDCODE vs DPIDR label",
                  b"IDCODE" in a and b"DPIDR" in b, f"a={a!r} b={b!r}")


def v10_lots_of_validates(n=50):
    """Stress: N validations back-to-back must all answer correctly."""
    s = open_uart()
    fails = 0
    for i in range(n):
        r = send(s, b"VALIDATE IDCODE 4BA00477\r")
        if b"ARM" not in r: fails += 1
    s.close()
    report(f"V10 {n}x VALIDATE", fails == 0, f"{fails}/{n} failed")


def main():
    print("--- jtag-finder VALIDATE exhaustive tests ---")
    v1_each_jedec_table_entry()
    v2_unknown_jedec_rejected()
    v3_bit0_zero_rejected()
    v4_all_ones_rejected()
    v5_all_zeros_rejected()
    v6_short_hex_accepted()
    v7_extremely_long_hex()
    v8_validate_dpidr_each_entry()
    v9_dpidr_vs_idcode_label()
    v10_lots_of_validates(50)
    print(f"\n=== {PASS} PASS, {FAIL} FAIL ===")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
