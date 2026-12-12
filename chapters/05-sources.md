# 05. Sources (inputs)

## Summary

- **[P]** The HW-H600 has seven source descriptors but six ordinary Source-button positions. The model record at `0x1BCB4` specifies counts of 7 and 6.
- **[P]** The cycle is **D.IN → AUX → HDMI → BT → TV → USB → D.IN**. TV ARC occupies the D.IN position when ARC is active (`0x09357`, `0x0953A`).
- **[P]** TV SoundConnect and TV ARC are separate inputs, with source IDs 4 and 6 respectively (`0x03D7A`, `0x035DE`).
- **[P]** The manager distinguishes the current source at `0xD83A` from the pending selection at `0xD83B`. Ordinary cycling allows an 800 ms selection window (`0x0938B`).
- **[P]** Source entry normally saves the selected index at settings offset `0x04`. ARC substitution can update that setting independently (`0x096E1`, `0x0955C`, `0x09586`).
- **[P]** Optical activity comes from active-low P5.2. HDMI and ARC share a MAIN-reported activity flag. The remaining sources supply their own activity predicates (`0x098BB`).
- **[P]** The applied speaker route at `0xD83C` is independent of optical activity. Source entry normally restores AVR speaker routing (`0x0958E`).
- **[HW]** On the single observed unit, optical and Bluetooth playback worked. ARC remained silent after initialization despite the connected television reporting ARC established.

## 5.1. Source registration and descriptor layout

### Model selection

**[P]** The HW-H600 is model index 4. The model-name pointer table at ROM `0x1BABA`, initialized into RAM `0xE820`, contains the pointer `0x3160` at ROM `0x1BAC2`. Its string at `0x03160` is `HW-H600`. The model getter is `0x06DD6`, and the name lookup is `0x06E38`. See chapter 01.

**[P]** The model-dependent source configuration is a separate array of four-byte records at ROM `0x1BCA4`, RAM `0xEA0A`. Initialization at `0x092A3` indexes this array by four times the model number and copies the selected record to `0xD836–0xD839`.

| Field | HW-H600 value | Meaning and evidence |
|---|---:|---|
| `0xD836` | 7 | **[P]** Number of registered sources. Bounds the constructor loop at `0x092BF` and ID lookup at `0x093C7`. |
| `0xD837` | 6 | **[P]** Ordinary Source-cycle limit at `0x09383`. |
| `0xD838–0xD839` | `0xE962` | **[P]** Pointer to the constructor array, read at `0x092C7`. |

**[P]** The HW-H600 record at `0x1BCB4` is `07 06 62 E9`. Its constructor array occupies ROM `0x1BBFC–0x1BC17`, copied to RAM `0xE962–0xE97D` by the reset initialization at `0x00107–0x0011A`.

Each constructor receives the address of a two-byte slot in the RAM descriptor-pointer array beginning at `0xD822`. The indirect constructor call is at `0x092E8`. The constructors install pointers to ROM descriptors and, where necessary, initialize source-specific state.

### Registered sources

**[P]** All seven entries below are installed on this model. The source labels are shown without their display-padding spaces.

| Index / ID | Source | Constructor | RAM slot | ROM descriptor | Name string | Secondary string |
|---:|---|---|---|---|---|---|
| 0 | D.IN | `0x08AC9` | `0xD822` | `0x03774` | `0x03766` | `S MUTE` `0x0376D` |
| 1 | AUX | `0x084CE` | `0xD824` | `0x03642` | `0x03634` | `ERROR` `0x0363B` |
| 2 | HDMI | `0x08C24` | `0xD826` | `0x037D8` | `0x037CA` | `TV SPK` `0x037D1` |
| 3 | BT | `0x086AB` | `0xD828` | `0x036B2` | `0x036A4` | `ERROR` `0x036AB` |
| 4 | TV SoundConnect | `0x1518A` | `0xD82A` | `0x03D7A` | `0x03D6C` | `ERROR` `0x03D73` |
| 5 | USB | `0x08D50` | `0xD82C` | `0x0383C` | `0x0382E` | `ERROR` `0x03835` |
| 6 | TV ARC | `0x08393` | `0xD82E` | `0x035DE` | `0x035D0` | `S MUTE` `0x035D7` |

**[P]** On this model the index and descriptor ID happen to match. The firmware nevertheless distinguishes them. `0x0939E` reads the current descriptor's ID, `0x093AF` reads an indexed descriptor's ID, and `0x093C2` searches the installed list for an ID, returning `0xFF` on failure.

### Descriptor structure

**[P]** All seven descriptors have the same `0x38`-byte layout. The first twelve fields are four-byte function-pointer slots. The indirect calls load the low address word and a separate high address byte, as illustrated by `0x096CE–0x096D4`. This matters for TV SoundConnect, whose functions lie above `0x10000`.

| Offset | Size | Interpretation |
|---|---:|---|
| `+0x00` | 4 | **[P]** Callback. AUX resamples its input at `0x084FE`. The other six implementations return immediately. **[U]** General invocation point. |
| `+0x04` | 4 | **[P]** Power-down callback, invoked at `0x0988D–0x09893`. |
| `+0x08` | 4 | **[P]** Normal source tick, invoked at `0x09623–0x09629`. |
| `+0x0C` | 4 | **[P]** Enter source, invoked at `0x096CE–0x096D4` and `0x09747–0x0974D`. |
| `+0x10` | 4 | **[P]** Reissues the source's MAIN selection through `0x0B247`. **[U]** Ordinary dispatcher for this slot. |
| `+0x14` | 4 | **[P]** Leave source, invoked at `0x09673–0x09679`. |
| `+0x18` | 4 | **[P]** Unhandled-key callback, dispatched by `0x097D9`. |
| `+0x1C` | 4 | **[P]** All seven target routines immediately return. **[U]** Intended purpose. |
| `+0x20` | 4 | **[P]** Activity predicate, called by `0x098BB`. Its result feeds automatic shutdown. |
| `+0x24` | 4 | **[P]** Speaker-route capability, checked at `0x09968–0x0996E` and `0x09A04–0x09A0A`. |
| `+0x28` | 4 | **[P]** Second predicate, exposed by `0x098D0`. BT and TV require their connected states. The others return 1. **[U]** Higher-level consumer. |
| `+0x2C` | 4 | **[P]** Source-local speaker-route handler for D.IN, HDMI and ARC. Other implementations are empty. **[U]** Dispatcher for this slot. |
| `+0x30` | 2 | **[P]** Near pointer to the source name, read at `0x0951B` and `0x09534`. |
| `+0x32` | 1 | **[P]** Source ID, read at `0x093A9`. |
| `+0x33` | 1 | **[P]** Zero in all seven records. **[U]** Padding or reserved. |
| `+0x34` | 2 | **[P]** Secondary display-string pointer, passed to `0x17AE4` at `0x097CC–0x097D3`. |
| `+0x36` | 1 | **[P]** Flag returned by `0x09C79`. Set for AUX, BT and USB. Clear for D.IN, HDMI, TV and ARC. **[U]** Meaning. |
| `+0x37` | 1 | **[P]** Zero in all seven records. **[U]** Padding or reserved. |

