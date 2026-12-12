# 10. Service menu, test modes, Hotel mode, Shop/demo mode and factory resets

## Summary

- **[P]** With the HW-H600 on, IR command `BF` enters `TEST`. Two subsequent digit presses execute a service code automatically (`0x072DD`, `0x14523`, `0x14ACC`).
- **[P]** The service switch implements 18 explicit decimal codes. Codes `38` and `60` periodically request maximum volume (`0x148FF`, `0x1441B`).
- **[P]** Hotel operation is controlled by `0xE5F7`, read at `0x15811`. Its setup screen uses a separate flag, `0xE5F8` (`0x1596A`).
- **[P]** Shop mode has five variants, stored at settings offset `0x08`. Holding Vol− in ordinary standby starts Shop setup (`0x0797F`, `0x077C8`, `0x174F0`).
- **[P]** Service `00`, service `51`, standby reset and UART `F2` all force settings defaults through `0x05445`. Their MAIN commands and shutdown sequences differ.
- **[HW]** On one HW-H600, `BF → 85 → 85` produced `INIT`, `OK`, version screens and standby. Bluetooth pairing was lost.
- **[P]** Service `51` and the standby reset invoke the `BRK1` path at `0x0556D`. Service `00` finishes through ordinary shutdown at `0x0621C`.

## 10.1. Scope and conventions

This chapter covers the HW-H600, main board AH41-01708A, MICOM firmware 1005.1. MAIN firmware 1004.0 is outside scope. MAIN commands below describe what the MICOM queues or receives.

**[P]** The HW-H600 model index is 4. Its name pointer is at ROM `0x1BAC2`, initialized into RAM `0xE828`, and points to `HW-H600` at `0x03160`. The model-name lookup starts at `0x06E38`. See chapter 01.

Service codes and UI key indices are decimal. IR command bytes, UART bytes, settings offsets and addresses are hexadecimal.

**[P]** Settings writes through `0x06C81` update the 90-byte RAM image at `0xD52A` and arm the pending-write counter. `0x06D26` forces a flush through `0x06CA8`. A settings write in the tables below means that the MICOM updates this image. Actual completion of a nonvolatile write requires the subsequent storage operation. See chapter 02.

### Timing

**[P]** The main task consumes the tick counter at `0x05AF4`. The scheduler registers the increment callback `0x0549C` with period `0x28` at `0x054D2–0x054DB`. The countdown helpers `0x12F57` and `0x12F80` subtract 40 per invocation.

**[I]** Periodic countdowns are therefore converted using 40 ms per task invocation, rounding up to a whole invocation. A value of 5,000 corresponds to 125 ticks, nominally five seconds.

Key-hold countdowns advance on accepted repeat events. Their frame counts are more reliable than an assumed wall-clock duration. The blocking delay routine `0x12FCB` uses a separate software loop. Its arguments are reported as nominal milliseconds where appropriate.

## 10.2. Entering and leaving the service menu

### Direct IR entry

**[P]** Start with the unit on, power state 2, and send a short `BF` press.

The IR lookup uses four-byte entries at RAM `0xE852`, initialized from ROM `0x1BAEC`. The record at `0x1BB7C` is `BF 40 24 00`, giving UI key 36 (`0x07BF9–0x07C0C`).

The normal, alternate speaker-routing and Hotel press dispatchers all recognize key 36 at `0x074D5`, `0x075B3` and `0x0738C`. All call `0x072DD`, which branches to `0x14523`.

**[P]** Entry performs the following initialization (`0x14523–0x14551`).

| RAM | Initial value | Function |
|---|---:|---|
| `0xE568` | `FF` | Current selection |
| `0xE579` | 1 | Service mode active |
| `0xE57B` | 0 | Number of digits entered |
| `0xE57C–0xE57D` | 0, 0 | Tens and units |
| `0xE584` | 0 | U TEST active flag |
| `0xEAD8` | 0 | Auxiliary service state |

The entry routine displays `TEST` twice, using the two strings at `0x03C0C` and `0x03C13`.

**[HW]** Three consecutive IR frames were often needed for a reliable short press in daylight. Such a burst counted as one press on the observed unit.

### AUX entry using the ordinary remote

**[P]** The AUX source descriptor at `0x03642` contains the key callback `0x0858E` at `0x0365A`. The source dispatcher invokes it through `0x097D9`.

1. Select AUX and reduce volume to zero.
2. Hold Repeat, IR `89`, UI key 16.
3. The initial press loads `0x05BA` into `0xD798` at `0x08596`. Accepted repeats decrement it through `0x085A7`.
4. On expiry, `0x085B0–0x085BB` checks key 16 and zero volume through `0x0A0A9`, then calls `0x14523`.

**[P]** The countdown requires 37 accepted repeats. The common dispatcher suppresses the first four repeats at `0x07A35–0x07A3E`. Under uninterrupted decoding, this gives 42 frames including the initial press.

**[P]** Source selection matters. In BT READY, the same Repeat hold reaches `0x08841 → 0x0BD21` and displays `BT INIT` at `0x036FC`. In AUX, holding Play/Pause `8A` instead reaches the Auto Power Down setting at `0x08661`. See chapters 03, 05 and 09.

### UART entry

**[P]** The UART command dispatcher at `0x13406` sends type `F3` to `0x13518`. Subcommand `13` passes the following byte to `0x143D6` at `0x13661`.

That byte contains two packed decimal digits. For example, `F3 13 47` selects service code 47. The helper splits the nibbles into `0xE57C/D`, sets the digit count to two, enables service mode and invokes `0x14ACC` (`0x143D6–0x143FD`).

**[P]** These are command and payload bytes, excluding framing. The receive parser and session gates are at `0x13373`, `0x133DD` and `0x133F2`. See chapter 09.

