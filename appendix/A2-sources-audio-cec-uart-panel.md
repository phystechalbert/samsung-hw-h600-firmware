# Appendix A2. Bugs, quirks and improvements: sources, audio, CEC/HDMI/I2C, UART/Bluetooth/USB, panel and display

## Summary

| ID | Finding | Category | Owner severity | Confidence |
|---|---|---|---|---|
| B1 | Audio Sync can consume the Source timer's expiry | Bug | Medium | High |
| B2 | One panel Source tap can advance twice | Bug | Low | High |
| B3 | Disabling Anynet+ can leave optical audio muted | Bug | Medium | High |
| B4 | Audio Sync can be reapplied to excluded sources | Bug | Low | High |
| B5 | Hotel startup volume can exceed its configured maximum | Bug | Medium | High |
| B6 | Failed HDMI reads can change the stored CEC address | Bug | Medium | High |
| B7 | HDMI version errors appear as valid numbers | Bug | Low | High |
| B8 | USB errors can indefinitely postpone automatic shutdown | Bug | Low | High |
| B9 | The tenth outstanding MAIN command discards the queue | Bug | Medium | High |
| B10 | UART button-test timeout wraps above 65 seconds | Bug | None | High |
| B11 | UART identification reply inherits an earlier field number | Bug | None | High |
| Q1 | Volume keys reveal the level and can unmute immediately | Quirk | Low | High |
| Q2 | Volume repeats can request a settings write every step | Quirk | Low | High |
| Q3 | A CEC Surround request can erase a sound preset | Quirk | Low | High |
| Q4 | Bluetooth disconnection can be displayed twice | Quirk | Low | High |
| I1 | Make Power Link accessible in ordinary speaker mode | Improvement | Medium | High |
| I2 | Report HDMI communication failures explicitly | Improvement | Low | High |
| I3 | Retry failed ARC configuration writes | Improvement | Medium | High |

The strongest owner-facing defects are the lost source-selection timeout, the optical speaker-route lock and the HDMI driver's use of failed reads as valid status. The observed ARC failure remains undiagnosed. Several independent firmware paths could produce silence after successful CEC negotiation.

**Verification.** The 131,072-byte MICOM 1005.1 image has SHA-256 `f0fa44bca66cd651908a1348ead71fd336fa3e46ba7a9858cc0a6d59a0c8a355`. Independent disassembly of 67 selected ranges reproduced all 9,175 listing instructions, including 156 conditional skips whose underlying bytes were inspected. All 40 entries in the claims block were checked against the listing or image.

**Notation.** [P] denotes static firmware evidence, [I] a derived consequence or interpretation, and [HW] the supplied observations from one unit. Confidence concerns the identified code behavior. Hardware reproduction remains prospective unless explicitly marked [HW]. Patch sizes are preliminary estimates of additional or replacement RL78 code and data.

## Bugs

### B1. Audio Sync can consume the Source timer's expiry

**Bug · Medium severity · High confidence**

**[P]** Source cycling loads `D844=800` at `0938B`, then asserts mute mask `0004` at `09394`. The ordinary tick at `09790` calls `12F57` with a zero default and starts the transition through `09798 → 094AB` only when that helper reports expiration.

The Audio Sync eligibility check at `0723A` calls a second consumer of the same timer.

```text
09cc9 onew AX
09cca push AX
09ccb movw AX, #0xd844
09cce call !0x12f57
```

`12F57` clears a positive remaining value of 40 or less and returns 1. An already-zero timer returns the caller's default instead (`12F6C`, `12F74`, `12F78`).

Consequently, when Audio Sync encounters exactly 40 remaining, it consumes the expiry. The next ordinary source tick sees zero and returns without calling `094AB`. The normal mask release at `0970A` is never reached through that selection.

**[I] Owner symptom.** A source label appears, playback stops, and the selected input fails to start. Another Source operation can recover it. Earlier Audio Sync presses also shorten the selection window by one tick each.