### Complete callback map

**[P]** The following addresses are decoded directly from the seven ROM descriptors listed above. All 84 callback pointers resolve to instruction boundaries in the disassembly.

| Source | `+00` | `+04` Power-down | `+08` Tick | `+0C` Enter | `+10` Reselect | `+14` Exit |
|---|---|---|---|---|---|---|
| D.IN | `0x08ADD` | `0x08ADE` | `0x08AE6` | `0x08B28` | `0x08B65` | `0x08B6A` |
| AUX | `0x084FE` | `0x0850A` | `0x08512` | `0x0852C` | `0x0856E` | `0x08573` |
| HDMI | `0x08C38` | `0x08C39` | `0x08C41` | `0x08C83` | `0x08CB7` | `0x08CBD` |
| BT | `0x086FC` | `0x086FD` | `0x08705` | `0x08750` | `0x087CB` | `0x087D2` |
| TV | `0x151D5` | `0x151D6` | `0x151DE` | `0x1521F` | `0x152A1` | `0x152AC` |
| USB | `0x08D58` | `0x08D59` | `0x08D61` | `0x08DAD` | `0x08DDD` | `0x08DE4` |
| ARC | `0x0839B` | `0x0839C` | `0x083A4` | `0x083E6` | `0x08420` | `0x08427` |

| Source | `+18` Key | `+1C` | `+20` Activity | `+24` Route | `+28` Predicate | `+2C` Local route |
|---|---|---|---|---|---|---|
| D.IN | `0x08B8C` | `0x08B92` | `0x08B93` | `0x08BA1` | `0x08BBB` | `0x08BBD` |
| AUX | `0x0858E` | `0x085D4` | `0x085D5` | `0x0863C` | `0x0863E` | `0x08640` |
| HDMI | `0x08CD8` | `0x08CDE` | `0x08CDF` | `0x08CE5` | `0x08CE7` | `0x08CE9` |
| BT | `0x08815` | `0x08898` | `0x088A4` | `0x08A61` | `0x08A63` | `0x08A71` |
| TV | `0x1531D` | `0x15386` | `0x15387` | `0x15395` | `0x15397` | `0x1563D` |
| USB | `0x08EEC` | `0x08F2C` | `0x08F2D` | `0x0902A` | `0x0902C` | `0x0902E` |
| ARC | `0x08442` | `0x08448` | `0x08449` | `0x0844F` | `0x08451` | `0x08453` |

## 5.2. Selecting an input

### Source-button cycle

**[P]** The normal Source-key path is `0x0744C → 0x07104 → 0x09357`. The alternative speaker-route dispatcher also calls `0x07104` at `0x07567`. The IR command is `0x75`, UI key 1, from ROM `0x1BAF0`. See chapter 03.

| Pending source before press | Pending source after press |
|---|---|
| D.IN | AUX |
| AUX | HDMI |
| HDMI | BT |
| BT | TV SoundConnect |
| TV SoundConnect | USB |
| USB | D.IN, subject to ARC substitution |
| TV ARC | AUX |

**[P]** `0x09357` operates on the pending index `0xD83B`. If its descriptor ID is 6, `0x09378` assigns index 1 directly. Otherwise it increments the index and wraps at `0xD837`, which is 6 on the HW-H600 (`0x0937D–0x09388`).

The routine sets `0xD852`, loads `0xD844` with `0x0320` and requests the source-change audio mask through `0x0A5B8(4)`. `0x07104` then calls `0x09529` to display the pending source name. Further presses advance the pending selection and reload the timer.

**[P]** The Hotel-mode getter `0x15811`, reading `0xE5F7`, prevents normal advancement when it returns 1 (`0x09357–0x09363`). See chapter 10.

### Direct selection

**[P]** `0x0944D(n)` passes the requested source ID to `0x093E8` with its second argument set to 1. The lookup uses `0x093C2`. The supported IDs are the registered IDs 0 through 6.

| Argument | Requested source | MAIN selection payload |
|---:|---|---|
| 0 | D.IN | `67 00` |
| 1 | AUX | `67 02` |
| 2 | HDMI | `67 04` |
| 3 | BT | `67 07` |
| 4 | TV SoundConnect | `67 11` |
| 5 | USB | `67 09` |
| 6 | TV ARC | `67 06` |

**[P]** The MAIN values come from `0x0B247–0x0B2A7` and `0x0B683–0x0B699`. The ARC and D.IN requests remain subject to `0x0953A`.

**[P]** `0x093E8` rejects Hotel mode, a nonzero manager state, and an unavailable ID. With the second argument equal to 1 it also rejects an unchanged source and a D.IN request while the current descriptor is ARC (`0x09410–0x09434`). Accepted requests set state 1, initialize `0xD846` to 40 and write the pending index (`0x0943B–0x09446`).

The alternative wrapper `0x0947F` supplies a zero second argument. This permits reselecting the current source while retaining the other gates. `0x0948C` is a stronger override that writes both indices and saves offset `0x04` immediately.

### Direct-select IR commands

**[P]** The following corrects the earlier analysis of the direct-input keys. The IR word table at ROM `0x1BAEC`, RAM `0xE852`, is followed by the UI translation at `0x07017` using ROM `0x03238`. The entries at `0x0326E–0x0327B` preserve the relevant indices. The successive subtractions in `0x07398` establish the actual switch cases.

