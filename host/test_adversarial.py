#!/usr/bin/env python3
# Adversarial: try to break the command parser.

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


def is_alive(s):
    r = send(s, b"V\r")
    return b"jtag-finder" in r


def report(label, ok, note=""):
    global PASS, FAIL
    print(f" {'PASS' if ok else 'FAIL'}  {label}  {note}")
    if ok: PASS += 1
    else:  FAIL += 1


def a1_v_not_prefix_match():
    """`V` matches only on its own — `VANANA` must NOT respond as version."""
    s = open_uart()
    r = send(s, b"VANANA\r")
    s.close()
    report("A1 V prefix isolation", b"jtag-finder" not in r and b"ERR" in r, f"{r!r}")


def a2_validate_v_prefix():
    """VALIDATE starts with V but must NOT be matched as `V`."""
    s = open_uart()
    r = send(s, b"VALIDATE IDCODE 4BA00477\r")
    s.close()
    report("A2 VALIDATE not V", b"MATCH" in r and b"ARM" in r, f"{r!r}")


def a3_garbage_then_alive():
    s = open_uart()
    s.write(bytes(range(0, 200)) + b"\r")
    time.sleep(0.5)
    s.read(s.in_waiting)
    ok = is_alive(s)
    s.close()
    report("A3 garbage then V", ok)


def a4_repeated_overflow():
    s = open_uart()
    for _ in range(20):
        send(s, b"X" * 60 + b"\r")
    ok = is_alive(s)
    s.close()
    report("A4 20x overflow", ok)


def a5_null_byte_in_cmd():
    s = open_uart()
    send(s, b"PINS \x00 4\r")
    ok = is_alive(s)
    s.close()
    report("A5 NUL in cmd", ok)


def a6_no_terminator_then_terminator():
    s = open_uart()
    s.write(b"V"); time.sleep(0.1)
    s.write(b"\r"); time.sleep(0.3)
    r = s.read(s.in_waiting)
    s.close()
    report("A6 split V cmd", b"jtag-finder" in r, f"{r!r}")


def a7_long_concatenated_cmds():
    s = open_uart()
    cmds = b"V\rPINS 4\rV\rSCAN SWD\rV\r"
    s.write(cmds)
    time.sleep(3.0)
    r = s.read(s.in_waiting)
    s.close()
    # 3 V replies expected + 1 PINS ok + 1 SWD_DONE
    ok = r.count(b"jtag-finder") == 3 and b"SWD_DONE" in r and b"OK pins=4" in r
    report("A7 multi-cmd batch", ok, f"{r!r}")


def a8_validate_no_args():
    s = open_uart()
    r = send(s, b"VALIDATE\r")
    s.close()
    report("A8 VALIDATE no args", b"ERR" in r, f"{r!r}")


def a9_lowercase_command():
    """Commands are case-sensitive. lowercase 'v' should not respond."""
    s = open_uart()
    r = send(s, b"v\r")
    s.close()
    report("A9 lowercase v rejected", b"jtag-finder" not in r, f"{r!r}")


def a10_high_bit_bytes():
    s = open_uart()
    s.write(bytes(range(0x80, 0xFF)) + b"\r")
    time.sleep(0.3)
    s.read(s.in_waiting)
    ok = is_alive(s)
    s.close()
    report("A10 high-bit bytes", ok)


def a11_scan_all_completes():
    """SCAN ALL must complete in bounded time even with PINS=8 (max combinatorial)."""
    s = open_uart()
    send(s, b"PINS 8\r")
    r = send(s, b"SCAN ALL\r", wait=20.0)
    s.close()
    ok = b"JTAG_DONE" in r and b"SWD_DONE" in r
    report("A11 PINS 8 SCAN ALL", ok, f"tail={r[-100:]!r}")


def a12_fake_start_stop_alive():
    s = open_uart()
    r1 = send(s, b"FAKE START 4BA00477\r")
    r2 = send(s, b"FAKE STOP\r")
    ok = is_alive(s)
    s.close()
    report("A12 FAKE start/stop", b"FAKE_STARTED" in r1 and b"FAKE_STOPPED" in r2 and ok,
                  f"r1={r1!r} r2={r2!r}")


def a13_repeated_v():
    """V called 10× — no leak, no state corruption."""
    s = open_uart()
    fails = 0
    for _ in range(10):
        r = send(s, b"V\r")
        if b"jtag-finder" not in r: fails += 1
    s.close()
    report("A13 10x V", fails == 0)


def a14_pins_then_scan_then_pins():
    s = open_uart()
    send(s, b"PINS 8\r")
    send(s, b"PINS 2\r")
    send(s, b"PINS 4\r")
    r = send(s, b"SCAN SWD\r", wait=3.0)
    s.close()
    report("A14 PINS sequence", b"SWD_DONE hits=0" in r, f"{r[-60:]!r}")


def main():
    print("--- jtag-finder adversarial tests ---")
    a1_v_not_prefix_match()
    a2_validate_v_prefix()
    a3_garbage_then_alive()
    a4_repeated_overflow()
    a5_null_byte_in_cmd()
    a6_no_terminator_then_terminator()
    a7_long_concatenated_cmds()
    a8_validate_no_args()
    a9_lowercase_command()
    a10_high_bit_bytes()
    a11_scan_all_completes()
    a12_fake_start_stop_alive()
    a13_repeated_v()
    a14_pins_then_scan_then_pins()
    print(f"\n=== {PASS} PASS, {FAIL} FAIL ===")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
