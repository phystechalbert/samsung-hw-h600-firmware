"""Samsung HW-H600 soundbar remote through the Perenio Red Atom IR blaster (Tuya, local LAN).

The bar's own remote (AH59-02615A) is missing. Its codes and timings come from the MICOM 1005.1 firmware
(Renesas RL78; see the firmware docs in this repository):
  - decoder 0x07CC2..0x07E17, timer 0.75 tick/us: leader 4500+4500, bit 0 = 500+500, bit 1 = 500+1500,
    16-bit customer 0x0F30 LSB first, separator 500+4500, 4 bits 0, 16-bit ((~cmd)<<8)|cmd LSB first, stop 500.
  - code table: ROM 0x1BAEC (RAM 0xE852), 37 entries of (code word, key index).
  - hold logic (0x7BE4 / 0x7C4F / 0x7A00 / 0x78FE): a frame of the same key within 4 ticks (40 ms tick)
    of the previous one is a repeat; any longer gap sends "release" and resets the count.
    Repeats 1-4 are dropped, then each repeat subtracts 40 from 0x5BA (1466), so a long-press action
    fires after ~1 + 4 + 37 = 42 back-to-back frames, and again every 37 frames after that.
  - long-press actions exist only in power mode 0 (standby, 0xD49A == 0): keys 13/14 (Audio Sync 0x7E /
    0x84) show the M / D / H versions (0x5FD7; H = live I2C read of the HDMI chip 0xC8 reg 0x04),
    keys 21/22 (0x8D / 0x8A) run INIT (0x5585). Key 20 (0x8B, Previous) goes to 0x62E8 instead: it
    sets flag 0xD492 and powers on. It is NOT init, don't hold it.

Transport: Tuya protocol 3.3, DPS {"1": "study_key", "7": base64(uint16 LE microseconds), "13": 0}.
Device id, IP and local key go in .perenio.key next to this file: copy .perenio.key.example and fill it in
(get the local key with tinytuya's wizard). Keep that file private.
Only one local TCP client at a time: if connect is refused, close the Tuya Smart app on your phone.

LIMITS (measured 2026-12-12 with Vol+/Vol- and CEC 50:7A; read the volume with TV mute twice):
  - the bar's first volume press only shows the level; then 1 frame = 1 step, and a payload of N frames
    gives 1 + (N - 5) steps, so frames inside one payload are one continuous hold.
  - one command carries <= 10 frames safely (2.2 KB); 20 frames (4.3 KB) get no reply and hang the
    blaster ~25 s.
  - a new command aborts the IR in progress, and the next IR starts > 160 ms after the last frame; multi-code
    commands (DP 7+8, DP 10 = 0) leave such a gap too. Chained raw payloads are NOT one hold
    (leads -60/-30/0/+80 ms all broke).
  - long press therefore uses head/key (DP 1 send_ir) with a SEND COUNT: the blaster repeats the frame
    itself without a break (count 10 = exactly +6 volume steps). Pure symbols only, see hk_key().

Usage:
  python hw_h600_ir.py keys
  python hw_h600_ir.py send volup [--frames 1] [--gap-ms 30]   # short press(es), raw
  python hw_h600_ir.py hold sync [--count 50]                  # long press ~4.7 s (in standby: M / D / H)
  python hw_h600_ir.py cec [--last 12]          # bar's CEC lines from an Android TV over adb (TV_ADB=host:5555)
Keys: a name from `keys` or a raw command byte in hex (e.g. 7e).
"""
import argparse
import base64
import json
import os
import re
import socket
import struct
import subprocess
import sys
import time
import zlib
from pathlib import Path

from cryptography.hazmat.primitives import padding
from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes

HERE = Path(__file__).resolve().parent
CFG = json.loads((HERE / ".perenio.key").read_text(encoding="utf-8"))
DEV_ID = CFG["dev_id"]
IP = CFG["ip"]
PORT = int(CFG.get("port", 6668))
KEY = bytes.fromhex(CFG["local_key_hex"])

ADB = os.environ.get("ADB", "adb")
TV = os.environ.get("TV_ADB", "")  # Android TV with adb over network, "host:5555"

