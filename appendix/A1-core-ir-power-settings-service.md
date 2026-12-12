# Appendix A1. Bugs, quirks and improvements: core, IR keys, power, settings, service modes

## Summary

The strongest owner-visible defects are the Hotel volume-limit bypass, the double Dimmer action, incomplete persistence of standby settings and misleading service diagnostics. The scheduler also contains three credible interrupt races whose actual frequency remains unknown. Optical Power Link is functional on the HW-H600, as confirmed by the later hardware observations.

| ID | Finding | Category | Severity | Confidence |
|---|---|---|---|---|
| A01 | Hotel startup volume can exceed its maximum | Bug | Medium | High |
| A02 | Hotel Dimmer toggles twice | Bug | Low | High |
| A03 | USB Shop setup uses a stale candidate | Bug | Medium | High |
| A04 | SHOP OFF can disappear after power removal | Bug | Medium | High |
| A05 | Damaged IR frames can spoil the next valid frame | Bug | Low | High |
| A06 | Scheduler can call a partially installed callback | Bug | High | Medium |
| A07 | Interrupt-time event posting can lose an event | Bug | Low | Medium |
| A08 | AUX inactivity timer can lose a refresh | Bug | Low | Medium |
| A09 | Settings storage errors are discarded | Bug | Medium | High |
| A10 | Anynet+ changes can remain pending through standby | Bug | Low | High |
| A11 | Service CHECK can report success with missing results | Bug | Medium | High |
| A12 | HDMI read failures become apparently valid zeroes | Bug | Medium | High |
| A13 | Power Link requires an unusual control sequence and optical rearm | Quirk | Medium | High |
| A14 | Standby transport-key holds perform factory initialization | Quirk | High | High |
| A15 | Service volume tests leave the changed volume behind | Quirk | High | High |
| A16 | Make AUTO POWER available during ordinary operation | Improvement | Medium | High |
| A17 | Coalesce settings writes during repeated adjustments | Improvement | Low | High |

**Verification.** The decoded image is 131,072 bytes and matches the reference SHA-256 digest. Independent disassembly of 49 selected ranges reproduced all 8,519 corresponding listing instructions. Conditional skips were checked against the image bytes. All 37 IR records and their secondary mappings were checked, and the principal press and standby-hold switches were evaluated for every key index.

**[P]** denotes verified firmware behavior. **[I]** denotes an inferred consequence or proposed modification. **[HW]** denotes the supplied observations from one unit with faulty ARC audio. No hardware experiments, flashing or modifications were performed for this review. Patch sizes are approximate additional code sizes before placement and relocation.

## Findings

### A01. Hotel startup volume can exceed its maximum

**Bug · Medium severity · High confidence**

**[P]** The Hotel editor independently limits maximum volume (VM) to 50 and initial volume (VI) to 20. Neither editor checks the other value (`0x1587D`, `0x1589E`, `0x15929`, `0x1594A`). Save accepts both at `0x159EB–0x15A14`.

During startup, `0x09EE1–0x09EEE` loads the two limits. The following sequence applies VI directly.

```asm
09efb mov A, [0xd860]
09efe mov [0xd856], A
09f01 onew AX
09f02 push AX
09f03 movw HL, #0xd856
```

The value is saved at `0x09F09`. Ordinary volume requests instead enforce VM at `0x0A12A–0x0A135`. The downstream sender `0x0B69A` uses a separate ceiling at `0xDDC0`, normally 50.

**[I] Owner symptom.** With VM 5 and VI 10, startup can request volume 10. A subsequent ordinary adjustment can abruptly bring the level down to 5.

**Hardware confirmation.** Use quiet test material, configure VM 5 and VI 10, wake the unit and compare the initial level with the first actual adjustment. Capture MAIN volume command `66` if available.

**Improvement.** Clamp VI to VM at `0x09EFB`, including values received through Hotel control events. Approximately 10–18 bytes, low risk. Applying the same constraint in the editor would make the displayed configuration consistent.

### A02. Hotel Dimmer toggles twice

**Bug · Low severity · High confidence**

**[P]** Hotel mode routes a new press through `0x07607 → 0x072E1`. Key 18, IR `86`, immediately calls Dimmer at `0x07384`.

