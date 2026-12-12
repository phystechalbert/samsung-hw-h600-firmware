# 07. Power, standby, wake, auto power-off, Power Link and Anynet+

## Summary

- **[P]** The MICOM uses four power states at `0xD49A`. Standby is 0, starting is 1, running is 2 and shutting down is 3 (`0x05B75–0x05B98`).
- **[P]** Fourteen calls and one tail branch enter `0x05800` with a shutdown reason. The diagnostic display reads that reason from `0xD494` (`0x0630C`).
- **[P]** Ordinary wake retains the saved source, with Shop, Hotel and ARC exceptions. Optical wake explicitly selects D.IN (`0x0574B`, `0x05681`, `0x0953A`).
- **[P]** INIT sets Power Link OFF, Anynet+ ON and Bluetooth POWER OFF on the HW-H600 (`0x053E0`, `0x031E8`, `0x086E4`).
- **[P]** Enabled Power Link requires approximately two seconds of low input on P5.2. Shutdown inhibits another optical wake until the input has gone high (`0x05652`, `0x05802`).
- **[P]** The common inactivity timeout is 25 minutes. Connected AUX adds a 455-minute countdown, producing the documented eight-hour total (`0x0560A`, `0x08512`, `0x085D5`).
- **[P]** CEC can request wake through power and routing messages. It can also establish the TV-speaker routing flag, correcting an earlier analysis of the event dispatcher (`0x0ED24`, `0x05F18`, `0x09B73`).
- **[I]** There is still no established stock HW-H600 control sequence for enabling Power Link. The firmware contains a gated AUTO POWER key and an internal serial command route (`0x07580`, `0x135FF`, `0x13D10`).

## 7.1 Power state machine

**[P]** The main loop calls `0x05AF4` at `0x00577`. A scheduled callback at `0x0549C` increments `0xD4B6`. The power task consumes one pending tick at `0x05B03` and dispatches according to `0xD49A`.

| `0xD49A` | Meaning [I] | Periodic handler [P] | Entry or exit [P] |
|---:|---|---|---|
| 0 | Standby | `0x05933` | Initialized at `0x05352`, restored at `0x05AD3` |
| 1 | Starting | `0x0595D` | Written at `0x056BF` |
| 2 | Running | `0x05A49` | Written at `0x059EF` |
| 3 | Shutting down | `0x05AB9` | Written at `0x0580C` |

**[P]** Other values fall through the dispatcher at `0x05B84`. The general power-state getter is `0x05BA0`. The narrower getter `0x06433` reports whether shutdown is in progress.

**[P]** The scheduler registration at `0x054D2–0x054DB` uses `0x28`, decimal 40. The countdown helpers at `0x12F57` and `0x12F80` subtract 40 from 16-bit and 32-bit counters respectively, saturating at zero. Their additional argument determines the result when a counter is already zero. See chapter 01 for scheduler entry `0x06690`.

**[I]** Timing estimates in this chapter use 40 ms per eligible task pass. A positive countdown of \(N\) milliseconds therefore takes \(\lceil N/40\rceil\) passes. Suspended tasks, blocking delays and missed input repeats can extend elapsed time. The separate delay routine `0x12FCB` uses a busy loop and limits accumulated scheduler ticks at `0x13005–0x1300E`. Its arguments are interpreted as nominal milliseconds.

### Work that continues outside the running state

**[P]** The power task services the ADC monitor, cycling test, MAIN communication and delayed power restoration before dispatching the four power states (`0x05B03–0x05B33`). The normal path also services input, event delivery, serial commands and the model-dependent HDMI/CEC tasks (`0x05B46–0x05B74`).

**[P]** Two conditions can bypass much of that work.

- `0x0638B` can temporarily take control for Bluetooth standby initialization. The branch at `0x05B37–0x05B3E` then permits panel polling before returning.
- `0xD49B=1` suppresses the normal processing path at `0x05B40`. The setter `0x06224` is used by update-related routines at `0x0A7DD`, `0x0A8EF`, `0x14FB3` and `0x1636A`. The key dispatcher independently checks this lock at `0x07A05`.

## 7.2 Shutdown reasons and startup diagnostics

### The ordinary shutdown transition

**[P]** `0x05800(reason)` takes the low byte of its argument and performs the following initial changes at `0x05802–0x05816`.

| RAM | New value | Purpose [I] |
|---|---:|---|
| `0xD4A2` | 1 | Inhibit immediate optical re-wake |
| `0xD494` | Reason argument | Last ordinary shutdown reason |
| `0xD493` | 0 | Discard the previous reset-factor indication |
| `0xD49A` | 3 | Enter shutdown |
| `0xD49B` | 0 | Release the processing lock |
| `0xD4A0` | `0x07D0` | Reload optical qualification time |

**[P]** The routine posts a power-state notification at `0x05823`, stops the source transition at `0x05829`, requests display shutdown at `0x0582D` and saves zero at settings offset `0x03` through `0x05831–0x0583C`. Settings are flushed at `0x05892`. A further notification follows at `0x058C1`.

### Complete direct caller list

**[P]** The following table accounts for all 15 direct transfers to `0x05800` in the disassembly. A separate search of the binary for absolute RL78 call and branch encodings found the same 15 locations. The presence of a caller establishes its code path. Some test paths lack a demonstrated way to enable them.

| `PO` decimal | Caller | Condition and interpretation |
|---:|---|---|
| 1 | `0x07442` | **[P]** Ordinary running-state POWER press, key 0. First clears the cycling flag at `0x0743D → 0x17E30`. |
| 1 | `0x0755F` | **[P]** POWER press in the TV-speaker dispatcher `0x0752D`. |
| 2 | `0x075D4` | **[P]** New POWER press in the restricted dispatcher `0x075BF`, selected when `0x09C73` returns 1 at `0x07A67–0x07A76`. Its flag is `0xD848`. **[U]** No ordinary direct setter to 1 was established. |
| 3 | `0x0731C` | **[P]** POWER press in the Hotel-mode dispatcher `0x072E1`, selected at `0x075FC–0x07607`. |
| 4 | `0x05640` | **[P]** Common source-inactivity countdown expired. |
| 5 | None | **[P]** Written separately at `0x058FD` by the completion/reset path `0x058C9`. |
| 6 | `0x05A16` | **[P]** Latched P14.0 condition returned by `0x06882`. |
| 7 | `0x05A41` | **[P]** Protection latch returned by `0x189B8`, following the `PROT!` display. |
| 8 | `0x05EF1` | **[P]** External event `0x2D`, argument 1, while running. MAIN command `97 05` supplies this event. |
| 8 | `0x05F58` | **[P]** External event `0x01`, argument 1, while running. Includes the CEC standby path. |
| 9 | `0x14A87` | **[P]** Tail branch from `0x14A69`, after displaying `SET OK` from `0x03CB7` and waiting nominally three seconds. **[U]** No direct caller of `0x14A69` was found. |
| 10 | `0x17E65` | **[P]** Automatic cycling routine reaches its eleventh one-second expiration. |
| 11 | `0x06286` | **[P]** `0x0625B(1)` after resetting settings, provided power state is 2. The serial F2 handler calls it at `0x13512`. |
| 11 | `0x135E5` | **[P]** Serial `F3 01` with `0xE520=1`. Sets a pending restart flag at `0x135DF`. |
| 12 | `0x06479` | **[P]** Power-cycle test enabled by `0xE812=1`, running interval expired. |
| 13 | `0x0621C` | **[P]** Version-display sequence completed with `0xEAD9=1`, the service INIT sequence. |

**[P]** Zero is the initial value of `0xD494` at `0x062E3`. No direct caller passes zero or a value above 13.

