# PRACTICAL.md — Owner's cheat sheet

**Samsung HW-H600 · MICOM 1005.1 · MAIN 1004.0**

Optical automatic power-on is available on this model, even though the original remote has no AUTO POWER button. The working procedure uses HDMI-CEC and two additional IR commands, `87` and `79`.

**[P]** Proven in MICOM firmware. **[HW]** Observed on one physical HW-H600. **[I]** Inferred behavior or practical recommendation. Addresses refer to the decoded MICOM image. IR commands are hexadecimal. Service-menu numbers are decimal.

## 1. Quick reference

| What you want | What to do | Evidence |
|---|---|---|
| Optical automatic wake | Follow section 2. Sending `79` during ordinary playback is insufficient. | [HW][P] `0x07580`, `0x05BD2` |
| Bluetooth automatic wake | With the bar on, tap `9D` again while the setting is displayed. Alternatively, hold Source in standby. | [P] `0x0774B`, `0x07999` |
| Treble, bass and subwoofer menu | Tap `98`, then use Previous/Next to adjust. | [P] `0x074CF`, `0x0CA42` |
| Disable eight-hour AUX shutdown | Select AUX and hold Play/Pause `8A`. | [P] `0x085C1`, `0x08661` |
| Read firmware versions | In standby, hold `84` or `7E`. | [P] `0x079A5` |
| Read reset and shutdown reasons | In standby, hold Previous `8B`. | [P] `0x0799F` |
| Check model name | With the bar on, send `BF 8C 8C`. Exit with `BF`. | [P] `0x149B3` |
| **Factory reset** | **With the bar on, send `BF 85 85`. Existing Bluetooth pairing can be lost.** | [HW][P] `0x14971`, `0x0625B` |
| **Avoid accidental resets** | **Never hold `8A` or `8D` in standby unless initialization is intended.** | [P] `0x079CA`, `0x079D0` |

## 2. Enable Power Link on the HW-H600

Power Link wakes the soundbar when optical activity appears. Anynet+ controls HDMI-CEC. The H600 normally prevents Power Link operation while Anynet+ is enabled.

The following procedure succeeded on a physical unit.

### What you need

- An optical connection from the TV to the soundbar.
- An HDMI cable and a TV HDMI input **without ARC**.
- A TV capable of requesting that System Audio Mode be turned off.
- A programmable IR transmitter capable of sending `87` and `79`.

### Working procedure

| Step | Action | Expected result and evidence |
|---:|---|---|
| 1 | Turn the bar on. Select **D.IN**. Start with Anynet+ ON and ordinary operating mode. | [P] `0x074BB`, `0x053F5` |
| 2 | Connect the soundbar's **HDMI OUT** to a **non-ARC HDMI input** on the TV. Enable CEC on the TV and establish System Audio Mode. | [HW] The bar remained on D.IN. An ARC-capable port instead caused ARC negotiation and input substitution. [P] `0x1285B`, `0x11BA9`, `0x0953A` |
| 3 | From the TV, request System Audio Mode OFF. The CEC frame is `05:70`, with **no operands**. On the tested Android TV, `cmd hdmi_control setsystemaudiomode off` generated this request. | [HW] The bar answered `5F:72:00`, displayed **S MUTE** and went silent. [P] `0x11722`, `0x126A7`, `0x09A27` |
| 4 | Tap IR `87` twice, about three seconds apart. Use three complete frames per tap if necessary. | [HW] **ANYNET+ ON**, then **ANYNET+ OFF**. [P] `0x0756F`, `0x05D05` |
| 5 | Wait about three seconds for the change to commit. Stay on D.IN. | [P] `0x05D27`, `0x05C89`, `0x05C28` |
| 6 | Tap IR `79` twice, about three seconds apart. If the first tap already shows ON, stop there. | [HW] **POWER LINK OFF**, then **POWER LINK ON**. [P] `0x07580`, `0x05BD2`, `0x05BFC` |
| 7 | Allow the setting to save. Turn the bar off normally. The HDMI connection can now be removed. | [P] The setting is persistent and shutdown flushes pending writes. [I] HDMI is unnecessary for subsequent optical detection. `0x06C6F`, `0x05892`, `0x05652` |
| 8 | Ensure the optical signal disappears, then returns. Allow about two seconds after it returns. | [HW] Disconnecting optical for approximately five seconds and reconnecting it with audio playing woke the bar into D.IN with sound. [P] `0x05664–0x05690` |

Do not change inputs between steps 3 and 6. Doing so can close the special key dispatcher that makes this procedure possible.

### Why it works