The common handler subsequently clears the hold-consumed flag at `0x0763B`. A short release reaches `0x076E0–0x076EC` and calls Dimmer again when Shop mode is inactive.

Both calls reach `0x07282 → 0x178E2` because model 4 has display selector zero at `0x031EB`. The second call reverses the first change to `0xE6D6`.

**[I] Owner symptom.** A short Dimmer press in Hotel mode can briefly change brightness and leave it exactly where it started. A successful Anynet+ hold can also change brightness immediately on initial press.

**Hardware confirmation.** Compare short `86` presses with Hotel disabled and enabled, keeping Shop disabled. Record the display continuously through the release interval.

**Improvement.** Remove the immediate Hotel-specific Dimmer action at `0x07384` and retain the common release action. Approximately 2–6 bytes of changed code, low risk.

### A03. USB Shop setup uses a stale candidate

**Bug · Medium severity · High confidence**

**[P]** The alternate setup path `0x079E3 → 0x077C3 → 0x1746F` requires USB and volume zero. It sets confirmation flags `0xE6BD` and `0xEB02` at `0x1748B–0x1748E` without selecting a candidate variant.

The only explicit candidate assignment found is `0x17502`, inside the separate ordinary Shop-selection routine. Startup clears this RAM location through `0x00134–0x00141`.

Confirmation nevertheless executes:

```asm
17596 mov A, [0xe6c6]
17599 mov [0xe6bc], A
1759c onew AX
1759d push AX
1759e movw DE, #0xe6bc
```

The candidate is persisted at `0x175A4–0x175AA`. Candidate zero selects `SET NG` through `0x175DC`, ROM pointer table `0x1BDAA`, and string `0x03F94`. The caller still requests wake at `0x17685`.

**[I] Owner symptom.** After a fresh boot, confirming USB Shop setup can display `SET NG` and wake without enabling Shop. Following an earlier canceled variant selection, the same operation can select that previous variant.

**Hardware confirmation.** Compare the USB/volume-zero procedure after a cold boot and after canceling an ordinary Shop candidate. Record the confirmation message and subsequent startup banner. Use a bench unit because some variants raise startup volume.

**Improvement.** Initialize `0xE6C6` explicitly at `0x1748B` and validate its range before `0x17596`. Approximately 12–24 bytes, medium risk until the intended USB variant is known.

### A04. SHOP OFF can disappear after power removal

**Bug · Medium severity · High confidence**

**[P]** With Shop active, the standby exit route goes through `0x077D6 → 0x174F0(0, variant)`.

`0x17537` clears the working mode, and `0x17542` updates settings offset `08`. The routine displays `SHOP OFF` and returns without flushing.

The only direct periodic settings task call is `0x05AAC`, inside the running-state handler. The standby handler `0x05933` contains no equivalent call.

For comparison, Shop confirmation flushes immediately at `0x175AA`. The separate clear routine at `0x17626` also flushes at `0x17638`.

A similar omission exists when canceling Hotel setup through `0x15A41–0x15A57`, which writes the disabled state without an immediate flush.

**[I] Owner symptom.** Disconnecting mains after seeing `SHOP OFF`, before another operation flushes settings, can restore Shop mode on the next cold boot. Variants 2–5 can then start automatically through `0x05547–0x05563`.

**Hardware confirmation.** Exit Shop in standby, wait for the display sequence to finish, remove mains without waking, and reconnect. Compare with a second trial that includes an ordinary wake and shutdown before disconnecting.

**Improvement.** Call the existing flush routine `0x06D26` after `0x17542` and after the Hotel cancellation write. Approximately 8–16 bytes total, low risk.

### A05. Damaged IR frames can spoil the next valid frame

**Bug · Low severity · High confidence**

**[P]** Invalid intervals clear the decoder state and field selector at `0x07CE0`, `0x07D2F` or `0x07D86`. These exits leave the bit counter `0xD5EC` and accumulator `0xD5E6` intact.

A new leader restarts reception without clearing either variable.

```asm
07cfc mov [0xd5dc], #0x2
07d00 clrb [0xd5dd]
07d03 mov [0xd5eb], #0x3
07d07 br $0x7d0f
```

