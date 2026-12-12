# 03. IR remote protocol, key table and key dispatchers

## Summary

- **[P]** The HW-H600 MICOM 1005.1 receives IR through a timer-capture interrupt at `0x00367`, which calls the decoder at `0x07CC2`.
- **[P]** A complete frame contains a 16-bit customer code `0x0F30`, a separator, four additional bits and a 16-bit command word (`0x07D94–0x07E14`).
- **[P]** Command validation uses an exact 37-entry word lookup. The exceptional word `0x9000` really can produce key 28 (`0x07BE4`, `0x1BB5C`).
- **[P]** The receiver generates press, repeat and release events. The common dispatcher suppresses the first four repeats (`0x07A30–0x07A41`).
- **[P]** An ordinary long press requires 42 successfully processed frames, including the initial press (`0x0792C–0x07954`, `0x12F57`).
- **[P]** Hotel mode selects the alternate on-state dispatcher. The applied TV-speaker route selects a different restricted dispatcher (`0x075FC–0x07632`).
- **[P]** **Holding `8D` or `8A` in ordinary standby restores factory defaults and requests a restart** (`0x079CA–0x079D0`, `0x05585`).
- **[HW]** On one tested unit, daylight interfered with reliable reception. Even a burst of approximately 55 frames could be interpreted as a short press.

## 1. Receive hardware and timing

### 1.1 Interrupt and timer

**[P]** The interrupt vector at `0x00030` contains `0x0367`. The interrupt wrapper at `0x00367` saves the working registers, calls `0x07CC2` at `0x0037B`, restores the registers and executes `reti` at `0x00395`.

The initialization sequence is `0x05524 → 0x06F66 → 0x07B98 → 0x07B49`.

| Address | Register or operation | Interpretation |
|---|---|---|
| `0x07B9E` | Set `0xFFF21.7` | **[P]** Configure PM1.7 as an input. |
| `0x065FC–0x065FF` | Write `0x0005` to `0xF01B6` | **[I]** TAU0 prescaler TPS0, clock division by 32. |
| `0x07B49` | Set `0xF00F0.0` | **[I]** Enable TAU0 peripheral clock. |
| `0x07B4D–0x07B56` | Configure bit 6 of `0xFFFE6`, `0xFFFE2`, `0xFFFEA`, `0xFFFEE` | **[P]** Mask, clear the interrupt request and configure priority before starting capture. |
| `0x07B59–0x07B5C` | Write `0x0105` to `0xF0194` | **[I]** TMR02, channel 2 interval measurement. |
| `0x07B2A–0x07B34` | Unmask interrupt and set bit 2 of `0xF01B2` | **[I]** Start TAU0 channel 2 through TS0. |
| `0x07CC2–0x07CCD` | Read `0xFFF64`, check `0xF01A4` | **[I]** Read TDR02 and reject a capture with nonzero TSR02 status. |

**[I]** The register addresses, channel number, vector and port configuration identify the receiver input as **P17/TI02**, using **INTTM02**. The firmware measures intervals between selected input edges. The exact package pin and board connection remain unverified.

**[P]** The scheduler uses another channel of the same timer array. Its setup writes `0x02EE` (750) to `0xFFF1A` at `0x0661C`. The corresponding interrupt calls `0x06765` at `0x0034B`. See chapter 01.

### 1.2 Capture units

**[I]** Using the 24 MHz clock identified in earlier analysis, the prescaler at `0x065FC–0x065FF` gives:

\[
f_\text{capture}=\frac{24\,000\,000}{2^5}=750\,000\ \text{Hz}
\]

\[
1\ \text{count}=\frac{1}{750\,000}\ \text{s}
               =\frac{4}{3}\ \mu\text{s}
\]

This also agrees with the approximately 1 ms scheduler base implied by the 750-count reload at `0x0661C` and the measured IR leader.

**[P]** The decoder uses unsigned lower-inclusive, upper-exclusive comparisons. The following limits are the actual integer comparisons converted at the inferred clock rate. They describe captured intervals, without an additional correction for the timer's hardware counting convention.

| Interval | Accepted counts | Approximate accepted interval | Evidence |
|---|---:|---:|---|
| Global validity | 451–7200 | 601–9600 µs | `0x07CD3–0x07CE6` |
| Leader | 6451–7051 | 8601–9401 µs | `0x07CEF–0x07CFA` |
| Separator | 3450–4051 | 4600–5401 µs | `0x07D19–0x07D24` |
| Data zero | 600–900 | 800–1200 µs | `0x07D67–0x07D72` |
| Data one | 1350–1650 | 1800–2200 µs | `0x07D45–0x07D50` |

**[HW]** The tested unit responded to frames generated with a 4500 µs mark and 4500 µs space for the leader, customer code `0x0F30` sent least-significant bit first, a separator and a command followed by its inverse.

**[I]** The useful nominal edge intervals are therefore approximately 9000, 5000, 1000 and 2000 µs. The decoder does not separately compare the mark and space widths making up each interval (`0x07CC2–0x07D86`). Carrier frequency and duty cycle cannot be recovered from those comparisons.

## 2. Frame decoding

### 2.1 State and working storage

**[P]** The interrupt decoder and its periodic consumer share the following RAM locations.

| RAM | Function | Evidence |
|---|---|---|
| `0xD5DC` | Decoder state, 0 waiting for leader, 1 waiting for separator, 2 receiving bits | `0x07CE7–0x07D42` |
| `0xD5DD` | Field selector, 0 customer, 1 four-bit field, 2 command | `0x07D8F–0x07DE6` |
| `0xD5DE` | Received customer word | `0x07DA3` |
| `0xD5E0` | Completed customer word | `0x07DF2–0x07DF5` |
| `0xD5E2` | Completed command word | `0x07DEC–0x07DEF` |
| `0xD5E6` | 16-bit shift register | `0x07D52–0x07D7E` |
| `0xD5E8`, `0xD5E9` | Intermediate and completed four-bit-field storage | `0x07DD5–0x07DD8`, `0x07DF8–0x07DFB` |
| `0xD5EB` | Incomplete-frame timeout | `0x07D03`, `0x07E18–0x07E29` |
| `0xD5EC` | Bit counter | `0x07D5F`, `0x07D81`, `0x07D94` |
| `0xD5FE` | Captured interval | `0x07CC4` |
| `0xD60A` | Command word awaiting lookup | `0x07DFE–0x07E01` |
| `0xD60C` | Complete-frame flag | `0x07E04`, `0x07C58–0x07C82` |

### 2.2 Customer, separator and four additional bits

**[P]** A valid leader sets state 2, selects field 0 and loads `0xD5EB = 3` at `0x07CFC–0x07D03`.