| Firmware operation | Evidence |
|---|---|
| The addressed, two-byte CEC `70` request normally invokes audio-mode action 1 with argument 1. | [P] `0x11F7F → 0x11722 → 0x1174C → 0x10A17` |
| For an ordinary eligible route, the action updates the CEC audio state and requests speaker-route notification. | [P] `0x10B23–0x10B32 → 0x109E2` |
| The notification posts group 3, event `0F`, value 1. The source listener accepts it, checks committed Anynet+ and applies the TV-speaker route. | [P] `0x10A0F → 0x09B6D → 0x09C11 → 0x099F5` |
| The response is queued as action `21`, producing broadcast `5F:72:00`. | [P] `0x10B3C → 0x1113D → 0x1114A → 0x12B94 → 0x126A7` |
| The applied route becomes 1 at `0xD83C`. D.IN supplies the `S MUTE` label. Audio mute request `0x0100` silences the bar. | [P] `0x09A27`, `0x037A8`, `0x0376D`, `0x0991E`, `0x0C704` |
| The key dispatcher now selects `0x0752D`. This dispatcher contains the `87`, `88` and `79` cases missing from ordinary operation. | [P] `0x07610–0x0762E`, `0x0756F`, `0x07577`, `0x07580` |
| Committing Anynet+ OFF writes zero to `0xD497` **before** requesting restoration of AVR speakers. D.IN's speaker-capability check now returns zero, so restoration is rejected. | [P] `0x05C34`, `0x05C5D`, `0x09A0A–0x09A0D`, `0x08BA1–0x08BB9` |
| With both pending and committed Anynet+ OFF, `79` can display and change Power Link. | [P] `0x05BD3–0x05C14` |
| Ordinary source entry restores AVR speakers, resets the applied route and releases the speaker mute request. | [P] `0x096BF → 0x0958E → 0x0C698 → 0x0C6FE` |

The CEC request has state-dependent exceptions. In particular, a nonzero `0xE0A8` selects a different action at `0x1173C`, and internal route 7 follows a special branch at `0x10B09`. Use the soundbar's `S MUTE` indication and successful `87` response as practical confirmation.

**Ordinary Mute does not open this dispatcher.** It controls a different mute request, `0x0002` (`0x0A61D`).

### Why the optical wake test can fail

[P] Normal shutdown sets an inhibit latch at `0x05802`. The standby detector then needs the following sequence.

1. **P5.2 high** — optical activity absent. Clear the inhibit latch and reload the 2,000-unit timer (`0x0568A`).
2. **P5.2 low continuously** — optical activity present. Count down for 50 eligible 40 ms passes (`0x05678`).
3. Select D.IN and wake (`0x05681`, `0x05685`).

[HW] The tested TV remained optically active during approximately ten seconds of TV standby. The soundbar consequently stayed off. Removing and reconnecting the optical cable produced a successful wake.

[I] A silent optical stream can keep the detector active. Switching the TV off must actually interrupt the detected signal. The exact electrical distinction between optical light, carrier and receiver lock remains unknown.

### Samsung TV alternative

[I] On a compatible Samsung TV, enable Anynet+, establish the receiver/home-theatre audio route, then select **TV Speaker** in the TV's speaker-output menu. If this produces `S MUTE` on the soundbar, continue with steps 4–8. Menu wording and CEC behavior vary by television. This particular menu sequence was not hardware-tested here (`0x11722`, `0x10B32`).

A compatible Samsung TV can also use **TV SoundConnect** with Bluetooth POWER enabled for wireless TV-linked operation. Select the TV input with Source or `91`, complete pairing on the television and enable Bluetooth POWER with `9D` (`0x1521F`, `0x0774B`, `0x05ED3`). This uses a separate wireless connection.

### Keeping Power Link enabled

- [P] **Turning Anynet+ ON clears Power Link** (`0x05C44–0x05C54`).
- [P] **INIT clears Power Link** and restores Anynet+ ON (`0x053E5–0x05404`).
- [P] Holding the original Dimmer/Anynet+ button changes Anynet+, but the H600 skips the automatic Power Link coupling used by some related models (`0x05D6D–0x05D72`, `0x06F47`).
- [I] If the bar remains silent after configuration, return to ordinary operation by switching to AUX and back to D.IN, or by completing a normal power cycle (`0x0958E`).

## 3. Programming an IR transmitter

### Protocol

| Parameter | Value | Evidence |
|---|---|---|
| Carrier | Unknown from firmware. Try 38 kHz as a starting point. | [I] `0x07CC2` |
| Leader | 4,500 µs mark + 4,500 µs space | [HW] `0x07CEF` |
| Zero | Approximately 500 µs mark + 500 µs space | [I] `0x07D67` |
| One | Approximately 500 µs mark + 1,500 µs space | [I] `0x07D45` |
| Separator | Approximately 500 µs mark + 4,500 µs space | [I] `0x07D19` |
| Customer | `0x0F30`, 16 bits, least-significant bit first | [P][HW] `0x07DAA` |
| Additional field | Four bits. Use `0000`. | [P] `0x07DC9–0x07DDC` |
| Command | Eight bits followed by eight inverted bits, each byte LSB first, subject to one exception below | [P] `0x07DEC`, `0x07BE4` |
| End | Finish with a short mark, approximately 500 µs | [I] `0x07CC2` |
| Repeat | Retransmit the entire frame | [P] `0x07C0C`, `0x07CC2` |