CUSTOMER = 0x0F30
# name -> (command byte, firmware key index, note)
KEYS = {
    "power":    (0x70, 0, "Power"),
    "source":   (0x75, 1, "Source / Function"),
    "mute":     (0x71, 5, "Mute"),
    "volup":    (0x77, 8, "Volume +"),
    "voldown":  (0x78, 9, "Volume - (hold ~5 s in standby = Shop/demo-mode setup 0x077C8, see PRACTICAL.md)"),
    # ON-state meanings: firmware handler 0x7398; IR->key table checked against ROM 0x1BAEC.
    # Effect, surround, woofer, BT power: 1st tap shows the current value, taps while it's shown change it.
    "effect":   (0x7B, 2, "Sound Effect: STANDARD > MUSIC > VOICE > SPORTS > CINEMA (resets Surround to OFF)"),
    "surround": (0x81, 7, "Surround Sound: AUTO > ON > OFF"),
    "woofer":   (0x7A, 10, "show woofer level SW -6..+6"),
    "wooferup": (0x82, 11, "Woofer +"),
    "wooferdn": (0x83, 12, "Woofer -"),
    "sync":     (0x7E, 13, "Audio Sync display; hold in standby = M / D / H versions (didn't work in standby)"),
    "syncplus": (0x84, 14, "Audio Sync +; hold in standby = M / D / H versions"),
    "anynet":   (0x86, 18, "tap (release) = DIMMER ON/OFF; hold 5 s = ANYNET+ ON/OFF"),
    "prev":     (0x8B, 20, "BT previous / adjust - in a tone screen; hold in standby = 0x62E8 power on, NOT init"),
    "init":     (0x8D, 21, "stop/pause; hold in standby = INIT factory reset (0x5585, didn't work in standby)"),
    "init2":    (0x8A, 22, "Play/Pause; hold = AUX auto power down; hold in standby = INIT as well"),
    "next":     (0x8C, 23, "BT next / adjust + in a tone screen"),
    "tone":     (0x98, 34, "hidden tone menu: TREBLE > BASS > SW, adjust with next(+) / prev(-)"),
    "btpower":  (0x9D, 35, "Bluetooth POWER: 1st tap shows, 2nd tap toggles + saves"),
    # hidden service menu (checked against the ROM: ROM 0x1BB7C = BF 40 24 00, 0x1BB28 = 85 7A 0F 00):
    # bar ON, short presses `service`, `digit0`, `digit0` = code 00: defaults (INIT, OK), then M / D / H.
    "service":  (0xBF, 36, "short press when ON: service menu (TEST); again or Power exits"),
    "digit0":   (0x85, 15, "digit 0 in the service menu"),
}


def resolve_key(name: str) -> int:
    n = name.lower()
    if n in KEYS:
        return KEYS[n][0]
    v = int(n, 16)
    if not 0 <= v <= 0xFF:
        sys.exit(f"command byte must be 00..FF, got {name}")
    return v


# ---------------------------------------------------------------- IR frames

def frame(cmd: int) -> list[int]:
    word = ((~cmd & 0xFF) << 8) | (cmd & 0xFF)
    p = [4500, 4500]
    for b in range(16):
        p += [500, 1500 if (CUSTOMER >> b) & 1 else 500]
    p += [500, 4500]
    p += [500, 500] * 4
    for b in range(16):
        p += [500, 1500 if (word >> b) & 1 else 500]
    p.append(500)
    return p


def burst(cmd: int, frames: int, gap_us: int) -> list[int]:
    one = frame(cmd)
    out: list[int] = []
    for i in range(frames):
        out += one
        if i < frames - 1:
            out.append(gap_us)
    return out


def b64(pulses: list[int]) -> str:
    return base64.b64encode(struct.pack("<%dH" % len(pulses), *pulses)).decode("ascii")


