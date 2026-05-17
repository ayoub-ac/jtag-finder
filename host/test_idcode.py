#!/usr/bin/env python3
# IDCODE / DPIDR pattern matcher tests via VALIDATE command.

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


def send(s, cmd, wait=0.3):
    s.write(cmd if isinstance(cmd, bytes) else cmd.encode())
    time.sleep(wait)
    return s.read(s.in_waiting)


def report(label, ok, note=""):
    global PASS, FAIL
    print(f" {'PASS' if ok else 'FAIL'}  {label}  {note}")
    if ok: PASS += 1
    else:  FAIL += 1


# Known good IDCODEs from real chips (designer field at bits [11:1])
KNOWN_GOOD = [
    (0x4BA00477, "ARM"),           # Cortex-M generic, designer 0x23B
    (0x2BA01477, "ARM"),           # ADIv5 DP, designer 0x23B
    (0x06433041, "STMicroelectronics"),  # STM32F4 BSDL example, designer 0x020
    (0x16410041, "STMicroelectronics"),  # STM32F1 example
]

# Patterns that must be rejected
KNOWN_BAD = [
    0xFFFFFFFF,                    # all 1s (open inputs)
    0x00000000,                    # all 0s
    0xDEADBEEE,                    # bit 0 = 0 -> invalid IDCODE
    0x12345670,                    # bit 0 = 0
    0xDEADBEEF,                    # bit 0 = 1 but designer 0x7F7 unknown
]


def i1_known_good_accepted():
    s = open_uart()
    fails = []
    for v, mfg in KNOWN_GOOD:
        r = send(s, f"VALIDATE IDCODE {v:08X}\r".encode())
        if b"MATCH" not in r or mfg.encode() not in r:
            fails.append(f"{v:#x} expected {mfg} -> {r!r}")
    s.close()
    report("I1 known-good accepted", not fails, str(fails))


def i2_known_bad_rejected():
    s = open_uart()
    fails = []
    for v in KNOWN_BAD:
        r = send(s, f"VALIDATE IDCODE {v:08X}\r".encode())
        if b"NO" not in r:
            fails.append(f"{v:#x} should reject -> {r!r}")
    s.close()
    report("I2 known-bad rejected", not fails, str(fails))


def i3_dpidr_match():
    s = open_uart()
    r = send(s, b"VALIDATE DPIDR 2BA01477\r")
    s.close()
    report("I3 ARM DPIDR", b"MATCH" in r and b"ARM" in r, f"{r!r}")


def i4_no_prefix_accepted():
    s = open_uart()
    r1 = send(s, b"VALIDATE IDCODE 4BA00477\r")
    r2 = send(s, b"VALIDATE IDCODE 0x4BA00477\r")
    s.close()
    report("I4 0x prefix optional", b"MATCH" in r1 and b"MATCH" in r2, f"r1={r1!r} r2={r2!r}")


def i5_lowercase_hex():
    s = open_uart()
    r = send(s, b"VALIDATE IDCODE 4ba00477\r")
    s.close()
    report("I5 lowercase hex", b"MATCH" in r, f"{r!r}")


def i6_malformed_rejected():
    s = open_uart()
    fails = []
    for cmd in [b"VALIDATE\r", b"VALIDATE IDCODE\r",
                b"VALIDATE IDCODE XYZ\r", b"VALIDATE FOOBAR 1\r"]:
        r = send(s, cmd)
        if b"ERR" not in r:
            fails.append(f"{cmd!r} -> {r!r}")
    s.close()
    report("I6 malformed rejected", not fails, str(fails))


def main():
    print("--- jtag-finder IDCODE pattern tests ---")
    i1_known_good_accepted()
    i2_known_bad_rejected()
    i3_dpidr_match()
    i4_no_prefix_accepted()
    i5_lowercase_hex()
    i6_malformed_rejected()
    print(f"\n=== {PASS} PASS, {FAIL} FAIL ===")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