The full timed reset at `0x07E18 → 0x07B81` does clear both.

**[P]** A concrete failure follows from receiving one zero data bit, encountering an invalid interval, and accepting another leader before timeout. The next customer comparison occurs after only 15 new bits. The reconstructed customer word is `0x1E60` instead of `0x0F30`, calculated using the shifts at `0x07D52–0x07D81`.

**[I] Owner symptom.** A brief disturbance can cost an additional complete frame and break a hold into separate presses.

**[HW]** Daylight reception failures and an approximately 55-frame `86` burst producing `DIMMER OFF` are consistent with interrupted holds. They do not establish this particular cause.

**Hardware confirmation.** Compare a known-good Volume frame arriving immediately after an incomplete frame with the same frame after the three-poll decoder timeout.

**Improvement.** Clear the bit counter and accumulator on every accepted leader at `0x07CFC`. Approximately 7–14 bytes, low risk. Avoid calling the complete reset indiscriminately because `0x07B94` also clears the pending completed-frame flag.

### A06. Scheduler can call a partially installed callback

**Bug · High severity · Medium confidence**

**[P]** Boot enables interrupts at `0x00566`. Scheduler initialization starts channel 1 through `0x0668A → 0x0662A` before application callbacks are registered.

Registration publishes the callback address in separate instructions.

```asm
066c6 movw AX, [HL+0x2]
066c8 movw [DE], AX
066c9 mov A, [0xffed4]
066cb mov [DE+0x2], A
```

The period follows at `0x066DC–0x066DF` and the elapsed count at `0x066F0–0x066F3`.

The interrupt dispatcher treats a nonzero low address word as an occupied slot (`0x0677C–0x06787`). A newly cleared slot still has period zero, so its incremented elapsed count passes the comparison at `0x067C4–0x067CE`.

The most consequential registration is `0x13075–0x1307B`. It installs callback `0x13042`. Between the low-word store and segment store, the observable address is `0x03042`, inside the Anynet+ text at `0x03026`. The eventual indirect call is at `0x067EE`.

**[I] Owner symptom.** An interrupt in this narrow interval could execute ROM text as code, potentially causing an intermittent startup failure or reset. An interrupt slightly later could invoke a valid callback prematurely.

**Hardware confirmation.** Trace timer interrupts and scheduler slot writes during repeated cold boots. Capture the segment and address used at `0x067EE` during registration.

**Improvement.** Protect slot installation with a short critical section that preserves the previous interrupt state. Approximately 10–24 bytes, low to medium risk. Avoid delaying interrupts throughout unrelated initialization.

### A07. Interrupt-time event posting can lose an event

**Bug · Low severity · Medium confidence**

**[P]** The IR processing callback runs inside the scheduler interrupt, through `0x0034B → 0x06765`, registration `0x07BC6`, callback `0x07C4F` and key translation `0x07056`.

An accepted Volume adjustment can therefore reach event posting at `0x0A1AF` from interrupt context. The foreground dispatcher independently consumes events through `0x05B56 → 0x05193 → 0x05246`.

The queue-removal procedure shifts records, clears the vacated slot at `0x0531F–0x0534A`, then decrements the count at `0x0534C`.

**[I]** Consider a queue containing one event. Once the foreground has decided that no shifting is required, an interrupt can append a new event in slot 1 and increment the count to two. The foreground then clears slot 0 and decrements the count to one. The next dispatch sees an empty slot 0, while the newly posted event remains outside the logical queue.

**Owner symptom.** A rare missing notification or temporarily inconsistent volume, source or CEC state.

**Hardware confirmation.** Correlate rapid Volume events with queue counts, record contents and delivered event IDs. Look for count one with an empty first record and a populated second record.

**Improvement.** Protect queue mutation while keeping listener callbacks outside the critical section. Approximately 20–50 bytes for guarded append/removal, medium risk because interrupt latency and nested posting matter.

### A08. AUX inactivity timer can lose a refresh

**Bug · Low severity · Medium confidence**

**[P]** Every accepted running-state IR event calls `0x07A4D → 0x09C8A → 0x08646`. This reloads the AUX timer in two word stores.