**Hardware confirmation.** Start with audible D.IN playback and AVR speakers. Sweep the interval between Source and an Audio Sync press across the final 40 ms of the nominal 800 ms selection window. Compare the pending and current input and, where accessible, `D844`, `D820` and `D862`.

**Possible fix.** Replace `09CC9` with a non-mutating test of `D844`. Approximately 8–14 bytes, low risk. Preserve the existing return convention.

### B2. One panel Source tap can advance twice

**Bug · Low severity · High confidence**

**[P]** The H600 panel table at `0328A` maps decoded index 2 to UI key 1. The callback at `070DC` supplies panel origin 1.

In ordinary AVR mode, `0744C–07455` defers a panel Source press until release. With applied route `D83C=1`, `07610` selects the alternate dispatcher instead. Its Source case at `07567` calls `07104` immediately.

The common release handler still executes:

```text
076d4 clrw AX
076d5 cmpw AX, [0xd5d6]
076d8 bz $0x770b
076da call !0x7104
```

The press initialized `D5D6` at `075F2`. The repeat branch at `07646` bypasses its Source countdown while the TV route is applied. A short tap therefore satisfies both paths.

**[I] Owner symptom.** With TV SPEAKER active, one physical Source tap can skip an input. Starting from D.IN, the pending selection can advance through AUX to HDMI before the selection window expires.

**Hardware confirmation.** Establish TV SPEAKER on D.IN, tap the physical Source button briefly, and film the displayed selection. Compare against the same operation with AVR SPEAKER active and against an IR Source press.

**Possible fix.** Defer panel-origin Source in the alternate dispatcher as well, or suppress the second action after an immediate press. Approximately 12–24 bytes, low to medium risk. Retest the long-press behavior separately.

### B3. Disabling Anynet+ can leave optical audio muted

**Bug · Medium severity · High confidence**

**[P]** Applying TV SPEAKER asserts mask `0100` at `0C704–0C706`. D.IN permits speaker selection only while committed Anynet+ is enabled, through descriptor slot `03798 → 08BA1`.

The Anynet+ commit routine changes the committed value **before** attempting to restore AVR speakers:

- `05C34` stores the new value in `D497`.
- `05C5D` calls `099F5` with requested route zero.
- `09A0A` invokes the current source's capability callback.
- `08BB5 → 05DCF` now returns zero on D.IN.
- `09A0D` consequently exits before updating `D83C` or applying the AVR route.

The normal speaker key checks the same capability at `0996E`. CEC speaker notifications subsequently fail the committed Anynet+ check at `09C11`.

The separate D.IN-local flag checked at `08BA8` does not guarantee recovery. The global CEC route setter writes `D83C/D83D` at `09A27`, independently of that local flag.

**[I] Owner symptom.** Turning Anynet+ off while optical playback is routed to TV speakers can leave `S MUTE` and silence in place. The speaker-selection key can then report `NOT AVAILABLE`. Ordinary source entry can restore the route through `096BF → 0958E`.

**[HW]** The observed unit entered `S MUTE` following a CEC System Audio off request. Anynet+ was subsequently disabled and Power Link became accessible. Continuous local audio immediately after disabling Anynet+ was not established.

**Hardware confirmation.** Reproduce that sequence with a continuous optical signal. After the Anynet+ commit, check local audio and the speaker key before changing sources. Then select AUX and return to D.IN. Monitor `D83C` and mask `0100` if available.

**Possible fix.** Restore the global AVR route before revoking D.IN capability, or allow an explicit return to AVR despite disabled capability. Approximately 16–36 bytes, medium risk because this changes speaker routing during CEC teardown.

### B4. Audio Sync can be reapplied to excluded sources

**Bug · Low severity · High confidence**

**[P]** `0723A` rejects Audio Sync adjustment on BT, TV SoundConnect and USB. The ordinary source transition explicitly sends zero delay for these sources at `0968C → 0C920 → 0C93C`.

Two other paths bypass that source-dependent policy.