The receiver measures intervals between edges. The individual mark/space splits above are practical nominal values. The firmware establishes their combined durations.

| Interval | Approximate accepted duration | Evidence |
|---|---:|---|
| Leader | 8,601–9,401 µs | [P][I] `0x07CEF–0x07CFA` |
| Separator | 4,600–5,401 µs | [P][I] `0x07D19–0x07D24` |
| Zero | 800–1,200 µs | [P][I] `0x07D67–0x07D72` |
| One | 1,800–2,200 µs | [P][I] `0x07D45–0x07D50` |

The time conversions assume a 750 kHz capture clock. The programmed prescaler and nominal 24 MHz system clock support this interpretation (`0x065FC`, `0x00620`).

**Frame layout**

```text
Leader
16 customer bits, LSB first
Separator
4 additional bits
8 command bits, LSB first
8 inverse-command bits, LSB first
Final mark
```

[P] The four additional intervals are mandatory. Their values do not affect ordinary key selection because the decoder reads the low byte of a shift register whose four received bits occupy the high nibble.

### Raw example — Volume Up, `77`

The transmitted data bits are:

```text
00001100 11110000 | separator | 0000 11101110 00010001
```

[I] Example alternating mark/space durations in microseconds, with a 100 ms start-to-start repeat period. Concatenate the lines.

```text
4500 4500
500 500  500 500  500 500  500 500  500 1500  500 1500  500 500  500 500
500 1500  500 1500  500 1500  500 1500  500 500  500 500  500 500  500 500
500 4500
500 500  500 500  500 500  500 500
500 1500  500 1500  500 1500  500 500  500 1500  500 1500  500 1500  500 500
500 500  500 500  500 500  500 1500  500 500  500 500  500 500  500 1500
500 35500
```

[P] The lookup record is `77 88 08 00` at `0x1BB0C`. The example contains 36 data bits and takes 64.5 ms through its final mark. Its exact waveform has not been independently tested.

### Taps and holds

| Action | Successfully decoded frames | Approximate time at 100 / 120 ms spacing | Evidence |
|---|---:|---:|---|
| Tap | 1–3 | One short burst | [HW][P] `0x07A35` |
| First accepted repeat | 6 | 0.50 / 0.60 s | [P] `0x07A38` |
| TV SoundConnect reconnect | 25 | 2.40 / 2.88 s | [P] `0x15345` |
| Ordinary hold | **42** | **4.10 / 4.92 s** | [P] `0x07635`, `0x0792C`, `0x12F57` |
| Exit active Shop mode with Vol− | 84 | 8.30 / 9.96 s | [P] `0x07924` |

Times are measured from the first accepted frame to the triggering frame. Add approximately one frame duration when programming a complete transmission.

[P] The standard hold calculation is:

```text
1 initial press + 4 suppressed repeats + ceil(1466 / 40) = 42 frames
```

Ordinary hold timers reload after firing. Continuing indefinitely can trigger another action on frame 79, then 116 (`0x07693`, `0x07951`).

[P] Four consecutive empty receiver polls release the key, nominally 160 ms after the last successful poll (`0x07C88–0x07CA3`). A different valid key starts a fresh press.

**Practical blaster advice**

- Use full frames approximately 100–120 ms apart for holds.
- Disable abbreviated NEC-style repeat frames.
- For separate taps, leave at least 300 ms of silence between bursts.
- Aim directly at the receiver and shield it from strong daylight.
- [HW] Three-frame bursts worked as individual taps. A roughly 55-frame daylight transmission of `86` produced `DIMMER OFF`, indicating a broken hold.
- [HW] Standby holds of `7E` and `8D` were inconclusive. The firmware clearly contains their hold handlers.

## 4. Complete IR key table

The original remote's button names are taken from the owner's manual, pages 9–10. Additional commands are identified by their firmware functions.

**ON** means ordinary operation with the bar speakers active. **TV route** means the special TV SPEAKER dispatcher. A dash means no additional action was identified in that context. A hold generally begins with the ordinary press action.

