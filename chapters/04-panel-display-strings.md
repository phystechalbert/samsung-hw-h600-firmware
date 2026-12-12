# 04. Front panel, display and strings

## Summary

- **[P]** The HW-H600 reads its front-panel keys over a software I²C bus on P7.4 and P7.5, using device bytes `0x84/0x85` (0x02778, 0x02835, 0x16046).
- **[P]** The four-byte reply contains a key code, a version byte and a status byte. The fourth byte has no identified application-level interpretation (0x15F00, 0x16046).
- **[P]** The four panel buttons map to Power, Source, Volume+ and Volume−. A normal Source tap changes input on release. Holding it requests mute (0x070C0, 0x0766D–0x076DA).
- **[P]** A standby Volume− hold can enter Shop mode setup. The service key test also recognizes all four panel buttons individually (0x0797F, 0x077C8, 0x1469A).
- **[P]** The text display has six character positions, each represented by five bitmap bytes. It uses a separate serial interface on P4 and P12 (0x07F67, 0x07F93, 0x081BB).
- **[P]** The MICOM contains its own font, transition masks, scrolling logic and startup animation (0x032BA, 0x0353A, 0x040C4, 0x0422C).
- **[P]** The power-message pointer table contains **11 entries**, including two AIRTRACK messages omitted from earlier analysis (0x1BA88–0x1BA9D).
- **[HW]** On one unit, service initialization displayed `INIT`, `OK`, the M/D/H/T version sequence, then `OFF`. The last two version screens read `H 0000` and `T 0002`.

## 1. Front-panel controller

### 1.1 Model selection and initialization

**[P]** Model index 4 selects `HW-H600` through ROM pointer 0x1BAC2, copied to RAM 0xE828, and string 0x03160. The eight-byte feature record starts at 0x031E8. Its display selector at offset 3 is zero and its panel selector at offset 5 is one (0x06E38, 0x06EF5, 0x06F15).

The reset copy at 0x00107–0x0011A initializes the RAM tables discussed below. For the model identification and startup sequence, see chapter 01, entry 0x06D64.

**[P]** Initialization at 0x0551D–0x05524 passes the panel selector to 0x06F66. That routine saves it in 0xD5D2 and chooses between two implementations.

| Selector | Initialization | Key callback | Mapping |
|---|---|---|---|
| 0 | 0x02B37, ADC-based input | 0x07067 | 0x03282 |
| Nonzero, including H600 | 0x15EB0, serial controller | 0x070C0 | 0x0328A |

**[P]** The ADC implementation compares samples against ranges at 0x043D4 and checks four classifications for agreement (0x02BA8, 0x02C1E). The H600 uses the second implementation. Both register the separate IR receiver at 0x07B98.

**[P]** The serial controller initializer at 0x15EB0 configures PM5.1, drives P5.1 low, initializes the bus through 0x02769, delays with argument 10, then drives P5.1 high. It saves the callback at 0xE616–0xE618 and the repeat interval at 0xE612.

**[I]** P5.1 is probably a controller reset or enable line. Its electrical function requires confirmation.

### 1.2 Bus signals and transactions

**[P]** The controller uses bit-banged I²C. The firmware generates START, STOP, individual clock transitions and acknowledgements directly through the port registers.

| Signal | RL78 register | Evidence |
|---|---|---|
| SDA | P7.4, 0xFFF07 bit 4 | 0x0284F, 0x028B2–0x028B7, 0x02A86 |
| SCL | P7.5, 0xFFF07 bit 5 | 0x02859, 0x028C1, 0x02A61–0x02A81 |
| SDA direction | PM7.4, 0xFFF27 bit 4 | 0x029E2, 0x02A53, 0x02AAC |
| SCL direction | PM7.5, 0xFFF27 bit 5 | 0x02772, 0x02838 |
| Reset/enable candidate | P5.1, 0xFFF05 bit 1, PM5.1 at 0xFFF25 | 0x15EB6–0x15EC8 |

**[P]** The seven-bit device address is `0x42`. The read wrapper 0x02778 ORs bit 0 into the supplied `0x84` at 0x02796. The write wrapper 0x027E5 sends `0x84` unchanged. These transactions have no separate register-address phase.

| Function | Entry | Operation |
|---|---|---|
| Bus initialization | 0x02769 | Establishes high idle levels |
| Read | 0x02778 | START, `85`, data bytes, ACK between bytes, final NACK, STOP |
| Write | 0x027E5 | START, `84`, supplied data, STOP |
| START / STOP | 0x02835 / 0x02863 | Direct port operations |
| Send byte | 0x028A0 | MSB first, clock and ACK checks |
| Receive byte | 0x02A47 | Eight sampled bits, MSB first |
| ACK / NACK | 0x02AB8 / 0x02AD6 | Drives the ninth bit low or high |

**[P]** There is a subtle length override. At 0x0277E–0x02787 the read wrapper inspects destination byte 3 before reading. A nonzero value changes the requested length to one. Both normal panel callers explicitly clear 0xE61D first (0x15F01, 0x16059).

**[P]** Address transmission failure returns status 1 at 0x027A1. A clock timeout inside the receive-byte helper instead returns 1 as the byte value at 0x02A83. The outer loop stores that result without checking a separate status at 0x027B3–0x027BD. Successful completion returns zero at 0x027E0.

Consequently, a successful wrapper return does not prove that every received byte was valid.

### 1.3 Four-byte reply

**[P]** The receive buffer occupies 0xE61A–0xE61D.

| Offset | RAM | Interpretation | Consumer |
|---:|---|---|---|
| 0 | 0xE61A | Encoded panel key | 0x16075 → 0x15F67 |
| 1 | 0xE61B | Panel version | 0x15F47–0x15F5C |
| 2 | 0xE61C | Controller status | 0x160BF copies it to 0xE615, then calls 0x15F8C |
| 3 | 0xE61D | **[U]** Returned meaning unknown | Cleared before reading, used by the wrapper's length check |

**[P]** Version reads occur at 0x15F1D and, after a failed first transaction, 0x15F38. The periodic key read occurs at 0x16066. A failed key read supplies the no-key index 4 at 0x16070.

### 1.4 Commands written to the controller

**[P]** All four application-level write sites send one data byte through 0x027E5. Both command builders first require panel selector **2** (0x15F91–0x15F98, 0x15FDE–0x15FEE).

| Write site | Command | Condition |
|---|---|---|
| 0x15FB0 | `A5` | 0xE614 = 0 and received status 0xE615 = `AA` |
| 0x15FCF | `A6` | 0xE614 = 1 and received status 0xE615 = `55` |
| 0x1600C | `A0` | 0xE614 = 0 and decoded index = 3 |
| 0x1603C | `A4`, `A3`, `A2`, `A1` | 0xE614 nonzero, decoded index 0, 1, 2, 3 respectively |

**[P]** The second builder, 0x15FD8, also excludes index 4 and service mode. The conditional skip at 0x15FEC is `SKNZ` (`61 F8`). The mode-transition wrappers 0x15EE4 and 0x15EEF invoke the builder with index 3 before setting or clearing 0xE614.

**[P]** The H600 feature byte at 0x031ED is `01`. These four command sites therefore exist in the firmware but fail their model gate on the ordinary H600 configuration.

**[I]** The commands appear to coordinate controller mode and key feedback on another panel variant. Their physical effects remain unknown.

## 2. Panel keys, holds and combinations

### 2.1 Complete mappings

**[P]** Both ROM tables consist of four two-byte records in the order `(UI key, decoded panel index)`. Their consumers compare the second byte and dispatch the first (0x07084–0x070AF, 0x070C8–0x070F3).

| UI key, decimal | Function | 0x03282 table | 0x0328A table |
|---:|---|---|---|
| 0 | Power | 0x03282 `00 00` | 0x0328A `00 03` |
| 1 | Source | 0x03284 `01 01` | 0x0328C `01 02` |
| 8 | Volume+ | 0x03286 `08 02` | 0x0328E `08 01` |
| 9 | Volume− | 0x03288 `09 03` | 0x03290 `09 00` |