For each valid data interval the decoder shifts the 16-bit accumulator right once. A one sets bit 15, and a zero clears it (`0x07D52–0x07D81`). This reconstructs a conventional least-significant-bit-first word after 16 intervals.

**[P]** At 16 bits the decoder saves the customer word, clears the accumulator and compares the saved word with `0x0F30`. A match selects the separator state. A mismatch resets the receive state (`0x07D94–0x07DBF`).

**[P]** There is no alternative customer-code comparison in this receive path. Every normally decoded complete frame passes the `0x0F30` check at `0x07DAA–0x07DB0`.

**[P]** The separator must satisfy the independent timing check at `0x07D16–0x07D24`. Success sets state 2 and field 1. Four further valid data intervals are required before the decoder advances to field 2 (`0x07D26–0x07D2A`, `0x07DC3–0x07DDF`).

There is an interesting implementation detail here.

**[P]** Four right shifts into a cleared 16-bit accumulator place those four incoming bits in bits 15–12. At `0x07DD5` the code reads the **low byte** of the accumulator and stores it at `0xD5E8`. Consequently, all 16 possible four-bit values produce zero in this location during normal reception. The accumulator is then cleared.

The completion code copies this byte to `0xD5E9` at `0x07DF8–0x07DFB`. I found no subsequent explicit read of `0xD5E9`.

**[I]** The field might originate from a protocol extension. Its duration matters to this decoder, but its value does not participate in key selection.

### 2.3 Command and inverse validation

**[P]** After another 16 bits, `0x07DEC–0x07E04` copies the complete command word to `0xD5E2` and `0xD60A`, then sets `0xD60C = 1`. The decoder clears its bit counter, state, accumulator and frame timeout at `0x07E07–0x07E14`.

The completed word is looked up by `0x07BE4`. The central comparison is:

```asm
07bfb addw AX, #0xe852
07bfe movw DE, AX
07bff movw AX, [DE]
07c00 cmpw AX, [HL+0x4]
07c03 bnz $0x7c46
```

**[P]** There is no independent XOR, complement or byte-sum validation. The entire received word must equal a table record. The search advances through 37 records and returns silently on exhaustion (`0x07BF0–0x07BF6`, `0x07C46–0x07C4E`).

This has two consequences:

- **[P]** An ordinary command with an incorrect inverse produces no key event unless the resulting word itself exists in the table. The receive task has already consumed the completed-frame flag at `0x07C7C`. This iteration also bypasses the ordinary no-frame release-counter increment (`0x07C7F–0x07C88`).
- **[P]** Entry 28 is reachable with the unusual byte pair **`00 90`**. ROM `0x1BB5C` contains `00 90 1C 00`, which matches word `0x9000` and returns decimal key 28. A transmitter automatically generating `00 FF` cannot produce this entry.

**[P]** The subsequent mapping at `0x07017` preserves index 28. None of the ordinary on-state or standby switches assigns it an action (`0x07398`, `0x0752D`, `0x078FE`). Reception and a visible result are separate questions.

### 2.4 Recovery from malformed frames

**[P]** An interval outside the global limits clears the decoder state and field selector at `0x07CE0–0x07CE6`. Invalid separator and data intervals also clear receive state (`0x07D2F–0x07D35`, `0x07D86–0x07D8C`).

These error exits do not all immediately clear the bit counter and accumulator. The complete reset routine `0x07B81` clears both, together with the receive state, timeout and pending-frame flag.

**[P]** The periodic task calls `0x07E18` at `0x07CBA`. This decrements the three-tick frame timeout and calls `0x07B81` on expiry. At 40 ms per task invocation, the nominal timeout budget is 120 ms, with the actual interval depending on the leader's position relative to the task.

**[I]** A damaged frame followed very quickly by another leader can encounter residual partial-frame state. This is an additional reason to distinguish transmitted frames from successfully decoded frames.

## 3. From decoded words to key events

### 3.1 The two mapping tables

**[P]** Reset copies initialized ROM data beginning at `0x1BA80` into RAM beginning at `0xE7E6` (`0x00107–0x0011A`). The IR table consequently occupies ROM `0x1BAEC–0x1BB7F`, RAM `0xE852–0xE8E5`.

Each record occupies four bytes:

| Offset | Meaning |
|---:|---|
| `+0` | Command byte |
| `+1` | Required second byte |
| `+2` | Decoder key index |
| `+3` | Zero in all 37 records |

**[P]** The search uses a four-byte stride at `0x07BF9`. On a match it reads byte `+2` at `0x07C0C` and `0x07C27`.

The callback installed at `0x06F9B–0x06FA1` is `0x07017`. It searches a second 37-entry table at ROM `0x03238`, using two-byte records (`0x07029–0x07056`). All 37 are identity mappings on this image.

**[P]** The decoder index and UI key index therefore agree for every row in the master table below. I checked all 37 records in both tables. Exactly one command pair fails the usual inverse relationship, entry 28.

The panel uses separate tables at `0x03282` and `0x0328A`, with UI indices 0, 1, 8 and 9 (`0x07067`, `0x070C0`). See chapter 04.

### 3.2 Press, repeat and release

**[P]** Initialization passes argument 3 to `0x07B98` at `0x06F97–0x06FA1`. The receiver adds one and stores 4 in `0xD608` (`0x07BD0–0x07BD3`).

The receiver's periodic callback is `0x07C4F`, registered with period `0x28` (40) at `0x07BBD–0x07BC6`. The scheduler's registration and execution routines are `0x06690` and `0x06765`. See chapter 01.

| Flag | Meaning | Generation |
|---:|---|---|
| 0 | Press | **[P]** Default for a matching record, including a different key or an expired previous key (`0x07BEB`, `0x07C0C–0x07C1D`). |
| 1 | Repeat | **[P]** Same index as `0xD600` and nonzero active counter `0xD606` (`0x07C0C–0x07C19`). |
| 2 | Release | **[P]** Active counter exceeds the threshold in `0xD608` (`0x07C88–0x07CB7`). |

**[P]** Every successful lookup sets `0xD606 = 1`, updates `0xD600` and invokes the registered callback using the event block at `0xD622` (`0x07C1C–0x07C42`).

With no completed frame, `0x07C8E` increments the active counter. The comparison at `0x07C91–0x07C97` retains values through 4 and releases at 5.

| Poll after last match | Counter if no frame arrives | Result |
|---:|---:|---|
| 0 | 1 | Matching frame processed |
| 1 | 2 | Still active |
| 2 | 3 | Still active |
| 3 | 4 | Still active |
| 4 | 5 → 0 | Release |