| IR / inverse | Button or function | ON tap | ON hold | Standby tap | Standby hold | Evidence [P] |
|---|---|---|---|---|---|---|
| `70 8F` | Power | Off | — | Wake | — | `0x07442`, `0x07911` |
| `75 8A` | Source | Cycle inputs | No IR mute shortcut | — | Toggle Bluetooth POWER | `0x0744C`, `0x07999` |
| `7B 84` | Sound Effect | Show/cycle preset | — | — | **Shop setup**, USB at volume 0 | `0x0745B`, `0x079D6` |
| `87 78` | Anynet+ extra key | TV route only, show/change | — | — | — | `0x0756F` |
| `88 77` | Speaker selection | TV route only, show/change | — | — | — | `0x07577` |
| `71 8E` | Mute | Toggle local mute | — | — | — | `0x0746E` |
| `7C 83` | Smart Volume | Hotel mode only | — | — | — | `0x07334` |
| `81 7E` | Surround Sound | Show/cycle AUTO, ON, OFF | — | — | **Shop 3**, conditional | `0x074F9`, `0x079C1` |
| `77 88` | Vol+ | Show/increase volume | Repeated increase | — | **Confirm pending Shop setup** | `0x07478`, `0x0765B`, `0x176C3` |
| `78 87` | Vol− | Show/decrease volume | Repeated decrease | — | **Shop 1 setup or Shop exit**. Hotel mode gives versions | `0x07482`, `0x07664`, `0x0797F` |
| `7A 85` | Woofer display | Show SW and arm adjustment | — | — | — | `0x07502` |
| `82 7D` | Woofer LEVEL + | Show/increase SW | — | — | — | `0x0750B` |
| `83 7C` | Woofer LEVEL − | Show/decrease SW | — | — | — | `0x07514` |
| `7E 81` | Audio Sync display | Show delay and arm adjustment | — | — | Version wake | `0x074DE`, `0x079A5` |
| `84 7B` | Audio Sync + | Show/increase delay | — | — | Version wake | `0x074E7`, `0x079A5` |
| `85 7A` | Audio Sync − | Show/decrease delay | — | — | — | `0x074F0`, `0x14790` |
| `89 76` | Repeat | USB repeat setting | **BT INIT** in BT READY, TEST in AUX at volume 0 | — | Hotel setup in AUX at volume 0 | `0x08E21`, `0x08841`, `0x085BB`, `0x07993` |
| `7D 82` | Unassigned | — | — | — | — | `0x1BB30` |
| `86 79` | Dimmer / Anynet+ | Toggle Dimmer on release | Toggle Anynet+ | — | — | `0x076EC`, `0x076A6` |
| `79 86` | AUTO POWER / Power Link | TV route only, show/change | — | — | — | `0x07580`, `0x05BD2` |
| `8B 74` | Previous | Adjust − or previous track | — | — | RE/PO diagnostic wake | `0x07496`, `0x0799F` |
| `8D 72` | Stop, extra key | BT/USB Stop | — | — | **Factory reset** | `0x08886`, `0x08F1A`, `0x079D0` |
| `8A 75` | Play/Pause | BT Play, USB Play/Pause | AUX auto-off toggle or TV reconnect | — | **Factory reset** | `0x08F14`, `0x085C6`, `0x15363`, `0x079CA` |
| `8C 73` | Next | Adjust + or next track | — | — | **Shop 2, 4 or 5**, conditional | `0x0748C`, `0x079AB` |
| `8E 71` | Empty handler | — | — | — | — | `0x074A0`, `0x0728E` |
| `8F 70` | Unassigned | — | — | — | — | `0x1BB50` |
| `90 6F` | Unassigned | — | — | — | — | `0x1BB54` |
| `91 6E` | TV SoundConnect direct | Select TV | — | — | — | `0x074A9` |
| `00 90` | Exceptional word | — | — | — | — | `0x1BB5C` |
| `93 6C` | D.IN direct | Select optical, subject to ARC | — | — | — | `0x074BB` |
| `94 6B` | AUX direct | Select AUX | — | — | — | `0x074C2` |
| `95 6A` | USB / BT direct | Select USB, or BT if already in USB | — | — | — | `0x074C9`, `0x09465` |
| `96 69` | BT direct | Select Bluetooth | — | — | — | `0x074B2` |
| `97 68` | Unassigned | — | — | — | — | `0x1BB70` |
| `98 67` | Tone control | Treble → Bass → SW | — | — | — | `0x074CF` |
| `9D 62` | Bluetooth POWER | Show/change setting | — | — | — | `0x0751D` |
| `BF 40` | Service | Enter TEST | — | — | — | `0x074D5` |

[P] All 37 records occupy `0x1BAEC–0x1BB7F`. The translation table at `0x03238` preserves their key indices. The receiver compares complete words at `0x07C00`. The exceptional `00 90` record is genuine and has no identified ordinary action. A transmitter that automatically generates `00 FF` cannot reproduce it.