**[P]** The serial panel has an additional translation stage. Routine 0x15F67 searches four bytes at RAM 0xEAF1, initialized from ROM 0x1BD8B. An unsuccessful search returns 4.

For models 3, 4, 5, 6 and 7, 0x16080–0x160BC exchanges indices 0 and 1. The conditional skip at 0x160BA is `SKNZ`. This matters when interpreting the physical controller reply.

| Reply byte | Initial index | H600 index after swap | UI key |
|---|---:|---:|---|
| `53` | 0 | 1 | 8 — Volume+ |
| `52` | 1 | 0 | 9 — Volume− |
| `51` | 2 | 2 | 1 — Source |
| `50` | 3 | 3 | 0 — Power |
| Anything else | 4 | 4 | No recognized key |

**[P]** The initial previous-key value is 4 at RAM 0xEAF5, from ROM 0x1BD8F. The adjacent polling inhibit byte 0xEAF0, from ROM 0x1BD8A, starts at zero. Value 1 bypasses polling at 0x16050–0x16056.

### 2.2 Event generation and timing

**[P]** The periodic path is 0x05AF4 → 0x05933 or 0x05A49 → 0x06FDC → 0x15EFA → 0x16046. The task period is 40 ms, registered at 0x054D2–0x054DB. The timer helper 0x12F57 subtracts 40 on each eligible call and saturates at zero.

| Transition | Event | Callback site |
|---|---:|---|
| No key → recognized key | 0, press | 0x160D9–0x160FB |
| Recognized key → no key | 2, release of previous key | 0x1610B–0x16127 |
| Recognized key remains active | 1, repeat when timer expires | 0x16137–0x16158 |

**[P]** The registration argument 3 at 0x06F88 becomes `3 × 40 = 120` at 0x15ED4–0x15EDA. The polling routine reloads this interval after an edge and after each generated repeat.

The callbacks normalize event codes through 0x06FFB and pass origin 1 to 0x07A00. The IR callback 0x07017 passes origin 0. See chapter 03, entry 0x07A00, for the common dispatcher.

**[P]** The dispatcher suppresses the first four repeat events using 0xE850, initialized from 0x1BAEA, and accepts the fifth onward (0x07A30–0x07A44). Non-repeat events clear the counter.

**[I]** With uninterrupted 40 ms polling, the first accepted panel repeat occurs approximately 600 ms after the press. Subsequent accepted repeats arrive approximately every 120 ms.

A direct change from one recognized key to another lacks a separate press/release pair in 0x160D9–0x1615D. It can reach the repeat path with the newly decoded key.

### 2.3 Normal actions and panel-only holds

**[P]** In ordinary powered-on operation, the key path reaches 0x075E4 and 0x07398.

| Button | Press | Hold or release |
|---|---|---|
| Power | 0x0743D clears a test flag, 0x07442 calls 0x05800(1) | No separate normal hold found |
| Source | 0x0744C–0x07455 defers the panel action | 0x076DA selects the next input on short release. 0x07682 requests mute on hold |
| Volume+ | 0x07478 → 0x07176 | Repeats at 0x0765B |
| Volume− | 0x07482 → 0x0718E | Repeats at 0x07664 |

**[P]** Source is the important panel-specific case. A press loads 0xD5D6 with `0x029A` (666) at 0x075F2. Accepted Source repeats from origin 1 decrement this timer at 0x0766D–0x07680. Expiration calls 0x07145 → 0x0A61D. Release changes source only if the timer remains nonzero (0x076CF–0x076DA).

**[I]** The nominal hold is approximately **2.52 seconds**. It takes 17 accepted repeats to exhaust 666 in steps of 40, plus four suppressed repeats, giving 21 × 120 ms. The timer is advanced on accepted repeats, not every scheduler pass.

**[P]** The source-mute and Hotel dispatch branches differ from this normal path (0x075FC–0x07632, 0x0752D, 0x072E1). Input selection itself begins at 0x09357, see chapter 05. Volume and mute begin at 0x0A2D9, 0x0A314 and 0x0A61D, see chapter 06.

**[HW]** On the observed unit, the first volume press displayed the level and subsequent presses changed it. The corresponding display-state check is at 0x0A2DF–0x0A2F7.

### 2.4 Standby holds and special modes

**[P]** The standby dispatcher 0x078FE accepts the same UI indices. This produces two additional panel-accessible holds.

| Button | Standby action | Evidence |
|---|---|---|
| Power | Wake | 0x0790C–0x07911 |
| Source | Toggle Bluetooth POWER when the model supports it, then display the result | 0x07999 → 0x07721 → 0x179F4 |
| Volume− | Request Shop profile 1 when Hotel is inactive, or request the version/wake sequence when Hotel is active | 0x0797F–0x07991 → 0x077C8 or 0x077AF |
| Volume+ | No ordinary standby hold action found. It can confirm an active Shop setup | 0x07957–0x0797D, 0x176AC–0x176C3 |

**[P]** The ordinary standby hold timer 0xD5DA receives `0x05BA` (1466). When Volume− is pressed with an existing Shop profile, it receives `0x0C3D` (3133) instead (0x07917–0x07932). The repeat handler decrements it at 0x07941–0x07951.

**[I]** These correspond to approximately **4.92 seconds** and **9.96 seconds** of uninterrupted panel holding, respectively, including the four suppressed repeats.

**[P]** With Shop inactive, the Volume− route reaches 0x077EE → 0x174F0(1,1), which stages profile 1. Its confirmation dispatcher 0x17668 can accept a Volume+ hold and call 0x1758A(1). With Shop already active, 0x077D6 selects the disable path. Panel polling is itself inhibited for certain Shop profiles at 0x06FDC–0x06FF6, so availability is profile-dependent.

**[P]** No simultaneous-key bitmask is decoded by the H600 panel reader. Neither panel table supplies service key 36, AUX test key 16, Hotel-entry key 16 in standby, or the alternate Shop-setup key 2 (0x03282–0x03291, 0x074D5, 0x085AF–0x085BB, 0x07957–0x07999, 0x079D6–0x079E3).

**[P]** There is a four-button test **inside** service mode. Routine 0x14635 clears 0xE57A and establishes test state 1. Routine 0x1469A assigns Power, Source, Volume− and Volume+ to bits 0, 1, 2 and 3. The mask is accumulated by 0x1464B. Reaching `0x0F` finishes the test at 0x1470F–0x14729.

**[U]** No panel chord entering service or Hotel mode was found. Shop has the sequential hold route described above. See chapter 10, entries 0x14523, 0x1596A and 0x174F0, for mode behavior.

## 3. Display hardware and driver

### 3.1 Architecture

**[P]** The H600 display selector is zero. Routine 0x17726 copies a 48-byte function table from ROM 0x03FDC into RAM 0xE6D8. The alternative table at 0x0400C points largely to empty implementations at 0x19051–0x1906B.

The selected table contains twelve four-byte function pointers.

| RAM slot | Target | Function |
|---|---|---|
| 0xE6D8 | 0x17B3B | Initialize display GPIO through 0x07E69 |
| 0xE6DC | 0x17B3F | Empty callback |
| 0xE6E0 | 0x17B40 | Start power-on sequence |
| 0xE6E4 | 0x17B4B | Start power-off sequence |
| 0xE6E8 | 0x17D23 | Synchronous startup through 0x08365 |
| 0xE6EC | 0x17D27 | Shutdown through 0x0838F |
| 0xE6F0 | 0x17B53 | Periodic update through 0x07EE5 |
| 0xE6F4 | 0x17D2B | Immediate update through 0x082D6 |
| 0xE6F8 | 0x17B57 | Submit text to 0x08084 |
| 0xE6FC | 0x17D2F | Select text slot through 0x0835D |
| 0xE700 | 0x17BF0 | Advance startup sequence |
| 0xE704 | 0x17C9F | Advance shutdown sequence |

**[P]** The display data interface is independent of the front-panel I²C controller.