**[U]** The presence of this command handler does not establish that an ordinary consumer interface can originate these commands.

### Digit map

**[P]** With service mode active, `0x07A51–0x07A60` directs events to `0x14579`. Normal digit entry accepts new presses and discards repeats and releases. The digit switch starts at `0x14756`.

| Digit | UI key | IR | Remote function **[I]** | Digit write **[P]** |
|---:|---:|:---:|---|---|
| 0 | 15 | `85` | Audio Sync − | `0x14790` |
| 1 | 9 | `78` | Volume − | `0x147A0` |
| 2 | 7 | `81` | Surround | `0x147AF` |
| 3 | 12 | `83` | Woofer − | `0x147BE` |
| 4 | 2 | `7B` | Sound Effect | `0x147CD` |
| 5 | 14 | `84` | Audio Sync + | `0x147DC` |
| 6 | 18 | `86` | Dimmer / Anynet+ | `0x147EB` |
| 7 | 20 | `8B` | Previous | `0x147FA` |
| 8 | 22 | `8A` | Play/Pause | `0x14809` |
| 9 | 23 | `8C` | Next | `0x14818` |

**[P]** The IR records span `0x1BAEC–0x1BB7F`. The panel maps at `0x03282` and `0x0328A` contain only keys 0, 1, 8 and 9. Panel Vol− can therefore supply digit 1. The panel cannot supply the full digit set. See chapter 03.

**[P]** `0x14ACC` prints the first digit with `%d` and both digits with `%d%d` at `0x03CC5` and `0x03CC8`. After the second digit it waits with argument 500, clears the digit count, checks for a pending region selection, then calculates:

`selection = 10 × tens + units`

The result goes into `0xE568` and is passed to `0x148FF` at `0x14B25`. There is no additional confirmation press.

### Exit

**[P]** In ordinary service entry, either `BF` or Power `70` invokes `0x14552` through `0x14595–0x145AA`. This clears `0xE579` and displays `T  OFF` from `0x03C1A`.

**[P]** Code `56` simply clears the service flag at `0x14A62`. It does not run the ordinary exit display sequence.

**[P]** Button test `01` treats Power as a test button. `BF` remains its explicit escape key (`0x14595–0x145B0`).

## 10.3. Complete service-code switch

**[P]** The subtract-and-branch sequence at `0x148FF–0x1496E` has 18 explicit cases. The conditional skips printed as `sk%c1` in the linear listing are `SKNZ` here, encoded `61 F8`. Evaluating the switch for all 100 decimal inputs gives the following table.

The owner-risk column is **[I]**, based on the verified actions. “No direct write” refers to the selected handler. Source transitions and subsequent subsystem operation can have additional effects.

| Code | Display | Action and evidence **[P]** | Stored settings | Owner risk |
|---:|---|---|---|---|
| **00** | `INIT`, `OK`, versions | `0x14971 → 0x0625B(0)`. Defaults, MAIN initialization request, version sequence and shutdown. | Yes | Destructive |
| **01** | `TEST` | `0x1498D → 0x14635`. Four-button test. | No direct write | Low |
| **15** | `TV ARC` | `0x149CF → 0x14824 → 0x09A65(2)`. Forces source index 6 and transition state 3. | Source can be saved | Disruptive |
| **16** | `BTTEST` | `0x149D6 → 0x14836`. Requests BT and monitors its state. | Source can be saved | Disruptive |
| **17** | `USBTST` | `0x149DD → 0x14856 → 0x14188`. Starts the USB test sequence. | Source can be saved | Disruptive |
| **31** | `CHECK` | `0x149C8 → 0x14B8F`. Starts subsystem checks, initially requesting AUX. | Source can be saved | Service use |
| **38** | `VOL 25` / `VOLMAX` | `0x149F2`. Requests 25, then alternates 50 and 25 at `0x14444`. | Yes, `24` | **High volume** |
| **46** | `REGION` | `0x14994`. Subsequent pairs select a region through `0x14A8B`. | Yes on valid selection, `20` | Configuration change |
| **47** | Region name | `0x149A3 → 0x06E90`. Displays the current region. | No | Low |
| **50** | `PEQOFF` | `0x14A46`. Queues an audio command and writes audio-device registers. | No direct settings write | Audio processing change |
| **51** | `INIT`, `OK` | `0x14983 → 0x055A6`. Defaults, MAIN initialization request and restart path. | Yes | Destructive |
| **56** | No dedicated message | `0x14A62`. Clears service mode. | No | Low |
| **60** | `VOL 15` / `VOLMAX` | `0x14A10`. Requests 15, then alternates 50 and 15 at `0x1448B`. | Yes, `24` | **High volume** |
| **89** | `8HR NO` | `0x14A34 → 0x08651`. Sets the AUX countdown-inhibit flag. | No direct write | Temporary behavior change |
| **90** | `FIX CH` | `0x149E4–0x149F0`. Displays the string. | No direct write | Low, purpose unresolved |
| **95** | `V %d.%d%d` | `0x14A5C → 0x1488D`. Reads and scales ADC channel 1. | No | Low |
| **98** | `U TEST` | `0x14A2E → 0x14B40`. Enables a USB-related event display. | No direct write | Service use |
| **99** | `H600` | `0x149B3 → 0x06E38`. Displays the model name starting at character four. | No | Low |

**[P]** The remaining 82 inputs take the default return at `0x14A65`. These are `02–14`, `18–30`, `32–37`, `39–45`, `48–49`, `52–55`, `57–59`, `61–88`, `91–94` and `96–97`.

