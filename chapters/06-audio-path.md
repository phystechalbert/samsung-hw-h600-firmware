# 06. Audio path and sound settings

## Summary

- **[P]** The HW-H600 MICOM controls both the MAIN processor and three local audio register interfaces. Volume, mute, Surround and woofer adjustments reach both paths (`0x0B69A–0x0B7C6`, `0x17E90–0x18785`).
- **[P]** The 16-bit word at `0xD862` combines independent mute requests. Removing one request leaves the bar muted while another remains active (`0x0A5B8`, `0x0A5DE`).
- **[P]** TV SPEAKER sets mask bit `0x0100`. The ordinary MUTE key controls `0x0002`, and volume zero controls `0x0020` (`0x0C704`, `0x0A61D`, `0x0A117`).
- **[P]** Normal volume is 0–50 in single steps, with a startup ceiling of 20 and a separate time-dependent output ceiling (`0x09EC0`, `0x09E61`, `0x0B69A`).
- **[P]** Woofer adjustment covers −6…+6. Treble and bass cover −3…+3. Audio Sync covers 0–300 ms in 25 ms steps (`0x0A48C`, `0x0CAFE`, `0x0C3CF`).
- **[P]** Sound Effect, Surround and Smart Volume have deferred application routines which also change other saved settings (`0x0C634`, `0x0C65B`, `0x0C0AD`).
- **[P]** A CEC-originated speaker notification can reach the routing handler. The event filter at `0x09B75` excludes sender 4, correcting an interpretation in earlier analysis.
- **[U]** The MAIN DSP algorithms and the physical cause of silence on any particular ARC installation cannot be established from this MICOM image alone.

## 6.1 Control architecture

**[P]** This chapter covers MICOM firmware 1005.1 on the HW-H600, model index 4. The model-name pointer at `0x1BAC2` selects `HW-H600` at `0x03160`. The model feature record begins at `0x031E8`. The model-selection and lookup routines are `0x06D64`, `0x06DD6` and `0x06E38`. See chapter 01.

**[P]** There are three relevant control paths.

| Path | Entry points | Function |
|---|---|---|
| MAIN command queue | `0x0B590`, `0x0B54E` | Copies outgoing command bytes into a queue and submits them to the processor interface. |
| Local audio register writes | `0x17E90`, `0x17ED5`, `0x17F97`, `0x17FCB` | Programs individual registers and sequences of one-byte or three-byte values on three logical targets. |
| Digital input routing | `0x0CC6D`, `0x0CD15`, `0x0CE6C` | Selects an external digital route and writes control registers through `0x02608`. |

### MAIN command transport

**[P]** The command builders use a scratch buffer beginning at `0xDDAA`. Routine `0x0B590` copies the specified number of bytes into one of ten 18-byte slots beginning at `0xDCE8`. Lengths begin at `0xDD9C`, with producer index `0xDDA6`, consumer index `0xDDA7` and occupancy `0xDDA8` (`0x0B595–0x0B5C6`).

**[P]** Reaching occupancy ten invokes `0x0B53E`, which clears the queue storage and bookkeeping. The drain routine `0x0B54E` inhibits transmission when `0xDDC2=1` and advances the consumer only after a successful return from `0x00B6B` (`0x0B555–0x0B589`).

**[P]** A transport distinction matters here. The outgoing audio queue reaches `0x00B6B → 0x00AA1`. That routine implements a GPIO handshake, accumulating a checksum and transmitting individual bytes through `0x00A0F`. It drives P6.3 (`0xFFF06`), changes P7.6 (`0xFFF07`) and monitors P7.7 and P3.1 (`0xFFF03`) at `0x00934`, `0x00A1F–0x00A4F` and `0x00AAB–0x00B66`.

**[P]** The separate UART receive path reads `0xFFF12` at `0x14F37` and reaches the parser at `0x133DD`. Its `F3` dispatcher at `0x13518` can change audio settings.

Consequently, describing every audio command below as a UART frame would be misleading. The tables give the bytes submitted to the MAIN command queue, excluding transport framing. See chapter 09 for both interfaces.

### MAIN command reference

**[P]** The following payloads are constructed directly by the MICOM. All command bytes and parameters in this table are hexadecimal.

| Payload | MICOM function | Builder |
|---|---|---|
| `67 ss` | Input selector | `0x0B683` |
| `66 00 vv` | Effective volume | `0x0B69A` |
| `6E 01` | Mute | `0x0B6CE–0x0B6DE` |
| `6E 02` | Unmute | `0x0B6E0–0x0B6F3` |
| `6D ww` | Raw woofer level | `0x0B7AA` |
| `6B dd` | Audio Sync in 25 ms increments | `0x0B711` |
| `72 ee` | Sound Effect, including a special service value | `0x0B728` |
| `73 rr` | Surround | `0x0B75F` |
| `83 vv` | Smart Volume | `0x0B748` |
| `6F tt` | Alternate 3D Sound Plus mode | `0x0B77C` |
| `B4 tt mm bb` | Three raw tone values | `0x0BC7A` |
| `B1 03 00` + 14 bytes | Stored audio parameter block | `0x0BC30` |
| `6C 02` | Additional command during local-audio restoration | `0x0C6EF → 0x0C2DB → 0x0B6FA` |
| `6A 82 xx` | Additional processor configuration | `0x0B650`, `0x0B114–0x0B118` |

**[U]** The precise DSP functions of `6C`, `6A 82` and the 14-byte `B1` block remain unidentified. The builders establish their format and call sites.

## 6.2 Input selection and digital routing

### MAIN input selector

**[P]** The HW-H600 source configuration at ROM `0x1BCB4`, copied to RAM `0xEA1A`, selects seven descriptors through RAM `0xE962`, initialized from ROM `0x1BBFC`. Routine `0x092A3` constructs the source list. The descriptor's byte at offset `+0x32` supplies the source type returned by `0x0939E`. See chapter 05.

**[P]** Routine `0x0B247` translates these source types into the second byte of command `67`.

| Source | Type | Entry routine | MAIN payload | Selector branch |
|---|---:|---|---|---|
| D.IN | 0 | `0x08B28` | `67 00` | `0x0B26C` |
| AUX | 1 | `0x0852C` | `67 02` | `0x0B264` |
| HDMI | 2 | `0x08C83` | `67 04` | `0x0B273` |
| Bluetooth | 3 | `0x08750` | `67 07` | `0x0B285` |
| TV SoundConnect | 4 | `0x1521F` | `67 11` | `0x0B28E` |
| USB | 5 | `0x08DAD` | `67 09` | `0x0B27C` |
| TV ARC | 6 | `0x083E6` | `67 06` | `0x0B297` |