[P] Ordinary source cycling follows **D.IN → AUX → HDMI → BT → TV → USB → D.IN**. TV ARC substitutes for D.IN when ARC is active. No dedicated ordinary HDMI or ARC IR command was identified (`0x09357`, `0x0953A`).

[P] The TV-speaker dispatcher retains Power, Source, `87`, `88`, `79`, `8E`, `91`, `93`, `94`, `95`, `9D` and `BF`. The common repeat and release handlers still operate. Ordinary volume control and direct `96` are absent from this dispatcher (`0x0752D–0x075BE`).

## 5. Hidden and easily missed functions

| Function | How to use it | Evidence |
|---|---|---|
| Tone menu | Tap `98` repeatedly to select Treble, Bass or SW. Adjust with `8B`/`8C`. Treble and Bass cover −3…+3, SW covers −6…+6. Middle is skipped. | [P] `0x0CA42`, `0x0CAFE`, `0x0CB56` |
| Woofer | Use `82`/`83`, or `7A` followed by Previous/Next. Factory level is 0. | [P] `0x0A48C`, `0x072B9` |
| Smart Volume | Available through `7C` in Hotel mode. Tap again while displayed to change it. The ordinary H600 dispatcher has no equivalent. | [P] `0x07334`, `0x0C108`, `0x076B1` |
| Audio Sync | Use `84`/`85`, or `7E` and Previous/Next. Range 0–300 ms in 25 ms steps. Available on D.IN, AUX, HDMI and ARC. | [P] `0x0723A`, `0x0C3CF`, `0x0C412` |
| Sound Effect | STANDARD, MUSIC, VOICE, SPORTS, CINEMA. Changing the preset resets Surround and Smart Volume. | [P] `0x0C009`, `0x0C634` |
| Surround Sound | AUTO, ON, OFF. Changing it restores STANDARD and disables Smart Volume. | [P] `0x0C175`, `0x0C65B` |
| Bluetooth POWER | Tap `9D` to show the setting, then again within five seconds to change it. Standby Source hold toggles directly. | [P] `0x0774B`, `0x07721` |
| AUX Auto Power Down | Hold `8A` while AUX is selected. The setting is saved. | [P] `0x08661`, `0x0867A` |
| Dimmer | Tap and release `86`. Brightness resets during shutdown/startup. | [P] `0x178E2`, `0x17779` |
| Speaker route | With TV SPEAKER already selected and the source eligible, tap `88` to display the route. Tap again within four seconds to request a change. Allow approximately one second for application. | [P] `0x0995B`, `0x097A9` |
| TV SoundConnect | Select TV with `91` or Source. Hold `8A` in an eligible TV state to request reconnection. | [P] `0x1531D`, `0x15363` |
| USB repeat | Tap `89` to display the setting. Further taps cycle OFF, FILE, ALL and RANDOM. | [P] `0x08E21`, `0x08E03` |
| Panel mute | Hold the **physical Source button** for approximately 2.5 seconds during ordinary operation. | [P][I] `0x0766D`, `0x07682` |

[HW] The first volume press displayed the current level. Subsequent presses changed it by one step. Several other adjustments follow the same display-first convention.

[P] Normal volume runs from 0 to 50. Ordinary startup reduces saved values above 20 to 20. Sustained playback above 44 can gradually lower the effective output ceiling without changing the displayed setting (`0x09FF3`, `0x09E61`, `0x0B69A`).

[HW] On the observed unit, a three-step woofer change produced approximately 1.5 dB of change around 80–125 Hz. The displayed steps do not establish a universal dB scale.

## 6. Service menu

### Entry and exit

| Action | Procedure | Evidence |
|---|---|---|
| Enter | Bar ON, tap `BF`. Display shows `TEST`. | [HW][P] `0x074D5`, `0x14523` |
| Original-remote alternative | Select AUX, reduce volume to zero, then hold Repeat `89`. | [P] `0x085AF–0x085BB` |
| Select a function | Enter two separate digit presses. Execution follows automatically. | [P] `0x14ACC`, `0x14B25` |
| Exit | Tap `BF`, or Power outside button test 01. Display shows `T OFF`. | [P] `0x14595–0x145AA` |
| Alternative exit | Enter code `56` from ordinary digit-entry mode. | [P] `0x14A62` |

### Service digits

| Digit | IR | Button | Evidence |
|---:|---|---|---|
| 0 | `85` | Audio Sync − | [P] `0x14790` |
| 1 | `78` | Vol− | [P] `0x147A0` |
| 2 | `81` | Surround | [P] `0x147AF` |
| 3 | `83` | Woofer − | [P] `0x147BE` |
| 4 | `7B` | Sound Effect | [P] `0x147CD` |
| 5 | `84` | Audio Sync + | [P] `0x147DC` |
| 6 | `86` | Dimmer | [P] `0x147EB` |
| 7 | `8B` | Previous | [P] `0x147FA` |
| 8 | `8A` | Play/Pause | [P] `0x14809` |
| 9 | `8C` | Next | [P] `0x14818` |

