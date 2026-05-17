#!/usr/bin/env python3
import os, re, struct, subprocess, sys, pathlib

ROOT = pathlib.Path(__file__).resolve().parents[1]
FW = ROOT / "firmware"
BIN = FW / "finder.bin"
ELF = FW / "finder.elf"

PASS = FAIL = 0


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    return r.returncode, r.stdout, r.stderr


def report(label, ok, note=""):
    global PASS, FAIL
    print(f" {'PASS' if ok else 'FAIL'}  {label}  {note}")
    if ok: PASS += 1
    else:  FAIL += 1


def main():
    run(["make", "-C", str(FW)])

    sz = BIN.stat().st_size
    report("B1 size <= 8KB", sz <= 8192, f"{sz} bytes")

    rc, out, _ = run(["arm-none-eabi-readelf", "-h", str(ELF)])
    m = re.search(r"Entry point address:\s+(0x[0-9a-fA-F]+)", out)
    entry = int(m.group(1), 16)
    report("B2 entry in flash + thumb",
           0x08000000 <= (entry & ~1) < 0x08020000 and (entry & 1) == 1,
           f"entry={entry:#x}")

    rc, out, _ = run(["arm-none-eabi-readelf", "-S", str(ELF)])
    m = re.search(r"\.isr_vector\s+PROGBITS\s+([0-9a-fA-F]+)", out)
    addr = int(m.group(1), 16)
    report("B3 isr_vector at 0x08000000", addr == 0x08000000, f"addr={addr:#x}")

    with open(BIN, "rb") as f: sp = struct.unpack("<I", f.read(4))[0]
    report("B4 SP in SRAM", 0x20000000 <= sp <= 0x20008000, f"sp={sp:#x}")

    rc, out, _ = run(["arm-none-eabi-nm", "-u", str(ELF)])
    undefs = [l for l in out.splitlines() if l.strip() and not l.startswith(" ")]
    report("B5 no undef syms", not undefs, str(undefs))

    rc, out, _ = run(["arm-none-eabi-nm", str(ELF)])
    forbidden = ["printf", "malloc", "free", "fopen"]
    found = [f for f in forbidden if f in out]
    report("B6 no libc", not found, str(found))

    print(f"\n=== {PASS} PASS, {FAIL} FAIL ===")
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