**[P]** There is also a type-7 branch which submits `67 12` at `0x0B2A0`. Type 7 is absent from the seven HW-H600 descriptors above.

**[P]** Bluetooth entry has additional conditions at `0x08783–0x08795` which can suppress a redundant selector command. The BT and TV SoundConnect initialization sequence can also submit `67 07` or `67 11` directly at `0x0B4DA–0x0B4EF`.

### External digital selector

**[P]** D.IN, ARC and HDMI also configure a separate interface. The D.IN entry checks model capability through `0x06ED4`; the HW-H600 record contains 1 at `0x031E8`.

| Source | Source call | Argument to `0x0CC6D` | Argument to `0x0CD15` | `0xDE1B` | `0xDE11` bit 0 |
|---|---|---:|---:|---:|---:|
| D.IN | `0x08B36` | 0 | 1 | 5 | 0 |
| TV ARC | `0x083EF` | 1 | 2 | 5 | 1 |
| HDMI | `0x08C8C` | 2 | 3 | 3 | 0 |
| Digital-source exit | `0x0843C`, `0x08B82`, `0x08CD2` | 3 | 0 | 0 | 0 |

**[P]** The translation occurs at `0x0CC6D–0x0CC97`. Routine `0x0CD15` sets the distinguishing bit through `0x0CFF7`, then calls `0x0CE33` to store the route number and schedule a write.

**[P]** Routine `0x0CE6C` constructs the external transaction. The target argument is `0xC8`, register `0x10`. For the enabled interface and the ordinary source selections, the resulting data are as follows.

| Selection | Register data | Evidence |
|---|---|---|
| D.IN | `A0 02` | `0x0CED9–0x0CEF0`, `0x0CE61`, `0x0CF05–0x0CF1A` |
| TV ARC | `A1 02` | Same path, with bit 0 set at `0x0CEDF` |
| HDMI | `A0 00`, potentially with a nonzero upper nibble in the second byte | `0x0CEBF–0x0CED7`, `0x0CE59` |
| Inactive route | `20` | `0x0CE7F–0x0CE86`, `0x0CEF2–0x0CEFD` |

**[P]** The external enable flag `0xDE1C` is set at `0x0CE22` and cleared at `0x0CE2A`. With this flag clear, the write path uses the single-byte value `20` at `0x0CE8A–0x0CE9A`. The periodic driver is `0x0CFCB`.

**[I]** These transactions distinguish the physical digital inputs. The ARC and optical paths share selector 5 and differ in the low control bit. A correct MAIN selector alone therefore does not establish the external route.

See chapter 08, particularly `0x02608` and `0x0CFCB`, for the external interface.

## 6.3 The aggregate mute mask

### Transition rules

**[P]** RAM word `0xD862` is the aggregate mute mask. Routine `0x09D06` returns its current value.

| Routine | Operation | Audio consequence |
|---|---|---|
| `0x0A5B8` | `mask = mask OR request` | Calls `0x09D2A` on a zero-to-nonzero transition. |
| `0x0A5DE` | `mask = mask AND NOT request` | Calls `0x09D0A` on a nonzero-to-zero transition. |
| `0x0A60B` | Clears the requested bits | Performs no transition callback. |
| `0x09D2A` | Mute output | Calls `0x0B6CE(1)` and posts an event. |
| `0x09D0A` | Restore output | Sends volume through `0x0B69A`, then calls `0x0B6CE(0)` and posts an event. |

**[P]** The linear listing renders several conditional skips as `sk%c1`. The original bytes resolve the important cases. At `0x0A5D4`, `61 E8` means skip if zero. At `0x0A601`, `61 F8` means skip if nonzero. These confirm the transition conditions above.

**[P]** For example, a mask of `0x0102` represents TV SPEAKER plus local mute. Clearing `0x0002` leaves `0x0100`, so `0x0A5DE` does not call the unmute routine.

**[P]** Some initialization, shutdown and volume routines modify the word directly. The transition rules describe the shared helpers and do not imply that every physical mute command originates in those helpers (`0x09D40`, `0x09E48`, `0x0A117`, `0x0B087`).

### Mask-bit inventory

The table covers the direct calls to the shared mask helpers and the direct `0xD862` writers in the disassembly. The functional names are interpretations of the surrounding code.

| Mask | Meaning | Set or asserted | Cleared or released |
|---|---|---|---|
| `0001` | **[I]** Startup/shutdown hold | **[P]** Initialization `0x09D46`, defaults `0x09DC5`, shutdown `0x09E56` | **[P]** Startup completion `0x0A02C–0x0A03C`, special reset return `0x062A9` |
| `0002` | **[P]** Local MUTE | `0x0A55E–0x0A57E` | `0x0A583–0x0A5B2`, volume paths `0x0A250–0x0A26B`, `0x0A2BE`, `0x0A30F`, `0x0A352`, shutdown `0x09E4B–0x09E52` |
| `0004` | **[I]** Source transition | **[P]** `0x09394`, `0x09631`, `0x09837` | **[P]** `0x0970A`, `0x09757`, subject to `0xD844` |
| `0008` | **[I]** USB transport hold | **[P]** Pause and stop paths `0x08E71`, `0x08E91` | **[P]** `0x08DF5`, `0x090A0`, `0x09241`. Shutdown silently clears it at `0x05853`. |
| `0010` | **[I]** AUX input detection | **[P]** `0x085E9–0x085F2` when `0xD790=1` | **[P]** `0x085FA`, `0x08584`, `0x0967E`, `0x0584C` |
| `0020` | **[P]** Volume zero | `0x09D5B–0x09D62`, `0x0A16C–0x0A173`, `0x0A216–0x0A21D` | `0x09D67–0x09D6E`, `0x0A188–0x0A198`, `0x0A22D–0x0A23D`, special startup branches `0x09EF1–0x09FDA` |
| `0040` | **[P]** Audio Sync reconfiguration | `0x0C3FC`, `0x0C43D`, reset `0x0C520` | `0x0C393` or `0x0C3AF` |
| `0080` | **[P]** Deferred effect configuration and initial audio restore | `0x0BECE`, `0x0C4DB`, `0x0C8F5` | `0x0C690` |
| `0100` | **[P]** TV SPEAKER route | `0x0C706` | `0x0C6FE` |
| `0200` | **[P]** Smart Volume reconfiguration | `0x0C0F6`, `0x0C13A`, reset `0x0C4FB` | `0x0C0C4` |
| `0400` | **[I]** Additional MAIN configuration hold | **[P]** `0x0B1D8` | **[P]** `0x0B136`, `0x0B222` |
| `0800` | **[I]** TV SoundConnect connection hold | **[P]** `0x15270`, `0x152ED` | **[P]** `0x151F3`, `0x152C5`, `0x15674` |
| `1000` | **[I]** Bluetooth connection hold | **[P]** `0x0877F`, `0x0894D` | **[P]** `0x087E7`, `0x0889C`, `0x0893B` |
| `2000` | **[U]** Dormant timed hold | No direct setter located | **[P]** `0x0C300`, using timer `0xDE00` |
| `4000` | **[U]** Unassigned in the traced code | No direct setter located | No dedicated clearer located |
| `8000` | **[U]** Apparently unreachable source-return hold | **[P]** `0x09CA7`, behind contradictory comparisons | No dedicated clearer located |