**[P]** A same-key frame available at the fourth poll takes the completed-frame branch before the timeout calculation. It still counts as a repeat. Four consecutive empty polls cause release, nominally **160 ms after the previous successful poll** (`0x07C58`, `0x07C88–0x07CA3`).

There is no distinct abbreviated repeat-frame recognition in `0x07CC2–0x07E17`. Repeats arise from repeated complete matching words.

**[P]** A different valid key replaces the active key and generates a fresh press. The lookup contains no intervening release callback for the previous index (`0x07C0C–0x07C42`).

### 3.3 The common repeat filter

**[P]** `0x07A00` receives the UI key, event flag and origin. The observed origins are IR 0 (`0x0703E–0x07056`), panel 1 (`0x07098–0x070AF`) and internal UART-generated events 2 (`0x131DF–0x131E9`). See chapter 09.

The common filter at `0x07A30–0x07A41` increments byte `0xE850` on flag 1. Its initialized value comes from ROM `0x1BAEA`.

- **[P]** Repeat counts 1–4 return without dispatch.
- **[P]** Repeat count 5 and subsequent counts pass.
- **[P]** A press or release clears the counter.
- **[P]** The counter is one byte. An exceptionally long uninterrupted stream encounters another suppressed interval when it wraps through zero.

The first repeat reaching the downstream dispatchers is therefore **frame 6**, counting the initial press as frame 1.

## 4. Hold timing and release actions

### 4.1 Countdown arithmetic

**[P]** `0x12F57` implements a saturating countdown. With the zero argument used by these key handlers, it:

1. Subtracts 40 from values of 41 or greater and returns false (`0x12F5F–0x12F6A`).
2. Changes a nonzero value of 40 or less to zero and returns true (`0x12F6C–0x12F76`).
3. Returns false for an already-zero value (`0x12F78–0x12F7C`).

The distinction between reaching zero and remaining at zero determines whether an action repeats.

| Counter | Initial value | Accepted repeats to expiry | First triggering frame |
|---|---:|---:|---:|
| `0xD5D6`, panel Source | `0x029A` = 666 | 17 | 22 |
| `0xE5CE`, TV SoundConnect | `0x0320` = 800 | 20 | 25 |
| `0xD5D8`, ordinary ON | `0x05BA` = 1466 | 37 | 42 |
| `0xD5DA`, ordinary standby | `0x05BA` = 1466 | 37 | 42 |
| `0xD798`, AUX | `0x05BA` = 1466 | 37 | 42 |
| `0xD7CA`, BT READY | `0x05BA` = 1466 | 37 | 42 |
| `0xE6C8`, Shop confirmation | `0x05BA` = 1466 | 37 | 42 |
| `0xD5DA`, Shop-active Vol− | `0x0C3D` = 3133 | 79 | 84 |

**[P]** Initializers are at `0x075F2`, `0x15345`, `0x07635`, `0x0792C`, `0x08596`, `0x08823`, `0x176A4` and `0x07924`, respectively.

For the standard hold:

\[
1466-36\times40=26
\]

The 37th accepted repeat expires the timer. Including the initial press and four suppressed repeats gives:

\[
1+4+37=\boxed{42\ \text{frames}}
\]

**[P]** The ordinary ON and standby handlers reload 1466 immediately after expiry (`0x07693–0x07699`, `0x07951–0x07954`). Continued repeats can therefore trigger the same threshold on frames **42, 79, 116, …**, provided the relevant dispatcher and state remain active.

The AUX and BT callback timers have different rearming rules. Their expiry branches do not reload the countdown (`0x085A2–0x085D2`, `0x0882F–0x08863`).

### 4.2 Frames versus elapsed seconds

**[P]** The countdown receives a 40-unit decrement **per dispatched repeat**. Its call sites are inside the repeat branches at `0x07641–0x07691` and `0x07935–0x0794E`.

**[I]** Thirty-seven decrements represent 1.48 seconds of nominal countdown accounting. The elapsed hold time depends on the spacing of complete accepted frames. From the first accepted frame to frame 42 there are 41 frame intervals.

| Effective frame spacing | First standard hold | Subsequent 37-frame period |
|---:|---:|---:|
| 40 ms | 1.64 s | 1.48 s |
| 80 ms | 3.28 s | 2.96 s |
| 100 ms | 4.10 s | 3.70 s |
| 120 ms | 4.92 s | 4.44 s |

The 40 ms row illustrates the task-rate limit. A complete physical IR frame contains many timed intervals, so the longer examples are more useful when evaluating a blaster.

### 4.3 On-state repeat and release

**[P]** A new press entering `0x075E4` initializes `0xD5D6`, refreshes the Shop timers through `0x17453`, selects the press dispatcher, then initializes `0xD5D8` and clears `0xD5D4` (`0x075F2–0x0763B`).

| Condition | Repeat or release action |
|---|---|
| Volume ± with applied route 0 | **[P]** Accepted repeats immediately call `0x07176` or `0x0718E` (`0x07646–0x07668`). |
| Source, origin 1, route 0 | **[P]** Accepted repeats count down `0xD5D6`. Expiry calls mute at `0x07145` (`0x0766D–0x07682`). |
| Source, origin 0, route 0 | **[P]** The origin test exits the repeat handler at `0x0766D–0x07672`. The panel hold-to-mute action is unavailable through this IR key. |
| General hold | **[P]** Expiry reloads `0xD5D8` and sets the hold-consumed byte `0xD5D4 = 1` (`0x07686–0x07699`). |
| Key 18, `86` | **[P]** Hold calls `0x07120 → 0x05D3E` to change Anynet+ (`0x076A6`). |
| Key 2, `7B` | **[P]** The additional hold action requires model index 2 (`0x076AC–0x076B5`). The HW-H600 uses index 4. |
| Panel Source release | **[P]** Calls `0x07104` only if `0xD5D6` is still nonzero (`0x076CF–0x076DA`). |
| Key 18 release | **[P]** With `0xD5D4 = 0`, ordinary operation calls `0x07282 → 0x178E2` for Dimmer. Active Shop mode substitutes `0x07133(1)` (`0x076E0–0x076F3`). |
| Key 2 release | **[P]** The deferred short action is model-2-specific (`0x076F9–0x07707`). |

**[P]** A successful `86` hold suppresses the Dimmer action on release. A broken hold that expires before the threshold can execute Dimmer instead.

## 5. How the dispatcher is selected

### 5.1 Common entry at `0x07A00`

**[P]** The first guard reads `0xD49B` through `0x0623E`. A value of 1 exits without dispatch (`0x07A05–0x07A0C`). The setter is `0x06224`. The subsequent helper `0x079FB` always returns 1 in this image, bypassing the restricted-key checks at `0x07A1A–0x07A2D`.

