#!/usr/bin/env python3
# SPDX-License-Identifier: MIT
# Copyright (c) 2026 HW-H600 project contributors
#
# Permission is hereby granted, free of charge, to any person obtaining a copy
# of this software and associated documentation files (the "Software"), to deal
# in the Software without restriction, including without limitation the rights
# to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is
# furnished to do so, subject to the following conditions:
#
# The above copyright notice and this permission notice shall be included in
# all copies or substantial portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
# IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
# FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
# AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
# LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
# OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN
# THE SOFTWARE.

"""Rebuild Samsung HW-H600 MICOM and MAIN images. Requires Python 3.8+."""

import argparse
import hashlib
import io
import re
import struct
import subprocess
import sys
import zipfile
import zlib
from http.client import HTTPException
from pathlib import Path
from urllib.request import Request, urlopen

MICOM = "HMS-H600WWM-1005.1.ssp"
MAIN = "HMS-H600WWB-1004.0.ROM"
IMAGE = "micom-1005.1.bin"
IMAGE_SHA = "f0fa44bca66cd651908a1348ead71fd336fa3e46ba7a9858cc0a6d59a0c8a355"

# Official Samsung Canada HW-H600/ZC support page, 2015-02-16 release.
URL = ("https://org.downloadcenter.samsung.com/downloadfile/ContentsFile.aspx?"
       "CDSite=UNI_CA&OriginYN=N&ModelType=N&ModelName=HW-H600"
       "&CttFileID={}&CDCttType=FM&VPath=FM%2F201502%2F20150216135244520%2F{}")

# Samsung file ID, member size, ZIP SHA-256, member SHA-256.
FILES = {
    MICOM: (5885746, 141376,
            "0c955ac03099b3effafdd088455a32008814f56be4cbaec2e01b78bc7abc537c",
            "b6675b8a51407582aa23e8bdeb404d79e42d9094f931ca2bebb391e6e422a8ac"),
    MAIN: (5885745, 2097152,
           "1b04de558f41ad0cc530719992ed24cb12fad60175973595b3b969097dde5508",
           "4613146009920e3611c228985e37725d6ff926428ed079d2857e471580171cd4"),
}


def check(ok, message):
    if not ok:
        raise ValueError(message)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def bounded_read(f):
    limit = 8 * 1024 * 1024
    data = f.read(limit + 1)
    check(len(data) <= limit, "ZIP exceeds 8 MiB")
    return data


def unpack(data, source, force, expected=None):
    """Identify a ZIP and verify its exact firmware member."""
    digest = sha(data)
    known = next((n for n, spec in FILES.items() if spec[2] == digest), None)

    if known is None:
        msg = f"{source}: unknown ZIP SHA-256 {digest}"
        check(force, msg + " (use --force only for a trusted repack)")
        print("warning:", msg, file=sys.stderr)

    with zipfile.ZipFile(io.BytesIO(data)) as z:
        hits = [i for i in z.infolist() if i.filename in FILES]
        check(len(hits) == 1,
              f"{source}: expected exactly one known firmware member")
        info = hits[0]
        name = info.filename

        check(name == (expected or known or name),
              f"{source}: unexpected {name}")

        _, size, _, wanted = FILES[name]
        check(info.file_size == size,
              f"{name}: unexpected size {info.file_size}")

        raw = z.read(info)
        check(sha(raw) == wanted, f"{name}: wrong SHA-256 {sha(raw)}")
        return name, raw


def inputs(paths, force):
    """Use supplied ZIPs first, downloading any missing firmware."""
    found = {}

    for path in paths:
        with path.open("rb") as f:
            name, raw = unpack(bounded_read(f), path, force)
        check(name not in found, f"duplicate input for {name}")
        found[name] = raw

    for name, spec in FILES.items():
        if name in found:
            continue

        url = URL.format(spec[0], Path(name).with_suffix(".zip").name)
        print("Downloading", url)

        try:
            request = Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urlopen(request, timeout=45) as r:
                data = bounded_read(r)
        except (OSError, HTTPException) as exc:
            raise ValueError(
                f"{name}: download failed ({exc}); try --zip"
            ) from exc

        found[name] = unpack(data, url, force, name)[1]

    return found[MICOM], found[MAIN]


def decode_ssp(s):
    """Decode the block-indexed Samsung SSP MICOM update."""
    magic, start, vendor = struct.unpack_from(">4sI8s", s)
    count, size = struct.unpack_from(">HH", s, 0x20)
    first, last = struct.unpack_from(">II", s, 0x30)

    check(magic == b"SSP\0" and vendor == b"SAMSUNG\0",
          "bad SSP signature")
    check((count, size) == (512, 256), "unexpected SSP geometry")

    stride = size + 16

    check(start == first == 0x40 + 4 * count and
          last + stride == len(s) == start + count * stride,
          "bad SSP bounds")

    image = bytearray()

    for i in range(count):
        pos = struct.unpack_from(">I", s, 0x40 + 4 * i)[0]

        check(pos == start + stride * i,
              f"SSP block {i}: bad offset")

        block = s[pos:pos + size]

        check(s[pos + size:pos + stride - 1] == bytes(15),
              f"SSP block {i}: bad padding")

        check(sum(block) % 256 == s[pos + stride - 1],
              f"SSP block {i}: bad checksum")

        image.extend(block)

    check(sum(image) % 256 == s[0x25], "SSP: bad overall sum")
    check(sha(image) == IMAGE_SHA,
          f"MICOM: wrong decoded SHA-256 {sha(image)}")

    return bytes(image)