**[P]** The separate reason-5 routine displays the supplied message, waits, flushes settings, clears the saved power request and enters the reset path at `0x0592C`. Its callers are `0x0A859`, `0x150CE` and `0x16479`. All three supply a ` DONE` string, at `0x03988`, `0x03D66` and `0x03ED8` respectively. The first is part of the update sequence beginning at `0x0A7C1`.

**[U]** Reason 5 is not guaranteed to survive the ensuing restart. The boot code zeros this RAM region at `0x00134–0x00141` and initializes `0xD494` again at `0x062E3`.

### Reading `RE` and `PO`

**[P]** The diagnostic latch is `0xD492`. Routine `0x062E8` sets it. The standby key-20 handler calls that routine at `0x077B3` and then enters ordinary wake at `0x077B7`.

**[P]** During startup, `0x059CF–0x059D8` tests and clears the latch before calling `0x062EC`. The display sequence is:

| Display | Format string | Value | Delay |
|---|---|---|---|
| `RE %d` | `0x03131` | `0xD493`, loaded at `0x062EC` | `0x0BB8` at `0x06304` |
| `PO %d` | `0x03137` | `0xD494`, loaded at `0x0630C` | `0x0BB8` at `0x06324` |

**[I]** Each screen lasts approximately three seconds. The complete diagnostic adds about six seconds before normal running.

**[P]** Boot calls `0x062DD` at `0x054AA`. The instruction at `0x062DE` reads `0xFFFA8` (RESF), and `0x062E0` saves the byte unchanged. There is no bit decoding in the display routine.

**[I]** The following is the conventional RL78 RESF interpretation. **[U]** The exact MCU derivative and its register manual were unavailable for verification, so this bit assignment is provisional.

| Bit | Decimal contribution | Conventional meaning [I] |
|---:|---:|---|
| 7 | 128 | LVIRF, low-voltage detection reset |
| 5 | 32 | IAWRF, illegal memory access reset |
| 4 | 16 | RPERF, RAM parity error reset |
| 3 | 8 | WDTRF, watchdog timer reset |
| 1 | 2 | TRAP, illegal instruction reset |
| 6, 2, 0 | — | Reserved or derivative-dependent |

**[P]** A normal shutdown clears the saved RESF byte at `0x05809`. Consequently, `RE 0` after an ordinary shutdown cannot identify the original reset cause. The `PO` value describes the last recorded transition within the current RAM lifetime (`0x05806`, `0x062E3`).

**[HW]** On the observed unit, service INIT displayed the version sequence and then entered standby. This agrees with the `0x14974 → 0x05FD7 → 0x0621C` path. See chapter 10 for service entry `0x148FF`.

## 7.3 Starting and selecting the wake source

### Saved power and source

**[P]** `0x05351` initializes standby and restores `0xD4AC` from settings offset `0x03` at `0x053B1–0x053B9`. The initialized countdown `0xE7EC`, copied from ROM `0x1BA86`, starts at 100. Its expiration at `0x05B21–0x05B2F` calls `0x0574B` if `0xD4AC=1`.

**[I]** This is automatic restoration after a restart or interrupted supply. The delay is three eligible 40 ms passes, approximately 120 ms after periodic processing begins. An ordinary shutdown saves zero instead (`0x05831–0x0583C`).

**[P]** The saved source index is `0xD83A`, loaded from settings offset `0x04` at `0x09258–0x09265`. The requested source `0xD83B` initially receives the same value at `0x09275–0x09278`. INIT selects index 0 at `0x0932B–0x09336`.

**[P]** `0x0948C` converts a source ID to its model-specific index, writes both source bytes and saves the result. On the HW-H600 the source list is ROM `0x1BBFC`, copied to `0xE962`, selected by the model entry at ROM `0x1BCB4` / RAM `0xEA1A`. See chapter 05 for source registration `0x092A3`.

### Ordinary wake wrapper

**[P]** `0x0574B` normally records the ON request at settings offset `0x03`. A nonzero result from `0x14182`, the getter for `0xE42C`, skips the preliminary work at `0x05753–0x05766`.

**[P]** The wrapper then applies these overrides in order.

| Condition | Action | Addresses |
|---|---|---|
| Shop 1 | Run additional audio initialization, retain source | `0x05768–0x05773` |
| Shop 2 | Select AUX, ID 1 | `0x05777–0x05783` |
| Shop 3 | Select D.IN | `0x05785–0x05791` |
| Shop 4 | Additional audio initialization, then D.IN | `0x05793–0x057A7` |
| Shop 5 | Select D.IN | `0x057A9–0x057B1` |
| Hotel enabled | Select D.IN after the Shop checks | `0x057B5–0x057BD` |

**[P]** The Shop predicates compare `0xE6BC` against values 1 through 5 at `0x176D6–0x17707`. Hotel enabled is `0xE5F7`, returned by `0x15811`. The boot path independently starts Shop modes 2–5 at `0x05547–0x05563`.

**[P]** The wrapper obtains Bluetooth POWER through `0x08A94`. If the temporary Bluetooth initialization flag `0xE80E` is set, it cancels that initialization at `0x057D5` and forces the full-start argument to zero. A pending temporary display is closed at `0x057DB–0x057E6`. It then calls `0x0569B` at `0x057EB`.

### Common startup and readiness

**[P]** `0x0569B` refuses startup when `0x06882` returns 1. Otherwise it records the power request unless suppressed by `0xE42C`, enters state 1 at `0x056BF` and posts a starting notification at `0x056CC`.

**[P]** The startup argument determines whether existing powered circuitry can be reused.

- With argument 1 and `0x05EBB=1`, it calls `0x17760(1)` and `0x0AFC0` at `0x056E9–0x056EE`. The predicate requires `0xD4AD=0`, current source ID 4 and `0xD498=1`.
- Otherwise, with argument 1 and Bluetooth POWER enabled, it calls `0x17760(0)` and `0x0AFC0` at `0x056FF–0x05704`.
- The full-start branch calls `0x0682C`, `0x17760(0)` and `0x0B18B` at `0x0570A–0x05713`.

**[P]** Both reuse branches skip the normal P0.0 assertion and MAIN initialization sequence. `0x0AFC0` sets `0xD878=1` and clears `0xEA48`. The cold-start routine `0x0B18B` initializes the MAIN startup state `0xD876=1` and clears the activity byte `0xD87A`.

**[P]** Common initialization continues through `0x05717–0x0573D`, including output initialization at `0x185AB`, serial state at `0x130DE`, input initialization at `0x06FAC`, HDMI handling at `0x0CC61` and clearing the optical inhibit latch.

**[P]** The state-1 task `0x0595D` requires successful returns from three routines on the same pass.

| Routine | Tested subsystem [I] | Relevant code [P] |
|---|---|---|
| `0x17970` | Display readiness | Indirect callback at `0x17978` |
| `0x0AFC7` | MAIN startup | State `0xD876`, completion check `0x0AFB7` |
| `0x185AF` | Audio-output initialization | State `0xEB2A`, cleared at `0x186AE` |

**[P]** MAIN readiness includes a retry fallback. At `0x0B0AF–0x0B0D8`, repeated unsuccessful waits eventually clear the startup state and set `0xD878` even without the normal response. Thus reaching state 2 alone does not prove successful MAIN communication.

**[P]** Once ready, `0x059A0` calls `0x0C8DC`. The normal source-start routine `0x09807` is called only if `0xEA49=0` (`0x059A4–0x059A9`). This exception matters for Bluetooth wake.

**[P]** Source initialization calls `0x0953A`, which converts ARC to D.IN when `0xD842=0` and D.IN to ARC when `0xD842=1` (`0x0953B–0x09586`). Even an explicit D.IN selection can therefore be redirected by ARC state.