**[P]** At Bluetooth entry, `0x08770` clears AX and `0x0877D` loads its high byte with `0x10`. The resulting request at `0x0877F` is `0x1000`. Reading the immediate alone would incorrectly identify this as the AUX bit.

**[P]** The `0x8000` path tests the same byte, `0xD849`, for equality to 3 and then 4 at `0x09C98–0x09CA2`. Each failed comparison branches to the return. With a stable byte, execution cannot reach the setter.

**[P]** The `0x0400` state machine at `0x0B1B3` compares `0xD87C` with zero. A difference starts a 200 ms timer, sends `6A 82 00`, then starts a further 500 ms timer before release (`0x0B1CA–0x0B226`). Initialization clears `0xD87C` at `0x0B114`.

**[U]** No ordinary nonzero writer for `0xD87C` was found. This makes `0x0400` a poor explanation for routine ARC silence without additional evidence.

### Local MUTE

**[P]** The normal MUTE handler at `0x0A61D` tests only bit `0x0002`. The set path displays ` MUTE`, ROM `0x03938`, through `0x0A54A`, then asserts the bit. The clear path restores a display and removes that bit through `0x0A583`.

**[P]** The direct setter at `0x0A635` accepts 0 or 1. UART command `F3 06` reaches it at `0x13627`. `F3 09` reaches the absolute-volume wrapper at `0x1363B`. See chapter 09, `0x13518`.

**[P]** The local mute handlers contain no settings-image write. Ordinary power-down also clears the local mute bit at `0x09E48–0x09E52`.

## 6.4 Speaker routing and silence while powered on

### AVR SPEAKER and TV SPEAKER

**[P]** RAM `0xD83D` holds the requested speaker route, and `0xD83C` holds the applied selection. The display pointer table at RAM `0xEA3E`, initialized from ROM `0x1BCD8`, resolves as follows (`0x09939–0x09947`).

| Value | String | Audio application |
|---:|---|---|
| 0 | `AVR SPEAKER`, `0x038FD` | `0x098ED–0x098F9 → 0x0C698` |
| 1 | `TV SPEAKER`, `0x03909` | `0x09912–0x0991E → 0x0C704` |

**[P]** TV SPEAKER asserts `0x0100` and submits `83 00`, `73 02`, `72 00` and `6F 00` at `0x0C704–0x0C71B`. These calls do not overwrite the saved effect selections.

**[P]** Returning to AVR SPEAKER invokes `0x0C698`. It restores Audio Sync, any active 3D setting, the effect state, Smart Volume when enabled, Surround when non-OFF, and the tone block. It also submits `6C 02`. The final operation clears `0x0100` at `0x0C6FE`.

The restoration logic avoids sending STANDARD when another active mode already occupies the effect path (`0x0C6A8–0x0C6EF`).

**[P]** The speaker-selection UI changes the request and starts a 1,000 ms timer at `0x09992–0x099A2`. The periodic task copies the request and applies it at `0x097A9–0x097BC`. The direct UART setter `F3 04` instead updates both copies immediately through `0x135FF → 0x099AF`.

**[P]** The normal source-entry path resets the route through `0x096BF → 0x0958E`. ARC, optical and HDMI also have source-local speaker variables and application routines at `0x084A1`, `0x08C0B` and `0x08D37`. ARC can display `S MUTE` from `0x03616` when `0xD78A` is nonzero (`0x083B2–0x083CF`).

### Correction to earlier analysis: CEC event filtering

**[P]** Earlier analysis interpreted `0x09B6D` as accepting only event group 4. The original opcode bytes establish the opposite condition.

At `0x09B73`, the comparison with 4 is followed by `61 F8`, meaning skip the next instruction if unequal. The next instruction branches to the handler exit. Sender 4 therefore exits, while other senders continue to event decoding.

**[P]** The event queue stores the sender and event number separately at `0x05203–0x05213`. Its dispatcher passes both to registered callbacks at `0x05268–0x05289`. The source handler is registered at `0x09320–0x09326`.

**[P]** The resulting speaker-notification path is:

1. `0x109E2` updates bit 3 of `0xE086` and, when notification is requested, posts sender 3, event `0x0F`, with the bit value at `0x10A02–0x10A0F`.
2. `0x09B6D` accepts that sender and selects event `0x0F` at `0x09B7C–0x09B84`.
3. `0x09C11` checks committed Anynet+ through `0x05DCF`.
4. `0x099F5` checks the source's capability callback at descriptor offset `+0x24`, then applies a changed valid route through `0x09A27–0x09A49`.

**[P]** D.IN uses `0x08BA1`, which returns the committed Anynet+ state. HDMI and ARC use `0x08CE5` and `0x0844F`, which return 1.

**[I]** A speaker-selection change originating in the CEC subsystem can therefore mute the local audio through `0x0100`. This establishes the internal connection. The external CEC message sequences and negotiation conditions belong to chapter 08, entry `0x109E2`.

### ARC establishment and signal detection

**[P]** The ARC selection flag `0xD842` is separate from speaker routing. Routine `0x0953A` substitutes D.IN for ARC when the flag is zero and substitutes ARC for D.IN when the flag is one. Routine `0x09A65` handles corresponding transition requests. See chapter 05.

**[P]** Activity detection also uses a separate path. Routine `0x098BB` calls the selected descriptor's callback at offset `+0x20`.