After repeat filtering, `0x05BA0` returns power state `0xD49A`.

| State and condition, in priority order | Destination | Evidence |
|---|---|---|
| ON, state 2 | Refresh activity through `0x09C8A → 0x08646` | `0x07A44–0x07A4D` |
| ON, `0xE579 = 1` | Service dispatcher `0x14579` | `0x07A51–0x07A65`, `0x143BA` |
| ON, `0xD848 = 1` | Restricted handler `0x075BF` | `0x07A67–0x07A7B`, `0x09C73` |
| ON, remaining events | Main on-state dispatcher `0x075E4` | `0x07A7D–0x07A8E` |
| ON, main handler returned zero | Source callback `0x097D9`, then `0x02AF4` | `0x07A90–0x07AAC` |
| Standby, state 0, `0xE5F8 = 1` | Hotel editor `0x15A7F` | `0x07AB6–0x07ADB` |
| Standby, `0xE5F9 = 1` | Secondary editor `0x15DB7` | `0x07ADD–0x07B02` |
| Standby, `0xE6BD = 1` | Shop confirmation `0x17668` | `0x07B04–0x07B18` |
| Ordinary standby | `0x078FE` | `0x07B1A–0x07B26` |
| Other power states | Return | `0x07AAF–0x07AB4` |

**[P]** The first two standby editors additionally forward key 0 to `0x078FE`. Shop confirmation takes exclusive control.

**[P]** `0x075BF` accepts only a new Power press and calls `0x05800(2)` at `0x075D4`. I found explicit clears of `0xD848` at `0x0928F`, `0x09848`, `0x098AF` and `0x09C39`, but no direct assignment of 1.

**[U]** The circumstances making this restricted handler active remain unresolved.

**[P]** `0x02AF4` saves and restores registers and returns without implementing another key action.

### 5.2 Ordinary, Hotel and TV-speaker presses

**[P]** The HW-H600 model-name pointer is the index-4 record at ROM `0x1BAC2`, RAM `0xE828`, pointing to `HW-H600` at `0x03160` (`0x06E38–0x06E44`). Its feature record is at `0x031E8`. See chapter 01.

The press path in `0x075E4` selects exactly one of these switches:

| Priority | Test | Switch |
|---:|---|---|
| 1 | `0x15811` returns 1 | `0x072E1`, Hotel |
| 2 | `0x09A50` returns zero | `0x07398`, ordinary |
| 3 | `0x09A50` returns nonzero | `0x0752D`, TV-speaker route |

**[P]** The selection is at `0x075FC–0x07632`. `0x15811` reads `0xE5F7`, restored from settings offset `0x18` at `0x15732–0x15744`. The Hotel editor saves it at `0x15A1A–0x15A25`. The corresponding text `HOTEL` is at `0x03E99`.

Thus the alternate dispatcher is selected by **Hotel mode**. Shop mode has a separate state byte `0xE6BC` and predicate `0x17708`.

**[P]** The Hotel switch handles keys 0, 2, 5–15, 18 and 36 (`0x072E5–0x07390`). Its distinctive actions include:

- Power uses shutdown reason 3 (`0x07319–0x0731C`).
- Key 6 calls Smart Volume through `0x07334 → 0x0714B → 0x0C108(1)`.
- Key 18 calls Dimmer immediately at `0x07384`. The general release handler still has its own key-18 test at `0x076E0`.
- Source and direct input keys are absent. The source routines also check Hotel mode at `0x09357` and `0x093EE`.

**[P]** Unhandled Hotel events can still reach the source callback through the return-value test at `0x07A90`.

### 5.3 What TV SPEAKER means

**[P]** `0x09A50` returns the applied speaker-route byte `0xD83C`. The requested route is `0xD83D`, copied into the applied byte at `0x097A9–0x097B4`.

The display routine `0x09939` uses RAM table `0xEA3E`, initialized from ROM `0x1BCD8`, to select `AVR SPEAKER` at `0x038FD` or `TV SPEAKER` at `0x03909`.

**[P]** Local mute uses a separate audio flag and handler at `0x0A61D`. Pressing Mute does not itself select the restricted `0x0752D` switch.

The restricted dispatcher contains three controls absent from ordinary on-state presses:

| IR | Action | Conditions |
|---|---|---|
| `87` | Anynet+ status/change | **[P]** `0x0756F → 0x07114 → 0x05D05`. Display state `0x13` permits changing the pending value. |
| `88` | Speaker selection | **[P]** `0x07577 → 0x07133(0) → 0x0995B`. Requires source capability, nonzero `0xD83E` and an expired `0xD4A8` guard. Display state 8 permits toggling. |
| `79` | Power Link status/change | **[P]** `0x07580 → 0x072B5 → 0x05BD2`. Both Anynet+ copies must be zero. An accepted press during display state 1 toggles the setting. |

**[P]** The speaker capability callback is at descriptor offset `+0x24`. ARC and HDMI return 1 (`0x0844F`, `0x08CE5`), D.IN returns the committed Anynet+ value (`0x08BA1–0x08BB5`), and AUX, BT, TV SoundConnect and USB return zero (`0x0863C`, `0x08A61`, `0x15395`, `0x0902A`).

**[HW]** Three-frame `79` bursts produced no visible response on the tested unit while playing optical audio in D.IN.

**[I]** A zero applied speaker-route byte explains that result, although the observation does not establish the actual RAM value or successful decoding of those bursts.

For Power Link and Anynet+ state changes, see chapter 07 at `0x05BD2`, `0x05D05` and `0x05D3E`. For speaker-route events, see chapter 08 at `0x099F5`.

## 6. Master IR key table

**[P]** This table combines all 37 physical lookup records with the ordinary ON switch (`0x07398`), TV-speaker switch (`0x0752D`), repeat and release paths (`0x07641–0x07707`), standby switch (`0x078FE`) and source callbacks (`0x097D9`).

Entry and key are decimal. Both command columns are hexadecimal bytes in reception order. A dash means no additional action in the indicated dispatcher on this model. The source column describes fallback behavior when the preceding handler leaves the event available.

**[I]** Transport names describe the likely function of the verified outgoing commands. Exact MICOM command values appear in section 7.