| IR command | UI key, decimal | Normal action | Evidence |
|---|---:|---|---|
| `91` | 27 | TV SoundConnect, ID 4 | `0x1BB58`, `0x0740B → 0x074A9` |
| `93` | 29 | D.IN, ID 0 | `0x1BB60`, `0x07412 → 0x074BB` |
| `94` | 30 | AUX, ID 1 | `0x1BB64`, `0x07418 → 0x074C2` |
| `95` | 31 | USB, or BT if already in USB | `0x1BB68`, `0x0741E → 0x074C9 → 0x07299` |
| `96` | 32 | BT, ID 3 | `0x1BB6C`, `0x07424 → 0x074B2` |
| `97` | 33 | No direct selection in this switch | `0x1BB70`, `0x07421–0x0742B` |

**[P]** The `95` behavior depends on `0x06EE5`. The HW-H600 capability byte at `0x031EA` is 1, selecting `0x0945A`. That routine requests ID 3 when the current ID is 5 and ID 5 otherwise (`0x09465–0x09479`).

**[P]** The alternate dispatcher at `0x0752D` retains the direct actions for keys 27, 29, 30 and 31 (`0x07547–0x075A5`). It lacks the normal key-32 selection.

**[U]** The normal IR switch contains no corresponding dedicated HDMI or ARC selection case. Both exist as internal source IDs.

## 5.3. Source-manager state machine

### Main variables

| RAM | Meaning |
|---|---|
| `0xD820` | **[P]** Manager state, dispatched by `0x095EE`. |
| `0xD83A` | **[P]** Current index, used to retrieve the descriptor at `0x0939E`. |
| `0xD83B` | **[P]** Pending index, advanced at `0x09357`. |
| `0xD83C`, `0xD83D` | **[P]** Applied and requested speaker routes (`0x097A9–0x097B4`). |
| `0xD83E` | **[P]** Speaker-selection permission, initialized at `0x0927B` and updated at `0x09C25`. |
| `0xD840` | **[P]** Deferred speaker-route timer (`0x0999F–0x099A2`). |
| `0xD842` | **[P]** ARC substitution flag (`0x0953A`, `0x09A65`). |
| `0xD843` | **[I]** Source-manager active flag. Set at `0x09841`, cleared at `0x098B2` or `0x09C92`. |
| `0xD844` | **[P]** Source-cycle selection timer (`0x0938B`, `0x0978D`). |
| `0xD846` | **[P]** State-transition timer (`0x0963B`, `0x09694`, `0x096EB`). |
| `0xD848`, `0xD849` | **[P]** Special-source flag and saved return index (`0x09895–0x098AF`). |
| `0xD84E` | **[P]** Entry permission tested at `0x0969F`. |
| `0xD852` | **[P]** Source-cycle indicator, set at `0x09364`, cleared at `0x09724`. |

### Timing

**[P]** The scheduler registration at `0x054D2–0x054DB` supplies `0x28` to the task whose callback at `0x0549C` increments `0xD4B6`. The main task consumes that counter at `0x05AF4–0x05B03`. Power state 2 reaches `0x05A49` through `0x05B92`, then calls the source tick at `0x05A85 → 0x09784`. See chapter 01.

**[P]** Timer helpers `0x12F57` and `0x12F80` subtract 40 from positive 16-bit and 32-bit countdowns respectively. A remaining value from 1 through 40 expires on the current invocation. A zero starting value returns the caller-supplied default.

**[I]** Using the nominal 40 ms task period, a countdown of `N` takes `ceil(N / 40)` eligible invocations. Thus `0x0320` is 20 ticks or 800 ms, `0x03E8` is 25 ticks or one second, and `0x0BB8` is 75 ticks or three seconds. Actual elapsed time can vary when execution is gated or a helper is called from another path.

### Transition sequence

**[P]** `0x09784` calls `0x095EE` first. The state machine performs the following operations.

| State | Entry | Action |
|---:|---|---|
| 0 | `0x09618` | Invoke the current descriptor's `+0x08` tick. |
| 1 | `0x0962E` | Request audio mask `0x0004`, advance to state 2 and load `0xD846=40`. |
| 2 | `0x09644` | On expiry, normally call the old source's `+0x14` exit. Release mask `0x0010`, copy pending to current, perform ARC substitution, call `0x0C920`, then start state 3 with 40. |
| 3 | `0x0969F` | Wait for entry permission and the BT-related guard. On timer expiry, reset speaker routing, invoke `+0x0C`, save the current index and advance to state 4 with 40. |
| 4 | `0x096F5` | On expiry, if no selection window remains, release mask `0x0004`, call `0x0A583(0)` and restore the source display. Reset the inactivity timer, clear the manager state and clear `0xD852`. |
| 5 | `0x09729` | Wait for `0xD846` to expire, then set state 6. |
| 6 | `0x0973C` | Invoke the current enter callback again, conditionally release mask `0x0004`, then return to state 0. |

**[P]** State 2 skips the old-source exit when `0xEA49` is nonzero and `0xEA4A` is not 1 (`0x0965D–0x09679`). These flags participate in the Bluetooth wake sequence described below.

**[P]** State 3 requires nonzero `0xD84E` and zero `0xD7CC`, returned by `0x08AC5`. Bluetooth connection and name processing can load `0xD7CC` with 1000 at `0x08AB3`. Its countdown runs at `0x05AA4 → 0x08ABA`. The entry call itself occurs at `0x096D4`, following `0x096BF → 0x0958E`.

**[P]** A completed transition stage can return 1 and suppress the remainder of `0x09784` for that invocation (`0x09788–0x09789`). Otherwise the manager processes the selection timer and speaker-route timer.

When `0xD844` expires, `0x094AB` chooses state 1 if the indices differ or the applied speaker route is nonzero. If both indices match and the route is zero, it goes straight to state 4 with a timer of 1. This avoids a full leave-and-enter sequence after cycling back to the original selection (`0x094AB–0x094D4`).

**[P]** The Audio Sync eligibility helper at `0x0723A` also calls `0x09CC9`, which advances `0xD844` through `0x12F57`. Consequently 800 ms is the ordinary selection interval, with additional countdown opportunities during those checks.

**[P]** States 5 and 6 have a separate trigger in the MAIN receive path. The `0xDC` branch at `0x0AE0F` recognizes status `0x80` at `0x0AE74`, calling `0x09CF0` to start a three-second wait. Status `0x08` can advance an already recognized special state directly to 6 at `0x0AE83–0x0AE93`. See chapter 09.

