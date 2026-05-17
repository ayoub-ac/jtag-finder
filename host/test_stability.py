#!/usr/bin/env python3
# Long-running stability: lots of cmds, no state corruption, no leaks.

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


def s1_100_v_commands():
    s = open_uart()
    fails = 0
    for _ in range(100):
        r = send(s, b"V\r", wait=0.05)
        if b"jtag-finder" not in r: fails += 1
    s.close()
    report("S1 100x V", fails == 0, f"{fails}/100 missed")


def s2_50_validate_back_to_back():
    s = open_uart()
    fails = 0
    for _ in range(50):
        r = send(s, b"VALIDATE IDCODE 4BA00477\r", wait=0.1)
        if b"ARM" not in r: fails += 1
    s.close()
    report("S2 50x VALIDATE", fails == 0, f"{fails}/50 missed")


def s3_alternating_scan_and_v(cycles=10):
    """Alternate SCAN + V — verify V works between scans."""
    s = open_uart()
    send(s, b"PINS 4\r")
    fails = 0
    for _ in range(cycles):
        r = send(s, b"SCAN JTAG\r", wait=3.0)
        if b"JTAG_DONE" not in r: fails += 1
        r = send(s, b"V\r")
        if b"jtag-finder" not in r: fails += 1
    s.close()
    report(f"S3 {cycles}x SCAN+V", fails == 0, f"{fails} failed")


def s4_fake_cycle_repeated():
    """Start/stop FAKE many times — no state corruption."""
    s = open_uart()
    fails = 0
    for i in range(20):
        v = 0x4BA00477 + (i & 0xFF)
        r = send(s, f"FAKE START {v:08X}\r".encode())
        if b"FAKE_STARTED" not in r: fails += 1
        r = send(s, b"FAKE STOP\r")
        if b"FAKE_STOPPED" not in r: fails += 1
    # Final sanity
    s.write(b"V\r"); time.sleep(0.2)
    alive = b"jtag-finder" in s.read(s.in_waiting)
    s.close()
    report("S4 20x FAKE cycles", fails == 0 and alive, f"fails={fails} alive={alive}")


def s5_pins_change_repeated():
    """PINS 1..8 repeatedly — ensure state machine accepts all."""
    s = open_uart()
    fails = 0
    for cycle in range(5):
        for n in range(1, 9):
            r = send(s, f"PINS {n}\r".encode(), wait=0.05)
            if f"OK pins={n}".encode() not in r: fails += 1
    s.close()
    report("S5 PINS cycle 5x8", fails == 0, f"{fails}/40 failed")


def s6_long_session_sanity():
    """Mixed commands over many iterations — final V must still respond."""
    s = open_uart()
    send(s, b"PINS 4\r")
    for i in range(50):
        send(s, b"V\r", wait=0.05)
        send(s, b"VALIDATE IDCODE 4BA00477\r", wait=0.05)
        if i % 10 == 0:
            send(s, b"TRY JTAG 0 1 2 3\r", wait=0.3)
    s.write(b"V\r"); time.sleep(0.3)
    r = s.read(s.in_waiting)
    s.close()
    report("S6 long mixed session", b"jtag-finder" in r, f"tail={r[-60:]!r}")


def main():
    print("--- jtag-finder stability tests ---")
    s1_100_v_commands()
    s2_50_validate_back_to_back()
    s5_pins_change_repeated()
    s4_fake_cycle_repeated()
    s6_long_session_sanity()
    s3_alternating_scan_and_v(10)
    print(f"\n=== {PASS} PASS, {FAIL} FAIL ===")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