| Entry | ROM | Cmd | Byte 2 | Key | ON, ordinary short | ON, TV SPEAKER short | ON hold | Standby short | Standby hold | Source-specific behavior |
|---:|---|:---:|:---:|---:|---|---|---|---|---|---|
| 0 | `0x1BAEC` | `70` | `8F` | 0 | Power off | Power off | — | Wake | — | — |
| 1 | `0x1BAF0` | `75` | `8A` | 1 | Cycle source | Cycle source | — | — | Toggle Bluetooth POWER | Panel has a separate hold action |
| 2 | `0x1BAF4` | `7B` | `84` | 2 | Sound Effect | — | — | — | Shop setup, conditional | USB, volume 0 |
| 3 | `0x1BAF8` | `87` | `78` | 3 | — | Anynet+ | — | — | — | — |
| 4 | `0x1BAFC` | `88` | `77` | 4 | — | Speaker selection | — | — | — | Source capability required |
| 5 | `0x1BB00` | `71` | `8E` | 5 | Mute/unmute | — | — | — | — | — |
| 6 | `0x1BB04` | `7C` | `83` | 6 | — | — | — | — | — | Smart Volume in Hotel mode |
| 7 | `0x1BB08` | `81` | `7E` | 7 | Surround | — | — | — | Shop 3, conditional | HDMI, volume 0, SW +1 |
| 8 | `0x1BB0C` | `77` | `88` | 8 | Volume + | — | Repeat + on local route | — | — | Also used by Shop confirmation |
| 9 | `0x1BB10` | `78` | `87` | 9 | Volume − | — | Repeat − on local route | — | Shop 1 or Shop exit | Hotel version wake |
| 10 | `0x1BB14` | `7A` | `85` | 10 | Show woofer | — | — | — | — | Arms adjustment |
| 11 | `0x1BB18` | `82` | `7D` | 11 | Woofer + | — | — | — | — | — |
| 12 | `0x1BB1C` | `83` | `7C` | 12 | Woofer − | — | — | — | — | — |
| 13 | `0x1BB20` | `7E` | `81` | 13 | Show Audio Sync | — | — | — | Version wake | D.IN, AUX, HDMI, ARC |
| 14 | `0x1BB24` | `84` | `7B` | 14 | Audio Sync + | — | — | — | Version wake | D.IN, AUX, HDMI, ARC |
| 15 | `0x1BB28` | `85` | `7A` | 15 | Audio Sync − | — | — | — | — | Service digit 0 |
| 16 | `0x1BB2C` | `89` | `76` | 16 | Source callback | Source callback | BT INIT or AUX TEST | — | Hotel setup | USB Repeat, BT READY, AUX volume 0 |
| 17 | `0x1BB30` | `7D` | `82` | 17 | — | — | — | — | — | — |
| 18 | `0x1BB34` | `86` | `79` | 18 | Dimmer on release | Dimmer on release | Anynet+ | — | — | Shop changes release action |
| 19 | `0x1BB38` | `79` | `86` | 19 | — | Power Link | — | — | — | Anynet+ gates apply |
| 20 | `0x1BB3C` | `8B` | `74` | 20 | Adjust − or Previous | Previous | — | — | Diagnostic wake | BT and USB Previous |
| 21 | `0x1BB40` | `8D` | `72` | 21 | Source callback | Source callback | — | — | **INIT / reset** | BT command `03`, USB Stop |
| 22 | `0x1BB44` | `8A` | `75` | 22 | Source callback | Source callback | AUX auto-off or TV reconnect | — | **INIT / reset** | BT Play, USB Play/Pause |
| 23 | `0x1BB48` | `8C` | `73` | 23 | Adjust + or Next | Next | — | — | Shop 2, 4 or 5, conditional | BT and USB Next |
| 24 | `0x1BB4C` | `8E` | `71` | 24 | Empty handler | Empty handler | — | — | — | — |
| 25 | `0x1BB50` | `8F` | `70` | 25 | — | — | — | — | — | — |
| 26 | `0x1BB54` | `90` | `6F` | 26 | — | — | — | — | — | — |
| 27 | `0x1BB58` | `91` | `6E` | 27 | Select TV | Select TV | — | — | — | TV SoundConnect |
| 28 | `0x1BB5C` | `00` | `90` | 28 | — | — | — | — | — | Exceptional command pair |
| 29 | `0x1BB60` | `93` | `6C` | 29 | Select D.IN | Select D.IN | — | — | — | ARC special case |
| 30 | `0x1BB64` | `94` | `6B` | 30 | Select AUX | Select AUX | — | — | — | — |
| 31 | `0x1BB68` | `95` | `6A` | 31 | Select USB or BT | Select USB or BT | — | — | — | USB → BT, otherwise USB |
| 32 | `0x1BB6C` | `96` | `69` | 32 | Select BT | — | — | — | — | — |
| 33 | `0x1BB70` | `97` | `68` | 33 | — | — | — | — | — | — |
| 34 | `0x1BB74` | `98` | `67` | 34 | Tone selector | — | — | — | — | Treble, Bass, SW |
| 35 | `0x1BB78` | `9D` | `62` | 35 | Bluetooth POWER | Bluetooth POWER | — | — | — | Show, then toggle |
| 36 | `0x1BB7C` | `BF` | `40` | 36 | Enter TEST | Enter TEST | — | — | — | Service dispatcher takes over |

### 6.1 Ordinary press evidence and corrections

**[P]** The normal switch uses a cumulative subtract-and-branch sequence. Its `sk%c1` disassembly placeholders require checking the opcode bytes. For example, `61 F8` is skip-if-nonzero and `61 E8` is skip-if-zero.

**[P]** Earlier analysis misplaced the direct D.IN and AUX commands and omitted the USB/BT selector. The sequence after key 27 subtracts **2**, then decrements successively at `0x0740E–0x07424`.

| Key | Normal case | TV-speaker case | Result |
|---:|---|---|---|
| 27 | `0x074A9` | `0x0758E` | `0x0728F(4)` |
| 29 | `0x074BB` | `0x07597` | `0x0728F(0)` |
| 30 | `0x074C2` | `0x0759E` | `0x0728F(1)` |
| 31 | `0x074C9` | `0x075A5` | `0x07299` |
| 32 | `0x074B2` | Absent | `0x0728F(3)` |

**[P]** `0x07299` reads the model feature through `0x06EE5`. Its index-4 feature byte at `0x031EA` is 1, selecting `0x0945A`. That routine requests source type 3 when the current type is 5 and type 5 otherwise (`0x09465–0x09479`).

`0x093E8` checks source availability and current state. It suppresses a redundant direct D.IN request while already in ARC (`0x09426–0x09434`). See chapter 05.

### 6.2 Display-first controls

**[P]** A short press can merely open a setting's display. A subsequent press while that display remains active performs the adjustment.