| Input | Activity result |
|---|---|
| D.IN | `0x08B93` inverts input 19 from `0x06A77`, which samples P5.2 at `0x06BB5`. |
| AUX | `0x085D5` tests the input state and its activity timer. AUX detection also controls mute bit `0x0010` through `0x085E9`. |
| HDMI | `0x08CDF → 0x0B3B4` returns `0xD87A`. |
| ARC | `0x08449 → 0x0B3B4` returns `0xD87A`. |

**[P]** The MAIN receive dispatcher at `0x0AC9B` routes command `8E` through `0x0AD71–0x0AD78` to `0x0AB01`. This stores 1 in `0xD87A` only when the supplied byte equals 1.

**[P]** The automatic power-off supervisor consumes activity through `0x0560A → 0x098BB`. Its inactivity branch eventually calls `0x05800`. See chapter 07.

**[U]** No direct optical- or ARC-signal-loss setter for a dedicated `0xD862` bit was found. A missing audio stream can produce silence even when the aggregate mute mask is zero.

**[HW]** On the observed unit, ARC remained silent after initialization despite an external indication that ARC was established. Optical and Bluetooth playback worked. The version display included `H 0000`.

**[U]** Those observations do not identify the failing stage or establish the values of `0xD842`, `0xD83C`, `0xD862` or `0xD87A` during the failure.

## 6.5 Volume and output limiting

### User controls

**[P]** RAM `0xD856` holds the selected volume. The normal maximum is `0xD85F=50`, and `0xD860` holds the startup target or ceiling (`0x09D74–0x09D78`).

**[P]** Volume Up at `0x0A2D9` and Volume Down at `0x0A314` first check the startup timer `0xD868`. With the timer expired, they inspect display state `0x0E`.

- Outside that display state, they show the current level and clear local mute through `0x0A30F` or `0x0A352`.
- While that display state is active, they increment or decrement by one and call `0x0A117`.
- The repeat dispatcher invokes the same controls at `0x0765B` and `0x07664`. See chapter 03.

**[HW]** The first press displayed the level on the observed unit. Subsequent presses changed it by one step.

**[P]** The formatter at `0x0A0AF` uses these ROM strings.

| Condition | Display | ROM |
|---|---|---|
| Volume zero | `VOLMIN` | `0x03914` |
| Volume at or above the current maximum | `VOLMAX` | `0x0391B` |
| Intermediate volume | `VOL %.2d` | `0x03922` |

See chapter 04, `0x177F4`, for display rendering.

**[P]** The ordinary setter clamps the requested value, writes `0xD856`, saves it at settings offset `0x24` and updates the display (`0x0A117–0x0A14A`). If no mute reason is active, it calls `0x0B69A`. Selecting zero also calls `0x09D2A` and sets bit `0x0020`; raising the level clears that bit and restores output only if the remaining mask is zero (`0x0A14E–0x0A1A0`).

### Startup volume

**[P]** Factory audio defaults set volume 20 and woofer raw level 6 at `0x09DB1–0x09DDF`. Normal initialization loads the saved values at `0x09D40–0x09D84`.

**[P]** After the startup delay, `0x09EC0` selects the applicable volume policy.

| Mode | Maximum | Startup behavior | Evidence |
|---|---:|---|---|
| Ordinary operation | 50 | Retain saved volume up to 20. Reduce and save larger values as 20. | `0x09FF3–0x0A014` |
| Hotel | Configured | Load separate maximum and startup settings | `0x09EDA–0x09F0D`, `0x15877`, `0x15923` |
| Shop 1 | 50 | Falls through to ordinary startup volume logic | `0x09F12–0x09FF3`, `0x176D6–0x17707` |
| Shop 2 | 50 | Set and save 40 | `0x09F12–0x09F43` |
| Shop 3 | 50 | Set and save 40 | `0x09F46–0x09F77` |
| Shop 4 | 50 | Set and save 25 on model 4 | `0x09F7A–0x09FBE` |
| Shop 5 | 50 | Set and save 30 | `0x09FC0–0x09FEF` |

**[P]** The Hotel maximum comes from `0xE60C`, settings offset `0x19`, and the startup level from `0xE60E`, offset `0x1A` (`0x15748–0x1575E`). See chapter 10.

**[P]** The ordinary startup code uses a shared volume setting across the seven source types. No separate per-source user-volume ceiling was found in the writers of `0xD85F`. AUX does have a distinct local register adjustment described below.

### Startup delay and timer units

**[P]** The 16-bit timer helper `0x12F57` subtracts `0x28`, decimal 40, per invocation and reports expiry for a remaining nonzero value of 40 or less. The corresponding 32-bit helper is `0x12F80`.

All nominal times below use the 40 ms task period. A timer loaded with \(N\) expires after \(\lceil N/40\rceil\) active updates. Scheduling and task inhibition can extend elapsed time.

**[P]** Routine `0x09DFC` normally loads `0xD868` with 300. When the flags returned by `0x08A94` and `0x14182` are both zero, Audio Sync is nonzero, and the source type is D.IN, AUX or HDMI, it loads 2,900 instead (`0x09E03–0x09E41`).

These correspond to eight updates, approximately 320 ms, or 73 updates, approximately 2.92 seconds. ARC type 6 takes the shorter branch. Startup completion clears bit `0x0001` at `0x0A02C–0x0A03C`.

### Time-dependent output ceiling

**[P]** A second ceiling at `0xDDC0` starts at 50 (`0x0BA99`). The volume builder at `0x0B69A` submits:

`66 00 min(selected volume, 0xDDC0)`

The command parameter is the capped volume index itself. There is no nonlinear conversion before this MAIN command (`0x0B69C–0x0B6C7`).

**[P]** Routine `0x09E61`, called at `0x0A091`, implements a separate limiter outside Shop mode.

- At selected volume 44 or below, or with a nonzero mute mask, it reloads the 32-bit timer `0xEA44` with 360,000 and restores the ceiling to 50 (`0x09E6B–0x09E75`, `0x09EAC–0x09EBA`).
- Above 44 with no mute request, timer expiry reduces the ceiling by one and resubmits the volume (`0x09E77–0x09E93`).
- While the ceiling remains above 44, it reloads 20,000 (`0x09E97–0x09EA7`).

**[I]** Under continuous qualifying operation after a reload, the first reduction occurs after six minutes, followed by one reduction every 20 seconds until the ceiling reaches 44. The selected volume and saved setting remain unchanged. This can explain a gradual reduction in output with a constant displayed volume.