**[P]** There is an important exception to treating those inputs as harmless. The digit routine stores the selection before calling the switch. Selection **39** consequently changes subsequent key handling at `0x145BE–0x145E4`, which selects `0x1472F` instead of the digit handler. That routine can invoke the source transition helper `0x094AB`.

**[U]** The intended function of this otherwise unimplemented selection is unresolved.

## 10.4. Individual diagnostics

### 01 — button test

**[P]** `0x14635` clears the four-bit completion mask at `0xE57A` and sets `0xE568 = 1`. The event handler `0x1469A` recognizes four UI keys.

| Button | UI key | Mask | Display | Handler |
|---|---:|---:|---|---|
| Power | 0 | `01` | `D.IN` | `0x146AE` |
| Source | 1 | `02` | `AUX` | `0x146F9` |
| Vol− | 9 | `04` | `USB` | `0x146E0` |
| Vol+ | 8 | `08` | `VOL` | `0x146C6` |

**[P]** The strings occupy `0x03C44–0x03C5F`. The mask accumulation is at `0x1464B–0x14699`. Source is unusual because its initial press is suppressed at `0x14587–0x14593`. A subsequent event, including release, can register it.

**[P]** Once the mask equals `0F`, `0x1470F–0x14729` performs two delays, restores `0xE568 = FF` and exits through `0x14552`.

UART `F4 08` also starts this test, with an optional timeout argument or default countdown of 10,000 (`0x13785–0x137A8`). The result is checked at `0x130FC–0x13134`.

### 15, 16 and 17 — source tests

**[P]** Code `15` sets `0xD83A = 6`, `0xD820 = 3` and `0xD846 = 1` at `0x09AAD–0x09ABB`. This directly enters the ARC source-start sequence. The descriptor is at `0x035DE`. It does not prove that an ARC connection or audio stream has been established.

**[P]** Code `16` requests source 3 through `0x0947F` and arms countdowns of 10,000 and 1,000 at `0x14849–0x14852`. The periodic handler `0x144D1` subsequently checks `0x088B3` for BT state 1. This is the `BT READY` state, identified by the string pointer table at RAM `0xE8F8`, ROM `0x1BB92`.

It shows `BT OK` at `0x03C00` when that state is detected after the initial delay, or `BT NG` at `0x03C06` on timeout. It does not require state 2, `BT CONNECTED` (`0x144DE–0x14509`, `0x088BA`).

**[P]** Code `17` initializes `0xE432 = 1` and clears `0xE434` at `0x14188`. The USB test task `0x13135` increments the counter, operates output 14 and requests source 5 when the count reaches 7. Status value 2 in `0x09034–0x0906B` reports success through `0x13195`. Otherwise the timeout threshold is 250 task counts, approximately ten seconds.

The result strings are `USB OK` and `USB NG` at `0x03C75` and `0x03C7C`, selected by `0x14866`.

**[P]** Source entry can save settings offset `04` at `0x096E1`. See chapter 05 for the source manager at `0x095EE`.

### 31 — CHECK

**[P]** `0x14B8F` clears the progress byte `0xE58A`, displays `CHECK`, requests AUX if necessary, fills 16 result bytes at `0xE569–0xE578` with 1 and clears the 50-byte failure-name buffer at `0xE536`.

The periodic routine `0x14CB1` waits for the source manager to become ready, then invokes `0x0BB88`. On model 4, that queues `B5 E4 03` through `0x0B590` (`0x0BBA4–0x0BBB3`).

**[P]** Incoming MAIN opcode `74` reaches `0x0AD82 → 0x14BCB`. The result handler records the supplied status and appends a name when status differs from 1.

| Result ID | Failure text | ROM | Handler |
|---:|---|---|---|
| 3 | `AUX.` | `0x03CE8` | `0x14BF0` |
| 6 | `DIN.` | `0x03CED` | `0x14C09` |
| 7 | `ARC.` | `0x03CF2` | `0x14C35` |
| 8 | `HDMI.` | `0x03CF7` | `0x14C54` |
| 9 | `USB.` | `0x03CFD` | `0x14C6C` |
| 10 | `BT.` | `0x03D02` | `0x14C84` |

**[P]** Results 6, 7 and 10 also invoke HDMI-related control `0x0CD15` on this model (`0x14C1F–0x14C4E`, `0x14C9A–0x14CAB`). See chapter 08.

When progress reaches 10, `0x14CD6–0x14D0B` counts non-1 results and displays `OK` if none are present. Otherwise it constructs `NG:<count>(<failure names>)` and repeatedly refreshes the display (`0x14D0E–0x14D96`).

**[I]** An `OK` result has limited diagnostic value. The initial result array already contains successful values, so completion alone does not establish that the MICOM received every individual test result.

### 38 and 60 — alternating volume tests

**[P]** Both tests use countdown `0xE580 = 5000` and phase byte `0xE57E`. The periodic service task re-arms the countdown after each transition (`0x14444–0x144D0`).

| Code | Initial request | After 5 seconds | After 10 seconds |
|---|---:|---:|---:|
| 38 | 25 | 50 | 25 |
| 60 | 15 | 50 | 15 |

The sequence continues while the corresponding selection remains active. The display strings are at `0x03BE4–0x03BFF`, `0x03C9B` and `0x03CA2`.

**[P]** These are actual calls to the volume setter `0x0A117`. It constrains the request against `0xD85F`, updates `0xD856`, and writes settings offset `24` at `0x0A140`. The ordinary service exit at `0x14552` does not restore the preceding volume.

**[I]** Treat both codes as high-volume tests even if the initial display appears modest.

### 46 and 47 — region programming and readout

**[P]** Code `46` displays `REGION` at `0x03C8D`. The next two digits are intercepted at `0x14B0D → 0x14A8B` before the normal service switch.