**[P]** The remaining startup sequence includes serial configuration, an ON notification, optional diagnostics and the Shop display. It clears pending ticks, writes state 2 and reloads the inactivity timer at `0x059EB–0x059FC`.

## 7.4 Standby keys and special modes

### Immediate and held keys

**[P]** The IR table begins at ROM `0x1BAEC` / RAM `0xE852`. The decoder searches 37 entries at `0x07BE4–0x07C4B`. New presses, repeats and releases reach the central dispatcher `0x07A00` with flags 0, 1 and 2. See chapter 03.

**[P]** In ordinary standby, `0x078FE` accepts only key 0 for immediate wake (`0x07907–0x07915`). Other new presses initialize a hold timer.

| IR command | Key decimal | Standby behavior [P] |
|---|---:|---|
| `70` | 0 | Immediate ordinary wake at `0x07911` |
| `75` | 1 | Hold toggles Bluetooth POWER through `0x07999 → 0x07721` |
| `7B` | 2 | Hold enters a Shop setup path when its prerequisites hold, `0x079D6–0x079E3` |
| `81` | 7 | Shop 3 selection logic at `0x079C1 → 0x077C8` |
| `78` | 9 | Hotel-enabled version wake at `0x0797F–0x07986`, otherwise Shop selection |
| `7E`, `84` | 13, 14 | Hold schedules version display and wakes through `0x079A5 → 0x07792` |
| `89` | 16 | Hotel setup request through `0x07993 → 0x077A6` |
| `8B` | 20 | Hold sets the `RE`/`PO` latch and wakes through `0x0799F → 0x077B3` |
| `8D`, `8A` | 21, 22 | Hold enters destructive INIT through `0x079D0` or `0x079CA → 0x077A2 → 0x05585` |
| `8C` | 23 | Shop mode-selection checks at `0x079AB–0x079BB` |

**[P]** The usual hold counter is `0xD5DA=0x05BA`, decimal 1466, at `0x0792C`. Four repeat events are discarded at `0x07A35–0x07A3E`. The remaining repeats decrement the counter at `0x07946`. This gives 37 accepted repeats, or 42 decoded frames including the initial press and discarded repeats. Each accepted standby repeat also reloads the optical timer through `0x0793D`.

**[P]** Key 9 uses `0x0C3D` instead when Shop mode is active (`0x07917–0x07927`), giving 79 accepted repeats. The ordinary hold threshold is reloaded after expiration at `0x07951`.

**[I]** These counts describe input events. They do not establish a 1.466-second physical IR hold. The owner's manual specifies holds exceeding five seconds for several functions.

**[HW]** On the observed unit, long IR bursts frequently broke into separate presses in daylight. Standby tests of `7E` and `8D` produced no visible response, and a long `86` burst produced `DIMMER OFF`. These results do not establish that the hold branches are unreachable.

### Panel POWER

**[P]** Model index 4 supplies panel type 1 through `0x06F15` and ROM `0x031ED`. `0x06F88–0x06F92` registers `0x070C0`. Its table at `0x0328A` maps panel indices 3, 2, 1 and 0 to keys 0, 1, 8 and 9.

**[P]** The panel decoder `0x15F67` uses ROM `0x1BD8B` / RAM `0xEAF1`, containing `53 52 51 50`. The model-specific swap at `0x1609B–0x160BC` affects indices 0 and 1. A newly detected index 3 therefore reaches the POWER path through `0x160FB → 0x070C0 → 0x07A00 → 0x07911`.

**[P]** Shop modes 2, 3 and 5 suppress this panel polling at `0x06FDC–0x06FFA`. Shop 2 also suppresses its normal registration at `0x06F6C`. Neither panel table, `0x03282` or `0x0328A`, contains key 19. See chapter 04 for panel entry `0x16046`.

### Hotel and Shop exceptions

**[P]** Hotel enabled (`0xE5F7`) and Hotel setup (`0xE5F8`) are different flags. Setup requires AUX and volume zero at `0x15970–0x1597E`. While active, keys go first to `0x15A7F` and only POWER continues to the ordinary standby dispatcher (`0x07AB6–0x07AD6`). A separate editing flag `0xE5F9` selects `0x15DB7` with the same POWER exception (`0x07ADD–0x07AFD`).

**[P]** Shop configuration uses `0xE6BD`. While it equals 1, `0x07B04–0x07B18` routes keys exclusively to `0x17668`. A new key 22 with `0xEB02=1` accepts the selected Shop setting and directly calls `0x0569B(1)` at `0x17685`. The setup path that sets `0xEB02` requires USB and volume zero at `0x1747B–0x1748E`.

**[P]** The additional wrapper `0x077BB` requests a temporary task through `0x0632C` before waking at `0x077BF`. **[U]** No direct caller or matching near pointer was found. See chapter 10 for `0x1596A`, `0x1746F` and `0x1758A`.

## 7.5 Events, Bluetooth and serial wake

### Event direction matters

**[P]** `0x051CC` appends a six-byte event to the queue at `0xD3EE`. The first byte identifies its originating group, followed by an event code, two byte arguments and a word. `0x05246` delivers the event to registered callbacks at `0x05268–0x05289`.

**[P]** The power callback `0x05F12` and source callback `0x09B6D` both **exclude group 4**. This corrects the opposite interpretation in earlier analysis. At `0x05F1A` and `0x09B75`, the raw opcode `61 F8` is SKNZ. Consequently, a group unequal to 4 skips the branch to the routine's exit. Group 4 takes that branch.

**[P]** This explains why the power manager's own state notifications at `0x056CC`, `0x05823`, `0x059C9` and `0x05ADE` do not recursively trigger its own transitions. Events from groups 3, 6 and 10 can reach the power callback.

| Event | State and argument | Result [P] |
|---|---|---|
| `01` | Standby, argument 0 | `0x05F44 → 0x0574B` |
| `01` | Running, argument 1 | `0x05F58 → 0x05800(8)` |
| `2D` | Standby, argument 0 | `0x05F62 → 0x05ED3 → 0x05742` |
| `2D` | Running, argument 1 | `0x05EF1 → 0x05800(8)` |
| `2F` | Standby | `0x05F68 → 0x05EF7`, subject to Bluetooth POWER |

### Bluetooth POWER

**[P]** Bluetooth POWER is `0xE8F6`, restored from settings offset `0x38` at `0x086CA–0x086D2`. INIT clears it at `0x086E4–0x086F4`. The getter is `0x08A94`, the toggle is `0x08AA0`, and `0x08A77` saves the new value and requests an immediate settings flush.

**[P]** While running, key 35, IR `9D` at `0x1BB78`, reaches `0x0774B` through `0x0751D` or `0x075AB`. The first press displays the current setting. Another press in display state `0x26` toggles it. The message pointers are at ROM `0x1BAE6` / RAM `0xE84C`, referring to `0x03292` and `0x032A6`.

**[P]** In standby, holding SOURCE toggles the setting directly. Enabling starts the staged sequence `0x0636C → 0x0638B → 0x0B42D`. Disabling takes `0x057F8`. The display routine at `0x179F4` starts a nominal six-second temporary display (`0x17A10`).

**[P]** The MAIN receive callback is installed at `0x0B17D–0x0B183` and called at `0x0BA46`. In `0x0AC9B`, command `DC` takes the branch at `0x0AD05`. Subcommand `10` while in standby sets `0xEA49`, conditionally sets `0xEA4A` for source 4, requests BT source ID 3 through `0x0947F`, and posts group 10 event `2F` at `0x0AE3E`.