| Signal | Register | Evidence |
|---|---|---|
| Serial clock | P4.1, 0xFFF04 | 0x07F69, 0x07F73, 0x07F86 |
| Serial data | P4.2, 0xFFF04 | 0x07F7C, 0x07F81 |
| Active-low transaction select | P12.0, 0xFFF0C | 0x07F99, 0x07FB9 |
| Additional control | P4.3, 0xFFF04 | 0x07E99, 0x07EAA |
| Additional control | P13.0, 0xFFF0D | 0x07EA5, 0x07EDB |

**[P]** Bytes are shifted least-significant bit first at 0x07F67. Routine 0x07FC7 sends command `40` followed by 30 bitmap bytes, then command `20` followed by character assignments 0 through 5. The ordinary refresh routine 0x082A4 sends the same two packet types.

**[I]** This is a six-position dot-matrix display using downloadable character patterns. The commands, brightness control and staged startup are consistent with a dedicated display controller.

**[U]** The image does not conclusively identify the controller part number or establish whether the emitting technology is VFD or LED.

### 3.2 Font and character handling

**[P]** ROM 0x032BA–0x03539 contains 128 five-byte glyphs. The renderer at 0x081BB iterates over six positions and copies five bytes per character from:

`0x032BA + 5 × character_code`

| Character | Code | Glyph address | Bitmap bytes |
|---|---:|---|---|
| Full block | `1F` | 0x03355 | `7F 7F 7F 7F 7F` |
| Space | `20` | 0x0335A | `00 00 00 00 00` |
| `0` | `30` | 0x033AA | `3E 41 41 41 3E` |
| `A` | `41` | 0x033FF | `7E 11 11 11 7E` |
| `Z` | `5A` | 0x0347C | `61 51 49 45 43` |

**[P]** Before rendering, 0x08018 replaces bytes at or above `0x80` with a space and converts `a`–`z` to uppercase. Lowercase glyphs exist in the font but are normally bypassed by this normalization.

**[I]** The uppercase font uses a 5 × 7 dot pattern. Some lowercase glyphs contain an eighth bit. The physical visibility of that bit is unresolved.

### 3.3 Formatting, slots and scrolling

**[P]** Routine 0x177F4 is the ordinary formatted-display interface. It checks service mode through 0x143BA, clears a 100-byte buffer at 0xE708, formats through 0x1B614 and calls the selected text callback at 0x17838.

**[P]** Routine 0x17851 is the service-oriented counterpart. It bypasses the ordinary service exclusion and requests an immediate refresh at 0x17893. Service mode itself is held in 0xE579 (0x143BA, 0x14548).

**[P]** Routine 0x08084 maintains two records of `0x6E` bytes, starting at 0xD62A and 0xD698. The selected slot is 0xD628. The refresh loop processes both records but transmits only the selected one (0x082D6–0x08317).

| Record offset | Purpose |
|---:|---|
| `+01` | 100-byte text buffer |
| `+65` | Transition enabled |
| `+66` | Scrolling enabled |
| `+67` | Original text length |
| `+68` | Transition frame |
| `+69` | Scroll phase |
| `+6C` | Scroll delay word |

**[P]** Slot 0 carries temporary foreground text. Slot 1 carries the underlying source display. Submitting foreground text selects slot 0 and initially places `0xFFFF` in the foreground timeout at 0xE6CE (0x1783E–0x1784A). Most callers immediately establish a finite display state.

**[P]** With transition mode enabled, seven or more characters trigger scrolling. The driver appends six spaces and initializes the scroll delay to 250 at 0x08100–0x08145. Shorter strings disable scrolling. With transition mode disabled, the driver clears both animation flags at 0x0816F–0x081A9.

**[P]** The first five animated frames apply the 30-byte masks at 0x0353A through 0x035CF by bitwise AND (0x081F8–0x0823B). Afterward 0x08240 advances the text by one character on alternating scroll phases. It stops after the phase counter exceeds twice the original length (0x0825B–0x0829F).

**[I]** The ordinary update path calls 0x082D6 every second eligible 40 ms task pass (0x177DF–0x177E7, 0x17B53, 0x07EE5). This gives approximately 80 ms per update and 160 ms per subsequent character shift. The initial delay also counts down only when 0x08240 runs. Immediate refreshes and special-mode loops can change these timings.

### 3.4 Display states and timeouts

**[P]** RAM 0xE6CC is the display-state ID. Routine 0x17969 returns it. The countdown is 0xE6CE, read by 0x17961.

- 0x178FF sets a default duration of `0x3E` ticks, or 62 × 40 ms = **2.48 s**.
- 0x1792C divides its duration argument by 40 using 0x001C2 and stores the integer result.
- 0x17786 decrements a finite countdown once per eligible pass. `0xFFFF` suppresses countdown. State `0x0A` and service mode bypass this update.
- At expiration, 0x17799–0x177C9 restores the source-specific override, the mute message, or slot 1, then clears the state.

The following are the state assignments found in the display setters and direct writes. Durations are nominal countdown values, excluding scheduling delays and any subsequent overwrite.

| ID | **[P]** Use | Nominal duration | Evidence |
|---:|---|---:|---|
| `00` | Ordinary/background restoration | Variable | 0x177C6, 0x17B14 |
| `01` | Power Link | 4 or 6 s | 0x05BCA, 0x05C0C–0x05C21 |
| `02` | Audio Sync | 2.48 s | 0x0C361–0x0C363 |
| `03` | Smart Volume | 4 s | 0x0C086–0x0C099 |
| `05` | Sound Effect | 3 s, alternate 5.48 s | 0x0BE7B, 0x0BE95 |
| `06` | 3D Sound Plus | 5.20 s | 0x0C20E |
| `07` | Woofer | 2.48 s | 0x0A3AE |
| `08` | Speaker selection | 4 s | 0x09939 |
| `09` | Startup completion | 0.48 s | 0x17970–0x17986 |
| `0A` | Initial/inactive display state | Suspended | 0x1771A, 0x1778D |
| `0E` | Volume | 2.48 s | 0x0A10A, 0x0A2C2 |
| `0F` | Dimmer | 2.48 s | 0x178D4–0x178DB |
| `11` | Mute | 2.48 s, with restoration flag | 0x0A557, 0x17912–0x17923 |
| `13` | Anynet+ | 4 or 6 s | 0x05CC0, 0x05CFB |
| `14` | Protection, update and test messages | Default, often overridden | 0x05A2F, 0x0A7B7, 0x14F7D, 0x16334, 0x18BA0 |
| `15` | Versions and reset diagnostics | 2.48–3.08 s | 0x06043, 0x061DA, 0x062FD |
| `17` | Hotel settings and editor | 2.48 s | 0x15897, 0x15991, 0x15E79 |
| `18` | Shop messages | 2.48 or 5 s | 0x17434, 0x174B3, 0x17521 |
| `19` | Source-mute override pending | Immediate | 0x17AFE–0x17B09 |
| `1B` | AIRTRACK ON | 6 s | 0x05DED |
| `1F` | Input selection label | 1.20 s | 0x094D5 |
| `20` | Seconds counter | 2.48 s | 0x17E81 |
| `21` | Not available | 4 s | 0x17B21 |
| `23` | Tone adjustment, alternate woofer screen | 8 or 4 s, also default | 0x0C9F2–0x0C9FF, 0x03B48, 0x0A3BC |
| `24` | Additional woofer-display variant | 2.48 s | 0x0A3CB |
| `25` | Surround Sound | 5.48 s | 0x0C15B–0x0C16E |
| `26` | Bluetooth POWER | 5 s | 0x07784–0x0778B |
| `27` | General temporary notification | Variable | 0x0651B, 0x08852, 0x14565, 0x179BB |
| `28` | AUX Auto Power Down | 5 s | 0x08693–0x0869A |

**[P]** The mute-restoration flag is 0xE6D2. State `11` sets it and state `0E` clears it. The source override flag and text pointer are 0xE6D3 and 0xE6D4 (0x178FF, 0x1792C, 0x17AE4).

**[U]** No normal caller was found for the alternate state-5 renderer 0x0BE95 or the state-`24` argument variant. Unlisted state numbers have no identified assignment in these setters.

### 3.5 Dimmer and power sequences

**[P]** The normal short-release handler at 0x076E0 reaches 0x07282 and then 0x178E2 on the H600. It toggles RAM 0xE6D6, applies the brightness through 0x17B70 and displays the corresponding label through 0x178C0.