1. An adjustment loads a 500-unit timer at `0C400` or `0C441`. Its expiry unconditionally sends the saved delay divided by 25 at `0C37E–0C387`. Ordinary source changes do not cancel this timer.
2. The common restoration routine `0C698` also sends the saved delay unconditionally at `0C6A4`. Startup reaches it through `059A0 → 0C8DC → 0C8F9`, then enters the saved source through state 3 at `0982A`, bypassing the normal state-2 delay selection.

The command builder at `0B711` submits `6B dd`.

**[I] Owner symptom.** A nonzero delay configured on a digital input could persist or reappear on Bluetooth or USB even though the adjustment screen is unavailable there. The audible consequence depends on MAIN's treatment of this command.

**Hardware confirmation.** Save 200 ms on D.IN. Compare GPIO command traffic when selecting USB normally, powering up with USB saved, and directly selecting USB shortly after adjusting delay. Look for `6B 08` versus `6B 00`, then measure playback latency.

**Possible fix.** Route both unconditional submissions through the existing source-aware policy at `0C920`, preserving the delayed mute-release logic. Approximately 12–30 bytes, medium risk. Startup source availability and Bluetooth wake require regression testing.

### B5. Hotel startup volume can exceed its configured maximum

**Bug · Medium severity · High confidence**

**[P]** The Hotel maximum and initial volume are independently limited to 50 and 20 at `1584A` and `158F1`. The vendor-settings consumer at `15AC9` and `15AD0` passes both values separately. Neither setter enforces initial volume ≤ maximum.

Hotel startup performs the following assignments:

```text
09ee1 call !0x15877
09ee5 mov A, C
09ee6 mov [0xd85f], A
09ee9 call !0x15923
09eed mov A, C
```

The initial value subsequently goes to `D860` and directly to `D856` at `09EEE` and `09EFE`. Execution branches to `0A016`, bypassing the ordinary setter's maximum check at `0A12B`.

The output builder at `0B6A8` compares against the separate dynamic ceiling `DDC0`, initially 50. It does not enforce the Hotel maximum.

**[I] Owner symptom.** A configuration with maximum 10 and initial volume 20 can start at 20. The display can still show `VOLMAX`, since `0A0DE` treats values at or above the maximum as maximum. A subsequent adjustment can cause an abrupt reduction.

**Hardware confirmation.** On a controlled test unit, configure a low maximum and a slightly higher initial value. Use a low-level test signal and capture the startup volume command. Compare the initial value with the first actual adjustment.

**Possible fix.** Clamp the startup target to the configured maximum immediately before `09EFE`. Approximately 8–16 bytes, low risk. Include zero-maximum configurations in the tests.

### B6. Failed HDMI reads can change the stored CEC address

**Bug · Medium severity · High confidence**

**[P]** The status reader requests four bytes from HDMI register `08` at `0D04B`. The I²C wrapper clears the destination at `02680` and returns error status on address or register failure at `02698`, `026A7` or `026C7`.

The caller immediately consumes the buffer:

```text
0d04b call !0x266d
0d04f addw SP, #0x6
0d051 mov A, [0xde2a]
0d054 mov [0xde27], A
0d057 mov A, [0xde2b]
```

The physical-address comparison rejects `FFFF` at `0D062` but accepts zero. If the previous cached address differed, `0D06F` stores zero and `0D083` invokes the registered callback.

That callback writes settings offset `0C` at `0CBC3` and posts a physical-address event at `0CBD8`. The CEC application accepts zero at `11431–11448`. Its leading-zero fallback selects address `1000` at `10FCF–10FD2`.

The supplementary register-`22` read at `0D155` also discards its transaction status.

**[I] Owner symptom.** An intermittent HDMI communication failure can temporarily change routing information, trigger unnecessary CEC rediscovery and request persistence of an invalid address. Alternating failed and successful reads can repeat this behavior.

