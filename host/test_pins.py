#!/usr/bin/env python3
# PINS command + scan-pin boundary tests.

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


def p1_pins_1_works():
    """PINS=1 has no JTAG permutations possible (need 4 pins) — must complete with 0 hits."""
    s = open_uart()
    send(s, b"PINS 1\r")
    r = send(s, b"SCAN JTAG\r", wait=1.0)
    s.close()
    report("P1 PINS=1 JTAG no perms", b"JTAG_DONE hits=0" in r, f"{r!r}")


def p2_pins_2_swd_works():
    """PINS=2: 2 SWD permutations (a,b) and (b,a)."""
    s = open_uart()
    send(s, b"PINS 2\r")
    r = send(s, b"SCAN SWD\r", wait=2.0)
    s.close()
    report("P2 PINS=2 SWD runs", b"SWD_DONE hits=0" in r, f"{r!r}")


def p3_pins_3_jtag_still_no_perms():
    """PINS=3: JTAG needs 4 distinct pins, so 0 permutations runnable."""
    s = open_uart()
    send(s, b"PINS 3\r")
    r = send(s, b"SCAN JTAG\r", wait=1.0)
    s.close()
    report("P3 PINS=3 JTAG no perms", b"JTAG_DONE hits=0" in r, f"{r!r}")


def p4_pins_4_jtag_24_perms():
    """PINS=4: exactly 4!/(4-4)! = 24 JTAG perms. Scan completes."""
    s = open_uart()
    send(s, b"PINS 4\r")
    r = send(s, b"SCAN JTAG\r", wait=4.0)
    s.close()
    report("P4 PINS=4 JTAG", b"JTAG_DONE hits=0" in r, f"{r!r}")


def p5_pins_8_max():
    """PINS=8: 8!/4! = 1680 JTAG perms. Should complete in tens of seconds."""
    s = open_uart()
    send(s, b"PINS 8\r")
    r = send(s, b"SCAN JTAG\r", wait=30.0)
    s.close()
    report("P5 PINS=8 JTAG max", b"JTAG_DONE hits=0" in r, f"tail={r[-60:]!r}")


def p6_pins_persists_across_commands():
    """PINS value sticks: set PINS=2, then run other cmd, then check PINS still 2."""
    s = open_uart()
    send(s, b"PINS 2\r")
    send(s, b"V\r")
    send(s, b"VALIDATE IDCODE 4BA00477\r")
    # Now PINS should still be 2 (only 2 SWD perms)
    r = send(s, b"SCAN SWD\r", wait=2.0)
    s.close()
    report("P6 PINS persists", b"SWD_DONE hits=0" in r, f"{r!r}")


def p7_try_jtag_index_out_of_range():
    """TRY JTAG with pin index >= PINS must fail."""
    s = open_uart()
    send(s, b"PINS 4\r")
    fails = []
    for cmd in [b"TRY JTAG 4 0 1 2\r", b"TRY JTAG 0 4 1 2\r",
                b"TRY JTAG 5 0 1 2\r"]:
        r = send(s, cmd)
        if b"ERR" not in r:
            fails.append(f"{cmd!r} -> {r!r}")
    s.close()
    report("P7 TRY JTAG out-of-range", not fails, str(fails))


def p8_try_jtag_duplicate_pins():
    s = open_uart()
    send(s, b"PINS 4\r")
    fails = []
    for cmd in [b"TRY JTAG 0 0 1 2\r", b"TRY JTAG 0 1 1 2\r",
                b"TRY JTAG 3 3 3 3\r"]:
        r = send(s, cmd)
        if b"ERR" not in r:
            fails.append(f"{cmd!r} -> {r!r}")
    s.close()
    report("P8 TRY JTAG duplicates", not fails, str(fails))


def p9_pins_change_then_try():
    """Change PINS=2, then TRY JTAG with pin index 2 must fail."""
    s = open_uart()
    send(s, b"PINS 2\r")
    r = send(s, b"TRY JTAG 0 1 2 3\r")
    s.close()
    report("P9 TRY after PINS shrink", b"ERR" in r, f"{r!r}")


def p10_pins_0_rejected():
    s = open_uart()
    r = send(s, b"PINS 0\r")
    s.close()
    report("P10 PINS=0 rejected", b"ERR" in r, f"{r!r}")


def p11_pins_negative_rejected():
    s = open_uart()
    r = send(s, b"PINS -1\r")
    s.close()
    report("P11 PINS=-1 rejected", b"ERR" in r, f"{r!r}")


def main():
    print("--- jtag-finder PINS + permutation tests ---")
    p1_pins_1_works()
    p2_pins_2_swd_works()
    p3_pins_3_jtag_still_no_perms()
    p4_pins_4_jtag_24_perms()
    p6_pins_persists_across_commands()
    p7_try_jtag_index_out_of_range()
    p8_try_jtag_duplicate_pins()
    p9_pins_change_then_try()
    p10_pins_0_rejected()
    p11_pins_negative_rejected()
    p5_pins_8_max()
    print(f"\n=== {PASS} PASS, {FAIL} FAIL ===")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