| Control | Case and handler | Display-state test |
|---|---|---|
| Sound Effect | `0x0745B → 0x07110 → 0x0C009` | 5, `0x0C00A–0x0C013` |
| Surround | `0x074F9 → 0x07155 → 0x0C175` | `0x25`, `0x0C176–0x0C17F` |
| Volume ± | `0x07478/0x07482 → 0x0A2D9/0x0A314` | `0x0E`, with `0xD868` guard |
| Woofer ± | `0x0750B/0x07514 → 0x0A48C/0x0A4B8` | 7 |
| Audio Sync ± | `0x074E7/0x074F0 → 0x0C3CF/0x0C412` | 2, adjustment step 25 ms |
| Bluetooth POWER | `0x0751D → 0x0774B` | `0x26`, `0x07755–0x07770` |

**[HW]** The tested unit showed the current volume on the first press and changed it by one step on following presses.

**[P]** Audio Sync availability is checked at `0x0723A`. Following the transition guard at `0x09CC9`, source types 5, 3 and 4 produce `NOT AVAILABLE` through `0x17B21`, ROM `0x040B5`.

**[P]** Keys 10 and 13 arm `0xD5D3` through `0x072B9` and `0x072C9`. Keys 20 and 23 then adjust the displayed woofer or sync setting through `0x071E4` and `0x071A6`. The display expiry path clears the arm flag at `0x177C9 → 0x072B1`.

**[P]** The tone display takes priority in those adjustment handlers. Key 34 reaches `0x0CA42`, which skips selector index 1 and cycles through 0, 2 and 3 on this model (`0x0CA58–0x0CA8D`). The first two select Treble and Bass from ROM `0x1BD18`, RAM `0xEA7E`, and index 3 selects SW at `0x0C9C4`.

For the audio settings and limits, see chapter 06. For display state management, see chapter 04 at `0x1792C` and `0x17969`.

## 7. Source-specific fallback handlers

### 7.1 Callback selection

**[P]** `0x097D9` indexes the current source descriptor through `0xD83A` and `0xD822`. It loads the far function pointer at descriptor offset `+0x18` and calls it at `0x09802`, passing the key and event flag.

The index-4 source configuration record at ROM `0x1BCB4`, RAM `0xEA1A`, contains the pointer to the initializer list at ROM `0x1BBFC`, RAM `0xE962`. `0x092A3` constructs the runtime descriptor list.

| Source type | Initializer | ROM descriptor | Key callback |
|---|---|---|---|
| 0 D.IN | `0x08AC9` | `0x03774` | `0x08B8C` |
| 1 AUX | `0x084CE` | `0x03642` | `0x0858E` |
| 2 HDMI | `0x08C24` | `0x037D8` | `0x08CD8` |
| 3 BT | `0x086AB` | `0x036B2` | `0x08815` |
| 4 TV SoundConnect | `0x1518A` | `0x03D7A` | `0x1531D` |
| 5 USB | `0x08D50` | `0x0383C` | `0x08EEC` |
| 6 TV ARC | `0x08393` | `0x035DE` | `0x08442` |

**[P]** D.IN, HDMI and ARC have empty key callbacks (`0x08B8C–0x08B91`, `0x08CD8–0x08CDD`, `0x08442–0x08447`).

**[P]** Fallback depends on the main handler's return value. Some ordinary actions deliberately return zero after acting, including Mute and Volume (`0x0746E–0x07489`). The adjustment paths return their own handled status (`0x0748C–0x0749D`).

### 7.2 Bluetooth

**[P]** `0x08815` distinguishes BT READY (`0xD7AC = 1`) and BT CONNECTED (`0xD7AC = 2`). The corresponding strings are at `0x0370B` and `0x03714`, indexed through ROM `0x1BB92`, RAM `0xE8F8`, by `0x088BA`.

In READY, a press loads `0xD7CA = 1466`. An expiring repeat of key 16 calls `0x0BD21` and displays `BT INIT` from `0x036FC` (`0x08819–0x0885D`). The outgoing command is `7A 00` at `0x0BD21–0x0BD2E`.

**[U]** The precise scope of the Bluetooth module's initialization, including which pairing records it clears, requires separate confirmation.

In CONNECTED, only flag 0 reaches the transport switch (`0x08866–0x08896`).

| Key | IR | Callback target | Queued bytes | Interpretation |
|---:|---|---|---|---|
| 20 | `8B` | `0x0880D → 0x0B813` | `06 00` | **[I]** Previous |
| 21 | `8D` | `0x08806 → 0x0B7DA` | `03 00` | **[I]** Stop |
| 22 | `8A` | `0x08802 → 0x0B7C7` | `02 00` | **[I]** Play/resume |
| 23 | `8C` | `0x08811 → 0x0B800` | `05 00` | **[I]** Next |

**[P]** The command bytes and enqueue calls at `0x0B590` are present in the MICOM. The receiving processor's interpretation is outside this chapter. See chapter 09.

### 7.3 AUX

**[P]** The AUX callback at `0x0858E` loads `0xD798 = 1466` on press and release, then counts down on accepted repeats.

- Key 16 (`89`) at volume zero enters TEST through `0x085AF–0x085BB → 0x14523`.
- Key 22 (`8A`) toggles AUTO POWER DOWN through `0x085C1–0x085C6 → 0x08661`.

**[P]** The latter saves settings offset `0x23` at `0x0867A`. Its display table is ROM `0x1BB8C`, RAM `0xE8F2`, pointing to `0x0367A` and `0x0368F`. See chapter 07.

### 7.4 USB

**[P]** `0x08EEC` requires `0xD7DA = 4` and flag 0. Its five cases are:

| Key | Target | Operation |
|---:|---|---|
| 16 | `0x08E21` | Repeat selection. Increment when `0xD7F4 = 1`, wrapping through four modes. |
| 20 | `0x08E9E` | Previous in playback states 1 or 2. Resume if previously paused. |
| 21 | `0x08E7E` | Stop and clear repeat state if playback state is nonzero. |
| 22 | `0x08E41` | Change stopped/paused to playing, otherwise pause. |
| 23 | `0x08EC5` | Next in states 1 or 2. Resume if previously paused. |

**[P]** The repeat display strings OFF, FILE, ALL and RANDOM are selected through ROM `0x1BB9A`, RAM `0xE900`, at `0x08E03`. The pause command is `04 00` at `0x0B7ED`, distinct from the stop command `03 00`. See chapter 09.

### 7.5 TV SoundConnect

**[P]** `0x1531D` ignores states 0, 6 and 7. For eligible states, key 22 uses the 800-count timer at `0xE5CE`. Other keys, fresh presses and releases reload the timer (`0x15334–0x15356`, `0x1537E`).

After 20 accepted repeats, the handler calls `0x0B35D → 0x0B868(1)`, queuing `96 01`. If `0xE5D0` is zero, it sets state 7 and calls `0x152F7` and `0x154B5` (`0x15363–0x15378`).