```asm
08646 movw AX, #0x90a0
08649 movw [0xd792], AX
0864c oneb A
0864d movw [0xd794], AX
```

Meanwhile the foreground AUX callback calls `0x12F80` at `0x08526`. Its subtraction result is written back in two stores at `0x12FA6` and `0x12FA9`.

**[I]** An IR interruption between those stores can leave the refreshed low word combined with the old high word. An interruption after the foreground calculation but before either store can lose the refresh completely.

For example, when the old high word is zero, the mixed value can be `0x000090A0`, only 37.024 seconds of AUX-specific countdown before the common timeout takes over. A later accepted event normally repairs the timer.

**Owner symptom.** Very occasionally, AUX can power down earlier than expected after recent interaction.

**Hardware confirmation.** Observe the two timer words around the final key-release event while AUX Auto Power Down is enabled. Check whether the full refresh survives the foreground update.

**Improvement.** Have interrupt-time key handling set a refresh flag and perform the 32-bit reload in the foreground AUX task. Approximately 16–32 bytes, low risk.

**Correct but unusual.** The normal reload value really is `0x01A090A0`. The `oneb A` instruction preserves X. Its 455 minutes plus the 25-minute common timeout at `0x05618–0x05621` correctly produce eight hours.

### A09. Settings storage errors are discarded

**Bug · Medium severity · High confidence**

**[P]** The storage request routines check completion status `0xD3C1` at `0x050FE` and `0x05127`. The higher wrappers translate that result into a success flag at `0x0BE0E–0x0BE1C` and `0x0BE4E–0x0BE5B`.

The boot caller effectively discards it.

```asm
06c00 cmp0 C
06c01 sk%c1
06c03 nop
06c04 clrw AX
06c05 movw [0xd584], AX
```

The skip is `61 F8`, SKNZ. Either outcome reaches the same timer clear.

The boot settings validity check at `0x06CE5` examines only signature bytes `0C 22`. A failed read leaving the initial zero-filled buffer leads to default initialization and an immediate write at `0x05496`.

For normal saves, the countdown helper clears the pending timer before `0x06C7C` calls the writer. No application-level retry is scheduled after failure. Immediate flush `0x06D26` also clears the timer before transferring control to the writer.

**[P]** The library contains its own recovery machinery, including an integrity-error branch at `0x19E6D–0x19E78`. The application-level omission remains significant when that machinery cannot complete successfully.

**[I] Owner symptom.** Settings may revert after a restart, or a transient boot-read failure may lead to defaults replacing previously usable preferences. An `INIT`/`OK` display does not prove successful persistence.

**Hardware confirmation.** On a storage test fixture, observe `0xD3C1`, the wrapper return and `0xD584` during a failed request. Check for another write attempt without making a subsequent setting change.

**Improvement.** Distinguish missing records from storage failures, bound retries and retain the dirty state after unsuccessful writes. Approximately 60–130 bytes, medium risk because recovery must avoid endless retries and unnecessary flash operations.

#### A related record-size mismatch

**[P]** The application passes 90 bytes at `0x06CA8`, while descriptor `0x19090` specifies 128 bytes. The EEL transfer uses the descriptor count at `0x19F27` and `0x1A067`. Record `0x6A` consequently spans `0xD52A–0xD5A9`, overlapping the first two bytes of the auxiliary record buffer at `0xD5A8`.

The auxiliary read at `0x06D56` likewise ignores its return and tests the buffer directly at `0x06D5B`.

**[I]** This is a latent stale-data hazard, including possible misleading update-completion handling. Ordinary successful startup clears the dirty timer and subsequently reads the auxiliary record. No independent owner-visible corruption from the overlap has been demonstrated.

### A10. Anynet+ changes can remain pending through standby

**Bug · Low severity · High confidence**

**[P]** A successful Anynet+ hold writes the pending value at `0x05D57` and starts a 1,000-unit timer at `0x05D5A–0x05D5D`. The display immediately uses the pending value at `0x05DA1`.

The only direct call to the periodic commit handler `0x05C7C` is at `0x05A9C` in the running state. The committed byte changes at `0x05C34`, and the settings image is updated at `0x05C3E`.