### Local volume register mapping

**[P]** Before queuing `66`, the builder calls `0x184DF` with the effective volume. This routine programs registers `0x2A` and `0x2B` on logical targets `0x32`, `0x30` and `0xB0` (`0x18507–0x185A1`).

**[P]** The register interface `0x17E90` treats bit 7 of the target argument as an interface selector. Targets `0x32` and `0x30` use `0x18F40`. Target `0xB0` becomes `0x30` on the other interface at `0x022A2`.

**[I]** These appear to be local audio amplifier or processing devices. Their exact part numbers and channel assignments are unresolved.

**[P]** The complete 51-entry base curve at ROM `0x04F5E–0x04F90` can be expressed exactly by the following piecewise formula. The values are register codes in decimal.

| Effective volume \(v\) | Base register code |
|---|---|
| 0 | 0 |
| 1–10 | \(69+6(v-1)\) |
| 11–40 | \(123+2(v-10)\) |
| 41–42 | \(183+4(v-40)\) |
| 43–50 | \(191+2(v-42)\) |

**[P]** All 51 entries were checked against the formula. The companion table at `0x04F91–0x04FC3`, used for register `0x2B`, contains 51 zero bytes.

**[P]** For nonzero volume, `0x1844E` and `0x18486` add a target-dependent trim from ROM `0x04FC4` to the base code.

| Selected trim row | Target `32` | Target `30` | Target `B0` |
|---|---:|---:|---:|
| Row 0 | `2B` | `2B` | `24` |
| Row 1 | `21` | `26` | `2C` |

**[P]** Row 1 is selected for Surround ON, or Surround AUTO when the channel-count variable `0xD85A` is at least three (`0x184E8–0x18504`). Otherwise row 0 is used. AUX adds one further register-code unit at `0x18454–0x18460`. Shop 1 adds six units on the third target at `0x1848C–0x184AC`. Volume zero bypasses the additions.

**[U]** The conversion from these register codes to dB is unknown. Neither the table nor the MAIN volume index establishes an acoustic calibration.

## 6.6 Woofer level and tone controls

### Woofer

**[P]** The saved woofer level is `0xD857`, settings offset `0x25`. The normal range is raw 0–12, with displayed level equal to raw minus six (`0x0A371–0x0A384`, `0x0A48C–0x0A4CE`).

| Displayed level | Stored value | MAIN payload |
|---:|---:|---|
| −6 | 0 | `6D 00` |
| −3 | 3 | `6D 03` |
| 0 | 6 | `6D 06` |
| +3 | 9 | `6D 09` |
| +6 | 12 | `6D 0C` |

**[P]** The separate Woofer keys use display state 7. The first press shows the value through `0x0A35D`; subsequent presses change it through `0x0A3FC`. The strings are `SW  0` at `0x0392B` and `SW %+d` at `0x03931`.

**[P]** The setter saves the new value at `0x0A41B` and invokes `0x0B7AA`. That builder calls `0x18756` before submitting the MAIN command.

**[P]** The local woofer table at `0x04FCA–0x04FD6` runs from `C9` through `D5`, increasing by one for each raw step. Routine `0x18756` adds the correction byte `0xE7B3` and writes the result to registers `0x38` and `0x3A` of target `0xB0`. Routine `0x18CDD` derives the correction from a read of register `0x38` minus `0xCF`.

**[HW]** On the observed unit, changing the woofer setting by ±3 steps changed the measured 80–125 Hz region by approximately ±1.5 dB. This is a measurement on one unit, not a general conversion formula.

### Treble, bass and SW selector

**[P]** The tone selector is reached through `0x074CF → 0x072D9 → 0x0CA42`. The HW-H600 model checks at `0x06E05` and `0x06E12` allow SW. The selector increments past index 1 at `0x0CA5B–0x0CA61`.

| Index | Item | RAM | Normal displayed range |
|---:|---|---|---|
| 0 | Treble | `0xDDDB` | −3…+3 |
| 1 | Middle, skipped | `0xDDDC` | No normal selector entry |
| 2 | Bass | `0xDDDD` | −3…+3 |
| 3 | SW | `0xD857` | −6…+6 |

**[P]** The tone display table at RAM `0xEA7E`, initialized from ROM `0x1BD18`, contains long and short labels. The long labels begin at `0x03B21`, `0x03B29` and `0x03B31`. Formatting uses `%s 0` and `%s%+d` at `0x03B4C` and `0x03B51`. The SW variant uses `0x03B57` and `0x03B5D` (`0x0C94F–0x0C9EC`).

**[P]** While display state `0x23` is active, the HW-H600 Next and Previous key paths call `0x0CAFE` and `0x0CB56` through `0x071B6` and `0x071F4`. The increase limit is raw 9 and the decrease limit is raw 3 (`0x0CB0B–0x0CB17`, `0x0CB63–0x0CB6F`).

**[P]** A tone change submits all three raw values through `0x0BC7A` as `B4 tt mm bb`, then saves the three-byte block at offset `0x2E` (`0x0CB1D–0x0CB34`, `0x0CB75–0x0CB8C`). The SW item instead calls `0x0A4DF` or `0x0A4F7`, sharing the ordinary woofer setting.

## 6.7 Sound Effect, Surround and Smart Volume

### Sound Effect presets

**[P]** Routine `0x0C009` uses display state 5. It shows the current selection on entry and advances an already displayed selection, wrapping after five presets at `0x0C013–0x0C01F`.

The string pointer table is RAM `0xEA5A`, initialized from ROM `0x1BCF4`. The selected index is `0xDDCE`, saved at offset `0x28`.

| Index | Display | ROM string | MAIN payload |
|---:|---|---|---|
| 0 | STANDARD | `0x03A22` | `72 00` |
| 1 | MUSIC | `0x03A2B` | `72 01` |
| 2 | VOICE | `0x03A31` | `72 02` |
| 3 | SPORTS | `0x03A38` | `72 0A` |
| 4 | CINEMA | `0x03A3F` | `72 04` |

**[P]** SPORTS is the exception to direct index transmission. The builder at `0x0B728` adds seven to index 3 at `0x0B72F–0x0B736`. The saved value remains 3.

**[P]** VOICE also selects an alternate local coefficient table. Routine `0x18010` tests the saved preset through `0x0C055`; index 2 selects ROM `0x04DCE` instead of `0x04406` (`0x18024–0x18049`).