# Tuya head/key format (DP 1 "send_ir", DP 3 head, DP 4 key; layout from tinytuya
# Contrib/IRRemoteControlDevice build_head / head_key_to_pulses). WORKS on this blaster only with pure
# symbols: tinytuya's packed-bit blocks ("00"+nbits+hex) are acknowledged but nothing usable goes out.
# head type 1, 38 kHz, timings in carrier cycles (26.3 us): @=500 #=1500 $=4500 %=gap; bit 0 = '@@', 1 = '@#'.
# key = 2 hex digits SEND COUNT + one frame. The blaster repeats the frame itself with no break:
# count 10 gave exactly +6 volume steps (press + 4 dropped + 5 repeats), so count 50 = a ~4.7 s long press.

def hk_head(gap_us: int = 30000) -> str:
    cyc = lambda us: round(us / (100000.0 / 3800))  # noqa: E731
    return ("%02X%04X0000000000" % (1, 3800) + "%02X%04X%04X%04X" % (4, cyc(500), cyc(1500), cyc(4500))
            + "%04X" % cyc(gap_us))


def hk_key(cmd: int, count: int = 1) -> str:
    word = ((~cmd & 0xFF) << 8) | (cmd & 0xFF)
    bits = lambda v, n: "".join("@#" if (v >> b) & 1 else "@@" for b in range(n))  # noqa: E731
    return "%02X" % count + "$$" + bits(CUSTOMER, 16) + "@$" + bits(0, 4) + bits(word, 16) + "@%"


def send_hk(cmd: int, count: int) -> None:
    if not 1 <= count <= 255:
        sys.exit("count must be 1..255")
    pl = json.dumps({"devId": DEV_ID, "uid": DEV_ID, "t": str(int(time.time())),
                     "dps": {"1": "send_ir", "3": hk_head(), "4": hk_key(cmd, count), "13": 0}},
                    separators=(",", ":")).encode()
    log: list = []
    ir_s = count * 0.0945
    s = connect()
    try:
        t0 = time.monotonic()
        s.sendall(pack(0x07, pl, 1))
        drain(s, time.monotonic() + 1.0, log, t0)
    finally:
        s.close()
    print(f"head/key cmd=0x{cmd:02X} count={count} (~{ir_s:.1f} s) payload={len(pl)}B replies={log}")
    if not acked(log, 1):
        sys.exit("NOT CONFIRMED by the blaster (no cmd 7 / rc 0): result unknown.")
    # a new IR command aborts the one in progress: return only after the whole press has been sent
    left = t0 + 0.15 + ir_s + 0.2 - time.monotonic()
    if left > 0:
        time.sleep(left)


# ---------------------------------------------------------------- Tuya 3.3

def _enc(data: bytes) -> bytes:
    p = padding.PKCS7(128).padder()
    c = Cipher(algorithms.AES(KEY), modes.ECB()).encryptor()
    return c.update(p.update(data) + p.finalize()) + c.finalize()


def _dec(data: bytes) -> bytes:
    c = Cipher(algorithms.AES(KEY), modes.ECB()).decryptor()
    u = padding.PKCS7(128).unpadder()
    return u.update(c.update(data) + c.finalize()) + u.finalize()


def pack(cmd: int, payload: bytes, seq: int) -> bytes:
    enc = b"3.3" + b"\x00" * 12 + _enc(payload)
    hdr = struct.pack(">IIII", 0x000055AA, seq, cmd, len(enc) + 8)
    crc = zlib.crc32(hdr + enc) & 0xFFFFFFFF
    return hdr + enc + struct.pack(">II", crc, 0x0000AA55)


def unpack(buf: bytes):
    out, pos = [], 0
    while pos + 20 <= len(buf):
        magic, seq, cmd, length = struct.unpack(">IIII", buf[pos:pos + 16])
        if magic != 0x000055AA:
            break
        end = pos + 16 + length
        if end > len(buf):
            break  # partial frame: wait for the rest
        rc = struct.unpack(">I", buf[pos + 16:pos + 20])[0]
        body = buf[pos + 20:end - 8]
        if body.startswith(b"3.3"):
            body = body[15:]
        txt = None
        if body:
            try:
                txt = _dec(body).decode("utf-8", "replace")
            except Exception as e:  # noqa: BLE001
                txt = f"<undecodable {len(body)} B: {e}>"
        out.append((seq, cmd, rc, txt))
        pos = end
    return out, pos