### Complete service-code reference

“Safe” means no direct persistent setting change or hazardous output was identified in that operation. Diagnostic tests can still interrupt playback.

| Code | Function | Classification | Evidence |
|---|---|---|---|
| **00** | **INIT, Bluetooth initialization request, version screens, standby** | **DANGEROUS — factory reset** | [HW][P] `0x14971` |
| 01 | Four-button test. Power, Source, Vol− and Vol+ complete the test. BF escapes. | Safe | [P] `0x14635` |
| 15 | Force TV ARC source. Cannot establish a working ARC link by itself. | Changes settings | [P] `0x14824` |
| 16 | BTTEST. Checks for BT READY and reports BT OK or NG. | Changes settings | [P] `0x14836`, `0x144D1` |
| 17 | USBTST. Requests USB and checks media response. | Changes settings | [P] `0x14856`, `0x14188` |
| 31 | CHECK. Runs subsystem tests beginning with AUX. | Changes settings | [P] `0x14B8F` |
| **38** | **Alternates volume 25 and maximum 50 every five seconds** | **DANGEROUS — max volume** | [P] `0x149F2`, `0x14444` |
| 39 | Changes subsequent key handling despite having no normal function case. Exit with BF. | Changes settings possible | [P] `0x145C4`, `0x1472F` |
| 46 | REGION programming. Following pairs select `00` NONE, `01` WORLD, `02` CHINA, `03` KOREA. | Changes settings | [P] `0x14994`, `0x14A8B` |
| 47 | Display current region. | Safe | [P] `0x149A3` |
| 50 | PEQOFF. Sends a special audio command and changes audio registers. | Changes settings | [P] `0x14A46`, `0x18786` |
| **51** | **INIT, Bluetooth initialization request and restart** | **DANGEROUS — factory reset** | [P] `0x14983` |
| 56 | Exit service mode. | Safe | [P] `0x14A62` |
| **60** | **Alternates volume 15 and maximum 50 every five seconds** | **DANGEROUS — max volume** | [P] `0x14A10`, `0x1448B` |
| 89 | `8HR NO`. Temporarily inhibits the connected-AUX countdown. | Changes settings temporarily | [P] `0x14A34`, `0x08651` |
| 90 | `FIX CH` display. No further action identified. | Safe | [P] `0x149E4` |
| 95 | ADC channel 1 voltage-style display. Calibration unknown. | Safe | [P] `0x1488D` |
| 98 | `U TEST`. USB event indicator. The next ordinary service input finishes the test. | Safe, diagnostic | [P] `0x14B40`, `0x14D9C` |
| 99 | Display model suffix `H600`. | Safe | [P] `0x149B3` |
| 02–14, 18–30, 32–37, 40–45, 48–49, 52–55, 57–59, 61–88, 91–94, 96–97 | No assigned function in the ordinary service switch. | Safe in ordinary digit-entry context | [P] `0x148FF–0x1496E`, `0x14A65` |

Code 46 remains in region-programming mode after a valid or invalid selection. Exit and re-enter TEST before entering another function.

The volume tests write the selected level to settings. Exiting does not restore the preceding volume (`0x0A140`, `0x14552`).

Code 31 initializes its result array with successful values. An `OK` result alone cannot establish that every subsystem returned a valid test result (`0x14B8F`, `0x14CD6`).

### Version screens

Use a standby hold of `84` or `7E` to request versions without intentionally resetting settings.

| Screen | Meaning | Evidence |
|---|---|---|
| `M 1005.1` / `M 05.1` | MICOM firmware. INIT displays the shortened form. | [P] `0x0601C`, `0x0602F` |
| `D 1004.0` / `D 04.0` | Expected MAIN version if that string is returned. `D ERR` indicates unavailable version data. | [P][I] `0x06077`, `0x0AA42`, `0x0AA69` |
| `H 0000` | Decimal value read from HDMI-device register `04`. Zero can also result from an unsuccessful transaction. | [HW][P] `0x060F2`, `0x0D2EB`, `0x02680` |
| `T 0002` | Front-panel controller version indication, consistent with returned byte `02`. | [HW][P] `0x15F00`, `0x15F47` |
| `W`, `R` | Dormant version screens on this model. | [P] `0x06EE3`, `0x0612A`, `0x06171` |

**`H 0000` is inconclusive.** The HDMI read routine initializes its destination to zero and the version getter discards the transaction status. A genuine zero and an early communication failure can produce the same display.