**[HW]** The observed presets sounded different. VOICE reduced bass, while SPORTS produced slightly more bass and flatter treble.

### Surround

**[P]** The HW-H600 Surround key reaches `0x07155 → 0x0C175`. Display state `0x25` controls the show-first behavior. The stored byte is `0xDDD0`, settings offset `0x31` (`0x0C17F–0x0C1A2`).

| Value | Display | ROM | MAIN payload |
|---:|---|---|---|
| 0 | SURROUND SOUND AUTO | `0x03A92` | `73 00` |
| 1 | SURROUND SOUND ON | `0x03AA7` | `73 01` |
| 2 | SURROUND SOUND OFF | `0x03ABA` | `73 02` |

**[P]** The pointer table is RAM `0xEA72`, initialized from ROM `0x1BD0C`. Factory defaults set Surround to AUTO at `0x0C7FC–0x0C807`.

**[P]** The builder `0x0B75F` invokes local configuration routine `0x186EA` before queuing the command. It selects one of two groups of register and coefficient sequences.

| Condition | Local routines |
|---|---|
| OFF, or AUTO with fewer than three counted channels | `0x18010`, `0x18061`, `0x180B2` |
| ON, or AUTO with at least three counted channels | `0x18130`, `0x18166`, `0x181B7` |

**[P]** The MAIN receive handler for `87` at `0x0AD59` invokes `0x0AAE8`. Its byte at offset 2 is passed to `0x0A510`, which counts set bits and stores the result in `0xD85A`. Routine `0x18AD5` can switch local configuration groups as that count changes in AUTO mode.

**[I]** This is consistent with a channel-presence bitmap and automatic selection between stereo and multichannel processing. The exact meaning of each individual bit is unresolved.

**[HW]** Surround ON audibly reduced the midrange and increased bass on the observed unit.

### Smart Volume

**[P]** Smart Volume uses byte `0xDDCF`, settings offset `0x29`, and display state 3. The lookup table at ROM `0x1BD08`, copied to RAM `0xEA6E`, contains two string pointers.

| Value | ROM string | MAIN payload |
|---:|---|---|
| 0 | ` SMART VOLUME OFF`, `0x03A6F` | `83 00` |
| 1 | ` SMART VOLUME ON`, `0x03A81` | `83 01` |

**[P]** The toggle routine is `0x0C108`. Argument 1 requests the show-first behavior; argument 0 allows immediate toggling (`0x0C10A–0x0C123`). The changed value is saved at `0x0C131`.

**[P]** Key index 6, command byte `7C` at ROM `0x1BB04`, reaches `0x07334 → 0x0714B → 0x0C108` through the Hotel dispatcher selected at `0x075FC–0x07607`. The ordinary on-state switch at `0x07398` jumps from key 5 to key 7, bypassing key 6. The long-press shortcut at `0x076AC–0x076B5` requires model index 2.

**[U]** An ordinary HW-H600 remote sequence to toggle Smart Volume outside that alternate dispatcher was not established. The setting, display strings, saved byte and MAIN command are nevertheless present.

**[U]** No Smart Volume compression curve was identified in the MICOM. The verified two-entry lookup is a display table. The local volume curve at `0x04F5E` serves ordinary volume processing.

### Deferred application and mutual resets

**[P]** Sound Effect and Surround share routine `0x0BEC9`. It asserts mask `0x0080`, loads `0xDDFC` with 500 and records the pending operation in `0xDE06`. Routine `0x0C462` transfers the operation to `0xDE02` on expiry. Routine `0x0C5D4` then executes it.

**[P]** The reset helpers write the settings image directly:

| Helper | Saved change |
|---|---|
| `0x0BFA8` | Surround = 2, OFF |
| `0x0BFC1` | 3D Sound Plus = 0 |
| `0x0BFD9` | Sound Effect = 0, STANDARD |
| `0x0BFF1` | Smart Volume = 0, OFF |

**[P]** The following interactions occur when the deferred operation runs, including when the selected setting itself has cycled back to its default value.

| User change | Deferred entry | Other settings overwritten | Principal MAIN command |
|---|---|---|---|
| Sound Effect | `0x0C634` | Surround OFF, 3D OFF, Smart Volume OFF | `72 ee` |
| Surround | `0x0C65B` | Sound Effect STANDARD, Smart Volume OFF | `73 rr` |
| Smart Volume | `0x0C0AD` | Surround OFF, 3D OFF, Sound Effect STANDARD | `83 vv` |
| Alternate 3D | `0x0C61F` | Sound Effect STANDARD, Smart Volume OFF | `6F tt` |

**[P]** The Sound Effect path also invokes `0x186EA` at `0x0C63E`, after resetting Surround. The helpers that overwrite settings do not each submit a separate MAIN command. The principal command and local register operations must be distinguished from the saved-state changes.

**[P]** After effect application, states 5 and 6 load a further 1,000 ms hold and release `0x0080` when it expires, provided no new `0xDDFC` operation is pending (`0x0C670–0x0C694`). The initial 500 timer represents 13 updates, approximately 520 ms. The subsequent hold represents 25 updates, with additional state-machine scheduling between them.

**[P]** Smart Volume has its own 500 timer at `0xDDFE` and mask `0x0200`. Its apply routine releases the mask immediately after submitting `83` (`0x0C0A0–0x0C0C4`).

## 6.8 Audio Sync

**[P]** Audio Sync is a 16-bit millisecond value at `0xDDD4`, saved at offsets `0x2C–0x2D`. The increase and decrease routines are `0x0C3CF` and `0x0C412`. Both require display state 2 before changing the value.

**[P]** The increase branch compares against 300 and adds 25 (`0x0C3DC–0x0C3E7`). The decrease branch checks for zero and subtracts 25 (`0x0C41C–0x0C428`). Starting from the factory default of zero at `0x0C82F`, this gives thirteen settings.

| Displayed delay | MAIN command |
|---:|---|
| 0 ms | `6B 00` |
| 25 ms | `6B 01` |
| 100 ms | `6B 04` |
| 200 ms | `6B 08` |
| 300 ms | `6B 0C` |

**[P]** The conversion uses the division helper `0x001C2` with divisor 25 before calling `0x0B711` (`0x0C37E–0x0C387`). The formatter `0x0C305` uses `0x03B0B`, `0x03B12` and `0x03B1A`.

**[P]** The availability gate at `0x0723A` rejects an outstanding source-selection delay and source types 3, 4 and 5. Bluetooth, TV SoundConnect and USB therefore reject the normal adjustment. The unavailable message comes from `0x040B5` through `0x17B21`.