| Dimmer | Driver index | Value |
|---|---:|---:|
| OFF | 2 | `FF` |
| ON | 1 | `20` |
| Shutdown | 0 | `00` |

**[P]** The values come from ROM 0x1BB85, copied to RAM 0xE8EB. Routine 0x07F27 compares the requested value against 0xE8EE and sends `E8`, then `E4` with the new value when a change is needed. The startup sequence selects index 2 at 0x07EB3. The dimmer flag is cleared at 0x17711 and 0x17779.

**[HW]** A long IR transmission that broke into a short press displayed `DIMMER OFF`. This observation does not establish the initial brightness following every startup.

**[P]** The startup animation at 0x17BF0 performs three hardware stages through 0x07E8B. Depending on 0xE774, it plays twelve 30-byte frames at 0x040C4, followed by eight at 0x0422C, or skips directly to the second sequence (0x17B85, 0x17BB2, 0x17C56–0x17C8C). It finishes with `HELLO `.

**[P]** The shutdown state machine starts at 0x17C9F. Its first active stage displays `  OFF   `, loads 1500 into 0xE77A, then displays six spaces and waits another 100 before calling 0x07EBE (0x17CB4–0x17D14). Earlier analysis identified 0x17CB6 as the OFF renderer. That address is the string load inside this state machine.

**[P]** The INIT display sequence at 0x17A5C explicitly submits ` INIT`, `  OK  ` and six spaces in order, refreshing between steps. Blocking delays use arguments 1000 and 1500. The wrapper at 0x17A9C additionally starts and stops the display and delays with argument 2000.

**[I]** These blocking arguments appear to represent milliseconds. The implementation at 0x12FCB uses a busy loop, so the 40 ms scheduler conversion does not apply to them.

## 4. Power-message table

**[P]** ROM 0x1BA88–0x1BA9D is copied to RAM 0xE7EE–0xE803. It contains eleven consecutive little-endian string pointers. The indices below describe table positions, independently of the display-state IDs.

Earlier analysis stopped at entry 8. The additional consumer at 0x05DDC establishes entries 9 and 10.

| Index | Pointer ROM / RAM | String ROM | Exact text | Renderer |
|---:|---|---|---|---|
| 0 | 0x1BA88 / 0xE7EE | 0x03007 | `" POWER LINK OFF"` | 0x05BA7, selector 0 |
| 1 | 0x1BA8A / 0xE7F0 | 0x03017 | `" POWER LINK ON"` | 0x05BA7, selector 1 |
| 2 | 0x1BA8C / 0xE7F2 | 0x03026 | `" NOT AVAILABLE WITH ANYNET+ ON"` | 0x05BA7, selector 2 |
| 3 | 0x1BA8E / 0xE7F4 | 0x03045 | `" ANYNET+ OFF"` | 0x05CA2, simple, 0 |
| 4 | 0x1BA90 / 0xE7F6 | 0x03052 | `" ANYNET+ ON"` | 0x05CA2, simple, 1 |
| 5 | 0x1BA92 / 0xE7F8 | 0x0305E | `" ANYNET+ OFF / POWER LINK ON"` | 0x05CA2, slash, 0 |
| 6 | 0x1BA94 / 0xE7FA | 0x0307B | `" ANYNET+ ON / POWER LINK OFF"` | 0x05CA2, slash, 1 |
| 7 | 0x1BA96 / 0xE7FC | 0x03098 | `" ANYNET+ OFF : POWER LINK ON"` | 0x05CA2, colon, 0 |
| 8 | 0x1BA98 / 0xE7FE | 0x030B5 | `" ANYNET+ ON : POWER LINK OFF"` | 0x05CA2, colon, 1 |
| 9 | 0x1BA9A / 0xE800 | 0x030D2 | `" AIRTRACK ON DISABLE"` | 0x05DD5, selector 0 |
| 10 | 0x1BA9C / 0xE802 | 0x030E7 | `" AIRTRACK ON ENABLE"` | 0x05DD5, selector 1 |

**[P]** Power Link selection occurs at 0x05BD2–0x05C21. The Anynet+ renderer selects its three subtables at 0x05CAF, 0x05CD6 and 0x05CEA. Its callers are 0x05D38, 0x05DA4 and 0x05DC4. Model index 4 fails the combined-style test at 0x05D6D–0x05D72.

**[P]** The AIRTRACK handler 0x05E26 checks state `1B`, toggles pending byte 0xE7E9 on a repeated adjustment and branches to 0x05DD5 at 0x05E52. The associated committed byte is 0xD498 (0x05DF7).

**[U]** No incoming call or branch to 0x05E26 was found. The two strings have a verified renderer but no established user-accessible entry. See chapter 07, entries 0x05BD2 and 0x05D3E, for power-setting behavior.

## 5. Version screens

**[P]** Routine 0x05FD7 starts the version sequence by setting 0xD4AA to 1. Routine 0x05FE1 advances it through seven stages. RAM 0xD4BA holds the inter-screen delay. The service INIT branch sets 0xEAD9 at 0x14974 before starting the sequence at 0x14977.

| Screen | Exact ROM format | Data source and display site |
|---|---|---|
| M, ordinary | 0x03103 `"M%s"` | 0x030FB `" 1005.1"` at 0x0601C–0x06027 |
| M, INIT | 0x03107 `"M %s"` | RAM 0xE807, initialized from 0x1BAA1 `"05.1"`, at 0x0602F–0x06039 |
| D, ordinary | 0x0310C `"D %s"` | 0x0AA3E returns 0xD87D, displayed at 0x06091 |
| D, INIT | 0x03111 `"D %s"` | 0x0AA42 selects the shortened version, displayed at 0x060A5 |
| D failure | 0x03116 `"D ERR"` | Failed version-availability check at 0x06077–0x060B3 |
| H | 0x0311C `"H %04d"` | 0x0CCAA, displayed at 0x060F2 |
| W | 0x03123 `"W%s"` | Disabled feature path at 0x0612A–0x06139 |
| R | 0x03127 `"R %s"` | Disabled feature path at 0x06171–0x06187 |
| T | 0x0312C `"T %s"` | 0x15F00, displayed at 0x061D0 |

### M — MICOM firmware

**[P]** The ordinary version is the literal ` 1005.1`. A second copy begins at ROM 0x1BA9E, RAM 0xE804. The INIT path uses a pointer three bytes into this copy, producing `M 05.1`. The choice is made through 0x148F9 at 0x06015.

### D — MAIN firmware

**[P]** The MAIN reply handler 0x0AA69 accepts a length-prefixed version field, limits the copy to nine bytes and stores it at 0xD87D. It sets availability flag 0xD887 at 0x0AAC3. The receive dispatcher reaches it at 0x0AD4F.

Routine 0x0AACD returns availability or requests the version through 0x0A9C2 with command `DA`. The shortened accessor 0x0AA42 scans for a decimal point. If it occurs at index 4 or later, the returned pointer begins two characters before it.

**[I]** For MAIN version `1004.0`, these paths would produce `D 1004.0` and `D 04.0`. The individual unit's returned bytes were not captured. See chapter 09, entry 0x0AC9B.

### H — HDMI controller

**[P]** The chain 0x0CCAA → 0x0CD5E → 0x0D2EB reads one byte from device `C8`, register `04`. The screen uses unsigned-range byte data with decimal format `%04d`.

The read wrapper clears its destination at 0x02680. Early transaction failure can therefore leave a zero that 0x0D301–0x0D305 returns as data. A receive-byte clock timeout can instead supply 1 at 0x024D6, stored at 0x026E3.

**[HW]** The observed unit consistently displayed `H 0000` after INIT.

**[U]** That value does not distinguish a genuine zero register value from an early failed read. See chapter 08, entry 0x0266D.

### W and R

**[P]** Both paths require 0x06EE3 to return 1. That routine unconditionally returns zero. Both dormant formatters also receive a zero string pointer (0x06131, 0x0617F).

**[I]** The additional TX/RX report templates at 0x03B99 and 0x03BA9 suggest wireless-component versions. No working H600 data source was established.