## 5.4. What source changes send

### MAIN processor

**[P]** `0x0B247` translates a source ID to the second byte of command `0x67`, using the mapping in section 5.2. `0x0B683` stores the two bytes in `0xDDAA–0xDDAB` and calls `0x0B590`, which queues the command. These are payload bytes before transport framing. See chapter 09.

**[P]** All seven ordinary exit callbacks call `0x0B2AD`. With Bluetooth POWER disabled, this queues `20 00` through `0x0B66C`. With Bluetooth POWER enabled, it normally queues `20 02`, subject to the `0xEA49/0xEA4A` wake exception (`0x0B2BA–0x0B2D4`).

The ordinary power-down callbacks additionally invoke `0x0B2CA`, which requests `20 01`. TV SoundConnect has a different sequence at `0x151D6`.

**[P]** State 2 also calls `0x0C920` after changing the current index. BT, TV and USB cause `0x0B711` to queue `6B 00`. The other inputs use the saved Audio Sync value at `0xDDD4`, divided by 25 (`0x0C941–0x0C94A`). See chapter 06.

### HDMI device

**[P]** Only D.IN, HDMI and TV ARC have direct `0x0CC6D` calls in their normal enter and exit callbacks. The routine translates its argument before passing control to `0x0CD15`.

| Source action | `0x0CC6D` argument | `0x0CD15` argument | Resulting `0xDE11.0` | `0xDE1B` |
|---|---:|---:|---:|---:|
| D.IN entry | 0 | 1 | 0 | 5 |
| ARC entry | 1 | 2 | 1 | 5 |
| HDMI entry | 2 | 3 | 0 | 3 |
| Digital-source exit | 3 | 0 | 0 | 0 |

**[P]** The flag is set or cleared through `0x0CFF7`. The mode is stored by `0x0CE33`. The deferred device-processing path is `0x05A90 → 0x0CC69 → 0x0CD11 → 0x0CFCB`.

When the device is enabled at `0xDE1C`, `0x0CE6C` builds the write to device address byte `0xC8`, register `0x10`, through `0x02608`. D.IN and ARC use the same mode value but differ in bit 0 of the first control byte (`0x0CED9–0x0CEEF`). HDMI selects the separate mode-3 branch (`0x0CEB1–0x0CED7`). See chapter 08.

**[I]** This provides a useful distinction when diagnosing silent ARC. The MICOM requests a different HDMI-device configuration for ARC even though ARC shares a source-cycle position with optical.

### Internal source event

**[P]** Each enter callback also posts event `0x10` through `0x051CC`, with origin 4. The event data is 0 for D.IN, 4 for HDMI, 8 for ARC and 2 for AUX, BT, TV and USB. The call sites are `0x08B50`, `0x08CA8`, `0x08418`, `0x0854A`, `0x087B3`, `0x15286` and `0x08DCD`.

The CEC-side listener at `0x1129E` processes this event through `0x113F2 → 0x10C71`. The internal event data therefore forms a third numbering scheme, separate from the descriptor IDs and MAIN command bytes.

## 5.5. Activity and automatic shutdown

**[P]** The common automatic-shutdown routine at `0x0560A` calls `0x098BB`, which invokes the current descriptor's `+0x20` callback. A return value of 1 reloads the 32-bit timer at `0xD49C` with `0x0016E360`, or 1,500,000. Otherwise the timer counts down through `0x12F80`. Expiry calls `0x05800(4)` at `0x05640`.

**[I]** At the nominal task period, 1,500,000 divided by 40 gives 37,500 calls, or **25 minutes**.

**[P]** The common gate at `0x055D0` suppresses this mechanism when the getters at `0x159B8`, `0x143BA`, `0x1417C` or `0x17708` return 1. These cover special operating contexts, including service and Shop modes. The source manager also reloads the timer whenever state 4 completes (`0x09717 → 0x05645`). See chapters 07 and 10.

| Source | Activity result of 1 |
|---|---|
| D.IN | **[P]** P5.2 low (`0x08B93`). |
| AUX | **[P]** Sampled input flag zero and AUX's own countdown nonzero (`0x085D5`). |
| HDMI | **[P]** MAIN activity flag `0xD87A` set (`0x08CDF`). |
| BT | **[P]** `0xD7AC` other than 0 or 1 (`0x088A4`). |
| TV SoundConnect | **[P]** `0xE5D1=5` (`0x15387`). |
| USB | **[P]** Source state `0xD7DA` in 2–6 and transport state `0xD7DD` equal to 1 or 2 (`0x08F2D`). |
| TV ARC | **[P]** MAIN activity flag `0xD87A` set (`0x08449`). |

**[I]** Activity here means the condition used to postpone automatic shutdown. Several predicates describe connection, cable or transport state. They do not establish that audible sound is reaching the loudspeakers.

## 5.6. Individual sources

### D.IN — optical digital input

**[P]** Constructor `0x08AC9` configures logical I/O number `0x13` through `0x0698C`. The activity routine `0x08B93` samples that number through `0x06A77`, whose corresponding branch reads P5.2 at SFR `0xFFF05`, bit 2, at `0x06BB5`. The return is inverted at `0x08B9A–0x08BA0`.

**[P]** Entry `0x08B28` selects MAIN ID 0, requests HDMI-device mode 0 when `0x06ED4` returns 1, displays `D.IN`, posts the source event and clears the local route state and timers at `0xD7CE–0xD7D3`. The HW-H600 model byte at `0x031E8` enables that HDMI-device call.

**[P]** Exit `0x08B6A` displays the six-space string at `0x038F6`, requests HDMI-device mode 3 under the same model gate, then calls `0x0B2AD`. The key fallback at `0x08B8C` performs no key action.

**[P]** The normal tick at `0x08AE6` selects between the input name and `S MUTE` according to local flag `0xD7CE`, and services the delayed route update at `0x08C0B`. The separate standby optical-wake path starts at `0x05652`. See chapter 07.

**[HW]** Optical playback worked on the observed unit. With Power Link off after initialization, optical playback did not wake it from standby.

### AUX — analog input

**[P]** Constructor `0x084CE` configures logical input 9, samples it into `0xD790` and loads the Auto Power Down setting from settings offset `0x23` into `0xD797`. Logical input 9 reads P0.1 at `0xFFF00`, bit 1 (`0x06B19`).