`0x06E4C` accepts values below 4, stores the value at `0xD5B0` and updates settings offset `20`. Invalid values display `WRONG` at `0x03CBE`.

The setter confirmation and readout use separate pointer tables with identical text but a nontrivial index order.

| Entered pair | Stored value | Region | Confirmation ROM / RAM pointer | Readout ROM / RAM pointer |
|---|---:|---|---|---|
| `00` | 0 | `NONE` | `0x03199` / `0xE836` | `0x031B0` / `0xE83E` |
| `01` | 1 | `WORLD` | `0x031AA` / `0xE83C` | `0x031C1` / `0xE844` |
| `02` | 2 | `CHINA` | `0x0319E` / `0xE838` | `0x031B5` / `0xE840` |
| `03` | 3 | `KOREA` | `0x031A4` / `0xE83A` | `0x031BB` / `0xE842` |

**[P]** The initialized pointer tables originate at ROM `0x1BAD0` and `0x1BAD8`. The selection logic is at `0x06E6A` and `0x06E90`.

**[P]** The region setter leaves `0xE568 = 46` after both valid and invalid attempts (`0x14A99–0x14AC9`, `0x14B0D–0x14B12`). Further digit pairs remain region selections. Exit and re-enter `TEST` before attempting another ordinary code.

**[P]** Code `47` reads the current region without writing it. Forced defaults select `WORLD` through `0x06DBF`.

**[U]** The wider effect of region selection on this model remains unresolved. These routines establish storage and display behavior.

### 50, 89 and 90 — processing and timer tests

**[P]** Code `50` displays `PEQOFF` from `0x03CB0`, then calls `0x0B3EA` and `0x18786`.

- `0x0B3EA → 0x0B728` queues MAIN command `72 08`.
- `0x18786` sets `0xE7B0 = 1` and passes three register tables at `0x04FD8`, `0x04FE0` and `0x04FE8` to `0x17F97`, using device selectors `32`, `30` and `B0`.

**[I]** The label suggests disabling parametric equalization. The precise transfer-function change and its duration have not been measured. See chapter 06.

**[P]** Code `89` displays `8HR NO` and sets `0xD796 = 1` at `0x08651`. The AUX task at `0x08512` then skips its long countdown. AUX initialization and entry clear this flag at `0x084EB` and `0x08569`.

**[P]** The AUX counter is initialized to `0x01A090A0`, or 27,300,000 ms, at `0x0855F–0x08566`. The ordinary no-signal counter is 1,500,000 ms at `0x05618–0x05621`. Their sum is eight hours. The AUX activity callback at `0x085D5` connects these mechanisms. See chapter 07.

Code `89` does not change the stored AUX Auto Power Down preference at offset `23`, whose writer is `0x08661`.

**[P]** Code `90` passes `FIX CH` at `0x03C94` to the service display and returns (`0x149E4–0x149F0`). No channel-setting command appears in this case.

**[U]** The meaning of “FIX CH” beyond the display label is unresolved.

### 95 — ADC readout

**[P]** `0x1488D` reads channel 1 using `0x17DA7`. The ADC routine selects the channel at SFR `0xFFF31`, starts conversion through `0xFFF30` and reads the result from `0xFFF1E`, shifted right six bits (`0x17DBC–0x17DE5`).

For ADC result `n`, the arithmetic at `0x1489B–0x148DD` produces:

- Integer part `floor(n / 310)`.
- First fractional digit `floor((n mod 310) / 31)`.
- Second fractional digit `floor(10 × (n mod 31) / 31)`.

It prints these through `V %d.%d%d` at `0x03C83`.

**[I]** The scale is consistent with displaying a voltage in volts. The measured circuit node and calibration remain unverified.

### 98 and 99 — event test and model readout

**[P]** Code `98` displays `U TEST` at `0x03CCD`, sets `0xE584` and clears `0xE585` (`0x14B40`). USB-related receive paths at `0x0AD99–0x0ADEB` submit zero or one through `0x14B35`. The periodic handler `0x14B53` displays four `0x1F` glyphs or blanks using `0x03CD4` and `0x03CDB`.

The next ordinary service input is consumed by `0x14D9C`, which displays `TSTFIN` at `0x03D4E` and clears the test flag. Explicit exit keys are checked earlier at `0x14595`.

**[P]** Code `99` obtains the selected model string and adds three to its pointer at `0x149B3–0x149BF`. For `HW-H600` at `0x03160`, the displayed substring is `H600`.

## 10.5. Hotel mode

### Entering and saving Hotel setup

**[P]** The standby sequence is implemented by `0x078FE → 0x07993 → 0x077A6 → 0x1596A`.

1. Select AUX and set the volume to zero before entering standby.
2. In standby, hold Repeat, IR `89`, UI key 16.
3. The ordinary threshold is 37 accepted repeats after the four-repeat filter.
4. `0x15970–0x1597C` checks source type 1 and volume zero.
5. `0x1597E` sets `0xE5F8 = 1`, displays `HOTEL` at `0x03E99` and copies the stored volume parameters into temporary editing bytes.

**[P]** While the setup flag is set, `0x07AB6–0x07AC5` routes standby keys to `0x15A7F`. This editor acts on new presses.

| Button | IR | Action | Handler |
|---|---|---|---|
| Vol+ | `77` | Raise maximum volume, up to 50 | `0x15A9F → 0x1587D` |
| Vol− | `78` | Lower maximum volume, down to 0 | `0x15AA5 → 0x1589E` |
| Next | `8C` | Raise initial volume, up to 20 | `0x15AAB → 0x15929` |
| Previous | `8B` | Lower initial volume, down to 0 | `0x15AB1 → 0x1594A` |
| Play/Pause | `8A` | Save parameters and enable Hotel | `0x15AB7 → 0x159EB` |
| Power or another unrecognized key | Various | Display `SET NO` and disable Hotel | `0x15ABD → 0x15A77` |