### T — front-panel firmware

**[P]** Routine 0x15F00 initializes RAM 0xE61E with ROM 0x03EBC `"0000"`. After a successful read it splits 0xE61B into high and low nibbles and formats them using 0x03EC1 `"00%d%d"`.

**[P]** A returned byte `02` produces `T 0002`. A returned zero and two unsuccessful read attempts can both produce `T 0000`. There is no comparison against an expected healthy version in this routine.

**[HW]** The observed version sequence showed `T 0002` three times.

### Sequence timing and other diagnostics

**[P]** The actual stage delays are independent of the foreground-display timeouts.

| After screen | Delay argument | Evidence |
|---|---:|---|
| M | 2800 | 0x0605D |
| D | 2800 | 0x060C5 |
| H, when displayed | 2000 | 0x06104 |
| W and R, when skipped | 10 each | 0x06157, 0x061A5 |
| T | 3000 | 0x061E2 |

**[I]** Using 40 ms decrements gives 2.8 s, 2.8 s, 2 s, one eligible pass per skipped stage and 3 s. The INIT sequence clears its flag and requests standby at 0x0620E–0x0621C.

**[P]** Additional diagnostic formats are:

| ROM | Exact text | Meaning |
|---|---|---|
| 0x03131 | `"RE %d"` | Saved reset-register byte 0xD493, sampled from 0xFFFA8 at 0x062DE and displayed at 0x062F7 |
| 0x03137 | `"PO %d"` | Shutdown reason 0xD494, written at 0x05806 and displayed at 0x06317 |
| 0x0313D | `"%s"` | Six decimal digits constructed from counter 0xE810 by 0x0648C |
| 0x03C83 | `"V %d.%d%d"` | ADC channel 1 reading scaled by 310 and 31 at 0x1488D–0x148EB |

**[I]** The V screen is a voltage-style measurement. Its physical test point and calibration are unresolved. The six-digit counter increments during the automatic cycling path at 0x06459.

## 6. ROM string catalogue

**[P]** A scan of the 131,072-byte image found 358 maximal NUL-terminated printable ASCII runs of at least three characters. This count includes instructions, font patterns, animation data, pointer bytes and library signatures. The catalogue below also includes referenced one- and two-character strings, embedded strings and non-ASCII display-test patterns.

The power and version strings in sections 4 and 5 form part of the catalogue. Quotation marks delimit the stored text and are not part of it. Spaces inside the quotes are significant. Addresses in a row correspond to the strings in the same order.

**[P]** Unless otherwise tagged, the following entries have verified string data and a direct or table-mediated consumer. A consumer identifies firmware support. It does not establish that every variant is reachable on the H600.

### 6.1 Power, brightness, protection and general messages

| ROM | Exact text | Display routine |
|---|---|---|
| 0x03000 | `"PROT! "` | 0x05A0C, display call 0x05A29 |
| 0x03292, 0x032A6 | `"BLUETOOTH POWER OFF"` / `"BLUETOOTH POWER ON"` | 0x0774B, table 0x1BAE6 / 0xE84C |
| 0x0367A, 0x0368F | `" AUTO POWER DOWN OFF"` / `" AUTO POWER DOWN ON"` | 0x08661, table 0x1BB8C / 0xE8F2 |
| 0x0403C | `" MUTE"` | Restoration at 0x177B3 |
| 0x04042, 0x0404D | `"DIMMER OFF"` / `"DIMMER ON"` | 0x178C0, table 0x1BDB6 / 0xEB1C |
| 0x04057, 0x0405E | `"USB OK"` / `"USB NG"` | 0x17999 |
| 0x04065, 0x0406C | `"ID SET"` / `"      "` | 0x179C4, **[U]** disabled gate at 0x07714 |
| 0x04073, 0x04077 | `"OFF"` / `"ON"` | 0x179F4, table 0x1BDBA / 0xEB20 |
| 0x0407A | `" BLUETOOTH POWER %s"` | 0x179F4 |
| 0x0408E | `"      "` | 0x17A18 |
| 0x04095, 0x0409A | `"DONE"` / `"      "` | 0x17A2C |
| 0x040A1, 0x040A7, 0x040AE | `" INIT"` / `"  OK  "` / `"      "` | 0x17A5C |
| 0x040B5 | `"NOT AVAILABLE"` | 0x17B21 |
| 0x043B2 | `"HELLO "` | 0x17BB2 |
| 0x043B9, 0x043C2 | `"  OFF   "` / `"      "` | 0x17C9F |
| 0x043CA | `"%02d SEC"` | 0x17E47, **[U]** enabling path unresolved |

**[P]** The seconds counter increments 0xE792, reloads its timer with 1000, and requests shutdown when the counter reaches 11 (0x17E59–0x17E84). Its enabling byte 0xEB24 starts at zero from ROM 0x1BDBE.

### 6.2 Sources and speaker routing

**[P]** Source descriptors contain a primary label at offset `+30` and an alternate label at `+34`. The generic selection path 0x094EE / 0x09529 sends the primary text to 0x094D5. Routine 0x17AE4 stores the alternate pointer for restoration by 0x17786. See chapter 05, entry 0x09357.

| ROM | Exact text | Consumer |
|---|---|---|
| 0x035D0 | `"TV ARC"` | 0x083A4, 0x083E6, descriptor 0x035DE |
| 0x035D7 | `"S MUTE"` | 0x035DE + `34`, generic override |
| 0x03616 | `"S MUTE"` | 0x083A4 |
| 0x0361D, 0x03629 | `"AVR SPEAKER"` / `"TV SPEAKER"` | 0x08453 |
| 0x03634 | `" AUX  "` | 0x0852C, descriptor 0x03642 |
| 0x0363B | `"ERROR"` | 0x03642 + `34`, generic override |
| 0x036A4 | `"  BT  "` | 0x08750, descriptor 0x036B2 |
| 0x036AB | `"ERROR"` | 0x036B2 + `34`, generic override |
| 0x03766 | `" D.IN "` | 0x08AE6, 0x08B28, descriptor 0x03774 |
| 0x0376D | `"S MUTE"` | 0x03774 + `34`, generic override |
| 0x037AC | `"S MUTE"` | 0x08AE6 |
| 0x037B3, 0x037BF | `"AVR SPEAKER"` / `"TV SPEAKER"` | 0x08BBD |
| 0x037CA | `" HDMI "` | 0x08C41, 0x08C83, descriptor 0x037D8 |
| 0x037D1 | `"TV SPK"` | 0x037D8 + `34`, generic override |
| 0x03810 | `"TV SPK"` | 0x08C41 |
| 0x03817, 0x03823 | `"AVR SPEAKER"` / `"TV SPEAKER"` | 0x08CE9 |
| 0x0382E | `" USB  "` | 0x08DAD, 0x08FA4, descriptor 0x0383C |
| 0x03835 | `"ERROR"` | 0x0383C + `34`, generic override |
| 0x038F6 | `"      "` | 0x08427, 0x08573, 0x087D2, 0x08B6A, 0x08CBD, 0x08DE4, 0x152AC |
| 0x038FD, 0x03909 | `"AVR SPEAKER"` / `"TV SPEAKER"` | 0x09939, table 0x1BCD8 / 0xEA3E |
| 0x03D6C | `"  TV  "` | Descriptor 0x03D7A + `30` |
| 0x03D73 | `"ERROR"` | 0x03D7A + `34`, generic override |

The descriptor-based strings have indirect callers even where an immediate-address search finds none.

### 6.3 Bluetooth and TV SoundConnect

**[P]** The BT status table starts at ROM 0x1BB92, RAM 0xE8F8. The TV status table starts at ROM 0x1BD7A, RAM 0xEAE0. Their renderers index the tables using 0xD7AC and 0xE5D1 respectively.

