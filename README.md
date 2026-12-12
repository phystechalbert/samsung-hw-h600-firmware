# Samsung HW-H600 soundbar: firmware reference (MICOM 1005.1, MAIN 1004.0)

An independent, community reverse-engineering reference for the **Samsung HW-H600 "SoundStand"** (2014,
main board AH41-01708A, remote AH59-02615A). It documents what the front-panel/system microcontroller (the
"MICOM", a Renesas RL78) does in firmware **1005.1**: IR remote codes and hidden keys, the service menu, factory
resets, power and auto power-off rules, Power Link (wake on optical audio), Anynet+ / HDMI-CEC, the link to the
MAIN audio processor, Hotel and Shop modes, and the settings it stores.

Not affiliated with or endorsed by Samsung. No Samsung firmware, listings or manuals are included: the
`get_firmware.py` tool downloads the official update files from Samsung and rebuilds the images on your machine.

> **Warning.** Everything here is provided as is, at your own risk. Some remote-control holds and service codes
> **erase all settings and the Bluetooth pairing** (holding `0x8D` or `0x8A` in standby, service codes `00` and
> `51`), and two service codes drive the volume to maximum. Read [PRACTICAL.md](PRACTICAL.md) before you try anything.

## Start here

- **[PRACTICAL.md](PRACTICAL.md)**: owner's cheat sheet. IR protocol and all 37 key codes, what each key does on,
  in standby and when held, the hidden service menu, factory resets, auto power-off, and **how to enable Power Link
  (optical auto power-on) on an HW-H600, which has no AUTO POWER button**.

## Chapters (MICOM 1005.1)

| # | Chapter | What is in it |
|---|---|---|
| 01 | [Memory map, boot and model table](chapters/01-memory-map-boot-models.md) | RL78 part, vectors, boot, scheduler and timers, the multi-model table, RAM map |
| 02 | [Settings and EEPROM emulation](chapters/02-settings-eeprom.md) | every byte of the 90-byte settings record, defaults, what INIT clears |
| 03 | [IR remote and key dispatchers](chapters/03-ir-remote-and-keys.md) | IR decoder and timings, the 37-key table, press/repeat/hold logic, every dispatcher |
| 04 | [Front panel, display and strings](chapters/04-panel-display-strings.md) | panel controller, display driver, the complete string catalogue, version screens |
| 05 | [Sources](chapters/05-sources.md) | D.IN, AUX, HDMI, TV ARC, BT, TV SoundConnect, USB; source manager |
| 06 | [Audio path and sound settings](chapters/06-audio-path.md) | mute/route masks, volume, effects, surround, tone, sync |
| 07 | [Power, standby, Power Link, Anynet+](chapters/07-power-standby-powerlink.md) | power states, wake sources, auto power-off, Power Link gate |
| 08 | [CEC, HDMI chip and I2C](chapters/08-cec-hdmi-i2c.md) | CEC stack and opcodes, Samsung vendor commands, HDMI chip registers, I2C map |
| 09 | [MICOM-MAIN UART, Bluetooth, USB](chapters/09-uart-bluetooth-usb.md) | the `1F` frame protocol, every command, Bluetooth and USB control |
| 10 | [Service menu, Hotel, Shop, resets](chapters/10-service-hotel-shop-reset.md) | all service codes, Hotel and Shop modes, every factory-reset route |

Chapters on the MAIN processor firmware 1004.0 (numbered 11 and up) are added as they are finished.

## Appendix: bugs, quirks and improvements

A descriptive pass over the analysed MICOM firmware — behavioural quirks an owner might mistake for faults,
latent bugs, owner-facing limitations, and where a hypothetical firmware update could do better (described only;
no patch bytes, nothing is flashed).

| # | Appendix | Area |
|---|---|---|
| A1 | [Core, IR keys, power, settings, service modes](appendix/A1-core-ir-power-settings-service.md) | boot/scheduler, IR dispatchers, standby/Power Link/Anynet+, settings/EEPROM, service/Hotel/Shop, resets |
| A2 | [Sources, audio, CEC/HDMI/I2C, UART/Bluetooth/USB, panel](appendix/A2-sources-audio-cec-uart-panel.md) | source manager, audio path, CEC/HDMI driver, MICOM–MAIN UART, Bluetooth, USB, front panel |

Each finding carries its firmware address, an evidence tag ([P]/[I]/[HW]) and an owner-visible symptom, and ends
with the same machine-checkable anchors as the chapters.

## Conventions

- Addresses: code and ROM tables as 5-digit offsets in the 128 KiB MICOM image (`0x1BAEC`); RAM and SFRs as RL78
  near addresses (`0xD496`, `0xFFF05`). 16-bit pointers to strings use the RL78 mirror, so pointer `0x3007` is image
  offset `0x03007`.
- Evidence tags: **[P]** proven from the code or ROM, **[I]** inferred, **[U]** unresolved, **[HW]** observed on a real
  unit.
- Every chapter ends with machine-checkable *verification anchors*: `STR` (a string at an offset), `BYTES` (raw bytes),
  `INS` (an instruction line) and `XREF` (a branch target). All 500 anchors of chapters 01-10 match the official
  1005.1 image.

## Rebuild the images and check the anchors

```
python tools/get_firmware.py --out fw            # downloads the two official zips, verifies SHA-256
python tools/check_claims.py fw/micom-1005.1.bin chapters/*.md
```

`get_firmware.py` decodes the MICOM `.ssp` update file into the flat RL78 image (SHA-256
`f0fa44bc...a355`) and unpacks the nine DEFLATE streams of the MAIN `.ROM`. With `--disasm` it also writes a listing
using GNU binutils for RL78 (`rl78-elf-objdump`), which you install yourself. `STR` and `BYTES` anchors need only the
image; `INS` and `XREF` anchors were written against a listing in `addr mnemonic operands` form and are checked when
you pass one with `--asm`.

## Tools

- [`tools/get_firmware.py`](tools/get_firmware.py): fetch and rebuild the firmware images (Python standard library).
- [`tools/hw_h600_ir.py`](tools/hw_h600_ir.py): send the bar's IR codes through a Tuya-based IR blaster on the local
  network (tested with a Perenio Red Atom). Copy `tools/.perenio.key.example` to `tools/.perenio.key` first.
- [`tools/check_claims.py`](tools/check_claims.py): verify the chapters' anchors against your image.

## Licence

Text: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Code in `tools/`: MIT. See [LICENSE](LICENSE).
Samsung, Anynet+, SoundStand and TV SoundConnect are trademarks of Samsung Electronics.