**[P]** The two displayed parameters are `VM  %.2d` at `0x03E75/0x03E7E` and `VI  %.2d` at `0x03E87/0x03E90`. Save displays `SET OK` at `0x03E9F` through `0x159C4`. Cancellation uses `SET NO` at `0x03EA6` through `0x15A58`.

**[P]** Cancellation explicitly writes zero to the Hotel enable setting at `0x15A41–0x15A53`. Power additionally falls through to the ordinary standby dispatcher at `0x07ACA–0x07AD6`.

### What Hotel stores

**[P]** The settings reader is `0x15732`, defaults are at `0x157A6`, and the setup save routine is `0x159EB`.

| Settings offset | RAM | Meaning **[I]** | Forced default |
|---|---|---|---|
| `18` | `0xE5F7` | Hotel enabled | 0 |
| `19` | `0xE60C` | Maximum volume | 50 |
| `1A` | `0xE60E` | Initial volume | 20 |
| `3C–40` | `0xE5FA–0xE5FE` | Five-character R field | `00000` |
| `41–44` | `0xE5FF–0xE602` | Four-digit P field | `0000` |

The temporary volume-editing bytes are `0xE60D` and `0xE60F`. The R/P defaults originate at `0x03E64` and `0x03E6D` and are saved by `0x156CF`.

**[P]** Saving Hotel writes both volume parameters and the enable flag, flushes them at `0x15A2B`, requests stored source 0 through `0x0948C`, and calls `0x05E73`. The latter enables the `AIRTRACK ON` setting associated with `0xD498`, settings offset `01`, and strings `0x030D2/0x030E7`.

**[P]** The maximum and initial volume editors apply independent bounds. No comparison between the two appears in `0x159EB`.

### Operational restrictions

**[P]** `0x15811` returns `0xE5F7`. This is the **Hotel operation flag**. Shop has a separate getter at `0x17708`.

| Behavior | Evidence **[P]** |
|---|---|
| Power-on source | `0x057B5–0x057BD` calls `0x0948C(0)`, selecting D.IN. Normal ARC substitution remains possible at `0x0953A`. |
| Initial volume | `0x09EDA–0x09F09` loads the Hotel maximum into `0xD85F`, initial volume into `0xD860`, then copies the initial value to `0xD856` and settings offset `24`. |
| Volume ceiling | `0x0A12A–0x0A140` limits ordinary volume requests to `0xD85F`. |
| Source cycle | `0x09357–0x09363` returns the existing source when Hotel is active. |
| Direct source requests | `0x093EE–0x093F3` rejects the ordinary source-change request. |
| Key restrictions | `0x075FC–0x0760E` selects the restricted press dispatcher `0x072E1`. |

**[P]** The Hotel press dispatcher handles keys 0, 2, 5–15, 18 and 36 (`0x072E5–0x07390`). It retains power, several audio adjustments and service entry. Key 6 reaches Smart Volume through `0x07334 → 0x0714B`.

The usual Source and direct-input press cases are absent. The normal Power Link key handler at `0x07580` is also bypassed. Repeat and release processing remains separate at `0x07641–0x0770B`. See chapter 03.

**[I]** This is a selective restriction of controls. An absolute key lock would overstate what the dispatcher implements.

### Auto-off and Power Link gates

**[P]** An important distinction corrects earlier analysis. `0x055D0` calls `0x159B8`, which returns **the setup flag `0xE5F8`**. It does not read the saved Hotel enable flag.

- `0x055D0–0x055F5` inhibits ordinary automatic shutdown during Hotel setup, service mode, an active factory UART session or any Shop mode.
- `0x055F6–0x05609` inhibits the standby Power Link check during Hotel setup or service mode.
- The actual standby optical-wake logic starts at `0x05652`.

**[P]** Saved Hotel operation restricts the ordinary Power Link user interface through `0x075FC`, but these two timer gates do not independently disable Power Link merely because `0xE5F7 = 1`. See chapter 07.

### Leaving an already enabled Hotel mode

**[P]** With Hotel enabled, holding Vol− in standby takes `0x0797F → 0x07986 → 0x077AF → 0x07792`. This starts the version display and wakes the unit.

During the first version screen, `0x0604B–0x06059` checks input 9 through `0x08655`. If it reads zero and Hotel is enabled, `0x15B52` clears `0xE5F7` in RAM. Input 9 reads P0.1 at `0x06B19`.

**[P]** This path has no settings write in `0x15B52`. The UART session command `F1 00` also calls that RAM-only clear at `0x134AE`.

**[I]** A temporary unlock can permit returning to AUX, setting zero volume and using the Hotel setup cancellation route. That complete recovery sequence has not been demonstrated on hardware.

**[P]** A separate persistent control route exists through addressed CEC vendor messages. The handler at `0x1045F` recognizes vendor bytes `00 00 F0` and subcommand `82`, then passes three parameters to `0x0E437` at `0x104B6`.

The event handler registered at `0x15764–0x1576A`, routine `0x15B10`, consumes the resulting events:

- Event `22` supplies maximum and initial volume through `0x15AC3`, bounded at 50 and 20.
- Event `21` supplies the operation at `0x15AD6`. Value 1 requests D.IN and enables Hotel. Value 2 disables Hotel. Both use the settings writer `0x157E5`.

Subcommand `84` goes through `0x0E468` to event `2C`. When Hotel is enabled, values 1–5 select sound-effect settings through `0x15AF9 → 0x0BF2E`.

See chapter 08 for the CEC receive entry `0x10565`.

**[U]** Successful external delivery and acceptance of these vendor messages have not been verified on hardware.