| ROM | Exact text | Display routine |
|---|---|---|
| 0x036FC | `"BT INIT"` | 0x08815, call at 0x0884C |
| 0x03704 | `" WAIT "` | 0x088BA, index 0 |
| 0x0370B | `"BT READY"` | 0x088BA, index 1 |
| 0x03714 | `"BT CONNECTED"` | 0x088BA, index 2 |
| 0x03721 | `"BT DISCONNECTED"` | 0x088BA, index 3 |
| 0x0373A, 0x03741 | `" WAIT "` / `"  BT  "` | 0x0899F |
| 0x03DB2 | `"     TV SOUNDCONNECT"` | 0x1521F |
| 0x03DC7 | `"BT TST"` | 0x1521F |
| 0x03DCE | `"TV WAIT"` | 0x152F7, index 0 |
| 0x03DD6 | `"TV READY"` | 0x152F7, index 1 |
| 0x03DDF | `"SEARCH"` | 0x152F7, index 2 |
| 0x03DE6 | `"TV REQUEST"` | 0x152F7, index 3 |
| 0x03DF1 | `"TV CANCEL"` | 0x152F7, index 4 |
| 0x03DFB | `"TV CONNECTED"` | 0x152F7, index 5 |
| 0x03E08 | `"TV DISCONNECTED"` | 0x152F7, index 6 |
| 0x03E18 | `"  TV RECONNECT"` | 0x152F7, index 7 |
| 0x03E38, 0x03E3F | `"  TV  "` / `"  TV  "` | 0x154C0, calls at 0x1557A and 0x155A3 |

**[P]** The BT status durations at 0x03732 are 1000, 3000, 4000 and 4500. The TV duration table at 0x03E28 contains 3000, 3000, 3000, 3000, 3000, 3500, 4200 and 4500. The renderers load these values at 0x088D4 and 0x15311.

**[P]** Additional text is supplied at runtime. The BT name routine 0x08957 prefixes two spaces and copies up to 17 bytes into 0xD7B2. The TV routine 0x1547C copies up to 15 bytes into 0xE5DC. These strings reach 0x177F4 at 0x0897A and 0x15497. See chapter 09, entries 0x08A2E and 0x1560A.

### 6.4 USB playback

| ROM | Exact text | **[P]** Display routine |
|---|---|---|
| 0x03874 | `" REPEAT OFF"` | 0x08E03, index 0 |
| 0x03880 | `" REPEAT FILE"` | 0x08E03, index 1 |
| 0x0388D | `" REPEAT ALL"` | 0x08E03, index 2 |
| 0x03899 | `" REPEAT RANDOM"` | 0x08E03, index 3 |
| 0x038A8, 0x038AF | `" STOP "` / `" PAUSE "` | 0x08F46 |
| 0x038B7 | `"NO USB"` | 0x08FA4 |
| 0x038BE | `" READ "` | 0x08FA4 |
| 0x038C5 | `"NODATA"` | 0x08FA4 |
| 0x038CC | `"ERROR "` | 0x08FA4 |
| 0x038D3 | `" ERROR TRACK"` | 0x08FA4 |
| 0x038E0 | `" %02d:%02d"` | 0x090D0, minutes below 100 |
| 0x038EB | `"%02d:%02d"` | 0x090D0, minutes at or above 100 |

**[P]** Repeat pointers reside at ROM 0x1BB9A, RAM 0xE900. The repeat screen loads a 3000-unit source timer at 0x08E19. Playback time is formatted into 0xD7EB and displayed at 0x08F9C. The minute field is capped at 999 at 0x0910D.

**[P]** Runtime track text occupies 0xD7F6. Routine 0x09074 copies up to 39 bytes and sends it to the source slot at 0x090AA. Routine 0x09248 can submit the same text to the foreground slot.

### 6.5 Audio settings

| ROM | Exact text | **[P]** Display routine |
|---|---|---|
| 0x03914, 0x0391B, 0x03922 | `"VOLMIN"` / `"VOLMAX"` / `"VOL %.2d"` | 0x0A0AF |
| 0x0392B, 0x03931 | `"SW  0"` / `"SW %+d"` | 0x0A35D |
| 0x03938 | `" MUTE"` | 0x0A54A |
| 0x03A22, 0x03A2B, 0x03A31 | `"STANDARD"` / `"MUSIC"` / `" VOICE"` | 0x0BEDE, 0x0C009 → 0x0BE7B |
| 0x03A38, 0x03A3F | `"SPORTS"` / `"CINEMA"` | Same |
| 0x03A46, 0x03A4F, 0x03A55 | `"STANDART"` / `"MUSIC"` / `"MOVIE"` | 0x0BF2E → 0x0BE7B |
| 0x03A5B, 0x03A67 | `"CLEAR VOICE"` / `"AMPLIFY"` | Same |
| 0x03A6F, 0x03A81 | `" SMART VOLUME OFF"` / `" SMART VOLUME ON"` | 0x0C0C9, 0x0C108 → 0x0C086 |
| 0x03A92, 0x03AA7, 0x03ABA | `" SURROUND SOUND AUTO"` / `" SURROUND SOUND ON"` / `" SURROUND SOUND OFF"` | 0x0C175, 0x0C1C4 → 0x0C15B |
| 0x03ACE, 0x03AE1, 0x03AF6 | `" 3D SOUND PLUS OFF"` / `" 3D SOUND PLUS MUSIC"` / `" 3D SOUND PLUS MOVIE"` | 0x0C228 → 0x0C20E |
| 0x03B0B, 0x03B12, 0x03B1A | `"  0 MS"` / `" %2u MS"` / `"%3u MS"` | 0x0C305 |
| 0x03B21, 0x03B29, 0x03B31 | `"TREBLE "` / `"MIDDLE "` / `"BASS  "` | 0x0C94F, full labels |
| 0x03B38, 0x03B3D, 0x03B42 | `"TREB"` / `"MID "` / `"BASS"` | 0x0C94F, short labels |
| 0x03B4C, 0x03B51 | `"%s 0"` / `"%s%+d"` | 0x0C94F |
| 0x03B57, 0x03B5D | `"SW  0"` / `"SW %+d"` | 0x0C94F |

**[P]** The six consecutive pointer groups are:

| Group | ROM | RAM |
|---|---|---|
| Sound Effect | 0x1BCF4 | 0xEA5A |
| Alternate presets | 0x1BCFE | 0xEA64 |
| Smart Volume | 0x1BD08 | 0xEA6E |
| Surround | 0x1BD0C | 0xEA72 |
| 3D Sound Plus | 0x1BD12 | 0xEA78 |
| Tone labels, both lengths | 0x1BD18 | 0xEA7E |

**[P]** `STANDART` is the actual alternate spelling. The alternate preset route is called from 0x15AF9. The H600's normal Surround key selects 0x0C175 instead of the 3D implementation through 0x07155–0x07171. The normal tone selector skips Middle at 0x0CA58–0x0CA61. See chapter 06, entry 0x0CA42.

### 6.6 Firmware updates and errors

| ROM | Exact text | **[P]** Consumer |
|---|---|---|
| 0x0393E | `"UPDATE"` | 0x0A7C1 → 0x0A7A4 |
| 0x03945 | `"D 00%%"` | 0x0A817 |
| 0x0394C | `" READING_FILE_FROM_DISC"` | 0x0A824 |
| 0x03964 | `" ERASING_FLASH"` | 0x0A831 |
| 0x03973 | `" WRITE_FILE_TO_FLASH"` | 0x0A83E |
| 0x03988 | `" DONE"` | 0x0A856 → 0x058C9 |
| 0x0398E | `" FILE INVALID"` | 0x0A864 |
| 0x0399C | `" READ_ERROR"` | 0x0A876 |
| 0x039A8 | `" ERASE_ERROR"` | 0x0A882 |
| 0x039B5 | `" WRITE_ERROR"` | 0x0A88E |
| 0x039C2 | `" FLASH_UPDATE_FAILED"` | 0x0A89A |
| 0x039D7 | `"D %.2d%%"` | 0x0A8AE–0x0A8B4 |
| 0x039E0 | `"M UPD"` | 0x0A8D0 |
| 0x03D56 | `"H 00%%"` | 0x14F87 → 0x14F6A |
| 0x03D5D | `"H %.2d%%"` | 0x15081–0x15087 |
| 0x03D66 | `" DONE"` | 0x150CB → 0x058C9 |
| 0x03EC8 | `"T 00%%"` | 0x1633E → 0x16321 |
| 0x03ECF | `"T %.2d%%"` | 0x16433–0x16439 |
| 0x03ED8 | `" DONE"` | 0x16476 → 0x058C9 |