def decode_main(rom):
    """Locate raw DEFLATE streams through the MAIN ROM directory."""
    # The final big-endian word is the mapped ROM base address.
    base = struct.unpack_from(">I", rom, len(rom) - 4)[0]
    ptr, count = struct.unpack_from(">II", rom, 4)
    table = ptr - base

    check(0 < table < table + 16 * count <= len(rom) - 4,
          "bad MAIN directory")

    starts = []

    for i in range(count):
        tag, addr = struct.unpack_from(">II", rom, table + 16 * i)

        # Type 8 points to an eight-byte prefix before raw DEFLATE.
        if tag == 8:
            starts.append(addr - base + 8)

    starts.sort()

    check(len(starts) == len(set(starts)) == 9,
          "expected nine distinct MAIN streams")

    images = {}

    # The next record prefix, or the directory, bounds each stream.
    # Some records have additional uncompressed data after the trailer.
    for off, stop in zip(starts, [x - 8 for x in starts[1:]] + [table]):
        label = f"MAIN 0x{off:06X}"

        check(8 <= off < stop <= table and off % 4 == 0,
              f"{label}: bad bounds")

        dec = zlib.decompressobj(-15)

        try:
            raw = dec.decompress(rom[off:stop], 4 * 1024 * 1024 + 1)
        except zlib.error as exc:
            raise ValueError(f"{label}: {exc}") from exc

        check(dec.eof and len(raw) <= 4 * 1024 * 1024,
              f"{label}: truncated or too large")

        tail = dec.unused_data
        end = stop - len(tail)

        # CRC-32 is complete. Only the low 1..4 bytes of ISIZE
        # survive before the following aligned data.
        n = 4 - end % 4

        check(len(tail) >= 4 + n, f"{label}: short trailer")

        check(tail[:4] == struct.pack("<I", zlib.crc32(raw)),
              f"{label}: CRC-32 mismatch")

        check(tail[4:4+n] == struct.pack("<I", len(raw))[:n],
              f"{label}: size mismatch")

        images[off] = raw

    return images


def listing(path, objdump):
    """Convert GNU objdump output to address mnemonic operands."""
    cmd = [
        objdump, "-D", "-z", "-b", "binary", "-m", "rl78",
        "--no-show-raw-insn", str(path.resolve()),
    ]

    try:
        run = subprocess.run(
            cmd, capture_output=True, encoding="utf-8", errors="replace"
        )
    except OSError as exc:
        raise ValueError(
            f"{exc}; install GNU binutils for rl78-elf or set --objdump"
        ) from exc

    check(run.returncode == 0,
          f"{objdump} failed: {run.stderr.strip()}")

    lines = []

    for line in run.stdout.splitlines():
        match = re.fullmatch(r"\s*([0-9a-fA-F]+):\s+(.+)", line)
        if match:
            asm = " ".join(match[2].split())
            lines.append(f"{int(match[1], 16):05x} {asm}\n")

    check(lines, f"{objdump}: no instruction lines found")
    return "".join(lines)


def main():
    p = argparse.ArgumentParser(description=__doc__)

    p.add_argument(
        "--zip", type=Path, nargs="+", action="extend", default=[],
        help="local ZIP(s), either order; missing ZIPs are downloaded",
    )
    p.add_argument(
        "--force", action="store_true",
        help="allow repacked ZIPs only; firmware hashes remain mandatory",
    )
    p.add_argument(
        "--out", type=Path, default=Path("."),
        help="output directory",
    )
    p.add_argument(
        "--disasm", action="store_true",
        help="write a linear RL78 listing",
    )
    p.add_argument(
        "--objdump", default="rl78-elf-objdump",
        help="GNU objdump executable",
    )

    args = p.parse_args()

    ssp, rom = inputs(args.zip, args.force)

    # Validate all firmware before writing any output.
    image, streams = decode_ssp(ssp), decode_main(rom)

    folder = args.out / "main-1004.0"
    folder.mkdir(parents=True, exist_ok=True)

    path = args.out / IMAGE
    path.write_bytes(image)
    print(path, sha(image))

    for off, raw in streams.items():
        dest = folder / f"stream_{off:06X}.bin"
        dest.write_bytes(raw)
        print(dest, len(raw), f"CRC-32 {zlib.crc32(raw):08x}")

    if args.disasm:
        path.with_suffix(".asm").write_text(
            listing(path, args.objdump), encoding="utf-8"
        )


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, zipfile.BadZipFile,
            struct.error, zlib.error) as exc:
        sys.exit(f"error: {exc}")