### R/P editor

**[P]** A second editor exists at `0x15DB7`. Vol± edits characters, Previous/Next moves the cursor, and Play/Pause advances through an `R` field and a `P` field before saving both at `0x15D69–0x15DA7`. The R field cycles through digits and uppercase letters. P uses digits (`0x15B56`, `0x15BF8`).

**[I]** Room identifier and PIN are plausible interpretations of the fields.

**[U]** The standby dispatcher requires `0xE5F9 = 1` at `0x07ADD`. The apparent Hotel Sound Effect hold route ends at `0x159B7`, an immediate return. No enabling write to `0xE5F9` was found. A working R/P entry sequence cannot be established for this firmware.

## 10.6. Shop and demonstration modes

### Entry, confirmation and exit

**[P]** Shop stores its variant number at `0xE6BC`, settings offset `08`. Zero means disabled. The reader, default setter and variant getters are at `0x17356`, `0x1737F` and `0x176D6–0x17710`.

For ordinary Shop 1 entry:

1. With Hotel and Shop disabled, hold Vol− (`78`) in standby.
2. `0x0798C–0x0798D` calls `0x077C8(1)`. The candidate is stored in `0xE6C6`, and `0x174F0` displays `SHOP`.
3. Hold Vol+ (`77`) in the pending setup state. `0x17692–0x176C3` arms and expires a `0x05BA` repeat countdown.
4. `0x1758A(1)` copies the candidate to `0xE6BC`, writes offset `08`, flushes at `0x175AA` and displays `SHOP ON`.

**[P]** A short Vol+ press alone does not confirm ordinary Shop setup. Other new presses normally invoke `0x1758A(0)` and display `SET NG` (`0x17668–0x176A7`).

**[P]** To leave an active Shop mode, hold Vol− in standby. Its initial countdown becomes `0x0C3D` at `0x07917–0x07927`, requiring 79 accepted repeats, or 84 uninterrupted frames including the initial press and four discarded repeats.

With Shop already active, `0x077CA–0x077DA` calls `0x174F0(0, variant)`. This clears `0xE6BC`, updates settings offset `08` and displays `SHOP OFF` (`0x17537–0x17582`). This exit path has no immediate `0x06D26` flush.

### Five Shop variants

**[P]** The conditions below are checked in standby by `0x077C8`. Source and volume refer to the values returned by `0x0939E` and `0x0A0A9` at the time of the hold.

| Variant | Hold and prerequisites | Power-on behavior on HW-H600 | Banner | ROM |
|---|---|---|---|---|
| 1 | Vol− `78`, ordinary standby | Retains normal source selection. Normal startup volume ceiling of 20. Resets audio presets. | `SHOP DISPLAY MODE` | `0x03EE8` |
| 2 | Next `8C`, AUX, volume 0 | AUX, volume 40 | `SHOP2 DISPLAY MODE` | `0x03EFA` |
| 3 | Surround `81`, HDMI, volume 0, woofer raw 7 | D.IN, volume 40 | `SHOP3 DISPLAY MODE` | `0x03F0D` |
| 4 | Next `8C`, TV source 4, volume 0 | D.IN, volume 25. Resets audio presets. | `SHOP4 DISPLAY MODE` | `0x03F20` |
| 5 | Next `8C`, D.IN, volume 30, Surround value 1 | D.IN, volume 30 | `SHOP5 DISPLAY MODE` | `0x03F33` |

**[P]** The candidate dispatch is at `0x079AB–0x079C8`. Variant conditions are at `0x077DE–0x077F5`, `0x077F6–0x0781E`, `0x07821–0x078A1`, `0x078A3–0x078CC` and `0x078CF–0x078FB`.

Raw woofer 7 displays as +1 because the display routine subtracts six at `0x0A373`. Surround value 1 selects `SURROUND SOUND ON` through RAM `0xEA72`, ROM `0x1BD0C`, at `0x0C1A6–0x0C1B1`.

**[P]** Source overrides occur at `0x05768–0x057B5`. The delayed volume initialization at `0x09F12–0x0A014` sets a maximum of 50. Shop 4 has a separate value of 35 for model index 2, which does not apply to the HW-H600.

**[P]** At boot, variants 2–5 invoke wake automatically through `0x05547–0x05563`. Shop 1 is absent from this boot check.

### Display tables and timers

**[P]** The Shop banner table at RAM `0xEAF8`, initialized from ROM `0x1BD92`, holds five pointers. The setup labels and confirmation labels use separate tables.

| Purpose | RAM | Initializing ROM | Strings |
|---|---|---|---|
| Startup banner | `0xEAF8` | `0x1BD92` | `SHOP DISPLAY MODE` through `SHOP5 DISPLAY MODE` |
| Setup candidate | `0xEB04` | `0x1BD9E` | `SHOP`, `SHOP2`…`SHOP5`, `SHOP OFF` |
| Confirmation | `0xEB10` | `0x1BDAA` | `SET NG`, `SHOP ON`…`SHOP5 ON` |

**[P]** At startup, `0x059E7 → 0x17411` selects the banner, requests scrolling and sets display state `18` for 5,000 ms. The display driver shifts long messages through `0x08084` and `0x08240`. See chapter 04.

**[P]** While that display state is active, `0x05A70–0x05A75` skips part of the normal on-state task. Afterward, `0x05AB0` services the Shop timers at `0x173C5`.

| Variant | Countdown | Expiry action |
|---|---:|---|
| 1 | `0x000493E0` = 300,000 ms | `0x173DD–0x173E1` resets sound-processing settings and woofer level. |
| 4 | `0x00015F90` = 90,000 ms | `0x173F9–0x1740C` performs the same resets, restores the startup volume and requests D.IN. |