**Hardware confirmation.** Compare a known nonzero physical address against the status read, cached address and subsequent CEC announcements during a naturally occurring communication failure or a controlled I²C test-fixture failure. Check whether a later valid read restores the correct address.

### B7. HDMI version errors appear as valid numbers

**Bug · Low severity · High confidence**

**[P]** The HDMI version chain is `060E6 → 0CCAA → 0CD5E → 0D2EB`. It reads register `04` and replaces the transaction result with the destination byte.

```text
0d2fb call !0x266d
0d2ff addw SP, #0x6
0d301 mov A, [HL+0x1]
0d303 shrw AX, 8
0d305 movw BC, AX
```

The display format at `0311C` is `H %04d`.

| Read outcome | Possible display |
|---|---|
| Valid register value `00` | `H 0000` |
| Failure before data reception | `H 0000` |
| Valid register value `01` | `H 0001` |
| Receive clock timeout at `024D6` | `H 0001` |

The last case arises because `024D6` returns 1 in the same register used for ordinary received data. `026E3` stores it and `02706` subsequently returns success.

The panel version path has a related ambiguity. It initializes `0000` at `15F04`, retries at `15F38`, and returns the unchanged fallback after two reported failures at `15F42`.

**[HW]** Three service-reset sequences showed `H 0000` and `T 0002` on the observed unit.

**[I] Owner symptom.** A failed peripheral can appear to have a legitimate numeric firmware version.

**Hardware confirmation.** Capture the register-`04` transaction alongside the version screen. Establish whether `C8`, `04` and `C9` were acknowledged and whether a complete zero byte was received.

### B8. USB errors can indefinitely postpone automatic shutdown

**Bug · Low severity · High confidence**

**[P]** USB source entry initializes transport state `D7DD` to 1 at `08D6D`, corresponding to playing. The USB activity callback at `08F2D` accepts display states 2 through 6 whenever transport remains 1 or 2.

This range includes several non-playing states.

| State | Display | Assignment |
|---:|---|---|
| 2 | `READ` | `09051`, `091A6` |
| 3 | `NODATA` | `091AC` |
| 5 | `ERROR` | `09061`, `091BB` |

These assignments leave `D7DD` unchanged. The subsequent playback-status decoder only updates transport when display state equals 4 (`091BF`).

The common inactivity routine reloads its 25-minute countdown whenever the callback returns 1 (`05611–05624`).

**[I] Owner symptom.** An unreadable or empty USB device can leave the bar powered indefinitely if the corresponding status persists and no stopped-state report has corrected the transport variable.

**Hardware confirmation.** Compare automatic shutdown with no device, an empty supported device and a device producing a persistent read error. Start each test from fresh USB entry, leave the controls untouched and observe for longer than 25 minutes.

**Possible fix.** Restrict USB activity to playback display state 4, optionally retaining a bounded enumeration grace period. Approximately 6–24 bytes, low to medium risk.

### B9. The tenth outstanding MAIN command discards the queue

**Bug · Medium severity · High confidence**

**[P]** The GPIO command queue has ten 18-byte slots. The producer copies a command before incrementing occupancy.

```text
0b5bf inc [0xdda8]
0b5c2 cmp [0xdda8], #0xa
0b5c6 bc $0xb5d8
0b5c8 call !0xb53e
0b5cc incw [0xea52]
```

`0B53E` zeroes `0xC2` bytes beginning at `DCE8`, covering all ten commands, their lengths and the producer, consumer and occupancy fields through `DDA9`.

The drain routine at `0B572` retains the head command after transmission failure. Continued enqueueing can therefore reach the reset threshold.

**[I] Owner symptom.** During communication trouble, a burst of configuration, source or volume commands can disappear together. The front display and locally programmed audio devices can advance while MAIN retains earlier settings.

The diagnostic counter at `EA52` suggests deliberate overflow recovery. Its loss of all outstanding commands remains a reliability defect.