**[P]** `0x05EF7` requires state 0 and Bluetooth POWER exactly 1. It calls `0x0569B(1)`, sets `0xD7AD=1` and loads `0xD4B2=0x1388`, nominally five seconds. This path bypasses the ordinary wrapper's source overrides. The source-request routine still rejects requests during Hotel mode or an existing transition (`0x093EE–0x093F8`).

**[P]** The `0xEA49` flag suppresses ordinary source startup at `0x059A4`. The five-second timer is decremented at `0x05A5C–0x05A63` and prevents competing CEC source requests at `0x09AF6–0x09AFA`.

**[I]** This implements the owner's manual description of wake when a previously paired Bluetooth device reconnects, manual lines 810–825. **[U]** The exact wireless conditions generating `DC 10` belong to MAIN and its Bluetooth subsystem.

### Other MAIN and serial commands

**[P]** MAIN command `97` reaches `0x0ABEB` through `0x0AF12–0x0AF1E`. Argument `04` posts event `2D,0` at `0x0AC42`. Argument `05` sets `0xEA48` and posts `2D,1` at `0x0AC57`. The wake wrapper `0x05742` calls `0x0569B(1)` and sets the TV-source participation flag through `0x152A8`. There is no Bluetooth POWER check in `0x05ED3`.

**[P]** A separate `1F`-prefixed command parser receives bytes from `0xFFF12` at `0x14F37`, using the callback registered at `0x130CA–0x130D0`. Its principal power commands are:

| Command, excluding framing | Behavior [P] |
|---|---|
| `F1 00` | Sets `0xE51C=1`, clears the runtime Hotel-enable flag through `0x15B52` and, with `0xE520=0`, submits POWER at `0x134EF`. |
| `F1 01` | Clears `0xE51C` at `0x134B9`. The common tail also submits POWER when `0xE520=0`. |
| `F6 00` | Submits a new POWER press with input origin 2 through `0x13C27–0x13C34`. |
| `F3 01` | With `0xE520=1`, requests shutdown reason 11, sets `0xE430=1` and marks the serial restart at `0x135CD–0x135E9`. Standby consumes the flag at `0x05933–0x0593E` and wakes again. |
| `F2` | Calls the reset-settings routine with argument 1 at `0x13512`, leading to reason 11 when running. |

**[P]** The serial parser has two relevant gates. `0x133DD` declines input when `0xE520=1` and `0xE51C=0`. `0x133F2` rejects ordinary commands without an active session, except F1. Initialization sets `0xE51C=1` at `0x130A9`. An ordinary completed startup clears it through `0x130F0 → 0x13234`, whereas the `0xE42C=1` path preserves the session (`0x130E2–0x130EF`).

**[U]** These are separate firmware interfaces. The presence of the `1F` parser does not establish that MAIN, a consumer application or any external connector normally supplies these commands. See chapter 09 for `0x0AC9B` and `0x13373`.

## 7.6 Optical Power Link

### Standby detector

**[P]** `0x05933` calls `0x05652` at `0x0594D`. Detection requires all of the following:

| Condition | Test |
|---|---|
| Hotel setup inactive | `0x055F6 → 0x159B8`, `0xE5F8 != 1` |
| Service mode inactive | `0x055FF → 0x143BA`, `0xE579 != 1` |
| Power Link enabled | `0x05659`, `0xD496 != 0` |
| Committed Anynet+ disabled | `0x0565E`, `0xD497 != 1` |
| Detector low | `0x05664–0x0566C`, selector `0x13` |
| Inhibit latch clear | `0x0566E`, `0xD4A2=0` |

**[P]** Selector `0x13` in `0x06A77` reaches `0x06BB5`, which samples P5.2 at `0xFFF05`. D.IN initialization requests this input at `0x08AD3–0x08AD5`. The direction-setting code is at `0x06902`, PM5.2 at `0xFFF25`.

**[P]** High input clears `0xD4A2` and loads `0xD4A0=0x07D0` at `0x0568A–0x05690`. Low input with the latch clear decrements the timer through `0x12F57`. Fifty eligible passes give approximately two seconds.

**[P]** At expiration, `0x05681` selects and saves source ID 0 through `0x0948C`, then `0x05685` calls ordinary wake. The saved source need not previously have been optical.

**[P]** Shutdown sets the inhibit latch at `0x05802`. Continuous low input across shutdown therefore prevents immediate re-wake. A qualifying high sample must first clear the latch. High samples and accepted standby key repeats restart the countdown (`0x0568A`, `0x05694`, `0x0793D`).

**[U]** The detector's external circuitry, its standby supply and whether low represents optical carrier, receiver lock or another signal cannot be established from this GPIO read.

**[HW]** Optical playback did not wake the observed unit after INIT with Power Link OFF. Optical audio played normally after manual power-on.

## 7.7 Power Link and Anynet+ settings

### Storage and defaults

**[P]** The two persistent settings occupy separate bytes of the settings image at `0xD52A`. The block is `0x5A` bytes and maps to emulated record `0x6A` through `0x06CA8 → 0x0BE21 → 0x0BD8A`, with the final size selection at `0x0BDDC`. See chapter 02 for the settings image entry `0x06C81`.

| Setting | RAM | Offset | Restore | INIT |
|---|---|---:|---|---|
| Power Link | `0xD496` | `00` | `0x0537F–0x05384` | OFF at `0x053E5`, saved at `0x053EF` |
| AIRTRACK ON | `0xD498` | `01` | `0x0538A–0x05390` | see chapter 06 |
| Anynet+, committed | `0xD497` | `02` | `0x05398–0x0539D` | Model default at `0x053F5–0x05404` |
| Anynet+, pending | `0xE7E8` | — | `0x053BF–0x053C2` | Mirrored at `0x05434–0x05437` |

The committed Anynet+ byte is at image offset `02`, not `01`; offset `01` holds AIRTRACK ON (`0xD498`). The load path
increments the image index from one to two at `0x0539C`, and the save path repeats that at `0x05C3D`. Chapters 02 and 06
carry the matching assignment.

**[P]** The initialized pending byte is ROM `0x1BA82` / RAM `0xE7E8`. Runtime restoration replaces that initializer. Model selection at `0x06D64–0x06DA0` can select index 4 or 5. Index 4 resolves through ROM `0x1BAC2` / RAM `0xE828` to `HW-H600` at `0x03160`. Its Anynet+ default is the first byte of the eight-byte record at `0x031E8`, read by `0x06ED4`.

**[P]** Changes through `0x06C81` update the RAM image and set its dirty countdown to 12 at `0x06C9F–0x06CA2`. The periodic flush at `0x06C6F` consequently occurs on the next eligible 40 ms pass. Shutdown also flushes outstanding changes at `0x06C14`.

### Complete direct flag access inventory

**[P]** The following inventory covers the explicit accesses to these three RAM addresses. Ranges include pointer loads used by settings-copy routines.

| Flag | Writers and save paths | Readers and uses |
|---|---|---|
| `0xD496` | Restore `0x0537F`; defaults `0x053E5–0x053EF`; toggle `0x05BEA–0x05BF4`, `0x05BFC–0x05C06`; Anynet+ commit `0x05C4A–0x05C54`; alternate-model coupling `0x05D7C–0x05D98` | Standby gate `0x05659`; toggle comparison `0x05BE4`; display selection `0x05C10` |
| `0xD497` | Restore `0x05398`; defaults `0x053FA–0x05404`; commit `0x05C34–0x05C3E` | Pending initialization `0x053BF`, `0x05434`; optical gate `0x0565E`; key gate `0x05BD3`; commit comparison `0x05C2C`; event publication `0x05C6A`, `0x05F99`; key initialization `0x05D14`, `0x05D47`; getter `0x05DCF` |
| `0xE7E8` | Initialization `0x053C2`, `0x05437`; short key `0x05D17`, `0x05D24`; hold `0x05D4A`, `0x05D57`; serial setter `0x05DB6` | Power Link gate `0x05BD8`; commit `0x05C29–0x05C44`; short-key logic `0x05D1A`, `0x05D35`; hold logic `0x05D4D`, `0x05D76`, `0x05DA1`; explicit display `0x05DC1` |