[HW] The observed unit consistently showed `H 0000` and `T 0002`. ARC remained silent after three successful service resets. Optical and Bluetooth playback worked.

## 7. Factory resets and pairing loss

| Trigger | Settings | Bluetooth pairing | Result and evidence |
|---|---|---|---|
| **ON, `BF 85 85` — service 00** | **Defaults restored** | **Erased on the tested unit** | [HW][P] INIT → OK → versions → OFF. `0x14971`, `0x06270` |
| **ON, `BF 84 78` — service 51** | **Defaults restored** | [I] Likely erased. Same `7A 00` request | [P] INIT → OK → restart. `0x14983`, `0x055B8` |
| **Standby, hold `8A`** | **Defaults restored** | Unknown. No explicit `7A 00` request | [P] INIT → OK → restart. `0x079CA`, `0x05585` |
| **Standby, hold `8D`** | **Defaults restored** | Unknown. No explicit `7A 00` request | [P] Same path. `0x079D0`, `0x05585` |
| **BT READY, hold Repeat `89`** | Ordinary MICOM settings retained | [I] Pairing loss possible | [P] Dedicated BT INIT request. `0x08841`, `0x0BD21` |
| Internal UART `F2` | Defaults restored | [I] Likely erased | [P] `7A 00`, shutdown if running, no ordinary INIT display. `0x13512`, `0x0625B` |
| Internal UART service selection | Same as selected service `00` or `51` | Same as corresponding service | [P] `0x13661`, `0x136C3`, `0x136F0`, `0x14B25` |
| Invalid settings signature at boot | Automatic defaults | Unknown | [P] `0x054BF`, `0x06CE5` |
| MICOM update preparation | Forced defaults | Unknown | [P] `0x0A8E7`, `0x062AF` |

The internal UART is included for completeness. Its physical accessibility to owners is unconfirmed.

### What INIT restores

| Setting | After INIT | Evidence |
|---|---|---|
| Source | D.IN | [P] `0x0932A` |
| Volume | 20 | [P] `0x09DB1` |
| Woofer, treble, bass | Neutral | [P] `0x09DD3`, `0x0C858` |
| Sound Effect / Surround | STANDARD / AUTO | [P] `0x0C7D4`, `0x0C807` |
| Smart Volume / Audio Sync | OFF / 0 ms | [P] `0x0C7F6`, `0x0C83C` |
| Power Link / Anynet+ | OFF / ON | [P] `0x053E5`, `0x053FA` |
| Bluetooth POWER | OFF | [P] `0x086E4` |
| AUX Auto Power Down | ON | [P] `0x084BA` |
| AIRTRACK ON | Enabled | [P] `0x0540A` |
| Region | WORLD | [P] `0x06DBF` |
| Hotel / Shop | Disabled | [P] `0x157A6`, `0x1737F` |
| TV SoundConnect initialization flag | Set | [P] `0x151C1` |

[P] Model identification and installed firmware survive INIT. Unassigned settings bytes can survive because the routine resets individual fields. The separate firmware-update completion record is outside the common defaults operation (`0x06D64`, `0x05445`, `0x06D33`).

[HW] Service 00 required fresh Bluetooth pairing. Pairing survival after other resets has not been independently demonstrated.

## 8. Power and standby

### Automatic shutdown

| Input or condition | Automatic shutdown rule | Evidence |
|---|---|---|
| D.IN | Approximately 25 minutes without detected optical activity | [P][I] `0x08B93`, `0x0560A` |
| HDMI / TV ARC | Approximately 25 minutes without MAIN's activity indication | [P][I] `0x08CDF`, `0x08449`, `0x0AB01` |
| BT | Approximately 25 minutes in WAIT or READY. The transient DISCONNECTED display initially counts as active. | [P][I] `0x088A4`, `0x0899F` |
| TV SoundConnect | Approximately 25 minutes outside TV CONNECTED | [P][I] `0x15387` |
| USB | Approximately 25 minutes without qualifying playback or pause state | [P][I] `0x08F2D` |
| AUX, unplugged | Approximately 25 minutes | [P][I] `0x085D5` |
| AUX, connected, Auto Power Down ON | 455 minutes of AUX inactivity followed by 25 minutes of common inactivity, approximately eight hours total | [P][I] `0x0855F`, `0x08512`, `0x05618` |
| AUX, connected, Auto Power Down OFF | Connected-cable countdown suspended. Unplugged shutdown remains available. | [P] `0x08512`, `0x08661` |
| Service, Hotel setup, active serial session or Shop | Common automatic shutdown inhibited | [P] `0x055D0–0x055F5` |

[P] Accepted on-state keys reload the long AUX timer (`0x07A4D`, `0x08646`). The common timer measures source-specific activity. Silence alone does not always start it.