Shutdown flushes the current image at `0x05892`. It does not first commit pending Anynet+ changes. Standby optical detection checks the committed byte at `0x0565E`.

**[I] Owner symptom.** Switching off quickly after `ANYNET+ ON` or `ANYNET+ OFF` can leave standby behavior governed by the previous setting. The pending change can resume after the next wake or disappear after mains removal.

**Hardware confirmation.** Compare power-off immediately after a successful toggle with power-off after at least two seconds. Check the setting after a cold restart. Also compare uninterrupted standby followed by an ordinary wake.

**Improvement.** Resolve pending Anynet+ changes before the shutdown flush, with equivalent treatment for the AIRTRACK ON timer if appropriate. Approximately 20–40 bytes, medium risk because the commit also changes speaker routing and publishes an event.

**Reference correction.** Committed Anynet+ occupies settings offset `02`. The loading code increments AX from one to two at `0x0539C`, and the save path repeats that operation at `0x05C3D`. Offset `01` belongs to AIRTRACK ON. Chapter 02 has the correct assignment.

### A11. Service CHECK can report success with missing results

**Bug · Medium severity · High confidence**

**[P]** Service code 31 initializes every one of its 16 result slots to success at `0x14BAD–0x14BB8`.

The MAIN result handler writes the latest received test ID into progress byte `0xE58A` at `0x14BD0`. Recognized result IDs are 3, 6, 7, 8, 9 and 10.

The periodic evaluator starts its final assessment when the latest ID equals 10.

```asm
14cd6 cmp [0xe58a], #0xa
14cda sk%c1
14cdc br $0x14d98
14cdf mov [HL+0x43], #0x0
```

The skip is `61 E8`, SKZ. The scan counts non-success values at `0x14CEB–0x14CF1`. A zero failure count selects `OK` at `0x14CFF`.

**[I] Owner symptom.** If the final BT result arrives successfully while an earlier result is missing, the missing subsystem can be counted as successful. If the final result never arrives, the evaluator has no visible completion timeout in this path.

**Hardware confirmation.** Capture the `B5 E4 03` request and incoming MAIN `74` reports. Compare every displayed `OK` with the actual list of received result IDs. A controlled MAIN test fixture can demonstrate missing or reordered reports.

**Improvement.** Track a received-result mask for the six expected H600 reports and add an overall timeout. Approximately 50–100 bytes and a few RAM bytes, medium risk until the exact MAIN response contract is confirmed.

### A12. HDMI read failures become apparently valid zeroes

**Bug · Medium severity · High confidence**

**[P]** The software I²C reader `0x0266D` zero-fills its destination at `0x02673–0x02686`. Address and register transmission failures return status 1 at `0x02698`, `0x026A7` or `0x026C7`. Successful completion returns zero at `0x02706`.

The HDMI version getter ignores that distinction.

```asm
0d2fb call !0x266d
0d2ff addw SP, #0x6
0d301 mov A, [HL+0x1]
0d303 shrw AX, 0x8
0d305 movw BC, AX
```

The version screen obtains this value through `0x060E6 → 0x0CCAA → 0x0CD5E → 0x0D2EB` and formats it using `H %04d` at `0x0311C`.

There is a persistent-settings consequence as well. The four-byte HDMI status read at `0x0D04B` ignores the status and accepts changed physical addresses other than `FFFF`. A failed zero-filled read can therefore produce `0000`, reaching the registered callback at `0x0D083` and the settings update at `0x0CBC3`.

**[HW]** The observed unit displayed `H 0000` while ARC audio was faulty.

**[I] Owner symptom.** A communication failure can resemble a genuine version zero. A transient read failure can also replace a previously stored HDMI physical address with zero. The observation alone cannot establish which condition occurred or identify the cause of silent ARC.

**Hardware confirmation.** Capture transactions to seven-bit address `0x64`, particularly register `04` during the version screen and register `08` during status polling. Check acknowledgement, returned bytes and subsequent address changes.

**Improvement.** Retain the read status before extracting the result. Display `H ERR` after a bounded retry, and preserve the previous address when the status read fails. Approximately 50–100 bytes including the new string, medium risk. A successful read returning zero should remain distinguishable from a failed transaction.