**[P]** On source changes, `0x0968C` invokes `0x0C920`. It sends zero delay for these same three excluded sources and sends the saved delay divided by 25 for D.IN, AUX, HDMI and ARC. This does not erase the saved value.

**[P]** An actual adjustment asserts `0x0040` and starts a 500 timer (`0x0C3F9–0x0C406`, `0x0C43A–0x0C447`). On expiry, `0x0C36B` submits the delay and normally starts a second timer from `0xDDD8`, initialized to 600 at `0x0C7B0–0x0C7B3`. It releases the mask after that second interval.

The nominal combined hold is 13 + 15 updates, approximately 1.12 seconds after the last adjustment. A new adjustment restarts the first timer.

## 6.9 Alternate 3D, AirTrack and PEQ

### 3D Sound Plus

**[P]** The alternate handler `0x0C228` cycles through OFF, MUSIC and MOVIE, using `0xDDD1`, settings offset `0x2A`. Its pointer table at RAM `0xEA78`, initialized from ROM `0x1BD12`, points to strings `0x03ACE`, `0x03AE1` and `0x03AF6`.

**[P]** `0x07155` selects this handler only for model indices 0, 1 and 2. Model 4 takes the Surround branch at `0x07171`. The shared restore routine nevertheless supports a nonzero saved 3D value at `0x0C6A8–0x0C6B5`.

### AirTrack

**[P]** ROM `0x030D2` and `0x030E7` contain ` AIRTRACK ON DISABLE` and ` AIRTRACK ON ENABLE`. The pointer table is ROM `0x1BA9A`, copied to RAM `0xE800`. Routine `0x05DD5` displays these strings.

**[P]** The associated requested and committed values are `0xE7E9` and `0xD498`. The settings load at `0x0538A–0x05390` and commit at `0x05E00–0x05E0C` use offset `0x01`. This corrects earlier analysis which assigned that offset to Anynet+. The Anynet+ commit at `0x05C37–0x05C3E` increments AX to offset `0x02`.

**[P]** The AirTrack state participates in the TV SoundConnect power-related test at `0x05EBB` and posts event `0x27` at `0x05E12–0x05E1E`. See chapter 07.

**[U]** No direct connection from this AirTrack setting to an equalizer or alternative spatial-audio algorithm was established.

### PEQ and stored parameter blocks

**[P]** The service switch at `0x148FF` has a branch through `0x1493C` which displays `PEQOFF` from ROM `0x03CB0`. At `0x14A52`, it calls `0x0B3EA`, which submits `72 08`. It then calls `0x18786`.

**[P]** Routine `0x18786` sets `0xE7B0` and applies local register sequences from `0x04FD8`, `0x04FE0` and `0x04FE8` to targets `0x32`, `0x30` and `0xB0`, respectively. See chapter 10 for service-mode entry and operation.

**[P]** A separate parameter-transfer mechanism loads 14 bytes from RAM `0xDDE0` through `0x0C2D3 → 0x0B3AB → 0x0BC30`. The resulting MAIN payload begins `B1 03 00`. Startup restoration invokes this transfer at `0x0C8E5`.

**[P]** The reverse path exists too. MAIN receive command `B1` reaches `0x0AF4F → 0x0AC6D`. Subcommand 3 copies 14 bytes into `0xDDE0` and saves them at offset `0x48` through `0x0C2B1`.

**[P]** There is a notable boundary condition. The initialization loop at `0x0C775–0x0C7AA` attempts two 14-byte blocks at offsets `0x48` and `0x56`. The defaults routine attempts corresponding writes at `0x0C87B–0x0C8D6`. The settings helpers at `0x06C81` and `0x06CB6` reject requests whose offset plus length is at least `0x5B`.

The first block ends at exclusive offset `0x56` and fits. The second would end at `0x64` and is rejected. The two one-byte flags at offsets `0x46` and `0x47` fit independently.

**[U]** The relationship between these 14-byte blocks and PEQ is unconfirmed. The explicit PEQOFF service branch proves the special preset command and register programming, without identifying the block format or filter coefficients.

## 6.10 Saved settings and Shop-mode overrides

**[P]** The settings-image writer `0x06C81` copies into RAM beginning at `0xD52A` and arms a pending-write timer. `0x06C6F` services that timer and calls `0x06CA8` to flush the image. See chapter 02.

| Offset | Working RAM | Content | Write or initialization evidence |
|---|---|---|---|
| `24` | `0xD856` | Selected volume | `0x0A140`, `0x09DBE` |
| `25` | `0xD857` | Woofer raw level | `0x0A41B`, `0x09DDF` |
| `28` | `0xDDCE` | Sound Effect | `0x0C02D`, `0x0C7E5` |
| `29` | `0xDDCF` | Smart Volume | `0x0C131`, `0x0C7F6` |
| `2A` | `0xDDD1` | Alternate 3D | `0x0C24C`, `0x0C818` |
| `2B` | `0xDDD2` | **[U]** Additional mode, default 1 | `0x0C75A–0x0C760`, `0x0C81E–0x0C829` |
| `2C–2D` | `0xDDD4` | Audio Sync, milliseconds | `0x0C3F3`, `0x0C434` |
| `2E–30` | `0xDDDB–0xDDDD` | Treble, Middle, Bass | `0x0CB34`, `0x0CB8C` |
| `31` | `0xDDD0` | Surround | `0x0C199`, `0x0C807` |
| `46–47` | `0xDDDE–0xDDDF` | Two additional flags | `0x0C780–0x0C78A` |
| `48–55` | `0xDDE0–0xDDED` | 14-byte parameter block | `0x0C2CB`, `0x0C7A3` |

**[P]** Shop display mode is stored separately at offset `0x08` and loaded into `0xE6BC` at `0x17356`. The display lookup table at ROM `0x1BD92`, copied to RAM `0xEAF8`, contains the following entries, selected by `0x17411–0x1742A`.

| Mode | Display | ROM |
|---:|---|---|
| 1 | SHOP DISPLAY MODE | `0x03EE8` |
| 2 | SHOP2 DISPLAY MODE | `0x03EFA` |
| 3 | SHOP3 DISPLAY MODE | `0x03F0D` |
| 4 | SHOP4 DISPLAY MODE | `0x03F20` |
| 5 | SHOP5 DISPLAY MODE | `0x03F33` |