**Hardware confirmation.** On a processor-interface test fixture, observe a stalled queue while issuing ordinary controls. Check whether occupancy reaches ten, clears to zero and increments `EA52` without transmitting the queued operations.

**Possible fix.** Detect capacity before copying, preserve queued operations and schedule a controlled state refresh after recovery. Approximately 40–100 bytes, medium to high risk because ordering and producer/consumer synchronization matter.

### B10. UART button-test timeout wraps above 65 seconds

**Bug · No ordinary owner severity · High confidence**

**[P]** The optional duration of UART button test `F4 08` is multiplied by 1,000 at `13797 → 00184`. Only the low 16 bits of the product are stored at `1379D` in `E42E`.

| Requested seconds | Stored countdown | Nominal observed timeout |
|---:|---:|---:|
| 10 | 10,000 | 10.00 s |
| 65 | 65,000 | 65.00 s |
| 66 | 464 | 0.48 s |
| 120 | 54,464 | 54.48 s |
| 255 | 58,392 | 58.40 s |

The periodic test at `130FC` is separately bypassed when the stored timer is zero. This makes an explicit zero-duration request distinct from the default ten seconds.

**[I] Owner symptom.** A diagnostic fixture requesting a long button-test duration can report a premature failure.

**Hardware confirmation.** Compare timed button tests with requested durations of 65 and 66 seconds, leaving the button sequence incomplete.

**Possible fix.** Reject or saturate durations above 65 seconds before multiplication. Approximately 8–16 bytes, low risk.

### B11. UART identification reply inherits an earlier field number

**Bug · No ordinary owner severity · High confidence**

**[P]** The `F9 A0` identification handler builds replies in a shared stack buffer. `13F73` writes the `A0` prefix. The first six selected fields explicitly initialize the following field-number byte at:

`13F7E`, `13FB8`, `13FF1`, `14051`, `14086`, `140BA`.

The seventh branch starts at `140E6`. It obtains the peer identifier through `140F2 → 0AB5F`, copies text beginning at buffer offset 3, adds two to the text length and sends from offset 1 at `14117`.

It never assigns buffer offset 2.

**[I] Owner symptom.** A diagnostic application requesting fields six and seven can receive two replies tagged as field six. Requesting only field seven can expose an unspecified field-number value.

**Hardware confirmation.** Compare the field identifiers in replies to requests selecting fields 6+7, 1+7 and 7 alone.

**Possible fix.** Assign the seventh field identifier explicitly before building its reply. Approximately 3–8 bytes, low risk once the expected external protocol value is confirmed.

## Quirks

### Q1. Volume keys reveal the level and can unmute immediately

**Quirk · Low severity · High confidence**

**[P]** Volume Up and Down inspect display state `0E` at `0A2DF` and `0A31A`. Outside that state they display the existing level, publish the current value and release local mute bit `0002` at `0A30F` or `0A352`.

The setters that actually change volume are reached at `0A2EE` and `0A331`. The display-state timeout starts at 62 ticks through `0A10D → 178FF`, nominally 2.48 seconds.

**[HW]** The observed unit displayed the current level on the first press and changed it on subsequent presses.

**[I] Owner symptom.** Pressing Volume Down while locally muted can restore audio at the previous level before reducing it. Other active mute reasons still prevent output.

**Hardware confirmation.** At a modest listening level, mute the bar, allow the display to settle, then press Volume Down once and again. Compare the displayed value and audible output.

### Q2. Volume repeats can request a settings write every step

**Quirk · Low severity · High confidence**

**[P]** The ordinary setter saves volume at settings offset `24` through `0A140 → 06C81`. The setter also reaches that write after clamping an attempted increase at maximum.

The apparent delayed-write mechanism has a very short effective delay:

```text
06c9f movw AX, #0xc
06ca2 movw [0xd584], AX
```

The settings service at `06C74` uses `12F57`, which consumes up to 40 units per invocation. A countdown of 12 therefore expires on its first eligible service call. The flush at `06CA8` submits the 90-byte image through `0BE21`.

