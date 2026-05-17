#!/usr/bin/env python3
# Command parser tests: every command + every error path.

import subprocess, sys, time, serial

PORT = "/dev/ttyACM0"
PASS = FAIL = 0


def reset_open():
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


def c1_version():
    s = reset_open()
    r = send(s, b"V\r")
    s.close()
    report("C1 V", b"jtag-finder" in r, f"{r!r}")


def c2_pins_valid():
    s = reset_open()
    fails = []
    for n in [1, 4, 8]:
        r = send(s, f"PINS {n}\r".encode())
        if f"OK pins={n}".encode() not in r:
            fails.append(f"n={n} {r!r}")
    s.close()
    report("C2 PINS valid", not fails, str(fails))


def c3_pins_invalid():
    s = reset_open()
    fails = []
    for n in [0, 9, 99, -1]:
        r = send(s, f"PINS {n}\r".encode())
        if b"ERR" not in r:
            fails.append(f"n={n} {r!r}")
    s.close()
    report("C3 PINS invalid", not fails, str(fails))


def c4_unknown_cmd():
    s = reset_open()
    r = send(s, b"BANANA\r")
    s.close()
    report("C4 unknown", b"ERR unknown" in r, f"{r!r}")


def c5_overflow():
    s = reset_open()
    r = send(s, b"X" * 60 + b"\r", wait=0.5)
    s.close()
    report("C5 overflow", b"ERR overflow" in r, f"{r!r}")


def c6_empty_line():
    s = reset_open()
    r = send(s, b"\r")
    s.close()
    report("C6 empty", r == b"", f"{r!r}")


def c7_try_jtag_invalid_pins():
    s = reset_open()
    send(s, b"PINS 4\r")
    fails = []
    for cmd in [b"TRY JTAG 0 0 0 0\r",   # duplicate
                b"TRY JTAG 4 0 1 2\r",   # out of range
                b"TRY JTAG\r",           # missing args
                b"TRY JTAG 0 1\r"]:      # too few
        r = send(s, cmd)
        if b"ERR" not in r:
            fails.append(f"{cmd!r} -> {r!r}")
    s.close()
    report("C7 TRY JTAG bad args", not fails, str(fails))


def c8_try_swd_invalid_pins():
    s = reset_open()
    send(s, b"PINS 4\r")
    fails = []
    for cmd in [b"TRY SWD 0 0\r", b"TRY SWD 5 0\r", b"TRY SWD\r"]:
        r = send(s, cmd)
        if b"ERR" not in r:
            fails.append(f"{cmd!r} -> {r!r}")
    s.close()
    report("C8 TRY SWD bad args", not fails, str(fails))


def c9_scan_jtag_no_target():
    """Without any target wired, SCAN JTAG must finish with hits=0."""
    s = reset_open()
    send(s, b"PINS 4\r")
    r = send(s, b"SCAN JTAG\r", wait=5.0)
    s.close()
    report("C9 SCAN JTAG empty", b"JTAG_DONE hits=0" in r, f"tail={r[-80:]!r}")


def c10_scan_swd_no_target():
    s = reset_open()
    send(s, b"PINS 4\r")
    r = send(s, b"SCAN SWD\r", wait=5.0)
    s.close()
    report("C10 SCAN SWD empty", b"SWD_DONE hits=0" in r, f"tail={r[-80:]!r}")


def c11_try_jtag_no_target():
    s = reset_open()
    send(s, b"PINS 4\r")
    r = send(s, b"TRY JTAG 0 1 2 3\r", wait=1.0)
    s.close()
    # Floating pins -> read whatever, almost never a valid IDCODE
    report("C11 TRY JTAG floating", b"NO" in r, f"{r!r}")


def c12_try_swd_no_target():
    s = reset_open()
    send(s, b"PINS 4\r")
    r = send(s, b"TRY SWD 0 1\r", wait=1.0)
    s.close()
    report("C12 TRY SWD floating", b"NO" in r, f"{r!r}")


def c13_scan_all():
    s = reset_open()
    send(s, b"PINS 4\r")
    r = send(s, b"SCAN ALL\r", wait=8.0)
    s.close()
    ok = b"JTAG_DONE" in r and b"SWD_DONE" in r
    report("C13 SCAN ALL", ok, f"{r[-100:]!r}")


def c14_pins_8_full_scan():
    """8 pins -> 8!/(8-4)! = 1680 JTAG permutations, ~minute. Long."""
    s = reset_open()
    send(s, b"PINS 8\r")
    r = send(s, b"SCAN SWD\r", wait=8.0)
    s.close()
    report("C14 PINS 8 SCAN SWD", b"SWD_DONE hits=0" in r, f"tail={r[-80:]!r}")


def main():
    print("--- jtag-finder cmd tests ---")
    c1_version()
    c2_pins_valid()
    c3_pins_invalid()
    c4_unknown_cmd()
    c5_overflow()
    c6_empty_line()
    c7_try_jtag_invalid_pins()
    c8_try_swd_invalid_pins()
    c11_try_jtag_no_target()
    c12_try_swd_no_target()
    c9_scan_jtag_no_target()
    c10_scan_swd_no_target()
    c13_scan_all()
    c14_pins_8_full_scan()
    print(f"\n=== {PASS} PASS, {FAIL} FAIL ===")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