**[P]** The D messages share the dispatcher 0x0A7C1. Its status field selects the stage or error, while the progress branch reads the next payload byte at 0x0A8A6. The doubled percent signs are stored format syntax.

### 6.7 Service and test displays

The principal renderer in this group is 0x17851. See chapter 10, entries 0x14523 and 0x148FF, for service operations.

| ROM | Exact text | **[P]** Consumer |
|---|---|---|
| 0x03BE4, 0x03BEB | `"VOLMAX"` / `"VOL 25"` | 0x14444 |
| 0x03BF2, 0x03BF9 | `"VOLMAX"` / `"VOL 15"` | 0x1448B |
| 0x03C00, 0x03C06 | `"BT OK"` / `"BT NG"` | 0x144D1 |
| 0x03C0C, 0x03C13 | `"TEST  "` / `"TEST  "` | 0x14523 |
| 0x03C1A | `"T  OFF"` | 0x14552 |
| 0x03C21 | `"\x1F\x1F\x1F\x1F\x1F\x1F"` | 0x145F7, six full blocks |
| 0x03C28 | `"      "` | 0x14616 |
| 0x03C2F, 0x03C32 | `"%s"` / `"%s"` | 0x145F7, 0x14616 |
| 0x03C35 | `" TEST "` | 0x14635 |
| 0x03C44, 0x03C4B | `" D.IN "` / `" VOL  "` | 0x1469A |
| 0x03C52, 0x03C59 | `" USB  "` / `" AUX  "` | 0x1469A |
| 0x03C60 | `"TV ARC"` | 0x14824 |
| 0x03C67 | `"BTTEST"` | 0x14836 |
| 0x03C6E | `"USBTST"` | 0x14856 |
| 0x03C75, 0x03C7C | `"USB OK"` / `"USB NG"` | 0x14866 |
| 0x03C83 | `"V %d.%d%d"` | 0x1488D |
| 0x03C8D | `"REGION"` | 0x14994 |
| 0x03C94 | `"FIX CH"` | 0x149E4 |
| 0x03C9B, 0x03CA2 | `"VOL 25"` / `"VOL 15"` | 0x149F2, 0x14A10 |
| 0x03CA9, 0x03CB0 | `"8HR NO"` / `"PEQOFF"` | 0x14A34, 0x14A46 |
| 0x03CB7 | `"SET OK"` | 0x14A69, **[U]** no traced incoming code reference |
| 0x03CBE | `"WRONG "` | 0x14A8B |
| 0x03CC5, 0x03CC8 | `"%d"` / `"%d%d"` | 0x14ACC |
| 0x03CCD | `"U TEST"` | 0x14B40 |
| 0x03CD4 | `" \x1F\x1F\x1F\x1F "` | 0x14B53, four full blocks |
| 0x03CDB | `"      "` | 0x14B53 |
| 0x03CE2 | `"CHECK"` | 0x14B8F |
| 0x03CE8, 0x03CED, 0x03CF2 | `"AUX."` / `"DIN."` / `"ARC."` | 0x14BCB, appended to results |
| 0x03CF7, 0x03CFD, 0x03D02 | `"HDMI."` / `"USB."` / `"BT."` | 0x14BCB, appended to results |
| 0x03D06 | `"OK"` | 0x14CB1 |
| 0x03D0E | `"NG:"` | 0x14CB1 |
| 0x03D4A, 0x03D4C | `"("` / `")"` | 0x14D51, 0x14D67 |
| 0x03D4E | `"TSTFIN"` | 0x14D9C |
| 0x04FFA, 0x04FFF, 0x05004 | `"WO L"` / `"TW L"` / `"MI L"` | 0x18BAA → 0x18B8D |
| 0x05009, 0x0500E, 0x05013 | `"WO R"` / `"TW R"` / `"MI R"` | Same |

**[P]** The failure report combines the `NG:` prefix, a decimal failure count and the parenthesized result buffer at 0xE536 (0x14D0E–0x14D78). The loop at 0x14D7E–0x14D96 explicitly refreshes it forty times with delay argument 120.

**[I]** The final six labels identify left/right woofer, tweeter and midrange channel-test stages. The code changes channel masks at 0x18C0E–0x18CB4, but the acoustic assignment was not independently measured.

### 6.8 Model and region strings

**[P]** Model pointers start at ROM 0x1BABA, RAM 0xE820. Routine 0x06E38 selects the full name. Service code at 0x149B3–0x149BF advances the pointer by three characters, displaying the suffix without `HW-`.

| Index | ROM | Exact text |
|---:|---|---|
| 0 | 0x03140 | `"HW-H350"` |
| 1 | 0x03148 | `"HW-H355"` |
| 2 | 0x03150 | `"HW-H450"` |
| 3 | 0x03158 | `"HW-H550"` |
| 4 | 0x03160 | `"HW-H600"` |
| 5 | 0x03168 | `"HW-HM60"` |
| 6 | 0x03170 | `"HW-H530"` |
| 7 | 0x03178 | `"HW-H570"` |
| 8 | 0x03180 | `"HW-H500"` |
| 9 | 0x03188 | `"HW-H7500"` |
| 10 | 0x03191 | `"HW-H430"` |

**[P]** Two independent region pointer tables start at 0x1BAD0 / 0xE836 and 0x1BAD8 / 0xE83E. The getter 0x06E6A serves the setting response at 0x14AAA. The getter 0x06E90 serves the query at 0x149A3.

| Stored region | First ROM | Second ROM | Exact text |
|---:|---|---|---|
| 0 | 0x03199 | 0x031B0 | `"NONE"` |
| 1 | 0x031AA | 0x031C1 | `"WORLD"` |
| 2 | 0x0319E | 0x031B5 | `"CHINA"` |
| 3 | 0x031A4 | 0x031BB | `"KOREA"` |

### 6.9 Hotel displays

| ROM | Exact text | **[P]** Consumer |
|---|---|---|
| 0x03E64, 0x03E6A | `"00000"` / `"%s"` | 0x156CF initializes 0xE5FA |
| 0x03E6D, 0x03E72 | `"0000"` / `"%s"` | 0x156CF initializes 0xE5FF |
| 0x03E75, 0x03E7E | `"VM  %.2d"` / `"VM  %.2d"` | 0x1587D, 0x1589E |
| 0x03E87, 0x03E90 | `"VI  %.2d"` / `"VI  %.2d"` | 0x15929, 0x1594A |
| 0x03E99 | `"HOTEL"` | 0x1596A |
| 0x03E9F | `"SET OK"` | 0x159C4 |
| 0x03EA6 | `"SET NO"` | 0x15A58 |
| 0x03EAD, 0x03EB0 | `"%s"` / `"%s"` | 0x15B56, 0x15BF8 |
| 0x03EB3, 0x03EB6 | `"%s"` / `"%s"` | 0x15CE2 |
| 0x03EB9 | `"%s"` | 0x15E01, blinking editor |

**[P]** The editor constructs additional six-character strings dynamically. It prefixes the five-character field with `R` at 0x15CF5 and the four-character field with `P ` at 0x15D34–0x15D38. Routine 0x15E01 blanks the selected character on alternate updates.

**[I]** VM and VI denote maximum and initial volume. See chapter 10, entry 0x1596A.

### 6.10 Shop and demonstration displays