Panel repeats are nominally 120 ms apart (`06F88`, `15ED6`, `16144`). The normal task services settings after panel polling at `05A94` and `05AAC`.

**[I] Owner symptom.** Usually none immediately. A sustained volume adjustment can request a storage transaction for each accepted repeat, including repeated attempts beyond the limit. This creates a potential endurance cost.

The number of physical flash programming and erase cycles per request remains unresolved.

**Hardware confirmation.** Count calls reaching `06CA8` and successful storage operations while holding a volume key, including several repeats at the maximum. Examine the storage-library result separately.

**Possible fix.** Avoid saving unchanged values and extend the ordinary volume-save delay to approximately 500–1,000 ms. Approximately 12–32 bytes for a volume-specific change, medium risk because sudden power loss could discard the last adjustment.

### Q3. A CEC Surround request can erase a sound preset

**Quirk · Low severity · High confidence**

**[P]** The vendor handler at `11CA5` accepts an addressed four-byte Vendor Command from logical address zero. With vendor flag `E087.1` set, it interprets the second operand at `11CC3` and `11CD9`, without checking the first operand.

Event `31` reaches `05FBD` or `05FC9`, which selects Surround AUTO or OFF through `0C1C4`.

That setter writes the requested value and schedules effect operation 4 at `0C1DE` even when Surround already has that value. Deferred execution at `0C65B` calls:

- `0BFD9`, restoring Sound Effect STANDARD and saving offset `28`.
- `0BFF1`, disabling Smart Volume and saving offset `29`.

It then applies Surround at `0C667`.

**[I] Owner symptom.** A compatible TV can cause the soundbar's selected preset to revert to STANDARD. A repeated request for an already-selected Surround setting can trigger the same reset and temporary audio hold.

**Hardware confirmation.** Select MUSIC and wait for it to settle. Capture ordinary TV-generated vendor traffic while changing TV audio options. Recheck the soundbar's preset after an applicable Surround request, including one requesting the existing value.

### Q4. Bluetooth disconnection can be displayed twice

**Quirk · Low severity · High confidence**

**[P]** A valid connected-to-disconnected transition reaches state 3 at `0890F`, clears `D7C8` through `0892B` and displays the state at `08951`.

The state-3 duration at ROM `03738` is 4,500. When that duration expires, the display handler does the following:

```text
089e4 cmp0 [0xd7c8]
089e7 bnz $0x89f1
089e9 inc [0xd7c8]
089ec call !0x88ba
```

The second call reloads the same duration. Only the subsequent expiration changes state to READY at `089F1`. Incoming READY reports are suppressed while the disconnected state remains active at `088FD`.

**[I] Owner symptom.** `BT DISCONNECTED` can persist for approximately 9.04 seconds of eligible updates, possibly longer when foreground text or device-name display intervenes. The activity predicate at `088A4` also continues to report activity during this transient state.

**Hardware confirmation.** Disconnect an established Bluetooth peer without selecting another source. Record the display until `BT READY` returns. Repeat without other key presses or a new connection.

## Possible improvements

### I1. Make Power Link accessible in ordinary speaker mode

**Improvement · Medium owner benefit · High confidence**

**[P]** An existing recognized IR command already supplies the required functionality. ROM `1BB38` associates command `79` with UI key 19, and `0325E` preserves that index.

The ordinary press dispatcher at `07398` advances from key 15 to key 20 at `073F3`, omitting key 19. The TV-speaker dispatcher explicitly handles key 19 at `07541 → 07580 → 072B5 → 05BD2`.

`05BD2` already checks both committed and pending Anynet+ values, implements show-first behavior and saves the Power Link setting at offset zero.

**[HW]** Command `79` gave no visible response during ordinary optical playback. After CEC had established `S MUTE` and Anynet+ was switched off, two taps three seconds apart displayed `POWER LINK OFF` and `POWER LINK ON`.