Entry `0x0852C` selects `67 02`, displays `AUX`, posts event data 2 and samples the input again. `0x085E9` requests mask `0x0010` when the sample equals 1 and releases it otherwise. The normal tick calls `0x08609`, which filters changes using the counter at `0xE8F0`, initialized from ROM `0x1BB8A`.

**[I]** The low input state is consistent with a connected AUX cable. The high state is consistent with cable removal (`0x085D5`, `0x085E9`).

**[P]** The long AUX timeout uses a separate 32-bit value at `0xD792–0xD795`. At `0x0855F–0x08566`, the low word is `0x90A0`. The instruction `oneb A` changes only the high byte of AX, retaining `X=0xA0`. The high word written is therefore `0x01A0`.

This gives the following nominal timing.

| Component | Countdown | Duration |
|---|---:|---:|
| AUX-specific inactivity | `0x01A090A0` = 27,300,000 | **[I]** 7 h 35 min |
| Common inactivity | `0x0016E360` = 1,500,000 | **[I]** 25 min |
| Combined | 28,800,000 | **[I]** 8 h |

**[P]** `0x08512` advances the AUX countdown only when `0xD796=0` and `0xD797=1`. The accepted on-state key path reloads it at `0x07A4D → 0x09C8A → 0x08646`. Once the countdown reaches zero, `0x085D5` stops reporting activity, allowing the common countdown to run.

**[P]** Cable removal independently makes the activity predicate false. Disabling AUX Auto Power Down therefore suppresses the long connected-cable countdown while leaving the disconnected-cable shutdown path available.

**[P]** The fallback at `0x0858E` implements two holds.

- UI key 22, IR `8A`, calls `0x08661` to toggle Auto Power Down and save offset `0x23` at `0x0867A`. The message pointers at ROM `0x1BB8C`, RAM `0xE8F2`, select `AUTO POWER DOWN OFF` or `AUTO POWER DOWN ON` at `0x0367A` and `0x0368F`.
- UI key 16, IR `89`, calls `0x14523` when volume is zero (`0x085AF–0x085BB`). See chapter 10.

**[P]** Both use the `0x05BA` repeat countdown at `0xD798`. Exit `0x08573` blanks the source display, releases the AUX mask and calls the common exit routine.

### HDMI — external HDMI input

**[P]** Constructor `0x08C24` installs the descriptor and configures logical I/O number `0x11` through `0x0698C`. Entry `0x08C83` queues `67 04`, calls `0x0CC6D(2)`, displays `HDMI`, posts event data 4 and clears `0xD7D4` and its display timer.

Exit `0x08CBD` blanks the display, calls `0x0B2AD` and requests HDMI-device mode 3. The key callback `0x08CD8` is empty.

**[P]** Activity comes from `0x08CDF → 0x0B3B4`, which returns `0xD87A`. The MAIN receive dispatcher at `0x0AC9B` routes command `0x8E` through `0x0AD71–0x0AD78` to `0x0AB01`. That routine stores 1 only when the received byte at packet offset 2 equals 1. Initialization clears the flag at `0x0B159` and `0x0B1A5`.

**[U]** The physical criterion MAIN uses to generate this activity report is outside the MICOM image.

### TV ARC — HDMI audio return

**[P]** The registration function is `0x08393`, and the enter routine begins at `0x083E6`. It queues `67 06` at `0x083EA` and calls `0x0CC6D(1)` at **`0x083EF`**. It then clears local route state `0xD78A/0xD78B`, clears the two timers, displays `TV ARC` and posts source event data 8 (`0x083F3–0x08418`).

**[P]** Exit `0x08427` blanks the label, calls `0x0B2AD` and requests HDMI-device mode 3. The source-specific key callback at `0x08442` is empty. The tick at `0x083A4` maintains the local speaker display and route timers.

**[P]** ARC activity uses exactly the same `0xD87A` getter as HDMI (`0x08449 → 0x0B3B4`). The ARC substitution flag `0xD842` has a separate function in input selection.

**[HW]** The observed unit remained silent in ARC after initialization while its television reported an established ARC connection. The diagnostic display included `H 0000`.

**[U]** Those observations do not identify which component failed, whether MAIN reported activity, or whether the requested HDMI-device configuration was accepted.

### BT — Bluetooth audio

**[P]** Constructor `0x086AB` installs the BT descriptor, initializes its state, loads Bluetooth POWER from settings offset `0x38` into `0xE8F6` and registers `0x08A2E` as an event listener.

Entry `0x08750` displays `BT`, sets the active flag `0xD7AD`, clears state `0xD7AC`, initializes display variables and normally queues `67 07` at `0x08791`. The wake flags can suppress this redundant selection (`0x08783–0x08795`). Entry also posts event `0x23` with origin 7 and value 1, followed by the ordinary source event.

**[P]** BT state messages use ROM `0x1BB92`, RAM `0xE8F8`. The state mapping is implemented by `0x088E0`, reached through event `0x24` at `0x08A2E`. The MAIN receive path posts that event at `0x0AE99–0x0AEB4`.

| MAIN status value | `0xD7AC` | Message | Activity |
|---:|---:|---|---:|
| `00` | 0 | `WAIT` `0x03704` | 0 |
| `02` | 1 | `BT READY` `0x0370B` | 0 |
| `04` | 2 | `BT CONNECTED` `0x03714` | 1 |
| `08` | 3 | `BT DISCONNECTED` `0x03721` | 1 |

**[P]** The disconnected transition is accepted from state 2. A READY report is suppressed while state 3 is being presented. The display routine at `0x0899F–0x089F7` subsequently returns state 3 to READY. Thus the transient disconnected indication still counts as activity at `0x088A4`. The separate predicate at `0x08A63` requires state 2.

**[P]** The source tick `0x08705` manages received names and status text. Event `0x25` reaches the name handler at `0x08957`. The status-duration table at `0x03732` contains 1000, 3000, 4000 and 4500 for states 0–3. See chapter 04 for display handling.

**[P]** The BT fallback at `0x08815` recognizes a held Repeat key in READY. Expiry of `0xD7CA` with key 16 calls `0x0BD21`, which queues `7A 00`, and displays `BT INIT` from `0x036FC` (`0x0883C–0x08859`).