Normal on-state key presses re-arm both counters through `0x075F8 → 0x17453`. Audio reset routines `0x0C493` and `0x0A43E` can write stored audio settings.

**[P]** The expiry calls use the zero-on-expired convention of `0x12F80`. Neither expiry branch reloads its own counter. The next qualifying key press re-arms it.

**[U]** No independent endlessly repeating Shop-banner sequence was found. The verified behavior consists of a scrolling startup banner and the separate inactivity actions above.

**[P]** Shop also suppresses ordinary auto-off at `0x055EB`. Variants 2, 3 and 5 bypass parts of normal panel processing at `0x06FBD–0x06FFA`. Shop 2 additionally bypasses panel initialization at `0x06F6C`.

### Alternate Shop setup

**[P]** A separate standby Sound Effect hold, key 2 (`7B`), reaches `0x079E3 → 0x077C3 → 0x1746F` when Hotel is disabled. It requires USB source 5 and zero volume.

It scrolls `SHOP MODE SET` from `0x03F49`, displays `PRSKEY` at `0x03F5B` and sets `0xEB02 = 1`. In this state, Play/Pause invokes the confirmation routine and wake path at `0x17679–0x17685`.

**[U]** This entry does not visibly initialize the candidate byte `0xE6C6`. The ordinary candidate setter at `0x17502` is the only explicit assignment found. The resulting variant therefore depends on previous RAM state, and this alternate sequence cannot be recommended as a reliable Shop selector.

## 10.7. Factory resets

### Shared default initialization

**[P]** Forced initialization is `0x05445(1)`. The argument overrides the normal settings-signature check at `0x05447–0x05450`. The function invokes subsystem default setters, restores the `0C 22` signature at `0x06D0A` and flushes the settings image at `0x05496`.

Important defaults on the HW-H600 include:

| Setting | Default | Evidence **[P]** |
|---|---|---|
| Region | 1, `WORLD` | `0x06DBF` |
| Source | 0, D.IN | `0x0932A` |
| Power Link | Off | `0x053E5` |
| Anynet+ | On | `0x053F5–0x05404`, model record `0x031E8` |
| Bluetooth POWER | Off | `0x086E4` |
| AUX Auto Power Down | On | `0x084BA` |
| Main volume | 20 | `0x09DB1` |
| Woofer | Raw 6, displayed 0 | `0x09DD3`, `0x0A373` |
| Sound processing | Default effect, Smart Volume off, Surround AUTO, sync zero, neutral tone values | `0x0B187 → 0x0C7D4–0x0C858` |
| Hotel | Disabled, maximum 50, initial 20, zero-filled R/P fields | `0x157A6`, `0x156CF` |
| Shop | Disabled | `0x1737F` |

The implementation initializes selected settings fields. It does not establish a complete physical erasure of every nonvolatile storage location. See chapter 02.

### Comparison of reset routes

| Route | Entry and shared defaults **[P]** | MAIN `7A 00` | Display and final action **[P]** |
|---|---|---|---|
| Service `00` | `0x14971 → 0x0625B(0) → 0x05445(1)` | Yes | `INIT`, `OK`, versions, ordinary shutdown |
| Service `51` | `0x14983 → 0x055A6 → 0x05445(1)` | Yes | `INIT`, `OK`, restart path |
| Standby Stop `8D` hold | `0x079D0 → 0x077A2 → 0x05585` | No explicit request | Standby display wrapper, `INIT`, `OK`, restart path |
| Standby Play/Pause `8A` hold | `0x079CA → 0x077A2 → 0x05585` | No explicit request | Same standby reset |
| UART `F2` | `0x134FD → 0x0625B(1)` | Yes | Requests shutdown when on, without the `INIT/OK` sequence |
| UART `F3 13 00` or `F3 47` | `0x13661` or `0x136F0 → 0x143D6` | Yes | Service `00` |
| UART `F3 13 51` | `0x13661 → 0x143D6` | Yes | Service `51` |

**[P]** All the reset wrappers above clear `0xD4AC` and update settings offset `03` before forced initialization (`0x05586–0x05591`, `0x055A7–0x055B2`, `0x0625D–0x06268`).

The standby holds use the ordinary `0x05BA` threshold at `0x0792C`, corresponding to 42 uninterrupted decoded frames including the initial press.

**[HW]** A standby `8D` hold produced no visible response in one daylight test. The IR transmission was unreliable under those conditions, so this does not establish that the reset route is unavailable.

### Service 00 — INIT and version display

**[P]** The complete short IR sequence is `BF → 85 → 85`. Use separate presses.

At `0x14971`, the MICOM clears service mode, sets `0xEAD9 = 1`, starts the version state machine through `0x05FD7`, and calls `0x0625B(0)`.

The display routine `0x17A5C` uses the following strings:

| ROM | Text |
|---|---|
| `0x040A1` | ` INIT` |
| `0x040A7` | `  OK  ` |
| `0x040AE` | Six spaces |

**[P]** `0x0629F` starts version processing at `0x05FE1`. The service-specific first screen uses `M %s` from `0x03107` and RAM `0xE807`, initialized from ROM `0x1BAA1`. The later display stages include `D %s`, `H %04d` and `T %s` at `0x06099`, `0x060E6` and `0x061C5`.

**[P]** At the end of the sequence, `0x0620B–0x0621C` clears the version state and service-version flag, then calls `0x05800(13)`. This is the ordinary shutdown path. The `OFF` string is at `0x043B9`, selected by `0x17CB6`.

**[HW]** Three trials produced `TEST → 0 → 00 → INIT → OK → M … → D … → H 0000 → T 0002 → OFF`. The observed ARC fault persisted after initialization.

### MAIN initialization and Bluetooth pairing

