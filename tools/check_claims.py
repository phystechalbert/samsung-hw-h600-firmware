#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
"""Check the verification anchors (```claims blocks) of the chapters against your own firmware image.

Usage:
  python check_claims.py micom-1005.1.bin chapters/*.md [--asm listing.txt]

Anchor forms (addresses are 5 hex digits, image offsets):
  STR   03007 " POWER LINK OFF"   NUL-terminated ASCII string at that offset
  BYTES 1bb7c bf 40 24 00         raw bytes (1-16)
  INS   075e4 push HL             listing line at that address (needs --asm)
  XREF  077a2 05585               branch/call at the first address targets the second (needs --asm)

The listing must have one instruction per line: "<hex address> <mnemonic> <operands>". The chapters' INS/XREF
anchors were written against such a listing; other disassemblers may print operands differently, so INS lines
are compared after normalising spaces and case, and skipped without --asm.
Exit status 1 if any checked anchor fails.
"""
import argparse
import glob
import re
import sys
from pathlib import Path

ap = argparse.ArgumentParser()
ap.add_argument("image")
ap.add_argument("chapters", nargs="+")
ap.add_argument("--asm")
a = ap.parse_args()
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

img = Path(a.image).read_bytes()
asm = {}
if a.asm:
    for ln in Path(a.asm).read_text(encoding="utf-8", errors="replace").splitlines():
        addr, _, rest = ln.strip().partition(" ")
        try:
            asm[int(addr.rstrip(":"), 16)] = rest.strip()
        except ValueError:
            pass
    if not asm:
        sys.exit(f"--asm {a.asm}: no 'address mnemonic operands' lines found")

files = []
for pat in a.chapters:  # PowerShell does not expand wildcards
    hits = sorted(glob.glob(pat)) if any(c in pat for c in "*?[") else [pat]
    if not hits:
        sys.exit(f"no file matches {pat}")
    files += hits


def norm(s):
    return re.sub(r"\s+", " ", s.replace(", ", ",").strip().lower())


def check(kind, addr, arg):
    if not 0 <= addr < len(img):
        return False, "address outside the image"
    if kind == "STR":
        m = re.fullmatch(r'"(.*)"', arg)
        end = img.find(b"\0", addr)
        if not m or end < 0:
            return False, "bad STR or no NUL"
        got = img[addr:end].decode("latin-1")
        return got == m.group(1), got
    if kind == "BYTES":
        want = bytes(int(x, 16) for x in arg.split())
        if not 1 <= len(want) <= 16:
            return False, "BYTES must be 1-16 bytes"
        got = img[addr:addr + len(want)]
        return got == want, got.hex(" ")
    if kind not in ("INS", "XREF"):
        return False, "unknown anchor kind"
    if not a.asm:
        return None, "skipped (no --asm)"
    got = asm.get(addr, "")
    if kind == "INS":
        return norm(got) == norm(arg), got
    if kind == "XREF":
        mnem = got.split(" ", 1)[0].lower()
        if not (mnem in ("call", "callt", "br") or mnem.startswith(("b", "sk"))):
            return False, f"not a branch: {got}"
        m = re.search(r"(?:^|[\s,$!])0x([0-9a-fA-F]+)\s*$", got)
        return bool(m) and int(m.group(1), 16) == int(arg, 16), got
    return False, "unknown anchor kind"


failed = 0
for f in files:
    text = Path(f).read_text(encoding="utf-8", errors="replace")
    blocks = re.findall(r"```claims\s*\n(.*?)```", text, re.S)
    if len(blocks) != 1 or not blocks[0].strip():
        print(f"{Path(f).name}: expected exactly one non-empty claims block, found {len(blocks)}")
        failed += 1
        continue
    ok = bad = skipped = 0
    for line in blocks[0].splitlines():
        if not line.strip():
            continue
        parts = line.strip().split(None, 2)
        if len(parts) < 3 or not re.fullmatch(r"[0-9a-fA-F]{5}", parts[1]):
            bad += 1
            print(f"  MALFORMED {line.strip()}")
            continue
        try:
            good, got = check(parts[0], int(parts[1], 16), parts[2])
        except ValueError as e:
            good, got = False, f"malformed: {e}"
        if good is None:
            skipped += 1
        elif good:
            ok += 1
        else:
            bad += 1
            print(f"  FAIL {line.strip()}   | got: {ascii(got)}")
    failed += bad
    print(f"{Path(f).name}: {ok} ok, {bad} failed, {skipped} skipped")
sys.exit(1 if failed else 0)