In connected state 2, new presses reach the following transport commands (`0x08866–0x08892`).

| UI key | IR | Function **[I]** | MAIN payload **[P]** | Builder |
|---:|---|---|---|---|
| 20 | `8B` | Previous | `06 00` | `0x0B813` |
| 21 | `8D` | Stop/pause | `03 00` | `0x0B7DA` |
| 22 | `8A` | Play/resume | `02 00` | `0x0B7C7` |
| 23 | `8C` | Next | `05 00` | `0x0B800` |

**[P]** Adjustment screens can consume Previous and Next first at `0x071E4` and `0x071A6`. Unhandled events reach the descriptor through `0x07A9B → 0x097D9`. See chapter 03.

**[P]** Exit `0x087D2` blanks the display, calls `0x0B2AD`, releases mask `0x1000`, clears the active and state bytes and posts event `0x23` with value zero.

### TV — TV SoundConnect

**[P]** This is source ID 4. Constructor `0x1518A` registers its event listener at `0x1560A`, initializes its state and reads settings offset `0x1C` into `0xE5EE`.

Entry `0x1521F` normally displays `TV SOUNDCONNECT` from `0x03DB2`. Test flag `0xE5D0` selects `BT TST` at `0x03DC7` instead. Entry sets `0xE5D2=1`, resets `0xE5D1`, requests mask `0x0800`, queues `67 11` at `0x15277` and posts source event data 2.

**[P]** State processing at `0x153A9` requires an active source flag and rejects normal source changes in progress through `0x09CB5`. Its display-pointer table is ROM `0x1BD7A`, RAM `0xEAE0`.

| Status value | `0xE5D1` | Text and ROM address |
|---:|---:|---|
| `01` | 0 | `TV WAIT` `0x03DCE` |
| `02` | 1 | `TV READY` `0x03DD6` |
| `20` | 2 | `SEARCH` `0x03DDF` |
| `21` | 3 | `TV REQUEST` `0x03DE6` |
| `22` | 4 | `TV CANCEL` `0x03DF1` |
| `04` | 5 | `TV CONNECTED` `0x03DFB` |
| `08` | 6 | `TV DISCONNECTED` `0x03E08` |
| Locally requested | 7 | `TV RECONNECT` `0x03E18` |

**[P]** The mapping is at `0x153C1–0x15440`. State 6 requires previous state 5. State 5 alone satisfies both the activity callback at `0x15387` and the secondary predicate at `0x15397`. The state-dependent audio action is at `0x152D5`.

**[P]** The fallback key handler `0x1531D` accepts a held key 22 (`8A`) outside states 0, 6 and 7. Its countdown starts at `0x0320`. On expiry it calls `0x0B35D → 0x0B868` to send `96 01`. In normal display mode it enters state 7, displays the reconnect message and clears the request counters (`0x15363–0x15378`).

**[P]** The tick at `0x151DE` runs the display state machine at `0x154C0`. It also services delayed audio release and the setting-related countdown at `0xE5F0`. Startup can clear a nonzero `0xE5EE`, save offset `0x1C`, and issue `96 02` through `0x0987C → 0x156A5 → 0x0B362`.

**[P]** Exit `0x152AC` blanks the display, releases the source mask, calls `0x0B2AD` and clears the active and state flags. Its power-down callback first issues `95 01` through `0x151D6 → 0x0B2A9 → 0x0B5DB`.

### USB

**[P]** Entry `0x08DAD` queues `67 09`, displays `USB`, posts source event data 2 and calls `0x08D6D` to initialize the playback variables and display buffers. Exit `0x08DE4` blanks the display, releases mask `0x0008`, calls `0x0B2AD` and sets `0xD7DA=7`.

The main USB variables are `0xD7DA` for the source/display state, `0xD7DB` for media status, `0xD7DC` for Repeat and `0xD7DD` for transport state (`0x09034`, `0x09176`).

**[P]** The tick at `0x08D61` calls the display switch at `0x08FA4` and the delayed audio-release routine at `0x09231`.

| `0xD7DA` | Display behavior | Evidence |
|---:|---|---|
| 1 | `NO USB` | `0x08FC4`, `0x038B7` |
| 2 | `READ` | `0x08FD3`, `0x038BE` |
| 3 | `NODATA` | `0x08FE2`, `0x038C5` |
| 4 | Transport, time or Repeat display | `0x08FF1 → 0x08F46` |
| 5 | `ERROR` | `0x08FF7`, `0x038CC` |
| 6 | `ERROR TRACK` | `0x09006`, `0x038D3` |
| 7 | `USB` | `0x09015`, `0x0382E` |

**[P]** MAIN media-status processing reaches `0x09034` through `0x0AD99`. The playback-status handler at `0x09176`, called from `0x0ADF8`, requires media status 2. For source state 4, it decodes transport from the low nibble and Repeat from the high nibble of the following status byte (`0x091C5–0x09214`).

**[P]** The source-key fallback at `0x08EEC` accepts new presses only in state 4. Key 22 selects Play or Pause through `0x08E41`, sending `02 00` or `04 00`. Key 21 stops through `0x08E7E`, resets Repeat and sends `03 00`. Keys 20 and 23 use `0x08E9E` and `0x08EC5` for Previous and Next. A skip from paused state also requests playback.

**[P]** Repeat, key 16 (`89`), reaches `0x08E21`. If `0xD7F4` is already 1, the mode increments and wraps after 3. The routine sets `0xD7F5` and sends the current value through `0x0B341 → 0x0B826`.

| `0xD7DC` | MAIN payload | Display string |
|---:|---|---|
| 0 | `19 00` | `REPEAT OFF` `0x03874` |
| 1 | `19 01` | `REPEAT FILE` `0x03880` |
| 2 | `19 02` | `REPEAT ALL` `0x0388D` |
| 3 | `19 03` | `REPEAT RANDOM` `0x03899` |

**[P]** The display table is ROM `0x1BB9A`, RAM `0xE900`. The playback-status handler consumes the pending flag at `0x09214–0x09225`, sets `0xD7F4` and calls `0x08E03`, which loads a 3000-unit display timer. `0x08F46` clears the display-active flag on expiry.

Consequently, the first accepted Repeat press can request and display the existing setting. Further presses while the Repeat display is active advance the mode.

## 5.7. Saved source, power-on and external selection

### Saved selection