**Proposed change.** Add an ordinary key-19 case near `073F3`, calling the existing `072B5` wrapper and marking the press handled. Preserve the existing TV-route case and Anynet+ exclusions.

**Estimated size and risk.** Approximately 14–28 bytes. Low risk for an H600-specific change. Verify surrounding switch arithmetic and other model dispatchers.

**Expected owner result.** Power Link becomes adjustable without deliberately selecting TV speakers first.

**Hardware confirmation.** Test two `79` taps with AVR speakers and Anynet+ off, then repeat with Anynet+ on. Confirm the exclusion message, saved value and ordinary optical wake after a signal interruption.

### I2. Report HDMI communication failures explicitly

**Improvement · Low owner benefit · High confidence**

**[P]** The HDMI byte receiver at `0249B` shares the value 1 between timeout and legitimate data. The outer read wrapper at `0266D` additionally reports transaction errors which its version and status callers discard.

**Proposed change.**

1. Give the byte receiver a distinct error indication, retaining all 256 valid data values.
2. Propagate receive errors through `026D9` and finish the transaction through a bounded cleanup path.
3. At `0D04B` and `0D155`, preserve the previous valid status when the corresponding read fails.
4. At `0D2EB` and `060E6`, propagate validity separately and display `H ERR` for failure.

The existing `D ERR` string at `03116` establishes a compatible diagnostic convention.

**Estimated size and risk.** Approximately 60–120 bytes including the new string. Medium risk because the register-access helper also serves other callers. A narrower address-phase-only diagnostic would be smaller but would preserve the receive-timeout ambiguity.

**Expected owner result.** A service read distinguishes a genuine zero HDMI version from a communication fault. Transient failures also cease to replace the cached physical address with zero.

**Hardware confirmation.** Compare valid `00`, valid `01`, address failure and receive-clock timeout using a controlled peripheral fixture. Verify both the displayed result and preservation of the last valid address.

### I3. Retry failed ARC configuration writes

**Improvement · Medium owner benefit · High confidence**

**[P]** ARC entry selects the source at `083EA`, requests the digital route at `083EF`, and submits `TV ARC` for display at `08407`.

The deferred writer clears its pending bit at `0CE78`. In enabled mode 5 it constructs register data `A1 02` using `0CEDF`, `0CEED` and `0CE61`. The transaction is sent at `0CF1A`.

The return handling is important:

```text
0cf20 mov A, C
0cf21 cmp0 A
0cf22 sk%c1
0cf24 call !0xce2e
```

The actual skip opcode is `61 F8`, SKNZ. A nonzero failure therefore skips `0CE2E`. A successful write sets the pending bit again. The periodic dispatcher then clears its scheduling state at `0CFF3`.

Consequently, setting the pending bit alone does not schedule another transaction. No bounded failure retry is present in this normal write path.

**Proposed change.** On a failed two-byte write, retain a retry count and schedule up to two later attempts through the normal control writer. Reconstruct the transaction from the current requested route on each attempt. Cancel retries on source change, interface disable or shutdown. Preserve the existing success handling until its purpose is established.

**Estimated size and risk.** Approximately 40–90 bytes plus one or two RAM bytes. Medium risk. Retry scheduling must respect the unconditional state clearing at `0CFF3` and avoid continuously blocking the application task.

**Expected owner result.** A transient failed register write need not leave an apparently established ARC source silent until the next routing operation.

**Hardware confirmation.** Capture CEC and HDMI I²C simultaneously. Compare an uninterrupted ARC startup with a fixture-induced single failed control write. Establish whether a later acknowledged write restores audio and whether source changes cancel pending retries.

## Open questions

- **Cause of the observed ARC failure.** [HW] The unit initiated ARC, received the television's confirmation and selected TV ARC, yet remained silent. Neither that exchange nor `H 0000` determines the actual register-write result, receiver lock, MAIN audio state or aggregate mute mask.

- **CEC termination.** `11BED` requires removal of a matching termination wait before processing the corresponding report. The ordinary producer of that wait remains unresolved. The direct termination builder's earlier local state change makes a missing wait insufficient evidence of a defect.