**[P]** Shop modes 1 and 4 reset several sound settings during startup through `0x0576F–0x05773` and `0x0579A–0x0579E`. Their inactivity routines call `0x0C493` and `0x0A43E` after nominal intervals of five minutes and 90 seconds, respectively (`0x173C5–0x17410`). Mode 4 also restores its target volume and requests D.IN.

**[P]** These routines can overwrite saved settings. A user adjustment that appears to revert automatically is therefore consistent with an active Shop mode. See chapter 10.

## 6.11 Distinguishing mute, missing input and protection

**[I]** For repair diagnosis, the MICOM code suggests checking the following conditions separately.

| Symptom or state | Relevant code and interpretation |
|---|---|
| MUTE displayed | **[P]** Check local bit `0x0002` and the display path `0x0A54A`. Other mute reasons may coexist. |
| TV SPEAKER or S MUTE displayed | **[P]** Check `0xD83C`, source-local route state and mask `0x0100` at `0x098E5`, `0x084A1` and `0x0C704`. |
| VOLMIN | **[P]** Zero volume has its own mask reason at `0x0A16C–0x0A173`. |
| Silent briefly after a source or effect change | **[P]** Examine the source transition, deferred effect and delay timers at `0x095EE`, `0x0C5D4`, `0x0C0A0` and `0x0C36B`. |
| ARC selected but silent | **[I]** Distinguish ARC selection `0x09A65`, the MAIN selector `0x0B297`, digital route `0x0CE6C`, speaker routing `0x098E5` and activity `0x08449`. |
| Volume gradually falls at high settings | **[P]** Check the effective ceiling `0xDDC0` and limiter `0x09E61`. |
| `PROT!` followed by shutdown | **[P]** Inspect the separate local-device status supervisor `0x1882F` and shutdown path `0x05A1C`. |

**[P]** Local mute also reaches the register controller `0x1872C`. Routine `0x183E5` writes register `0x29` on all three targets. The ordinary mute arguments produce `0x0F`, and the ordinary unmute arguments produce `0x0C` (`0x18732–0x1874E`). Volume zero additionally invokes `0x18360` from `0x0A177`.

**[P]** The protection supervisor reads register `0x0F` on the three targets at `0x18853–0x1888F`. A set bit `0x10` on any target enters the response at `0x188B8`. Repeated detections can set `0xE7C9` at `0x188FD`. The power supervisor checks this flag through `0x189B8`, displays `PROT! ` from `0x03000`, and requests shutdown reason 7 at `0x05A1C–0x05A41`.

**[U]** The physical fault represented by register `0x0F` bit 4 cannot be identified from these instructions alone.

## Open questions

- **[U]** The exact identities, channel allocation and gain calibration of the three local audio targets addressed through `0x17E90` remain unknown.
- **[U]** The MAIN processor's interpretation of the effect parameters, including SPORTS value `0x0A`, and its internal Smart Volume algorithm require separate MAIN analysis (`0x0B728`, `0x0B748`).
- **[U]** The precise format of the `B1 03` parameter block, the purpose of the rejected second settings block, and the meaning of settings offset `0x2B` remain unresolved (`0x0BC30`, `0x0C775`, `0x0C2E9`).
- **[U]** The `0x0400`, `0x2000`, `0x4000` and `0x8000` mask cases lack a demonstrated ordinary HW-H600 activation sequence (`0x0B1B3`, `0x0C2F0`, `0x09C98`).
- **[U]** The CEC speaker-notification route is statically established, but its actual use during the observed ARC failure was not measured (`0x109E2`, `0x09B6D`, `0x099F5`).
- **[U]** No live register readings, processor-bus captures or independent hardware tests were performed for this chapter. The hardware observations cited above are limited to the supplied single-unit evidence.

## Verification anchors (CLAIMS)

```claims
XREF 0b572 00b6b
INS 00a4c mov1 [0xfff07].6, cy
INS 0b685 mov [0xddaa], #0x67
INS 0b297 movw AX, #0x6
INS 0cedf set1 [0xde12].0
INS 0ce61 mov L, #0x2
INS 0cf18 mov X, #0xc8
XREF 0cf1a 02608
BYTES 1bcd8 fd 38 09 39
BYTES 09b73 4c 04 61 f8 ee f4 00
BYTES 10a09 c1 50 0f c1 50 03 fc cc 51 00
XREF 0991e 0c704
BYTES 0c704 f0 e1 fc b8 a5 00
BYTES 0c6fc f0 e1 fc de a5 00
INS 0a5c8 movw [0xd862], AX
INS 0a5f5 movw [0xd862], AX
BYTES 0a5d4 61 e8 fc 2a 9d 00
BYTES 0a601 61 f8 fc 0a 9d 00
XREF 09d0e 0b69a
INS 0b6d0 mov [0xddaa], #0x6e
INS 0b6e3 mov [0xddab], #0x2
XREF 0b6e9 1872c
INS 09d74 mov [0xd85f], #0x32
INS 09ffb mov A, #0x14
INS 09e62 mov L, #0x2c
INS 0b69c mov [0xddaa], #0x66
INS 0b6a8 mov A, [0xddc0]
XREF 0b6bc 184df
STR 03914 "VOLMIN"
STR 0391b "VOLMAX"
BYTES 04f5e 00 45 4b 51 57 5d 63 69 6f 75 7b
BYTES 04f86 b7 bb bf c1 c3 c5 c7 c9 cb cd cf
BYTES 04fc4 2b 2b 24 21 26 2c
BYTES 04fca c9 ca cb cc cd ce cf d0 d1 d2 d3 d4 d5
INS 0b7ac mov [0xddaa], #0x6d
BYTES 1bcf4 22 3a 2b 3a 31 3a 38 3a 3f 3a
INS 0b734 add A, #0x7
BYTES 1bd08 6f 3a 81 3a 92 3a a7 3a ba 3a
INS 0b74a mov [0xddaa], #0x83
INS 0b761 mov [0xddaa], #0x73
XREF 0c634 0bfa8
XREF 0c65b 0bfd9
XREF 0c0b5 0bfd9
INS 0ca61 inc [0xde0b]
INS 0bc7c mov [0xddaa], #0xb4
INS 0c3dc cmpw AX, #0x12c
INS 0c3e4 addw AX, #0x19
INS 0b713 mov [0xddaa], #0x6b
XREF 14a56 18786
BYTES 1bd92 e8 3e fa 3e 0d 3f 20 3f 33 3f
```