**[P]** The committed getter `0x05DCF` has four direct callers. `0x08BA1` and `0x08BB5` control the D.IN speaker capability, `0x09C11` gates external speaker events, and `0x10ABB` affects CEC audio-mode processing.

### Changing Anynet+

**[P]** An ordinary short press of IR `86`, key 18, performs Dimmer on release through `0x076E0–0x076EC`. An accepted hold takes `0x076A6 → 0x07120 → 0x05D3E`. Model index 4 passes the capability checks at `0x06ED4` and `0x06F54`.

**[P]** The hold toggles the pending value, loads `0xD4A4=1000` and `0xD4A8=2600` at `0x05D5A–0x05D63`, then displays the requested state. The first timer gives a nominal one-second commit delay. The second temporarily blocks speaker selection through `0x05C98` and `0x0997E`.

**[P]** IR `87`, key 3, offers an alternate control in the TV-speaker dispatcher (`0x0756F → 0x07114 → 0x05D05`). Its first press displays the pending value. A subsequent press during display state `0x13` toggles it.

**[P]** `0x05C7C` processes the commit timer. `0x05C28` returns immediately when pending and committed values match. Otherwise it saves the new Anynet+ value. Enabling Anynet+ clears and saves Power Link at `0x05C44–0x05C54`. Disabling Anynet+ leaves Power Link unchanged on this model.

**[P]** The alternate-model hold logic at `0x05D66–0x05D98` can set Power Link automatically. Model index 4 makes `0x06F47` return zero, so the HW-H600 skips this path, including the enabling instruction at `0x05D8E`.

**[P]** A changed Anynet+ setting also requests speaker route 0 at `0x05C5D` and posts event `0D` at `0x05C74`. The CEC callback consumes events `0D` and `0E` at `0x1132F–0x11352`. `0x10DC6` starts or stops CEC processing. The deferred disable path eventually clears `0xE086.0` at `0x11658`.

### Display messages

**[P]** The nine pointers beginning at ROM `0x1BA88` are copied to `0xE7EE`. `0x05BA7` selects Power Link messages and `0x05CA2` selects Anynet+ messages. Leading display padding is omitted below. See chapter 04 for rendering entry `0x177F4`.

| ROM | Message |
|---|---|
| `0x03007` | `POWER LINK OFF` |
| `0x03017` | `POWER LINK ON` |
| `0x03026` | `NOT AVAILABLE WITH ANYNET+ ON` |
| `0x03045` | `ANYNET+ OFF` |
| `0x03052` | `ANYNET+ ON` |
| `0x0305E` | `ANYNET+ OFF / POWER LINK ON` |
| `0x0307B` | `ANYNET+ ON / POWER LINK OFF` |
| `0x03098` | `ANYNET+ OFF : POWER LINK ON` |
| `0x030B5` | `ANYNET+ ON : POWER LINK OFF` |

**[P]** The four combined messages belong to the alternate-model display branch (`0x05CCA–0x05CF1`). Their presence in ROM does not establish that the HW-H600 displays them.

## 7.8 Can Power Link actually be enabled?

### The AUTO POWER key

**[P]** ROM `0x1BB38` / RAM `0xE89E` contains the command/inverse pair `79 86`, followed by key ID `0x13`, decimal 19. The only direct call chain to the normal Power Link handler is:

`0x07580 → 0x072B5 → 0x05BD2`

**[P]** An accepted press must satisfy all these conditions.

1. The processing lock is clear and the power state is 2 (`0x07A05`, `0x07A44`).
2. Service dispatch and the `0xD848` restricted dispatcher have been bypassed (`0x07A51–0x07A7D`).
3. The event is a new press, flag 0 (`0x075ED–0x075F0`).
4. Hotel mode is inactive (`0x075FC–0x07601`).
5. The applied speaker route `0xD83C` is nonzero (`0x07610–0x0762E`, `0x09A50`).
6. Both Anynet+ bytes are zero before a Power Link change is permitted (`0x05BD3–0x05BDB`).

**[P]** With Anynet+ active or pending, the handler selects message 2 and a six-second display argument at `0x05C1B–0x05C21`. With both bytes zero, the first accepted press displays the current setting for approximately four seconds. A further accepted press while display state 1 is active toggles and saves the flag (`0x05BDD–0x05C14`).

**[P]** The ordinary press switch at `0x07398` has no key-19 case. Neither the repeat/release logic at `0x07641–0x0770B`, standby dispatch at `0x078FE`, Hotel dispatch at `0x072E1` nor the service switch at `0x148FF` provides an alternative enabling writer.

**[I]** `79` is the relevant HW-H550-style AUTO POWER command for investigating this shared firmware. The HW-H600 owner's manual describes DIMMER/ANYNET+ and Bluetooth POWER separately, without documenting this optical-wake button (manual lines 418–424 and 484–487). The association with a particular physical HW-H550 remote remains unverified here.

### Establishing the TV-speaker route

**[P]** The requested route is `0xD83D` and the applied route is `0xD83C`. The display table at ROM `0x1BCD8` / RAM `0xEA3E` selects `AVR SPEAKER` at `0x038FD` for zero and `TV SPEAKER` at `0x03909` for one (`0x09939–0x09947`).

**[P]** The audio application paths are `0x098E5 → 0x0C698` and `0x098E5 → 0x0C704`. Ordinary MUTE acts through a separate mask at `0x0A61D`. See chapter 06.

**[P]** There are four significant route-writing paths.

| Entry | Effect |
|---|---|
| `0x0958E` | Clears the requested and applied routes on source entry, called at `0x096BF`. |
| `0x0995B` | Speaker-selection UI. Checks descriptor capability, `0xD83E` and the Anynet+ exclusion timer. Updates the request at `0x09992–0x099A2`, applied after about one second at `0x097A9–0x097B4`. |
| `0x099AF` | Serial setter accepting 0 or 1. Writes both copies immediately, without the source-capability check. |
| `0x099F5` | Capability-dependent external or internal request. Writes both copies at `0x09A27–0x09A2A`. |

**[P]** D.IN capability at `0x08BA1` depends on committed Anynet+. HDMI and ARC return 1 at `0x08CE5` and `0x0844F`. AUX, BT, TV and USB return zero at `0x0863C`, `0x08A61`, `0x15395` and `0x0902A`.

**[P]** Two details qualify the earlier analysis.

- In Shop mode, releasing key 18 without a completed hold calls `0x07133(1)` at `0x076F3`. This can toggle speaker selection through `0x0995B` if its capability and availability checks pass. In the TV-speaker dispatcher, key 4 (`88`) also calls `0x07133`, with argument zero at `0x07577–0x07578`.
- The Anynet+ commit's request to restore route zero is conditional. D.IN can reject it after Anynet+ has already been cleared, and HDMI index 2 is expressly exempted for this type of request at `0x09A15–0x09A1D`. A previously applied TV-speaker route can therefore survive an Anynet+ OFF commit, provided no subsequent source transition clears it.

**[I]** A non-serial sequence is to establish TV-speaker routing through CEC or the Shop UI, turn Anynet+ OFF while retaining that route, and send two accepted `79` presses. It still requires a transmitter capable of emitting key 19.

