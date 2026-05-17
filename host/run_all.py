#!/usr/bin/env python3
import subprocess, sys, time, pathlib, re

ROOT = pathlib.Path(__file__).resolve().parent

SUITES = [
    ("build",            "test_build.py"),
    ("cmd",              "test_cmd.py"),
    ("idcode",           "test_idcode.py"),
    ("validate_extens",  "test_validate_extensive.py"),
    ("pins",             "test_pins.py"),
    ("adversarial",      "test_adversarial.py"),
    ("stability",        "test_stability.py"),
    ("self_loopback",    "test_self_loopback.py"),
]


def main():
    total_pass = total_fail = 0
    t0 = time.time()
    for name, script in SUITES:
        path = ROOT / script
        if not path.exists(): continue
        print(f"\n{'='*60}\n{name.upper()}  ({script})\n{'='*60}")
        subprocess.run(["st-flash", "reset"], capture_output=True)
        time.sleep(1.0)
        ts = time.time()
        r = subprocess.run(["python3", str(path)], capture_output=True, text=True)
        elapsed = time.time() - ts
        print(r.stdout[-2000:])
        passes = len(re.findall(r"^\s*PASS\b", r.stdout, re.MULTILINE))
        fails  = len(re.findall(r"^\s*FAIL\b", r.stdout, re.MULTILINE))
        total_pass += passes; total_fail += fails
        print(f"--> {name}: {passes} PASS, {fails} FAIL, {elapsed:.1f}s")
    print("\n" + "="*60)
    print(f"AGGREGATE: {total_pass} PASS, {total_fail} FAIL in {time.time()-t0:.1f}s")
    print("="*60)
    return 0 if total_fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