**[P]** `0x09258` reads settings offset `0x04` into `0xD83A` and offset `0x05` into `0xD849`. It copies the current index to `0xD83B`, clears the ARC flag and initializes the manager. The settings image begins at `0xD52A`, making the saved-source byte `0xD52E` (`0x06CB6–0x06CCE`).

The defaults routine `0x0932A` clears and saves both source settings. It is called at `0x05456`. Thus the default registered selection is D.IN.

**[P]** Normal entry writes one byte from `0xD83A` at `0x096E1`. The writer `0x06C81` updates the RAM settings image and arms a pending write. The backing-store operation is separate at `0x06CA8`. See chapter 02.

### Ordinary and forced power-on

**[P]** Normal startup reaches `0x059A9 → 0x09807` after the readiness checks at `0x0595D–0x059A7`, unless the Bluetooth wake flag `0xEA49` is set. `0x09807` applies ARC substitution, sets manager state 3, enables entry, copies the resulting current index to pending and clears the Source-cycle timer.

The ordinary power-on routine `0x0574B` contains these explicit overrides.

| Condition | Forced source | Evidence |
|---|---|---|
| Shop mode 2 | AUX | `0x05777–0x0577F` |
| Shop mode 3 | D.IN | `0x05785–0x0578D` |
| Shop mode 4 | D.IN | `0x05793–0x057A3` |
| Shop mode 5 | D.IN | `0x057A9–0x057B1` |
| Hotel enabled | D.IN | `0x057B5–0x057BD` |
| Accepted optical Power Link wake | D.IN | `0x05680–0x05685` |

**[P]** The Shop-mode predicates at `0x176E0–0x17707` inspect `0xE6BC`, loaded from settings offset `0x08` by `0x17356`. The Hotel getter is `0x15811`. See chapters 07 and 10.

**[P]** When Bluetooth POWER is enabled and the saved source is neither BT nor TV, `0x09807–0x09822` additionally requests `20 02` before normal source entry.

The MAIN `0xDC/0x10` standby event branch sets `0xEA49`, sets `0xEA4A` if the previous source was TV, requests BT through `0x0947F(3)` and posts event `0x2F` (`0x0AE0F–0x0AE42`). Its power-management listener at `0x05F68 → 0x05EF7` checks standby and Bluetooth POWER before initiating wake. It sets `0xD7AD` and loads `0xD4B2` with 5000.

**[P]** During shutdown, `0x05829` clears the manager state. Bluetooth POWER disabled takes the descriptor power-down path at `0x05874 → 0x09881`. With Bluetooth POWER enabled, `0x05862–0x0586E` uses a separate sequence. `0x0587C → 0x0976D` cancels a pending selection window and copies the pending index to current RAM without itself calling the settings writer.

### ARC substitution and CEC events

**[P]** The substitution routine at `0x0953A` operates on the current index.

| ARC flag `0xD842` | Current descriptor ID | Result |
|---:|---:|---|
| 0 | 6 | Assign index 0 and save offset `0x04` at `0x0955C`. |
| 1 | 0 | Assign index 6 and save offset `0x04` at `0x09586`. |
| Either | Other IDs | Leave the selection unchanged. |

**[P]** The routine runs during source changes at `0x09688` and startup at `0x09826`. It writes the current index, leaving the pending index untouched within the routine itself. Startup subsequently synchronizes the two at `0x0983B–0x0983E`.

**[P]** ARC events reach the manager through `0x09B6D`, event `0x12`, dispatched at `0x09BEF–0x09BFC` to `0x09A65`.

- Argument 1 sets the ARC flag on a rising transition. If the current index is 0, it requests index 6 and starts state 1 (`0x09A67–0x09A83`).
- Argument 0 clears the ARC flag on a falling transition. If the current index is 6, it requests index 0 and starts state 1 when power state is 2 (`0x09A85–0x09AAB`).
- A direct argument 2 forces current index 6 and starts state 3 (`0x09AAD–0x09ABA`). This path is used at `0x13EF8` and `0x14832`. The ordinary event dispatcher converts event data other than 1 to argument 0.

**[P]** The CEC receiver at `0x12013 → 0x11EF7` dispatches opcode `0xC1` to `0x11BA9` and `0xC2` to `0x11BED`. Subject to the checks at `0x11B79`, these handlers post origin-3 event `0x12` with data 1 or 0 respectively (`0x11BE2`, `0x11C0D`). Additional ARC notifications occur at `0x11240`, `0x11292` and `0x11544`. See chapter 08.

**[P]** An important correction to the earlier analysis concerns the event-origin check. At `0x09B73` the comparison against 4 is followed by opcode `61 F8` at `0x09B75`, meaning skip if nonzero. Equality takes the branch to the return path. The source manager **ignores origin 4**, its own origin. Origin-3 CEC events can therefore reach the source and speaker handlers.

**[P]** External source-selection event `0x10` goes to `0x09AD8`, which accepts origins 3 and 6. The translation at `0x09AC0` maps event data 4 to HDMI and the other cases to D.IN. The handling requires `0xD4B2=0`, with a further Hotel-mode restriction. When `0xD843=0`, it updates the saved selection directly. Otherwise it normally calls `0x0944D` (`0x09AFC–0x09B34`).

## 5.8. AVR SPEAKER and TV SPEAKER

**[P]** The common route display at `0x09939` uses the pointer table at ROM `0x1BCD8`, RAM `0xEA3E`.

| Value | Meaning | Display string | Audio application |
|---:|---|---|---|
| 0 | AVR speaker route | `AVR SPEAKER` `0x038FD` | `0x098F9 → 0x0C698` |
| 1 | TV speaker route | `TV SPEAKER` `0x03909` | `0x0991E → 0x0C704` |

**[P]** The requested value is `0xD83D`. The applied value is `0xD83C`. The ordinary Mute key uses a separate path at `0x0746E → 0x0A61D`. See chapter 06.

The descriptor capability checks establish the following policy.

| Source | `+0x24` result |
|---|---|
| D.IN | **[P]** Committed Anynet+ setting, read through `0x08BA1 → 0x05DCF`. |
| HDMI | **[P]** Always 1 at `0x08CE5`. |
| TV ARC | **[P]** Always 1 at `0x0844F`. |
| AUX, BT, TV, USB | **[P]** Always 0 at `0x0863C`, `0x08A61`, `0x15395`, `0x0902A`. |