**[HW]** This sequence was later confirmed on the observed unit. With the bar on D.IN and its HDMI OUT on a non-ARC TV input, a CEC `<System Audio Mode Request>` without operands (opcode `0x70`) put the bar into the TV-speaker route (`S MUTE`); two `87` taps (ANYNET+ ON then OFF) and two `79` taps (POWER LINK OFF then ON) then enabled Power Link. See PRACTICAL.md for the full recipe. Optical wake also works once Power Link is on, but only after the optical signal actually drops and returns (the `0xD4A2` latch); a TV that keeps its optical transmitter lit through standby does not re-arm it.

**[HW]** Three-frame `79` bursts in ordinary D.IN with optical music produced no display response on the observed unit. That result is consistent with a closed routing gate or an unaccepted command. It does not establish the value of `0xD83C`.

### Explicit serial route

**[P]** The command dispatcher `0x13406` provides all the required operations.

| Command | Code path |
|---|---|
| `F3 05 00` | `0x13442 → 0x13518 → 0x13613 → 0x05DAB(0)`, immediate Anynet+ OFF commit |
| `F3 04 01` | `0x135F8 → 0x135FF → 0x099AF(1)`, apply TV SPEAKER |
| `F6 50` | `0x1345E → 0x13B8C → 0x13BF7 → 0x13D10`, submit key 19, flag 0, origin 2 |
| `F3 04 00` | `0x135FF → 0x099AF(0)`, restore AVR SPEAKER |

**[P]** A second Anynet+ command family also exists. `F3 22` with payload 0, 1 or 2 calls the explicit setter with 1, 0 or 1 respectively (`0x1366E–0x136A5`).

**[I]** Starting with Power Link OFF, an accepted serial session can use `F3 05 00`, then `F3 04 01`, then two `F6 50` commands within the four-second window, then `F3 04 00`. The expected Power Link displays are OFF followed by ON. This sequence follows the MICOM code and has not been demonstrated on hardware.

**[P]** No stock panel key, Hotel code or examined CEC handler directly submits key 19. The serial path and the decoded IR entry establish firmware support. **[U]** Whether any standard accessory emits the required command remains unresolved.

## 7.9 CEC wake, routing and standby

### Standby receive path

**[P]** The lower CEC processing path runs through scheduled entry `0x0E2CF → 0x1083B → 0x106AD → 0x1061E`. The frame dispatcher `0x10565` selects destination 5 at `0x105F1–0x105F7` and broadcast destination 15 at `0x105FD–0x10605`. See chapter 08 for the transport.

**[P]** Its local power-status byte `0xE04A` starts at 1 (`0x0E3FA`). The status-response builder `0x0E75C` emits opcode `90` and the byte at `0x0E781`. Internal command 3 updates it at `0x0FB50–0x0FB55`. The upper power-event receiver `0x10E15` queues the corresponding status actions through `0x12A72`.

**[P]** When `0xE04A=1`, the following messages can call `0x0ED24` and request wake. The table describes the code's tests after frame reception and validation.

| CEC message | Exact conditions and path |
|---|---|
| `44 40` or `44 6D`, User Control Pressed | **[P]** Addressed branch `0x103C1–0x103DB` and broadcast branch `0x1000D–0x10027` accept either operand and call `0x0ED24(5,1)`. |
| `82`, Active Source | **[P]** `0x0FFFC–0x10005` passes the first physical-address byte with selector 0. `0x0F957–0x0F97A` requires broadcast and rejects initiator zero with a nonzero first address byte. `0x0ED4F–0x0ED67` additionally requires a nonzero high nibble and low nibble 1–4. The corresponding addressed switch exists at `0x103B0`, but the preceding broadcast check excludes it. |
| `70`, System Audio Mode Request | **[P]** Addressed branch `0x1051E–0x10535` requires frame length 4 and passes the first physical-address byte with selector 2. At `0x0ED85–0x0EDAB`, matching high nibbles against `0xE051` require low nibble 1–4. A differing high nibble takes the fallback selection. |

**[P]** `0x0EC5A` posts a source request before `0x0EC94` posts group 6 event `01,0` at `0x0ECA9`. Selection 5 produces source argument 0. Selections 1–4 produce arguments 4–7. The source manager accepts origin 6 at `0x09AD8`, maps argument 4 to HDMI and the other listed arguments to D.IN at `0x09AC0`, subject to Hotel and timer guards.

**[P]** If the unit is not already shutting down, `0x0EC94` also changes `0xE04A` to 2. Power-event dispatch still requires actual standby state at `0x05F3F` before calling `0x0574B`.

**[P]** The standby opcode `70` is System Audio Mode Request. Opcode `72`, Set System Audio Mode, has no corresponding wake branch in the examined switches at `0x0FDBC`, `0x10196` and `0x11EF7`. Likewise, the standby POWER operand tests do not include `6B` or `6C`.

**[U]** These are MICOM receive paths. Actual reception also depends on CEC initialization and the lower interface state, including `0xE048` at `0x0DA46`. The wake handler itself has no direct `0xD497` check. This does not prove that a disabled Anynet+ interface will accept the frame electrically.

**[HW]** The observed unit answered Give Device Power Status in standby as logical address 5, reporting standby. Its ARC audio path was faulty. None of these CEC wake mechanisms was independently demonstrated on that unit.

### Running-state standby and speaker events

**[P]** The upper CEC task at `0x108D6` processes received messages when `0x10941` succeeds and `0xE086.4` is set. `0x10941` requires `0xE088=0` and `0xE086.0=1`. Frame handling then proceeds through `0x12039 → 0x12013 → 0x11EF7`, with the additional enable bit `0xE087.6`.

**[P]** Opcode `36`, Standby, reaches `0x11B31` at `0x11FC0`. It requires a two-byte frame and internal route `0xE08D` different from 1 and 7. It posts group 3 event `01,1` at `0x11B4B`, which reaches `0x05F58 → 0x05800(8)` while running.

**[P]** Route values 2–5 correspond to HDMI routing values, 6 includes D.IN/ARC, and 1 covers other source notifications (`0x10C71–0x10CC5`, `0x09B4F`). ARC establishment and termination instead use event `12` at `0x11BE2` and `0x11C0D`, handled through `0x09BEF → 0x09A65`. ARC termination alone does not call `0x05800`.

**[P]** Running-state User Control Pressed at `0x11A93` processes operands `41`, `42` and `43` for volume and mute. Its POWER behavior must be distinguished from the lower standby handler at `0x103C1`.

**[P]** CEC speaker notifications are effective. `0x109E2` can post group 3 event `0F` at `0x10A0F`. The source callback accepts this group at `0x09B73–0x09B77`, then requires committed Anynet+ ON at `0x09C11` before calling `0x099F5`.

**[P]** One concrete route is an addressed, two-byte `70` request at `0x11722–0x1174C`. With `0xE0A8=0`, it calls `0x10A17(1,1)`. For internal route other than 7, `0x10B23–0x10B32` passes the requested speaker value to `0x109E2` with notification enabled. This can establish `0xD83C=1` on a capable source.

**[P]** The process still needs a separate accepted key-19 press to change Power Link. CEC vendor handlers at `0x0E437` and `0x0E468` post events `22`, `21` and `2C` associated with the Hotel handlers at `0x15B10`. They provide no direct Power Link writer.

## 7.10 Automatic power-off

### Common inactivity gate

**[P]** The running task calls `0x0560A` at `0x05A98`. Its first action is the gate `0x055D0`.

| Disabling condition | Getter | Underlying state |
|---|---|---|
| Hotel setup active | `0x159B8` | `0xE5F8=1` |
| Service mode active | `0x143BA` | `0xE579=1` |
| Serial session active | `0x1417C` | `0xE51C=1` |
| Any Shop mode | `0x17708` | `0xE6BC != 0` |