def ir_payload(pulses: list[int]) -> bytes:
    return json.dumps({
        "devId": DEV_ID, "uid": DEV_ID, "t": str(int(time.time())),
        "dps": {"1": "study_key", "7": b64(pulses), "13": 0},
    }, separators=(",", ":")).encode()


def connect() -> socket.socket:
    s = socket.create_connection((IP, PORT), timeout=3.0)
    s.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
    _RX[id(s)] = b""
    return s


def drain(s: socket.socket, until: float, log: list, t0: float) -> None:
    """Read replies until time `until` (monotonic) into log as (ms, seq, cmd, rc).

    A partial frame left at the deadline is kept in _RX for the next drain() on the same socket."""
    buf = _RX.get(id(s), b"")
    try:
        while True:
            left = until - time.monotonic()
            if left <= 0:
                return
            s.settimeout(left)
            try:
                data = s.recv(65536)
            except (socket.timeout, TimeoutError):
                return
            except ConnectionResetError:
                log.append((round((time.monotonic() - t0) * 1000), "reset", None, None))
                return
            if not data:
                log.append((round((time.monotonic() - t0) * 1000), "closed", None, None))
                return
            buf += data
            msgs, used = unpack(buf)
            buf = buf[used:]
            for seq, cmd, rc, _txt in msgs:
                log.append((round((time.monotonic() - t0) * 1000), seq, cmd, rc))
    finally:
        _RX[id(s)] = buf


_RX: dict = {}  # per-connection receive remainder, keyed by id(socket); reset in connect()


def acked(log: list, seq: int) -> bool:
    """The blaster answers each control command with cmd 7, same seq, rc 0."""
    return any(e[1] == seq and e[2] == 7 and e[3] == 0 for e in log)