### A13. Power Link requires an unusual control sequence and optical rearm

**Quirk · Medium severity · High confidence**

**[P]** The existing AUTO POWER command is `79 86`, UI key 19, at `0x1BB38`. The ordinary press switch skips from key 15 to key 20 at `0x073F3`. Only the TV-speaker press switch provides the normal Power Link action at `0x07580 → 0x072B5 → 0x05BD2`.

The handler requires both committed and pending Anynet+ values to be zero. The first accepted press displays the current Power Link state. A subsequent press during display state 1 toggles it (`0x05BDD–0x05C14`).

Enabling Anynet+ clears Power Link at `0x05C44–0x05C54`. Disabling Anynet+ leaves Power Link unchanged on model 4, which bypasses the alternate-model coupling through `0x06F47`.

**[HW]** The later hardware trial established a working sequence on this model:

1. Keep the soundbar on D.IN using an HDMI connection without ARC.
2. Disable System Audio Mode from the TV. The TV sent addressed `05:70` without operands. The soundbar displayed `S MUTE`.
3. Send separate `87` presses approximately three seconds apart. The displays were `ANYNET+ ON`, then `ANYNET+ OFF`.
4. Send separate `79` presses approximately three seconds apart. The displays were `POWER LINK OFF`, then `POWER LINK ON`.

This resolves the earlier uncertainty about whether a non-serial enabling route exists.

**[P]** Optical wake also has a rearm requirement. Shutdown sets `0xD4A2=1` at `0x05802`. A high detector sample clears it at `0x0568A` and reloads the 2,000-unit timer. Subsequent low samples decrement the timer through `0x05678`. Expiry selects D.IN and wakes at `0x05681–0x05685`.

**[HW]** Switching the TV off and on while optical remained illuminated did not wake the bar. Disconnecting optical for approximately five seconds and reconnecting with audio playing woke it into D.IN with sound.

**Owner symptom.** AUTO POWER appears inoperative in ordinary local-speaker mode. Once enabled, a TV that keeps its optical output active through standby may still fail to wake the soundbar.

**Hardware confirmation.** Repeat the successful procedure, then compare continuous optical illumination with a genuine loss and restoration of the optical signal.

### A14. Standby transport-key holds perform factory initialization

**Quirk · High severity · High confidence**

**[P]** In ordinary standby, keys 21 and 22, IR `8D` and `8A`, reach `0x079D0` and `0x079CA`. Both call `0x077A2 → 0x05585`, which forces defaults, displays initialization messages and requests a restart.

The threshold is based on decoded frames:

- Four repeats are suppressed at `0x07A35–0x07A3E`.
- The countdown starts at 1,466 at `0x0792C`.
- Each accepted repeat subtracts 40 through `0x07946`.
- Expiration requires 37 accepted repeats, giving **42 uninterrupted decoded frames** including the initial press.

The same common countdown arithmetic applies to ordinary Anynet+ holds. Its automatic reload at `0x07693–0x07699` permits another action on frame 79 if the hold continues.

**Owner symptom.** A prolonged Play/Pause or Stop command in standby can restore factory settings without a confirmation prompt. An excessively long Anynet+ command can reverse its own first toggle.

**[HW]** Service `00`, entered with separate `BF`, `85`, `85` presses, produced `INIT`, `OK`, versions and standby three times. Existing Bluetooth pairing was erased.

The standby reset omits the explicit MAIN Bluetooth initialization request found at `0x06270` for service `00` and `0x055B8` for service `51`. Its pairing consequences remain unresolved.

**Hardware confirmation.** Use a disposable configuration on a bench unit. Establish reliable reception with harmless controls before testing the exact standby threshold. Compare saved settings and Bluetooth pairing after the different reset routes.

**Improvement.** Require a separate confirmation press before transferring to `0x05585`, or introduce a longer dedicated reset threshold. Approximately 30–70 bytes, medium risk because factory-service procedures may depend on the existing sequence.

### A15. Service volume tests leave the changed volume behind

**Quirk · High severity · High confidence**