| ROM | Exact text | **[P]** Consumer |
|---|---|---|
| 0x03EE8 | `"SHOP DISPLAY MODE"` | 0x17411, profile 1 |
| 0x03EFA | `"SHOP2 DISPLAY MODE"` | 0x17411, profile 2 |
| 0x03F0D | `"SHOP3 DISPLAY MODE"` | 0x17411, profile 3 |
| 0x03F20 | `"SHOP4 DISPLAY MODE"` | 0x17411, profile 4 |
| 0x03F33 | `"SHOP5 DISPLAY MODE"` | 0x17411, profile 5 |
| 0x03F46 | `"%s"` | 0x17411 |
| 0x03F49, 0x03F58 | `" SHOP MODE SET"` / `"%s"` | 0x1746F |
| 0x03F5B | `"PRSKEY"` | 0x174CF |
| 0x03F62, 0x03F68, 0x03F6F | `" SHOP"` / `" SHOP2"` / `" SHOP3"` | 0x174F0 |
| 0x03F76, 0x03F7D | `" SHOP4"` / `" SHOP5"` | 0x174F0 |
| 0x03F84 | `" SHOP OFF"` | 0x17548 |
| 0x03F8E, 0x03F91 | `"%s"` / `"%s"` | 0x17515, 0x17557 |
| 0x03F94 | `"SET NG"` | 0x1758A, result index 0 |
| 0x03F9B, 0x03FA5 | `"  SHOP ON"` / `"  SHOP2 ON"` | 0x1758A |
| 0x03FB0, 0x03FBB, 0x03FC6 | `"  SHOP3 ON"` / `"  SHOP4 ON"` / `"  SHOP5 ON"` | 0x1758A |
| 0x03FD1 | `"%s"` | 0x175F3 |
| 0x03FD4 | `"SET NG"` | 0x17626, **[U]** no traced incoming code reference |

**[P]** The three pointer groups are 0x1BD92 / 0xEAF8, 0x1BD9E / 0xEB04 and 0x1BDAA / 0xEB10. The first Shop string starts at 0x03EE8, despite a printable-byte scan crossing into it from preceding numerical data.

**[P]** Some Shop messages use explicit moving string pointers. The loops at 0x1749C–0x174C2, 0x1754F–0x17572 and 0x175EB–0x17611 increment the pointer after each display call, independently of the normal scrolling implementation.

### 6.11 Other printable strings and non-display consumers

The following complete the relevant text inventory. They are useful when distinguishing diagnostic protocol payloads from actual front-panel messages.

| ROM | Exact text or construction | **[P]** Consumer |
|---|---|---|
| 0x03220 | `" 1005.1"` | 0x06EB6 |
| 0x03228 | `"HMS-H600WWM-%s"` | 0x06EB6, report calls 0x139D4 and 0x14054 |
| 0x036EA | Six `"00"` fields joined by `":"` | 0x086AB, initializes 0xD79A |
| 0x03748 | `"%02X:%02X:%02X:%02X:%02X:%02X"` | 0x089FC |
| 0x039E6 | `"0000"` | 0x0AA69, version fallback |
| 0x039EB | `"%02X;%02X;%02X;%02X;%02X;%02X"` | 0x0AB63 |
| 0x03A09 | Six `"00"` fields joined by `";"` | 0x0B14A, initializes 0xD888 |
| 0x03A1B | `"00000"` | 0x0B14A, initializes 0xD87D |
| 0x03B64, 0x03BB9 | `"ZA"` / `"ZA"` | 0x13943, 0x13FBF |
| 0x03B67, 0x03BBC | `"HMS-H550WWB-"` / `"HMS-H550WWB-"` | 0x13985, 0x13FFE |
| 0x03B74, 0x03BDF | `"B/01"` / `"B/01"` | 0x13A0C, 0x140BD |
| 0x03B79 | `"HMS-H550WWT-%s"` | 0x13A85 |
| 0x03B88 | `"HMS-H550WWH-%04d"` | 0x13AC3 |
| 0x03B99 | `"HMS-H550WWTX-%s"` | 0x13AFC |
| 0x03BA9 | `"HMS-H550WWRX-%s"` | 0x13B35 |
| 0x03BC9 | `"HMS-H550WWB-XXXX"` | 0x14020 |
| 0x03BDA | `"None"` | 0x14089 |
| 0x03E46 | `"%02X;%02X;%02X;%02X;%02X;%02X"` | 0x155D8 |
| 0x03EBC, 0x03EC1 | `"0000"` / `"00%d%d"` | 0x15F00, T version construction |
| 0x1BA9E | `" 1005.1"` | Initialized RAM 0xE804, suffix used at 0x0602F |

**[P]** The H550-prefixed templates are present in the H600 image. The report-building path sends constructed buffers through 0x13283, for example at 0x13B59. No direct front-panel renderer was found for those full identifiers.

**[P]** Two library signatures, `"ERL78T01R110GV110"` at 0x19E0A and `"DRL78T01R110GV110"` at 0x1ABC4, have no identified display caller.

**[P]** Examples of rejected scan results include the printable tail of the IR index table at 0x03278, glyph data beginning at 0x033AA and 0x0347C, animation fragments at 0x042CB–0x04316 and pointer-table fragments at 0x1BD97 and 0x1BDB5. Their surrounding structures and consumers establish their non-text roles (0x07017, 0x081BB, 0x17BB2, 0x17411, 0x1758A).

## Open questions

- **[U]** The display controller's exact part number, emitting technology, supply arrangement and P4.3/P13.0 electrical functions remain unidentified. The serial protocol and six-position bitmap layout are established at 0x07E69–0x08017.
- **[U]** The physical meaning of panel reply byte 3 and the selector-2 commands remains unresolved (0x0277E, 0x15F8C, 0x15FD8).
- **[U]** No user-accessible AIRTRACK entry, simultaneous panel service chord or simultaneous Hotel chord was established (0x05E26, 0x070C0, 0x078FE). The standby Volume− Shop path is independently established.
- **[U]** The unused display-state numbers, alternate woofer state `24`, dormant W/R version screens and unreferenced test-message routines may reflect shared firmware variants.
- **[U]** Scroll speeds, hold durations and brightness levels are derived from code. They were not measured on the physical panel. The only hardware observations used here are those explicitly marked **[HW]**.

## Verification anchors (CLAIMS)

```claims
BYTES 031e8 01 00 01 00 00 01 07 00
BYTES 03282 00 00 01 01 08 02 09 03 00 03 01 02 08 01 09 00
BYTES 1bd8a 00 53 52 51 50 04
BYTES 160ba 61 f8
BYTES 15fec 61 f8
BYTES 03fdc 3b 7b 01 00 3f 7b 01 00 40 7b 01 00 4b 7b 01 00
BYTES 033ff 7e 11 11 11 7e
BYTES 1bb85 00 20 ff
BYTES 1ba88 07 30 17 30 26 30 45 30 52 30 5e 30 7b 30 98 30
BYTES 1ba98 b5 30 d2 30 e7 30
BYTES 1ba9e 20 31 30 30 35 2e 31 00
BYTES 03c21 1f 1f 1f 1f 1f 1f 00
INS 02796 or A, #0x1
INS 02a61 set1 [0xfff07].5
INS 02a86 bf [0xfff07].4, $0x2a9d
INS 15f47 mov A, [0xe61b]
INS 15f75 addw AX, #0xeaf1
INS 15f9f cmp [0xe615], #0xaa
INS 16075 mov X, [0xe61a]
INS 160bf mov A, [0xe61c]
INS 070d2 addw AX, #0x328a
INS 07a38 cmp [0xe850], #0x5
INS 075f2 movw AX, #0x29a
INS 07f73 clr1 [0xfff04].1
INS 07f7c set1 [0xfff04].2
INS 07f99 clr1 [0xfff0c].0
INS 081c4 cmp A, #0x6
INS 081de addw AX, #0x32ba
INS 08100 cmp A, #0x7
INS 08142 movw AX, #0xfa
INS 0820c addw AX, #0x353a
INS 17901 movw AX, #0x3e
INS 17933 mov C, #0x28
INS 178ec mov [0xe6d6], A
INS 05ddc movw AX, [BC+0xe800]
INS 0602f movw HL, #0xe807
XREF 06f92 15eb0
XREF 16066 02778
XREF 07682 07145
XREF 076da 07104
XREF 0798d 077c8
XREF 077ee 174f0
XREF 176c3 1758a
XREF 17b67 08084
XREF 17aa0 17a5c
XREF 061c5 15f00
STR 030d2 " AIRTRACK ON DISABLE"
STR 030e7 " AIRTRACK ON ENABLE"
STR 03ec1 "00%d%d"
STR 03ee8 "SHOP DISPLAY MODE"
```