def transmit(cmd: int, total_frames: int, per_burst: int, gap_us: int, lead_ms: float,
             quiet: bool = False) -> None:
    pulses = burst(cmd, per_burst, gap_us)
    ir_ms = sum(pulses) / 1000
    nbursts = -(-total_frames // per_burst)
    log: list = []
    sends: list[int] = []
    s = connect()
    try:
        t0 = time.monotonic()
        for i in range(nbursts):
            n = min(per_burst, total_frames - i * per_burst)
            p = pulses if n == per_burst else burst(cmd, n, gap_us)
            pl = ir_payload(p)
            sends.append(round((time.monotonic() - t0) * 1000))
            try:
                s.sendall(pack(0x07, pl, seq=i + 1))
            except ConnectionResetError:
                # the blaster sometimes resets a fresh connection (seen 12.12, intermittent); with nothing acked yet,
                # reconnect once. It may have taken the first send after all: then the press lands twice.
                if i or log:
                    raise
                print("  connection reset by the blaster, retrying once", file=sys.stderr)
                s.close()
                time.sleep(1.5)
                s = connect()
                t0 = time.monotonic()
                s.sendall(pack(0x07, pl, seq=i + 1))
            if i < nbursts - 1:
                # next burst after this burst's IR time minus lead (a new command aborts the IR in progress)
                drain(s, time.monotonic() + max(0.0, (sum(p) / 1000 - lead_ms) / 1000), log, t0)
        drain(s, time.monotonic() + 0.8, log, t0)
    finally:
        s.close()
    if not quiet:
        print(f"cmd=0x{cmd:02X} frames={total_frames} per_burst={per_burst} bursts={nbursts} "
              f"gap={gap_us/1000:.0f}ms burst_ir={ir_ms:.0f}ms payload={len(ir_payload(pulses))}B")
        print("  sends at ms:", sends)
        print("  replies (ms, seq, cmd, rc):", log[:40])
    missing = [i + 1 for i in range(nbursts) if not acked(log, i + 1)]
    if missing:
        sys.exit(f"NOT CONFIRMED by the blaster: command(s) {missing} got no ack (cmd 7, rc 0). "
                 "Result unknown; if it hangs after a big payload, wait ~25 s.")


# ---------------------------------------------------------------- CEC through the TV

CEC_RE = re.compile(r"time=(\S+ \S+) message=<([^>]*)> ((?:[0-9A-F]{2}:?)+)")


def cec_lines(last: int = 12) -> list[str]:
    if not TV:
        sys.exit("set TV_ADB=<tv-address>:5555 (adb over network enabled on the TV)")
    r = subprocess.run([ADB, "-s", TV, "shell", "dumpsys hdmi_control"], capture_output=True,
                       text=True, encoding="utf-8", errors="replace", timeout=20)
    if r.returncode != 0 or "CEC message history" not in r.stdout:
        sys.exit(f"TV not readable over adb ({TV}): rc={r.returncode} {r.stderr.strip()[:200]}")
    out = r.stdout
    rows = []
    for ln in out.splitlines():
        m = CEC_RE.search(ln)
        if m and (m.group(3).startswith("5") or m.group(3)[1] == "5"):
            direction = "R" if "[R]" in ln else "S" if "[S]" in ln else "?"
            rows.append(f"{m.group(1)} [{direction}] {m.group(2)} {m.group(3)}")
    return rows[-last:]


def state() -> dict:
    vol = power = None
    for r in cec_lines(200):
        m = re.search(r" 50:7A:([0-9A-F]{2})$", r)
        if m:
            v = int(m.group(1), 16)
            vol = (v & 0x7F, bool(v & 0x80), r[:19])
        m = re.search(r" 50:90:([0-9A-F]{2})$", r)
        if m:
            power = ({0: "on", 1: "standby", 2: "->on", 3: "->standby"}.get(int(m.group(1), 16)), r[:19])
    return {"volume": vol, "power": power}


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="action", required=True)
    sub.add_parser("keys")
    p = sub.add_parser("send", help="raw frames (study_key); <= 10 frames per command")
    p.add_argument("key")
    p.add_argument("--frames", type=int, default=1)
    p.add_argument("--per-burst", type=int, default=10,
                   help="frames per Tuya command (max 12; 20 hangs the blaster ~25 s)")
    p.add_argument("--gap-ms", type=float, default=30.0, help="space between frames (<= 32 ms)")
    p.add_argument("--lead-ms", type=float, default=0.0, help="send the next burst this much early")
    p = sub.add_parser("hold", help="long press: head/key with send count (blaster repeats seamlessly)")
    p.add_argument("key")
    p.add_argument("--count", type=int, default=50, help="frames, ~94.5 ms each; long press fires at ~42")
    p.add_argument("--allow-reset", action="store_true", help="allow holding 0x8D / 0x8A (INIT in standby)")
    p = sub.add_parser("cec")
    p.add_argument("--last", type=int, default=12)
    sub.add_parser("state")
    a = ap.parse_args()

    if a.action == "keys":
        for k, (c, idx, note) in KEYS.items():
            print(f"{k:10s} 0x{c:02X}  key {idx:2d}  {note}")
    elif a.action == "hold":
        cmd = resolve_key(a.key)
        if cmd in (0x8D, 0x8A) and not a.allow_reset:
            sys.exit("holding 0x8D / 0x8A in standby runs INIT (factory defaults, 0x5585); "
                     "0x8A hold in AUX toggles AUTO POWER DOWN. Add --allow-reset if you mean it.")
        if a.count >= 79:
            sys.exit("count >= 79 can fire the long-press action twice (every 37 frames after the first 42)")
        send_hk(cmd, a.count)
    elif a.action == "send":
        cmd = resolve_key(a.key)
        gap_us = int(a.gap_ms * 1000)
        if not 0 < gap_us <= 32767:
            sys.exit("--gap-ms must be 1..32")
        per = min(a.per_burst, a.frames)
        if per > 12:
            sys.exit("--per-burst > 12: the blaster hangs on ~20 frames (4.3 KB). Keep <= 10.")
        transmit(cmd, a.frames, per, gap_us, a.lead_ms)
    elif a.action == "cec":
        print("\n".join(cec_lines(a.last)))
    elif a.action == "state":
        print(state())


if __name__ == "__main__":
    main()