**[P]** `0x0BCE9` queues `7A 00` through `0x0B590`, clears the response latch `0xDDC9`, then polls up to 100 times with a delay argument of 30. Incoming opcode `7A` reaches `0x0AF70 → 0x0BD37`, setting the latch.

The same outgoing command is used by the BT READY initialization route at `0x08841 → 0x0BD21`.

**[HW]** Service `00` erased the observed unit's Bluetooth pairing. Pairing had to be performed again.

**[I]** The shared MAIN initialization request makes pairing loss plausible for service `51` and UART `F2` as well.

**[U]** Standby reset `0x05585` omits the explicit `0x0BCE9` call. Whether it independently clears pairing stored by MAIN is unresolved. Resetting the MICOM Bluetooth POWER preference does not establish that pairing records have been erased.

### Restart mechanism and additional default paths

**[P]** Service `51` calls `0x0556D` at `0x055C6`. The standby reset calls it at `0x055A0`, after wrapping the display sequence in `0x17A9C`.

At `0x05573–0x0557F`, the restart routine constructs address `0x0008C`, sets the code segment to zero and calls it indirectly. The image contains `FF` at that address, the RL78 `BRK1` instruction.

**[U]** The exact silicon-level reset mechanism and subsequent execution have not been demonstrated. The firmware clearly distinguishes this deliberate break path from ordinary shutdown.

**[P]** There are two additional contexts for the shared defaults routine:

- Boot calls `0x05445(0)` at `0x054BF`. An invalid settings signature triggers initialization through `0x06CE5`.
- The MICOM update path displays `M UPD` at `0x039E0`, calls `0x062AF → 0x05445(1)`, sets an update marker and branches to the update routine (`0x0A8D0–0x0A8F7`). See chapter 01.

These are separate from the owner-accessible reset sequences.

## 10.8. Owner guidance

**[I] Lower-risk operations**

- Enter `TEST` with `BF` and exit with `BF`.
- Read the current region using `47`, the ADC value using `95`, or the model using `99` (`0x149A3`, `0x14A5C`, `0x149B3`).
- Use `01` for button diagnostics, remembering that Power is part of the test (`0x1469A`).

**[I] Avoid during ordinary use**

- Codes `38` and `60`. Both automatically request maximum volume (`0x14444`, `0x1448B`).
- Code `46` unless the intended region is known. It remains in region-programming mode after a selection (`0x14A8B`).
- Codes `50`, `89` and the source tests when uninterrupted normal audio operation is required.
- Hotel and Shop setup unless their restrictions and stored changes are wanted (`0x159EB`, `0x1758A`).
- Codes `00`, `51` and standby `8D`/`8A` holds unless a factory reset is intended (`0x0625B`, `0x055A6`, `0x05585`).

**[HW]** Factory initialization did not repair the observed ARC fault. It did remove the existing Bluetooth pairing.

## Open questions

- **[U]** Which physical circuit node supplies the voltage displayed by code `95` (`0x17DA7`)?
- **[U]** What external behavior, if any, is associated with `FIX CH` and the otherwise unimplemented selection 39 (`0x149E4`, `0x1472F`)?
- **[U]** What activates the R/P editor flag `0xE5F9`, and how are those fields used outside the editor (`0x159BE`, `0x15DB7`)?
- **[U]** Does the alternate USB Shop setup reliably establish a candidate variant on real hardware (`0x1746F`, `0x1758A`)?
- **[U]** Does the standby reset erase MAIN's pairing database without the explicit initialization request (`0x05585`)?
- **[U]** What exact reset or exception sequence follows `BRK1` at `0x0008C`?
- **[U]** Hotel entry, CEC Hotel control, Shop variants and the individual diagnostics other than service `00` still require hardware confirmation.

## Verification anchors (CLAIMS)

```claims
BYTES 1bb7c bf 40 24 00
BYTES 1bb28 85 7a 0f 00 89 76 10 00
BYTES 1bb3c 8b 74 14 00 8d 72 15 00 8a 75 16 00 8c 73 17 00
XREF 072dd 14523
XREF 085bb 14523
XREF 13661 143d6
XREF 14b25 148ff
XREF 14908 14971
XREF 1498d 14635
INS 1470f cmp [0xe57a], #0xf
XREF 149c8 14b8f
INS 1445f movw AX, #0x32
XREF 0a140 06c81
XREF 14aa3 06e4c
INS 06e4f cmp A, #0x4
BYTES 1bad0 99 31 9e 31 a4 31 aa 31 b0 31 b5 31 bb 31 c1 31
STR 031aa "WORLD"
XREF 14a52 0b3ea
XREF 14a56 18786
XREF 14a40 08651
INS 149e4 movw AX, #0x3c94
STR 03c94 "FIX CH"
INS 14a62 clrb [0xe579]
XREF 07993 077a6
XREF 077a7 1596a
INS 1597e oneb [0xe5f8]
XREF 07ac5 15a7f
XREF 15ab1 1594a
XREF 15ab7 159eb
INS 15811 mov X, [0xe5f7]
XREF 075fc 15811
XREF 07607 072e1
XREF 055d0 159b8
XREF 055f6 159b8
XREF 104b6 0e437
XREF 0798d 077c8
XREF 176c3 1758a
INS 17599 mov [0xe6bc], A
BYTES 1bd92 e8 3e fa 3e 0d 3f 20 3f 33 3f
STR 03ee8 "SHOP DISPLAY MODE"
XREF 1497c 0625b
XREF 0621c 05800
XREF 13512 0625b
XREF 14986 055a6
XREF 055b8 0bce9
XREF 055c6 0556d
XREF 077a2 05585
XREF 055a0 0556d
INS 0557f call AX
BYTES 0008c ff
```