**[P]** Service codes 38 and 60 initialize real volume requests of 25 and 15 respectively at `0x14A01` and `0x14A1F`.

Their periodic tasks alternate these values with a request for 50 every 5,000 countdown units at `0x14444–0x144D0`. Maximum requests occur at `0x14462` and `0x144A9`.

The volume setter applies its current ceiling and updates persistent settings offset `24` at `0x0A140`. Ordinary service exit at `0x14552` clears the service flag and displays `T  OFF`. Its helper `0x14B2E` is an immediate return.

**[I] Owner symptom.** Leaving either diagnostic during its maximum phase can leave the soundbar at maximum volume. The next ordinary startup normally reduces a saved value above 20 through `0x09FF3–0x0A010`, but this offers no immediate protection while the unit remains on.

**Hardware confirmation.** Use a silent input or appropriately isolated audio test fixture. Monitor the displayed level and MAIN command after exiting during both phases. Avoid live program audio.

**Improvement.** Save the previous volume on test entry, restore it on every exit, and suppress persistent writes during the alternating test. Approximately 40–90 bytes and one or two RAM bytes, medium risk.

### A16. Make AUTO POWER available during ordinary operation

**Improvement · Medium severity · High confidence**

**[P]** The existing 37-entry IR table already contains the required key at `0x1BB38`. The secondary mapping at `0x0325E` preserves index 19. The Power Link handler includes the necessary Anynet+ checks, display behavior and persistence.

**[I] Proposed change.** Add key 19 to the ordinary on-state dispatcher around `0x073F3`, where the cumulative comparison currently jumps from key 15 to key 20. Call `0x072B5`, then use the ordinary dispatcher's handled-return path.

Retain the existing Hotel restrictions, two-press interaction and Anynet+ exclusion. No new IR record or persistent field is required.

**Estimated size and risk.** Approximately 14–30 bytes with a nearby branch or relocated switch fragment. Low risk if the original cumulative comparisons and return conventions are preserved.

**Owner benefit.** Power Link can be configured directly from ordinary D.IN operation with a compatible transmitter. The TV-speaker detour becomes unnecessary.

**Hardware confirmation.** With local speaker routing active, verify the Anynet+ warning, status-only first press, second-press toggle, persistence after restart and optical rearm. Regression-test keys 15, 20 and 23 adjacent to the modified comparison.

### A17. Coalesce settings writes during repeated adjustments

**Improvement · Low severity · High confidence**

**[P]** Successful image updates at `0x06C99` always arm a countdown of 12.

```asm
06c9f movw AX, #0xc
06ca2 movw [0xd584], AX
```

The countdown helper compares against 41 at `0x12F5F` and expires any nonzero value of 40 or less. Consequently, a write becomes eligible on the very next running-state settings pass.

The first ordinary Volume press generally opens the display through `0x0A2F3` or `0x0A336`. Subsequent adjustments and accepted repeats reach `0x0A117`, which saves the volume at `0x0A140`, even when clamping leaves the numerical level unchanged.

**[HW]** The observed unit showed the current volume on its first press and changed it on following presses.

**[I] Owner consequence.** A sustained adjustment can generate multiple full-record write requests. The actual number depends on accepted repeats, foreground timing and storage-library behavior. Physical flash wear has not been measured.

**Proposed change.** Increase the dirty countdown at `0x06C9F` to approximately 750–1,000 nominal milliseconds. Preserve explicit flushes on shutdown, reset and configuration confirmation. Optionally skip unchanged copies before `0x06C99`.

**Estimated size and risk.** The countdown-only change fits the existing immediate-value instruction. An unchanged-data check would require approximately 20–45 additional bytes. Low to medium risk because an unexpected mains interruption would expose a longer unsaved interval.

**Hardware confirmation.** Count successful record-`6A` submissions at `0x0BE49` during a fixed Volume hold, including repeats at the volume ceiling. Verify that an ordinary shutdown still saves the final level.

## Checks that held up

Several suspicious-looking details have reasonable explanations or insufficient evidence for a defect.