**[P]** The speaker UI at `0x0995B` checks this capability, `0xD83E` and the transition window at `0x05C98`. An unsupported source reaches `0x17B21`, displaying `NOT AVAILABLE` from `0x040B5`. An accepted toggle changes `0xD83D` and loads `0xD840=1000`. The periodic task copies the requested value into `0xD83C` on expiry and calls `0x098E5` (`0x097A9–0x097BC`).

**[P]** The CEC-side speaker notification at `0x109E2 → 0x10A0F` posts origin 3, event `0x0F`, with the route value. The source listener at `0x09C11` requires committed Anynet+ on and calls `0x099F5`. That setter checks source capability, validates a changed 0/1 value and updates both copies. Its special second argument of 1 excludes HDMI (`0x09A15–0x09A1D`).

**[P]** The host-command setter at `0x099AF`, reached through `0x135F8–0x135FF`, accepts 0 or 1 and applies both copies immediately without the descriptor capability check. See chapter 09.

**[P]** On ordinary source entry, `0x0958E` clears the request. If necessary it also clears the applied route, restores the AVR audio path and updates the secondary display. The descriptor's `+0x34` string is supplied to `0x17AE4`, which retains it at `0xE6D4`. The display task can use that pointer at `0x17799–0x177A5`.

**[P]** Three digital sources additionally maintain local route variables.

| Source | Applied / requested | Local setter | Apply routine |
|---|---|---|---|
| D.IN | `0xD7CE / 0xD7CF` | `0x08BBD` | `0x08C0B` |
| HDMI | `0xD7D4 / 0xD7D5` | `0x08CE9` | `0x08D37` |
| ARC | `0xD78A / 0xD78B` | `0x08453` | `0x084A1` |

Their local setters support delayed display and application, loading 2000 and 1000 respectively when the second argument is 1. Their ticks service these countdowns. The global setter paths described above call the common audio and display routines directly.

**[P]** Optical activity and speaker selection are independent. `0x08B93` reads P5.2, while `0x09A50` returns `0xD83C` to the key dispatcher at `0x07610`. An active optical signal consequently provides no direct evidence of the applied speaker route.

**[HW]** Three-frame IR `79` presses during optical playback produced no visible display change on the observed unit. **[U]** That observation alone cannot establish the value of `0xD83C` or whether the key was accepted. The Power Link control path is covered in chapter 07.

## Open questions

- **[U]** The general invocation points for descriptor slots `+0x00`, `+0x10`, `+0x1C` and `+0x2C` remain unresolved. Their individual implementations are identifiable in the descriptor map.
- **[U]** The intended consumer of the secondary predicate at `0x098D0` and the meaning of the `+0x36` flag exposed by `0x09C79` remain unresolved.
- **[U]** The manager contains special handling for source ID 7 and return index `0xD849` at `0x0985E–0x0986A`. No ID-7 descriptor is installed by the HW-H600 record at `0x1BCB4`.
- **[U]** The normal setter that would clear `0xD84E` was not identified. The inspected initialization and event paths set it to 1 at `0x0929B`, `0x0982E` and `0x09C4A`.
- **[U]** The exact physical meaning of MAIN's `0x8E` activity report, the downstream execution of queued source commands and the cause of the observed ARC failure require evidence beyond this MICOM image.
- **[U]** The nominal countdown conversions are established from the scheduler and timer arithmetic. The actual wall-clock duration of key holds depends on received repeat events. The corrected direct-select IR mapping has been verified statically, without an independent hardware test.

## Verification anchors (CLAIMS)

```claims
BYTES 1bcb4 07 06 62 e9
BYTES 1bbfc c9 8a 00 00 ce 84 00 00 24 8c 00 00 ab 86 00 00
BYTES 1bc0c 8a 51 01 00 50 8d 00 00 93 83 00 00
BYTES 037a4 66 37 00 00 6d 37 00 00
BYTES 03672 34 36 01 00 3b 36 01 00
BYTES 03808 ca 37 02 00 d1 37 00 00
BYTES 036e2 a4 36 03 00 ab 36 01 00
BYTES 03daa 6c 3d 04 00 73 3d 00 00
BYTES 0386c 2e 38 05 00 35 38 01 00
BYTES 0360e d0 35 06 00 d7 35 00 00
BYTES 1bb60 93 6c 1d 00 94 6b 1e 00 95 6a 1f 00 96 69 20 00
BYTES 03272 1d 1d 1e 1e 1f 1f 20 20
BYTES 09b73 4c 04 61 f8 ee f4 00
BYTES 1bb92 04 37 0b 37 14 37 21 37
BYTES 1bd7a ce 3d d6 3d df 3d e6 3d f1 3d fb 3d 08 3e 18 3e
BYTES 1bb9a 74 38 80 38 8d 38 99 38
BYTES 1bcd8 fd 38 09 39
BYTES 0855f 30 a0 90 bf 92 d7 e1 bf 94 d7
STR 0370b "BT READY"
STR 03dfb "TV CONNECTED"
STR 03899 " REPEAT RANDOM"
INS 09378 oneb [0xd83b]
INS 09383 cmp A, [0xd837]
INS 0938b movw AX, #0x320
INS 09551 clrb [0xd83a]
INS 0957a mov [0xd83a], #0x6
INS 09677 movw AX, [DE+0x14]
INS 096d2 movw AX, [DE+0xc]
INS 098ca movw AX, [DE+0x20]
INS 0996c movw AX, [DE+0x24]
INS 097b4 mov [0xd83c], A
INS 06bb5 mov1 cy, [0xfff05].2
INS 06b19 mov1 cy, [0xfff00].1
INS 0b685 mov [0xddaa], #0x67
INS 088a9 cmp [0xd7ac], #0x1
INS 15387 cmp [0xe5d1], #0x5
INS 08ef0 cmp [0xd7da], #0x4
INS 08e21 cmp [0xd7f4], #0x1
INS 05618 movw AX, #0xe360
INS 0561e movw AX, #0x16
XREF 07412 074bb
XREF 07418 074c2
XREF 0741e 074c9
XREF 072a0 0945a
XREF 05a85 09784
XREF 096bf 0958e
XREF 096e1 06c81
XREF 083ef 0cc6d
XREF 08b96 06a77
XREF 09c1e 099f5
```