- **HDMI status filtering.** The ordinary periodic path clears `DE2F` at `0CF3C` before calling `0D02E`, while a falling-status qualification at `0D1EA` requires `DE2F≥25`. Additional immediate reads at `0CE18` can encounter nonzero counts. The downstream importance of this filtered bit needs further investigation.

- **Second audio parameter block.** Initialization and defaults at `0C775` and `0C87B` attempt two 14-byte blocks. The second begins at offset `56` and ends at exclusive offset `64`, beyond the permitted settings image. Both settings helpers correctly reject it at `06C8A` and `06CBF`. The demonstrated MAIN transfer uses the first block at `DDE0`. No owner-visible loss of a second block has been established.

- **Apparently unreachable mute request.** The `8000` setter at `09CA7` requires the same stable byte `D849` to equal both 3 and 4 at `09C98` and `09C9E`. This is dead under ordinary stable-state execution. Its intended purpose and a corresponding release path remain unknown.

- **Correct but unusual source counts.** The H600 record `07 06 62 E9` at `1BCB4` intentionally registers seven descriptors while cycling through six positions. ARC substitutes for D.IN through `0953A`. Increasing the cycle limit merely to match the constructor count would change the intended routing policy.

- **Correct mute-mask behavior.** The conditional skips at `0A5D4` and `0A601` implement zero-to-nonzero and nonzero-to-zero transitions. Clearing local mute while another mute reason remains asserted correctly leaves audio disabled.

- **Correct limiter behavior.** The high-volume reduction at `09E61` deliberately changes the effective ceiling independently of the displayed setting. At continuous qualifying volume above 44, the nominal first reduction follows six minutes, with further reductions every 20 seconds down to 44. The timer stops at zero without wrapping through additional reductions.

- **Power Link wake.** Shutdown asserts the optical latch at `05802`. The inactive-signal branch at `0568A` clears it and reloads the qualification timer. [HW] The observed unit stayed asleep while the television kept optical output active and woke after the optical connection was interrupted and restored. This agrees with the implemented latch behavior.

- **Verification limits.** No hardware execution, firmware modification, independent bus capture or flash-endurance measurement was performed for this appendix. MAIN's internal interpretation of audio commands, actual peripheral behavior and the physical UART peer remain outside the verified MICOM evidence.

## Verification anchors (CLAIMS)

```claims
BYTES 1bcb4 07 06 62 e9
BYTES 0328a 00 03 01 02 08 01 09 00
XREF 07567 07104
XREF 076da 07104
INS 0938b movw AX, #0x320
XREF 09394 0a5b8
XREF 09cce 12f57
XREF 09798 094ab
INS 12f74 movw [DE], AX
INS 05c34 mov [0xd497], A
XREF 05c5d 099f5
BYTES 03798 a1 8b 00 00
XREF 08bb5 05dcf
XREF 096bf 0958e
XREF 0c387 0b711
XREF 0c93c 0b711
XREF 0c6a4 0b711
INS 09ee6 mov [0xd85f], A
INS 09efe mov [0xd856], A
INS 02680 mov [DE], #0x0
XREF 0d04b 0266d
INS 0d06f movw [0xde24], AX
XREF 0cbc3 06c81
XREF 0d2fb 0266d
STR 0311c "H %04d"
INS 08d6d oneb [0xd7dd]
BYTES 0385c 2d 8f 00 00
STR 038c5 "NODATA"
XREF 0b5c8 0b53e
INS 1379d movw [0xe42e], AX
INS 140ba mov [HL+0x2], #0x6
XREF 14117 13283
INS 06c9f movw AX, #0xc
XREF 0a30f 0a5de
XREF 0c65b 0bfd9
BYTES 03738 94 11
XREF 089ec 088ba
BYTES 1bb38 79 86 13 00
XREF 0cf1a 02608
BYTES 0cf22 61 f8
```