**[P]** State 7 selects `TV RECONNECT` at `0x03E18` through ROM `0x1BD7A`, RAM `0xEAE0`. This is a separate hold from the AUX behavior of the same key.

## 8. Standby commands and special editors

### 8.1 Ordinary standby

**[P]** `0x078FE` accepts only Power for immediate wake (`0x0790C–0x07911 → 0x0574B`). Other presses initialize the standby timer. Releases have no equivalent action (`0x079E9–0x079F2`).

Each accepted repeat refreshes `0xD4A0` through `0x05694`, then decrements `0xD5DA` (`0x0793D–0x0794E`).

The complete nonempty hold switch is:

| Key | IR | Case | Action |
|---:|---|---|---|
| 1 | `75` | `0x07999` | `0x07721` changes and saves Bluetooth POWER through `0x08A77`. |
| 2 | `7B` | `0x079D6` | Hotel selects the empty `0x159B7` path. Otherwise request Shop setup through `0x077C3`. |
| 7 | `81` | `0x079C1` | Request Shop variant 3 through `0x077C8(3)`. |
| 9 | `78` | `0x0797F` | Hotel requests version wake. Otherwise request Shop variant 1 or exit. |
| 13, 14 | `7E`, `84` | `0x079A5` | Version-display wake through `0x07792`. |
| 16 | `89` | `0x07993` | Hotel setup through `0x077A6 → 0x1596A(1)`. |
| 20 | `8B` | `0x0799F` | Diagnostic wake through `0x077B3`. |
| 21, 22 | `8D`, `8A` | `0x079D0`, `0x079CA` | **Restore defaults and restart through `0x077A2 → 0x05585`.** |
| 23 | `8C` | `0x079AB` | Try Shop variants 2, 4 and 5 in that order. |

**[P]** `0x07792` sets version-display state `0xD4AA` through `0x05FD7`, then branches to ordinary wake at `0x0574B`.

**[P]** Key 20 sets `0xD492` through `0x062E8` before waking. Startup consumes this flag at `0x059CF–0x059D8`. The diagnostic routine `0x062EC` displays `RE %d` and `PO %d` using ROM `0x03131` and `0x03137`. See chapter 07.

### 8.2 Reset warning

> **[P] Avoid holding `8D` or `8A` in standby unless factory initialization is intended.** Both enter `0x05585`. It forces settings initialization through `0x05445(1)`, displays INIT and OK through `0x17A9C`, then calls the restart path at `0x0556D`. The calls are at `0x05598`, `0x0559C` and `0x055A0`.

**[P]** `0x17A5C` uses the strings at `0x040A1` and `0x040A7`. The forced defaults routine flushes the settings image at `0x05496`. See chapters 02 and 10.

**[HW]** On the tested unit, initialization through service code `00` erased an existing Bluetooth pairing. The standby reset was not independently confirmed on hardware.

### 8.3 Hotel editor, `0xE5F8`

**[P]** `0x1596A(1)` checks for source type 1, AUX, through `0x0939E` and volume zero through `0x0A0A9`. On success, `0x1597E` sets `0xE5F8`, displays `HOTEL` and copies the two settings into editable bytes `0xE60D` and `0xE60F`.

The standby dispatcher now uses `0x15A7F`. Only new presses reach its editing switch.

| Key | Handler | Action |
|---:|---|---|
| 8 | `0x1587D` | Increase VM, maximum 50 |
| 9 | `0x1589E` | Decrease VM, minimum 0 |
| 20 | `0x1594A` | Decrease VI, minimum 0 |
| 23 | `0x15929` | Increase VI, maximum 20 |
| 22 | `0x159EB` | Save both values and enable Hotel mode |
| Other | `0x15A77` | Display SET NO, disable Hotel mode and leave editing |

**[P]** In particular, `0x15A94 → 0x15AB1 → 0x1594A` makes `8B` an adjustment key in this editor. It no longer invokes the ordinary standby diagnostic wake.

**[I]** VM and VI denote maximum and initial volume. The stored values are read into the audio limits at `0x09EDA–0x09EEE`.

**[P]** Saving writes settings offsets `0x19`, `0x1A` and `0x18`, flushes them and clears `0xE5F8` (`0x159EB–0x15A38`). The enabled state `0xE5F7` remains set. See chapter 10.

### 8.4 Secondary editor, `0xE5F9`

**[P]** `0x159BE` reads this flag. When it equals 1, `0x07ADD–0x07AEC` sends standby events to `0x15DB7`.

That switch uses keys 8 and 9 to change characters, 20 and 23 to move the cursor, and 22 to advance or save (`0x15DD7–0x15DEF`). The editing routines are `0x15B56`, `0x15BF8`, `0x15CD4`, `0x15CAA` and `0x15CE2`.

**[P]** Its two editable fields occupy five bytes at `0xE5FA` and four bytes at `0xE5FF`. The save path writes settings offsets `0x3C` and `0x41` and clears the flag (`0x15D69–0x15DAE`). Cancellation also clears it at `0x15DF9`.

**[U]** I found no explicit setter for `0xE5F9` in this image. The raw address occurrences agree with the getter, two clears and a test at `0x15E07`. This editor's existence is proven, but an accessible IR entry sequence remains unverified.

### 8.5 Shop setup and confirmation, `0xE6BD`

**[P]** The stored Shop variant is `0xE6BC`, loaded from settings offset 8 at `0x17356`. `0xE6BD` is a separate pending-confirmation flag, cleared on initialization at `0x17365`.

There are two explicit ways to set it:

- `0x1746F(1)` requires USB and volume zero. It sets `0xE6BD` and `0xEB02` at `0x1748B–0x1748E`, then displays `SHOP MODE SET` and `PRSKEY` from `0x03F49` and `0x03F5B`.
- `0x174F0(1, variant)` stores the proposed variant at `0xE6C6` and sets `0xE6BD` at `0x17502–0x17505`. Its variant strings come from ROM `0x1BD9E`, RAM `0xEB04`.

**[P]** For model index 4, `0x077C8` applies these entry conditions when Shop mode is inactive:

| Variant | Standby key | Required state | Evidence |
|---:|---|---|---|
| 1 | Vol− | No additional source/volume condition | `0x077DE–0x077EE` |
| 2 | Next | AUX, volume 0 | `0x077F6–0x07819` |
| 3 | Surround | HDMI, volume 0, raw woofer 7 | `0x07821–0x07849`, `0x07897` |
| 4 | Next | TV SoundConnect, volume 0 | `0x078A3–0x078C8` |
| 5 | Next | D.IN, volume 30, Surround value 1 | `0x078CF–0x078F7` |