- **Seven sources, six ordinary selections.** Model record `0x1BCB4` contains `07 06 62 E9`. Construction uses the first count at `0x092BF`, while cycling uses the second at `0x09383`. ARC is selected separately through `0x0953A`. The unequal counts are consistent.
- **Exceptional IR word `0x9000`.** Entry 28 at `0x1BB5C` is the only non-complementary command pair. The exact-word lookup at `0x07C00` accepts it. The ordinary, Hotel, TV-speaker and standby switches assign it no dedicated action. Its intended purpose remains unknown.
- **Discarded four-bit IR field.** The low-byte read at `0x07DD5` produces zero after four right shifts into a cleared 16-bit accumulator. The field's timing is required, but no downstream consumer of the saved value was established.
- **Second custom audio block.** The loops at `0x0C775` and `0x0C87B` attempt a second 14-byte transfer at offset `0x56`. Its exclusive end is `0x64`. The bounds checks at `0x06C8A` and `0x06CBF` reject it, protecting the signature. This appears to be unused or incomplete shared functionality.
- **Long software countdowns.** Both countdown helpers saturate at zero. The 25-minute and eight-hour values fit their 32-bit storage. Conditional execution can extend elapsed time.
- **Model selection.** The apparently redundant subtraction at `0x06D96` has no conditional effect. Every nonzero strap combination deliberately reaches model 4, while zero selects model 5. No incorrect HW-H600 feature record was established.

## Open questions

- How often do the interrupt windows in A06–A08 occur under real boot timing, IR reception and foreground workloads? Static inspection establishes the conflicting accesses. Runtime traces are needed to establish incidence.
- Does the EEL library suppress identical writes internally, and how many physical erase cycles result from sustained user adjustments?
- Can a failed auxiliary-record read expose stale overlapping data at `0xD5A8` and produce a false `DONE` indication?
- Which Shop variant was intended for the alternate USB setup path?
- Does MAIN guarantee an ordered and complete service CHECK report sequence? Can the soundbar distinguish an omitted test from a passed one?
- Does the observed `H 0000` represent a failed transaction or an acknowledged zero-valued register? Its relationship to the ARC fault remains unproven.
- Does standby INIT erase Bluetooth pairing without sending the explicit MAIN initialization request?
- What enables the secondary Hotel editor at `0x15DB7` or the restricted power-only dispatcher at `0x075BF`? No direct enabling assignment to `0xE5F9` or `0xD848` was established.
- What is the actual stack high-water mark during interrupt-driven service operations and nested callbacks? The initial stack pointer alone cannot establish a stack-overflow defect.

## Verification anchors (CLAIMS)

```claims
INS 1587d cmp [0xe60d], #0x32
INS 15929 cmp [0xe60f], #0x14
INS 09efe mov [0xd856], A
INS 0a12b cmp A, [0xd85f]
XREF 07384 07282
XREF 076ec 07282
INS 178ec mov [0xe6d6], A
INS 17502 mov [0xe6c6], A
INS 17596 mov A, [0xe6c6]
XREF 17680 1758a
STR 03f94 "SET NG"
XREF 17542 06c81
XREF 05aac 06c6f
INS 07d03 mov [0xd5eb], #0x3
INS 07d94 cmp [0xd5ec], #0x10
INS 07daa movw AX, #0xf30
INS 13075 movw AX, #0x3042
INS 13078 mov C, #0x1
INS 066c8 movw [DE], AX
INS 066cb mov [DE+0x2], A
INS 067ee call DE
INS 0523f inc [0xd466]
INS 0534c dec [0xd466]
INS 0864d movw [0xd794], AX
INS 12fa9 movw [DE+0x2], AX
BYTES 06c01 61 f8
BYTES 19090 6a 20 80 01
XREF 06c7c 06ca8
INS 05d5d movw [0xd4a4], AX
XREF 05a9c 05c7c
INS 14bb3 mov [C+0xe569], #0x1
INS 14cd6 cmp [0xe58a], #0xa
XREF 0d2fb 0266d
STR 0311c "H %04d"
BYTES 1bb38 79 86 13 00
XREF 07580 072b5
INS 05802 oneb [0xd4a2]
XREF 077a2 05585
XREF 144a9 0a117
INS 06c9f movw AX, #0xc
```