**[P]** The gate does not test Power Link, Bluetooth POWER, the current source or the persistent Hotel-enable flag `0xE5F7`. A disabled gate returns without decrementing or reloading the common timer (`0x0560E–0x0560F`).

**[P]** Running-state protection, special display mode `0x18`, the version sequence and the temporary `0xD4AB` task can also prevent that pass from reaching the inactivity check (`0x05A49–0x05A85`).

### Source activity tests

**[P]** `0x098BB` calls the active source descriptor's function at offset `+0x20`. A result of 1 reloads `0xD49C/0xD49E` to `0x0016E360`. Otherwise `0x12F80` counts down, and expiration calls `0x05800(4)`.

**[P]** `0x0016E360` is 1,500,000 ms, or 37,500 eligible passes, giving **25 minutes**. The timer is also initialized at `0x05358`, reset on startup at `0x059F3` and reloaded on source-transition completion through `0x09717 → 0x05645`.

| Source | Descriptor | Activity callback and condition [P] |
|---|---|---|
| D.IN | `0x03774` | `0x08B93`, P5.2 low |
| AUX | `0x03642` | `0x085D5`, `0xD790=0` and its separate 32-bit countdown is nonzero |
| HDMI | `0x037D8` | `0x08CDF → 0x0B3B4`, MAIN activity byte `0xD87A=1` |
| BT | `0x036B2` | `0x088A4`, `0xD7AC` neither 0 nor 1 |
| TV | `0x03D7A` | `0x15387`, `0xE5D1=5` |
| USB | `0x0383C` | `0x08F2D`, `0xD7DA` in 2–6 and `0xD7DD` equal to 1 or 2 |
| TV ARC | `0x035DE` | `0x08449 → 0x0B3B4`, the same MAIN activity byte as HDMI |

**[P]** MAIN command `8E` supplies byte 2 to `0x0AB01` through `0x0AD71–0x0AD78`. This routine converts argument 1 to active and other arguments to inactive. The BT event routine `0x088E0` maps reported states into `0xD7AC`, including active state 2 at `0x08907`.

**[I]** “No signal” has different meanings across sources. The firmware does not perform a common measurement of audio amplitude. For example, a continuously low optical detector refreshes the timer even if the optical stream contains silence. The manual's general 25-minute description is consistent with these callbacks, manual lines 699–708 and 818–820.

### AUX and the eight-hour timer

**[P]** The AUX jack detector is selector 9, which reads P0.1 at `0xFFF00` through `0x06B19`. `0x08609` filters changes before updating `0xD790`. Low is the connected condition used by the activity callback (`0x085D5–0x085E8`).

**[P]** AUX initialization reads its AUTO POWER DOWN setting from offset `0x23` into `0xD797` at `0x084EE–0x084F6`. INIT enables it at `0x084BA–0x084C0`. The AUX-specific hold handler `0x0858E` recognizes key 22 at `0x085C1` and calls `0x08661` to toggle and save the setting. Its display pointers are ROM `0x1BB8C` / RAM `0xE8F2`, referring to `0x0367A` and `0x0368F`.

**[P]** The additional counter occupies `0xD792/0xD794`. The code at `0x0855F–0x08566` loads the low word `0x90A0`, then changes only register A to 1 before storing the high word. The resulting high word is `0x01A0`.

| Stage | Counter | Duration |
|---|---:|---:|
| AUX-specific countdown | `0x01A090A0` = 27,300,000 ms | 455 minutes |
| Common inactivity countdown | `0x0016E360` = 1,500,000 ms | 25 minutes |
| Total connected AUX inactivity | `0x01B77400` = 28,800,000 ms | **480 minutes, eight hours** |

**[P]** The AUX periodic handler `0x08512` decrements its counter only when `0xD796=0` and `0xD797=1`. The connected jack keeps the common timer refreshed until the AUX counter reaches zero. Normal accepted running-state key events reload the AUX counter through `0x07A4D → 0x09C8A → 0x08646`.

**[P]** A disconnected jack immediately fails the activity callback, leaving the common 25-minute timeout. Disabling AUTO POWER DOWN prevents the connected-jack countdown from progressing. The manual distinguishes these cases at lines 707–715.

**[P]** Service code **89 decimal** selects `8HR NO` at `0x14A34`, referencing ROM `0x03CA9`, and calls `0x08651` to set `0xD796=1`. The service number is formed in decimal at `0x14B14–0x14B21`. AUX entry clears the override at `0x08569`. This is a temporary countdown inhibit, with no direct save to offset `0x23` on that service path.

## 7.11 Protection and automatic cycling

### P14.0 protection

**[P]** Initialization configures P14.0 as an input and P14.1 as an initially high output at `0x0681F–0x06828`. The periodic path `0x05B4E → 0x0687E → 0x06872` tests P14.0 at `0xFFF0E`.

**[P]** A high sample clears P14.1 through `0x0686E` and sets `0xD528=1`. The running-state check `0x05A0C` then requests reason 6. The common startup routine also refuses entry when the latch is set (`0x0569D–0x056A4`).

**[U]** This is a latched hardware condition. Its connection to a particular supply, temperature switch or external protection circuit is unresolved.

### `PROT!`

**[P]** The audio-output startup path initializes the protection monitor through `0x186A6 → 0x187F7`. It clears `0xE7C9` and loads an initial 500 ms monitoring delay. Running-state processing calls `0x17F8B → 0x1882F`.

**[P]** The monitor reads register `0x0F` from three device selectors, `0x32`, `0x30` and `0xB0`, at `0x18853–0x18893`. The common read routine `0x17F1A` treats bit 7 as an interface selection and masks it off for the second interface. Thus `0xB0` selects address `0x30` on that interface.

**[P]** Bit `0x10` in any of the three results triggers the handling at `0x188B8`. The code writes 1 to register `0x0E` on each device, starts a nominal five-second window on the first occurrence, increments `0xE7CA` and performs the recovery action `0x1881D`, including a nominal 300 ms delay.

**[P]** Four or more occurrences while `0xE7C6` remains nonzero set the protection latch at `0x188FD`. A clean evaluation after expiration clears the count at `0x18902–0x18908`.

**[P]** The next running-state protection check reads the latch at `0x189B8`, displays ROM `0x03000` (`PROT!` followed by a space), waits nominally one second and calls `0x05800(7)` at `0x05A41`.

**[U]** The hardware meaning of register `0x0F` bit 4 is unresolved. The code establishes the reporting and retry behavior without distinguishing thermal, overcurrent or other physical causes.

### ADC shutdown outside `0x05800`

**[P]** `0x06533` runs before normal state dispatch. While P0.0 is low it rotates among ADC channels 1, 3 and 6, reloading `0xE814` to 100 at `0x065D9`. The initialized timer is ROM `0x1BAAE` / RAM `0xE814`.

**[P]** `0x17DA7` selects a channel through ADS at `0xFFF31`, starts conversion through ADM0 at `0xFFF30` and returns ADCR at `0xFFF1E` shifted right six bits. The HW-H600 model enables seven channels through `0x05513–0x05519`, `0x06F25` and `0x031EE`.

| Channel | Result | Accepted raw range | Fault counter |
|---:|---|---|---|
| 1 | `0xD4C0` | 291–542 inclusive | `0xE816`, checks `0x06593–0x065B0` |
| 3 | `0xD4C2` | 417–776 inclusive | `0xE817`, checks `0x065B9–0x065D6` |
| 6 | `0xD4C4` | No limit test found here | Sampled at `0x06584–0x0658C` |

**[P]** Six consecutive out-of-range samples for either monitored channel enter `0x065E1`. This calls `0x0BB38(1)`, clears P14.1, sets P0.0 high and loops indefinitely at `0x065F4`. The ordinary shutdown-reason writer is bypassed.