The extra BT alternatives for variant 3 at `0x0784B–0x07895` require model indices 1 or 5. Raw woofer 7 represents displayed +1 because `0x0A373` subtracts six.

**[P]** With an active Shop variant, `0x077CA–0x077D6` requests the off path at `0x17537`. The Vol− hold initializer then uses the longer 3133-count threshold (`0x07917–0x07927`), independent of the Hotel test performed at expiry.

**[P]** Pending Shop confirmation takes over standby keys at `0x17668`. With `0xEB02 = 1`, key 22 commits through `0x1758A(1)` and requests wake through `0x0569B(1)`, while key 8 cancels. In the variant-selection path, key 8 arms the hold timer and its qualifying repeat confirms at `0x176C3`. Other presses normally cancel. The commit routine stores the proposed variant when requested and clears both confirmation flags (`0x17591–0x175B1`).

For the resulting demonstration behavior and settings changes, see chapter 10.

## 9. Service-mode diversion

**[P]** Key 36, `BF`, enters the service handler from all three press switches at `0x0738C`, `0x074D5` and `0x075B3`, through `0x072DD → 0x14523`.

Entry displays `TEST`, clears the digit state and sets `0xE579 = 1` (`0x14523–0x1454E`). Subsequent ON events take `0x07A51–0x07A60 → 0x14579`, ahead of the ordinary key dispatcher.

**[P]** Normal digit entry accepts flag 0. The button-test case has separate rules (`0x1457D–0x14595`). Service key 15, `85`, writes digit zero at `0x14789–0x14790`. Two entered digits execute through `0x14ACC → 0x148FF`.

**[P]** The sequence `BF`, `85`, `85` therefore reaches service code `00` and its defaults path at `0x14971 → 0x0625B`. This is another **INIT** operation. Repeated `85` frames belonging to one uninterrupted press do not constitute two ordinary digit-entry presses.

**[HW]** Three hardware trials of that sequence produced TEST, 0, 00, INIT, OK, version screens and eventual standby.

See chapter 10 for the service code table and its reset behavior.

## 10. Why a blaster hold can fail

**[P]** The firmware imposes three separate requirements for an ordinary standby hold:

1. Each frame must pass the timing and customer checks at `0x07CC2–0x07E17`.
2. Its complete command word must match `0x07BE4`, and successive accepted frames must remain within the repeat window at `0x07C4F`.
3. The sequence must survive four suppressed repeats and then produce 37 accepted repeats at `0x07A35–0x07A3E` and `0x07943–0x07954`.

**[I]** For example, at a 100 ms frame cadence, losing one complete frame creates an approximately 200 ms interval between successful frames. That can exceed the four-poll release window. The next successful frame starts a fresh press and reloads the standby countdown.

The same failure on key `86` can explain a Dimmer response during an attempted Anynet+ hold. The release handler sees a clear hold-consumed flag at `0x076E0` and performs the short action.

**[HW]** Single frames were frequently missed in daylight on the tested unit. Three back-to-back frames generally counted as one press. Approximately 55 transmitted `86` frames produced `DIMMER OFF`. Standby holds of `7E` and `8D` produced no visible response.

**[I]** Those observations are consistent with interrupted repeat streams. They do not establish that the standby handlers are disabled. The firmware counts successfully processed events, and an optical blaster has no direct indication of that count.

For checking reception, Volume is a useful visible control (`0x07478`, `0x0765B`). Avoid using the two standby reset commands as reception tests.

## Open questions

- **[U]** The exact physical receiver connection, input-edge polarity, oscillator accuracy, carrier frequency and duty cycle have not been verified electrically. The P17/TI02 identification and microsecond conversion derive from the firmware configuration at `0x065F8` and `0x07B49`.
- **[U]** The intended meaning of the four additional bits remains unknown. The stock implementation discards their information through the low-byte read at `0x07DD5`.
- **[U]** The purpose of the exceptional `00 90` table record at `0x1BB5C` is unknown. Its lookup reachability is established. A visible use for key 28 remains unidentified.
- **[U]** No direct enabling write was located for `0xE5F9` or `0xD848`. Indirect initialization or an unused firmware feature remains possible (`0x159BE`, `0x09C73`).
- **[U]** The exact real-world repeat cadence and sustained-hold reliability of the original remote have not been measured. The frame thresholds are established by the countdown and event code.
- **[U]** The Bluetooth module's interpretation of individual transport and initialization commands requires independent confirmation. This chapter establishes the MICOM's outgoing requests at `0x0B590` and `0x0BD21`.

## Verification anchors (CLAIMS)

```claims
BYTES 00030 67 03
XREF 0037b 07cc2
INS 07b9e set1 [0xfff21].7
INS 07b59 movw AX, #0x105
INS 065fc movw AX, #0x5
INS 07cc2 movw AX, [0xfff64]
INS 07cef cmpw AX, #0x1933
INS 07cf7 cmpw AX, #0x1b8c
INS 07d19 cmpw AX, #0xd7a
INS 07d21 cmpw AX, #0xfd4
INS 07d45 cmpw AX, #0x546
INS 07d4d cmpw AX, #0x673
INS 07d67 cmpw AX, #0x258
INS 07d6f cmpw AX, #0x385
INS 07daa movw AX, #0xf30
INS 07dc9 cmp [0xd5ec], #0x4
INS 07e04 oneb [0xd60c]
INS 07bf1 cmpw AX, #0x25
INS 07bfb addw AX, #0xe852
INS 07c00 cmpw AX, [HL+0x4]
BYTES 1bb5c 00 90 1c 00
BYTES 1bb60 93 6c 1d 00 94 6b 1e 00 95 6a 1f 00 96 69 20 00
BYTES 1bb7c bf 40 24 00
INS 06f97 movw AX, #0x3
INS 07bd2 inc A
INS 07c97 bnc $0x7cba
INS 07ca3 mov [0xd623], #0x2
INS 07a38 cmp [0xe850], #0x5
INS 12f5f cmpw AX, #0x29
INS 12f65 subw AX, #0x28
INS 0792c movw AX, #0x5ba
INS 07954 movw [0xd5da], AX
XREF 079ca 077a2
XREF 079d0 077a2
XREF 077a2 05585
XREF 07a60 14579
XREF 07a9b 097d9
XREF 075fc 15811
INS 15811 mov X, [0xe5f7]
XREF 07607 072e1
XREF 07620 07398
XREF 0762e 0752d
INS 07699 oneb [0xd5d4]
XREF 076a6 07120
INS 076e0 cmp0 [0xd5d4]
XREF 15ab1 1594a
INS 1748b oneb [0xe6bd]
INS 1597e oneb [0xe5f8]
XREF 074c9 07299
INS 09467 cmp A, #0x5
```