Protection and hardware faults can cause separate shutdowns, including `PROT!` (`0x05A1C`, `0x189B8`).

### Wake sources

| Source | Conditions | Evidence |
|---|---|---|
| IR or panel Power | Ordinary standby | [P] `0x07911`, `0x070C0` |
| Version or diagnostic hold | `7E`, `84`, `8B`, or Hotel-enabled `78` | [P] `0x07986–0x079A5` |
| Optical Power Link | Enabled, Anynet+ OFF, detector rearmed, sustained optical activity | [HW][P] `0x05652` |
| Bluetooth POWER | MAIN reports `DC 10` while standby and Bluetooth POWER is enabled. Typically a paired device reconnecting. | [P][I] `0x0AE0F`, `0x05EF7` |
| TV SoundConnect-related request | MAIN sends `97 04`, creating event `2D` with argument zero | [P] `0x0AC42`, `0x05ED3` |
| CEC power key | User Control Pressed `44 40` or `44 6D`, subject to CEC standby state | [P] `0x103C1`, `0x1000D` |
| CEC Active Source | Eligible broadcast `82` physical address | [P] `0x0FFFC`, `0x0ED4F` |
| CEC System Audio Mode Request | Eligible addressed `70` **with** a physical address | [P] `0x1051E`, `0x0ED85` |
| Power restoration | Saved power-on marker permits restart after interruption | [P] `0x05B29`, `0x0574B` |
| Shop operation | Profiles 2–5 at boot, or the alternate Shop confirmation path | [P] `0x05563`, `0x17685` |
| Internal serial control | Eligible `F1`, `F6 00` or queued `F3 01` restart | [P] `0x134EF`, `0x13C27`, `0x0593E` |
| Factory cycling functions | Dormant or externally enabled test paths | [P] `0x06455`, `0x17E42` |

CEC wake depends on interface availability and routing conditions. [HW] The observed bar answered CEC power-status queries in standby as logical address 5. Actual CEC-triggered wake was not demonstrated.

[P] While running, CEC Standby `36` can request shutdown on eligible routes (`0x11B31`, `0x05F58`). ARC termination alone does not issue an ordinary power-off command.

## 9. Hotel and Shop warnings

| Mode | How it can be entered | Consequences and exit |
|---|---|---|
| Hotel | AUX, volume zero, standby, hold `89` | [P] Vol± edits maximum volume, Previous/Next edits initial volume, `8A` saves. Other cancellation keys disable Hotel. `0x1596A`, `0x15A7F`, `0x15A41` |
| **Shop 1** | Standby hold `78` | [P] **Hold `77` to confirm.** Can reset sound settings. `0x077DE`, `0x176C3` |
| **Shop 2** | Standby hold `8C`, AUX at volume zero | [P] **Starts on AUX at volume 40.** `0x077F6`, `0x09F12` |
| **Shop 3** | Standby hold `81`, HDMI at volume zero, SW +1 | [P] **Starts on D.IN at volume 40.** `0x07821`, `0x09F46` |
| **Shop 4** | Standby hold `8C`, TV SoundConnect at volume zero | [P] **Starts on D.IN at volume 25 and can restore settings automatically.** `0x078A3`, `0x173F9` |
| **Shop 5** | Standby hold `8C`, D.IN at volume 30, Surround ON | [P] **Starts on D.IN at volume 30.** `0x078CF`, `0x09FC0` |
| **Alternate Shop setup** | Standby hold `7B`, USB at volume zero | [P] Displays `PRSKEY`. **Play/Pause can confirm and wake.** Candidate profile is uncertain. `0x1746F`, `0x17685` |

[P] Ordinary Shop profile selection requires subsequent confirmation. To exit an active Shop profile with Hotel inactive, hold `78` in standby for approximately 84 decoded frames until `SHOP OFF` appears (`0x07924`, `0x17537`). Allow a normal operating cycle to save the change.

## 10. Do not

- **Do not experiment with service 38 or 60.** Both repeatedly request maximum volume.
- **Do not use factory reset as a routine ARC troubleshooting step.** Pairing and settings can be lost.
- **Do not hold Repeat in BT READY casually.** It issues BT INIT.
- **Do not enable Shop or Hotel simply to gain another adjustment.** They change normal operating behavior.
- **Do not assume that `H 0000` identifies a failed HDMI chip.**
- **Do not assume that a glowing optical transmitter will rearm Power Link when the TV enters standby.**
- **Do not infer that every accepted IR command has a visible action.**

### Known unknowns

The original IR carrier frequency, exact optical detector circuitry, HDMI controller identity, physical UART connection, detailed Bluetooth pairing storage and the cause of the observed ARC failure remain unconfirmed. The working Power Link procedure has been demonstrated on one unit. Its applicability to other firmware versions and television implementations requires separate verification.