**[I]** A 100 ms timer rounded to three 40 ms passes gives a sample every 120 ms, or approximately 360 ms per channel. Six bad samples take roughly two seconds, depending on sampling phase.

**[U]** No calibration establishes the corresponding voltages or temperatures. A watchdog reset after the final loop is plausible but unverified. The separate volume-dependent adjustment at `0x189E9` changes device register `0x31` and has no direct shutdown branch.

### Cycling tests

**[P]** Two independent automatic cycling paths exist.

- `0x17E34` wakes when `0xEB24` is nonzero. `0x17E47` counts one-second intervals and requests reason 10 on count 11. `0x17E30` clears the enable byte. ROM `0x1BDBE` initializes `0xEB24` to zero.
- `0x0643D` uses `0xE812=1`, wakes at `0x06455`, increments `0xE810`, runs for seven seconds, requests reason 12 at `0x06479` and reloads a one-second standby interval. The enable routine is `0x06484`. ROM `0x1BAAC` initializes `0xE812` to zero.

**[U]** No ordinary enabling writer for the first test or direct caller of the second test's setter was found. Neither should be treated as a normal consumer auto-off timer.

## 7.12 Output sequencing on shutdown

**[P]** `0x05800` begins source and audio shutdown before the final output changes. It clears mask bit `0x08` through `0x0A60B`, calls `0x09E48` and examines Bluetooth POWER at `0x0585B`.

| Bluetooth POWER | First shutdown stage | Final stage after display completion |
|---|---|---|
| OFF | `0x05874 → 0x09881`, source-specific exit | `0x05ACB → 0x0684F`, then `0x05ACF → 0x0B1AC` |
| ON | `0x05862 → 0x0B2D5`, then `0x09D2A`, `0x08899`, `0x09C8E` | Skips both `0x0684F` and `0x0B1AC` at `0x05AC4–0x05AC9` |

**[P]** In the OFF branch, each of the seven source exit handlers eventually calls `0x0B2AD`, which requests MAIN command `20 00` when Bluetooth POWER is zero (`0x0B2AD–0x0B2B9`, `0x0B66C`).

**[P]** The ON branch at `0x0B2D5` requests `20 04` unless `0xEA48` is already set, then `20 03`. For a source other than BT or TV, it additionally requests `67 07` at `0x0B321–0x0B324`. The command constructors are `0x0B66C` and `0x0B683`. See chapter 09 for the MAIN queue at `0x0B590`.

**[P]** State 3 waits for `0x1798D` to return 1. The common output shutdown routine `0x17F5B` then calls `0x184DF(0)`, `0x18360(0)`, `0x182CD(1)` and drives P1.3 low at `0x17F7A`.

**[P]** With Bluetooth POWER OFF, the additional GPIO sequence is:

| Output | SFR | Final action | Instruction |
|---|---|---|---|
| P0.0 | `0xFFF00` | High | `0x0686A` |
| P6.2 | `0xFFF06` | Low | `0x0BB5A` |
| P7.6 | `0xFFF07` | Low | `0x0BB5D` |
| P6.3 | `0xFFF06` | Low | `0x0BB60` |

**[P]** `0x0684F` waits nominally 500 ms on this model before driving P0.0 high. `0x0B1AC` clears `0xD878` and branches through `0x0BAF9` to `0x0BB57`, which also sets bit 6 of `0xFFFE4` before changing the three outputs.

**[P]** Full startup reverses the principal power-control states. `0x0682C` drives P0.0 low, with a nominal 200 ms model-specific wait. `0x0BAEF` sets P6.3 and P7.6. The MAIN startup sequence calls `0x0BB38(1)` and later `0x0BB38(0)` at `0x0AFFB` and `0x0B024`, pulsing the three control outputs low and then high.

**[I]** The Bluetooth POWER ON shutdown path retains circuitry needed for standby communication. The proven distinction is the skipped GPIO shutdown sequence and the different MAIN commands.

**[U]** No board-level measurement assigns these outputs to individual voltage rails, the optical receiver, the MAIN processor or specific amplifier enables.

**[P]** After the applicable output sequence, the MICOM writes standby state 0 at `0x05AD3` and posts the standby notification at `0x05ADE`. A separate restart condition tests `0xD4AE` at `0x05AE4`; its initialization at `0x0537A` is zero and no normal setter was established.

## Open questions

- **[U]** Which exact RL78 derivative is fitted, and does its RESF register implement every provisional bit assignment listed for the read at `0x062DE`?
- **[U]** What electrical condition drives P5.2 at `0x06BB5`, and which standby configurations keep that detector powered?
- **[HW, resolved]** The CEC speaker-selection path does retain the TV-speaker route through an Anynet+ OFF commit on the observed unit: that is exactly how Power Link was enabled (§7.8). Whether the Shop UI path at `0x076F3` behaves identically was not separately tested.
- **[U]** Does any supplied remote or supported accessory produce `79` or the internal commands dispatched through `0x13406`? The firmware accepts the relevant decoded operations.
- **[U]** Which external components and fault types correspond to the P14.0 latch, the ADC limits at `0x06593` and `0x065B9`, and register `0x0F` bit 4 at `0x188A0–0x188B6`?
- **[U]** Are the apparently dormant paths for reasons 2, 9, 10 and 12 reachable through indirect factory tooling or another build configuration?
- **[HW]** The available observations come from one unit with faulty ARC audio. They establish standby CEC status reporting, CEC-assisted Power Link activation (§7.8) and optical wake with Power Link enabled (after a genuine optical drop and return). They do not validate CEC wake-from-standby, the serial `0x13406` Power Link activation, or the physical GPIO assignments.

## Verification anchors (CLAIMS)

```claims
INS 0580c mov [0xd49a], #0x3
INS 05806 mov [0xd494], A
INS 062de mov A, [0xfffa8]
INS 059d5 clrb [0xd492]
INS 059ef mov [0xd49a], #0x2
INS 05ad3 clrb [0xd49a]
BYTES 05f18 4c 04 61 f8 ee b5 00
BYTES 09b73 4c 04 61 f8 ee f4 00
XREF 05f58 05800
XREF 05ef1 05800
XREF 0621c 05800
XREF 06286 05800
XREF 06479 05800
XREF 0731c 05800
XREF 07442 05800
XREF 0755f 05800
XREF 075d4 05800
XREF 135e5 05800
XREF 14a87 05800
XREF 17e65 05800
XREF 05640 05800
XREF 05a16 05800
XREF 05a41 05800
INS 058fd mov [0xd494], #0x5
INS 05618 movw AX, #0xe360
INS 0561e movw AX, #0x16
INS 0855f movw AX, #0x90a0
INS 065f4 br $0x65f4
INS 188fd oneb [0xe7c9]
BYTES 031e8 01 00 01 00 00 01 07 00
BYTES 1bb34 86 79 12 00 79 86 13 00 8b 74 14 00
BYTES 0328a 00 03 01 02 08 01 09 00
INS 0565e cmp [0xd497], #0x1
INS 0568d movw AX, #0x7d0
INS 06bb5 mov1 cy, [0xfff05].2
XREF 05681 0948c
XREF 05685 0574b
INS 05bfc oneb [0xd496]
INS 05c4a clrb [0xd496]
XREF 07580 072b5
XREF 076f3 07133
XREF 135ff 099af
XREF 13613 05dab
XREF 13d10 07a00
XREF 0ae3e 051cc
XREF 103db 0ed24
XREF 10535 0ed24
XREF 11b4b 051cc
INS 0686a set1 [0xfff00].0
BYTES 0bb57 71 6a e4 71 23 06 71 63 07 71 33 06
```
