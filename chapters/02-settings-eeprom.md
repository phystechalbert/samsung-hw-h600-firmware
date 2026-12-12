# 02. Settings image and EEPROM emulation

## Summary

- **[P]** The MICOM maintains a 90-byte logical settings image at RAM `0xD52A–0xD583`. Its validity signature is `0C 22` at offsets `0x58–0x59` (`0x06C81`, `0x06CE5`).
- **[P]** The image is stored in internal data flash as EEPROM-emulation record `0x6A`. The library actually transfers **128 bytes**, including 38 bytes beyond the logical image (`0x0BD8A`, `0x19090`, `0x1A067`).
- **[P]** Normal updates become eligible for writing on the next execution of the 40 ms settings task. Several operations explicitly flush immediately (`0x06C6F`, `0x06D26`).
- **[P]** Power Link is offset `0x00`, AIRTRACK ON is `0x01`, and Anynet+ is `0x02`. Earlier analysis incorrectly assigned Anynet+ to `0x01` (`0x05384–0x0539D`, `0x05C3E`).
- **[P]** INIT restores volume 20, D.IN, region WORLD, Hotel and Shop disabled, Power Link off, Anynet+ on and Bluetooth POWER off (`0x05445`).
- **[P]** Service codes `00` and `51` additionally request Bluetooth initialization from MAIN. The standby reset at `0x05585` omits that request (`0x055B8`, `0x06270`).
- **[HW]** Service `00` erased the existing Bluetooth pairing on the observed unit.
- **[P]** The traced settings path uses no external serial EEPROM. I²C address byte `0x50` belongs to a separate update protocol (`0x150FE`, `0x02608`).

## 2.1. The logical image

**[P]** Three different storage areas matter when interpreting a setting.

| Area | Purpose | Evidence |
|---|---|---|
| Working RAM | Variables used by the individual subsystems | `0x05351`, `0x09258`, `0x09D40`, `0x0C71F`, `0x15732` |
| RAM `0xD52A–0xD583` | Common 90-byte settings image | `0x06BE9`, `0x06C81`, `0x06CB6` |
| Internal data flash | EEPROM-emulation records, principally ID `0x6A` | `0x0503C`, `0x0BD8A`, `0x1906C`, `0x19143` |

**[P]** At boot, `0x054A9` calls `0x06BE9` at `0x054B2`. The latter zero-fills 90 bytes starting at `0xD52A` through `0x1B5F1`, calls `0x06CD7` to read the stored image, and clears the pending-write timer at `0x06C05`.

**[P]** `0x06CB6` copies a requested interval from the image to a working variable. `0x06C81` copies in the opposite direction. Both use the byte-copy routine `0x1B562` and accept an interval only when the 16-bit sum of offset and length is below `0x5B` (`0x06C86–0x06C8D`, `0x06CBB–0x06CC2`).

**[P]** `0x06CE5` reads two bytes starting at offset `0x58`. It returns zero for `0C 22` and one otherwise (`0x06CEF–0x06D06`). `0x06D0A` constructs and saves those same bytes. There is no application-level checksum of the other 88 bytes in this validity test. The flash library has its own integrity checks, described below.

### Model-dependent defaults

**[P]** The HW-H600 is model index 4. The model-name pointer at ROM `0x1BAC2`, initialized into RAM `0xE828`, selects `HW-H600` at `0x03160`. The feature record starts at `0x031C8 + 4 × 8 = 0x031E8` and contains `01 00 01 00 00 01 07 00` (`0x06E38`, `0x06ED4–0x06F34`). For model detection and initialized-data copying at `0x00107`, see chapter 01.

| Default selector | HW-H600 ROM byte | Result | Use |
|---|---|---:|---|
| `0x06ED4` | `0x031E8` | 1 | Anynet+ and HDMI initialization, `0x053F5`, `0x05462` |
| `0x06EE5` | `0x031EA` | 1 | AIRTRACK ON, `0x0540A` |
| `0x06EF5` | `0x031EB` | 0 | Display/model variant, `0x05509` |
| `0x06F05` | `0x031EC` | 0 | Image offset `0x3A`, `0x0541E` |

**[P]** The first and second flags are easy to confuse because the code reuses the length argument in AX. At `0x0538A–0x05390`, AX remains one when the load into `0xD498` is called. At `0x05396–0x0539D`, AX is explicitly incremented to two before loading `0xD497`. The writes at `0x05404`, `0x05418` and `0x05C3E` independently confirm this ordering.

## 2.2. Complete offset map

All offsets below are hexadecimal and relative to `0xD52A`. Ordinary numeric setting values are decimal unless prefixed with `0x`. Multi-byte integers are little-endian.

**[P]** The map accounts for all 32 direct calls to the image reader `0x06CB6` and all 124 direct calls to the updater `0x06C81` in the supplied disassembly. The calls cover 57 distinct image bytes. The remaining 33 bytes have no successful field-specific access identified through those helpers.

**[P]** The default column describes the completed HW-H600 `0x05445` defaults sequence. A dash means that this sequence does not assign the field. Load and write addresses are call sites, including the default writes in the last column. Field names marked **[I]** describe inferred purposes.

### Power, sources and system settings

| Offset | Image RAM | Working RAM | Meaning and encoding | Default | Load | Change/save |
|---|---|---|---|---|---|---|
| `00` | `0xD52A` | `0xD496` | Power Link, 0 off, 1 on | 0 | `0x05384` | `0x053EF`, `0x05BF4`, `0x05C06`, `0x05C54`, `0x05D86`, `0x05D98` |
| `01` | `0xD52B` | `0xD498`, pending `0xE7E9` | AIRTRACK ON, 0 disable, 1 enable | 1 | `0x05390` | `0x05418`, `0x05E0C`, `0x05E8F` |
| `02` | `0xD52C` | `0xD497`, pending `0xE7E8` | Anynet+, 0 off, 1 on | 1 | `0x0539D` | `0x05404`, `0x05C3E` |
| `03` | `0xD52D` | `0xD4AC` | Power-on/resume marker, 0/1 | —, reset wrappers write 0 | `0x053B9` | `0x05591`, `0x055B2`, `0x056B9`, `0x05762`, `0x0583C`, `0x058F7`, `0x06268`, `0x062D1` |
| `04` | `0xD52E` | `0xD83A` | Selected source, 0–6 | 0 | `0x09261` | `0x09336`, `0x094A3`, `0x0955C`, `0x09586`, `0x096E1`, `0x098A9`, `0x09B18` |
| `05` | `0xD52F` | `0xD849` | **[I]** Fallback source index | 0 | `0x0926F` | `0x09347` |
| `06–07` | `0xD530–0xD531` | — | **[U]** Unassigned | — | — | — |
| `08` | `0xD532` | `0xE6BC` | Shop mode, 0 off, 1–5 variants | 0 | `0x1735F` | `0x1738B`, `0x17542`, `0x175A4`, `0x17632` |
| `09–0B` | `0xD533–0xD535` | — | **[U]** Unassigned | — | — | — |
| `0C–0D` | `0xD536–0xD537` | `0xDE0C–0xDE0D` | HDMI/CEC physical-address bytes, see below | `10 00` | `0x0CC12` | `0x0CBC3`, `0x0CC40` |
| `0E–17` | `0xD538–0xD541` | — | **[U]** Unassigned | — | — | — |
| `18` | `0xD542` | `0xE5F7` | Hotel mode, 0 off, 1 on | 0 | `0x1573E` | `0x157B5`, `0x157F6`, `0x15809`, `0x15A25`, `0x15A4D` |
| `19` | `0xD543` | `0xE60C` | Hotel maximum volume, 0–50 | 50 | `0x15750` | `0x157C7`, `0x15824`, `0x15842`, `0x1585B`, `0x1586F`, `0x15A00` |
| `1A` | `0xD544` | `0xE60E` | Hotel initial volume, 0–20 | 20 | `0x1575E` | `0x157D9`, `0x158CB`, `0x158E9`, `0x15902`, `0x15916`, `0x15A14` |
| `1B` | `0xD545` | `0xDDCD` | **[U]** Audio subsystem byte, only zero writer found | 0 | `0x0BD61` | `0x0BD47` |
| `1C` | `0xD546` | `0xE5EE` | **[I]** Pending TV SoundConnect initialization, 0/1 | 1 | `0x151AB` | `0x151CD`, `0x15213`, `0x156B6` |
| `1D–1F` | `0xD547–0xD549` | — | **[U]** Unassigned | — | — | — |
| `20` | `0xD54A` | `0xD5B0` | Region, 0 NONE, 1 WORLD, 2 CHINA, 3 KOREA | 1 | `0x06DAF` | `0x06DCB`, `0x06E5E` |
| `21–22` | `0xD54B–0xD54C` | — | **[U]** Unassigned | — | — | — |
| `23` | `0xD54D` | `0xD797` | AUX Auto Power Down, 0 off, 1 on | 1 | `0x084F6` | `0x084C6`, `0x0867A` |

### Audio, Bluetooth and remaining fields

| Offset | Image RAM | Working RAM | Meaning and encoding | Default | Load | Change/save |
|---|---|---|---|---|---|---|
| `24` | `0xD54E` | `0xD856` | Main volume, normally 0–50 | 20 | `0x09D50` | `0x09DBE`, `0x09F09`, `0x09F3D`, `0x09F71`, `0x09FB8`, `0x09FEB`, `0x0A010`, `0x0A140`, `0x0A1E1` |
| `25` | `0xD54F` | `0xD857` | Woofer, raw 0–12, displayed −6…+6 | 6 | `0x09D84`, `0x0A048` | `0x09DDF`, `0x09DF4`, `0x0A41B`, `0x0A44B` |
| `26–27` | `0xD550–0xD551` | — | **[U]** Unassigned | — | — | — |
| `28` | `0xD552` | `0xDDCE` | Sound Effect, 0–4 | 0 | `0x0C728` | `0x0BEF3`, `0x0BF81`, `0x0BFE9`, `0x0C02D`, `0x0C06D`, `0x0C206`, `0x0C4B0`, `0x0C56C`, `0x0C7E5` |
| `29` | `0xD553` | `0xDDCF` | Smart Volume, 0 off, 1 on | 0 | `0x0C736` | `0x0C001`, `0x0C0DE`, `0x0C131`, `0x0C4F2`, `0x0C59F`, `0x0C7F6` |
| `2A` | `0xD554` | `0xDDD1` | Alternate 3D Sound Plus, 0 off, 1 music, 2 movie | 0 | `0x0C752` | `0x0BE73`, `0x0BFD1`, `0x0C07E`, `0x0C24C`, `0x0C27F`, `0x0C4C1`, `0x0C57D`, `0x0C818` |
| `2B` | `0xD555` | `0xDDD2` | **[U]** Audio flag, only value 1 written | 1 | `0x0C760` | `0x0C5B0`, `0x0C829` |
| `2C–2D` | `0xD556–0xD557` | `0xDDD4–0xDDD5` | Audio Sync, 16-bit, 0–300 ms in 25 ms steps | 0 | `0x0C76F` | `0x0C3F3`, `0x0C434`, `0x0C517`, `0x0C83C` |
| `2E` | `0xD558` | `0xDDDB` | Treble, raw 3–9, displayed −3…+3 | 6 | `0x0C7CC` | Tone block below |
| `2F` | `0xD559` | `0xDDDC` | Middle, same encoding, skipped by HW-H600 selector | 6 | `0x0C7CC` | Tone block below |
| `30` | `0xD55A` | `0xDDDD` | Bass, raw 3–9, displayed −3…+3 | 6 | `0x0C7CC` | Tone block below |
| `31` | `0xD55B` | `0xDDD0` | Surround, 0 AUTO, 1 ON, 2 OFF | 0 | `0x0C744` | `0x0BFB9`, `0x0C199`, `0x0C1D5`, `0x0C4D2`, `0x0C58E`, `0x0C807` |
| `32–37` | `0xD55C–0xD561` | — | **[U]** Unassigned | — | — | — |
| `38` | `0xD562` | `0xE8F6` | Bluetooth POWER, 0 off, 1 on | 0 | `0x086D2` | `0x086F4`, `0x08A88` |
| `39` | `0xD563` | — | **[U]** Unassigned | — | — | — |
| `3A` | `0xD564` | `0xD499` | **[I]** Stored copy of model feature byte +4 | 0 | `0x053AB` | `0x0542E` |
| `3B` | `0xD565` | — | **[U]** Unassigned | — | — | — |
| `3C–40` | `0xD566–0xD56A` | `0xE5FA–0xE5FE` | Hotel `R` field, five ASCII alphanumeric characters | `00000` | `0x15778` | `0x1570B`, `0x15D82` |
| `41–44` | `0xD56B–0xD56E` | `0xE5FF–0xE602` | Hotel `P` field, four ASCII digits | `0000` | `0x15788` | `0x1572A`, `0x15DA1` |
| `45` | `0xD56F` | — | **[U]** Unassigned | — | — | — |
| `46` | `0xD570` | `0xDDDE` | **[I]** First custom audio-data enable flag, 0/1 | 0 | `0x0C78A` | `0x0C29E`, `0x0C89B` |
| `47` | `0xD571` | `0xDDDF` | **[I]** Second custom audio-data flag, only zero writer found | 0 | `0x0C78A` | `0x0C89B` |
| `48–55` | `0xD572–0xD57F` | `0xDDE0–0xDDED` | Fourteen-byte MAIN audio parameter block | All zero | `0x0C7A3` | `0x0C2CB`, `0x0C8CD` |
| `56–57` | `0xD580–0xD581` | — | **[U]** Unassigned, failed second-block access described below | — | — | — |
| `58–59` | `0xD582–0xD583` | Temporary stack buffer | Validity signature | `0C 22` | `0x06CF2` | `0x06D1D` |

**[P]** The three tone bytes are always transferred together. Their six save sites are `0x0C555`, `0x0C5CC`, `0x0C858`, `0x0CAF6`, `0x0CB34` and `0x0CB8C`. The adjustment routines test the upper bound at `0x0CB0B` and lower bound at `0x0CB63`. The display subtracts six at `0x0C972`. The selector skips index one at `0x0CA5B–0x0CA61`.

**[P]** Unassigned bytes are included in every whole-image write at `0x06CA8`. Forced defaults at `0x05445` do not clear the entire image first. Consequently, previously loaded contents of these gaps can survive INIT. Zero is the initial fill before the boot read at `0x06BE9`, with no guarantee that a previously stored gap contains zero.

## 2.3. Interpreting the fields

### Source and power settings

**[P]** The source table for index 4 is selected by ROM `0x1BCB4`, initialized into RAM `0xEA1A`. Its record points to `0xE962`, initialized from ROM `0x1BBFC`. `0x092A3` uses the seven constructors in that table.

| Stored value | Source | Constructor |
|---:|---|---|
| 0 | D.IN | `0x08AC9` |
| 1 | AUX | `0x084CE` |
| 2 | HDMI | `0x08C24` |
| 3 | BT | `0x086AB` |
| 4 | TV SoundConnect | `0x1518A` |
| 5 | USB | `0x08D50` |
| 6 | TV ARC | `0x08393` |

**[P]** Offset `0x05` is copied back to the active source by `0x09864–0x0986A` or `0x0989B–0x098A9` under particular source conditions. Its only identified image writer, `0x09347`, saves zero. **[U]** No ordinary nonzero save for this field was found. For source selection at `0x09357`, see chapter 05.

**[P]** Offset `0x03` is set during power-up at `0x056B9` or `0x05762` and cleared during shutdown at `0x0583C` or `0x058F7`. The boot-time timer branch tests it at `0x05B29` and can call `0x0574B` to power up. The bare defaults routine leaves this byte untouched.

**[P]** The AIRTRACK ON text pointers at ROM `0x1BA9A`, initialized into RAM `0xE800`, select `AIRTRACK ON DISABLE` and `AIRTRACK ON ENABLE` at `0x030D2` and `0x030E7`. `0x05DD5` renders them. `0x05DF7` commits the pending flag and posts event `0x27`. `0x05EBB` tests the committed flag with source 4 and a separate gate. **[I]** This is a TV SoundConnect-related automatic-on control.

**[P]** Anynet+ has its own pending copy and timer. `0x05D3E` changes `0xE7E8` and loads `0xD4A4` with 1,000. At expiry `0x05C89` calls `0x05C28`, which commits offset `0x02` and clears Power Link if Anynet+ is being enabled. For the Power Link entry `0x05BD2`, standby and wake behavior, see chapter 07.

### HDMI physical address

**[P]** `0x0CBF5` registers callback `0x0CBAE` through `0x0CCB0 → 0x0D011`. `0x0D02E` reads four bytes from I²C address byte `0xC8`, register `0x08`. A changed address pair other than `FF FF` reaches the callback at `0x0D083`.

**[P]** `0x0CBAE` saves the two callback arguments at offsets `0x0C–0x0D`, then posts event `0x19` to group 5. The saved pair is posted again during initialization at `0x0CC18–0x0CC27`. `0x11420–0x11466` reconstructs the word and updates `0xE092`, which supplies the CEC physical-address report at `0x1281A`.

**[P]** Defaults `0x0CC2F` write bytes `10 00` and invalidate the HDMI status cache through `0x0D309`. A subsequent HDMI status update can overwrite the default. For the HDMI and CEC handlers, see chapter 08.

### Audio settings

**[P]** The following ROM pointer tables are initialized into RAM by the reset copy at `0x00107`.

| ROM | RAM | Interpretation |
|---|---|---|
| `0x1BCF4` | `0xEA5A` | Sound Effect, STANDARD, MUSIC, VOICE, SPORTS, CINEMA |
| `0x1BD08` | `0xEA6E` | Smart Volume, OFF and ON |
| `0x1BD0C` | `0xEA72` | Surround, AUTO, ON and OFF |
| `0x1BD12` | `0xEA78` | 3D Sound Plus, OFF, MUSIC and MOVIE |
| `0x1BD18` | `0xEA7E` | Tone labels, Treble, Middle and Bass |

**[P]** The corresponding selectors and renderers are `0x0C009`, `0x0C108`, `0x0C175`, `0x0C228` and `0x0C94F`. HW-H600 takes the Surround branch at `0x07171`. The alternate 3D handler at `0x0716C` serves other model indices.

**[P]** The volume image byte is subject to startup policy. Normal startup loads a maximum of 50 and an initial ceiling of 20 at `0x09FF3–0x09FF7`. A saved volume above 20 is replaced with 20 and written back at `0x0A010`. Hotel mode instead uses its stored maximum and initial values at `0x09EDA–0x09F09`. Shop variants have separate startup writes at `0x09F3D`, `0x09F71`, `0x09FB8` and `0x09FEB`.

**[P]** Sound-setting changes can save several fields. The deferred Sound Effect application at `0x0C634` forces Surround OFF and clears alternate 3D and Smart Volume. Surround application at `0x0C65B` clears the preset and Smart Volume. The underlying reset helpers are `0x0BFA8`, `0x0BFC1`, `0x0BFD9` and `0x0BFF1`. For the audio path and user controls, see chapter 06.

### The fourteen-byte audio block

**[P]** MAIN receive dispatch `0x0AC9B` routes command `0xB1` through `0x0AF4F → 0x0AC6D`. Subcommand 3 reaches `0x0C2B1`, which copies fourteen bytes into `0xDDE0` and saves them starting at offset `0x48`. The reverse path `0x0C2D3 → 0x0B3AB → 0x0BC30` builds a `B1 03 00` message followed by the fourteen bytes.

**[I]** The surrounding sound-effect code and enable flag at `0x0C287` suggest custom audio processing parameters. **[U]** The exact meaning of each byte remains unresolved.

**[P]** Both the initialization loop at `0x0C775–0x0C7AA` and the defaults loop at `0x0C87B–0x0C8D6` iterate twice. The attempted parameter-block offsets are:

| Iteration | Offset | Length | Exclusive end | Result |
|---:|---:|---:|---:|---|
| 0 | `0x48` | `0x0E` | `0x56` | Accepted |
| 1 | `0x56` | `0x0E` | `0x64` | Rejected |

**[P]** The second working block at `0xDDEE–0xDDFB` is zeroed during defaults, but the image helpers reject its transfer. Its enable flag at `0x47` still fits. This explains why the apparent second block does not overwrite the signature at offsets `0x58–0x59`.

### Hotel and region

**[P]** `0x157A6` clears Hotel mode and its runtime flag, then writes maximum volume 50 and initial volume 20. `0x156CF` initializes both character fields using the ASCII strings at `0x03E64` and `0x03E6D`. The editor displays prefixes `R` and `P` at `0x15CF5` and `0x15D34`. Character editing and saving occur at `0x15B56`, `0x15BF8` and `0x15D69–0x15DA7`.

**[I]** The five-character field appears to be a room identifier and the four-digit field a PIN. **[P]** At startup `0x1578E–0x157A0` checks the first character of the four-digit field and reinitializes both fields if it is outside ASCII `0` through `9`.

**[P]** The region setter `0x06E4C` accepts values below four and saves offset `0x20`. `0x06E6A` and `0x06E90` select the region strings through ROM `0x1BAD0` and `0x1BAD8`, initialized into RAM `0xE836` and `0xE83E`. Their switch ordering gives WORLD for value 1, despite WORLD appearing last in each pointer table.

**[P]** Service code `46` enters region programming through `0x14994` and `0x14A8B`. Code `47` displays the current region through `0x149A3`. INIT calls `0x06DBF`, which unconditionally writes region 1. For the Hotel and service controls, see chapter 10.

## 2.4. Writing, reading and timing

### Deferred writes

**[P]** A successful `0x06C81` update copies the requested bytes and loads the 16-bit timer `0xD584` with `0x000C` at `0x06C9F–0x06CA2`. There is no comparison with the old contents before scheduling the write.

**[P]** The on-state task `0x05A49` reaches `0x06C6F` at `0x05AAC`. The latter calls `0x12F57` with the timer address and zero as the already-expired return value. The timer helper behaves as follows (`0x12F5E–0x12F7C`).

| Timer before call | Result |
|---|---|
| 0 | Remains zero and returns zero |
| 1–40 | Clears the timer and returns one |
| 41 or more | Subtracts 40 and returns zero |

**[P]** The instruction at `0x06C7A` is encoded `61 F8`, the RL78 skip-if-nonzero instruction. Following `dec C`, it permits the flush call at `0x06C7C` only when the timer helper returned one.

**[P]** The scheduler registration at `0x054D2–0x054DB` supplies a period of `0x28`, or 40 ms. Therefore the initial timer value 12 expires on **one eligible task pass**, calculated as `ceil(12 / 40) = 1`. It does not represent twelve 40 ms passes.

**[I]** Under ordinary continuous execution the delay is approximately zero to 40 ms, depending on the update's position within the task cycle. Early returns at `0x05A4E`, `0x05A75`, `0x05A7C` and `0x05A83` can postpone servicing. Flash programming adds its own completion time.

### Explicit flushes

| Entry or caller | Behavior |
|---|---|
| `0x06CA8` | **[P]** Submits the image pointer and logical length `0x5A` to `0x0BE21`. |
| `0x06C14` | **[P]** Clears a nonzero pending timer and flushes at `0x06C21`. Called during shutdown at `0x05892` and `0x05905`. |
| `0x06D26` | **[P]** Clears the timer if necessary and unconditionally branches to `0x06CA8` at `0x06D2F`. |
| `0x05496` | **[P]** Flushes completed defaults through `0x06D26`. |
| `0x058E8` | **[P]** Flushes during the special shutdown path, before clearing the resume marker. |
| `0x08A8E` | **[P]** Immediately flushes Bluetooth POWER changes. |
| `0x15A2B`, `0x15DA7` | **[P]** Flush Hotel configuration and character-field changes. |
| `0x175AA`, `0x17638` | **[P]** Flush Shop-mode operations. |

**[P]** `0x06C09` loads another timer, `0xD586`, with 1,000. Its separate handler `0x06C26` manipulates two 16-byte arrays at `0xD588` and `0xD598`. This timer does not control the image write at `0x06C7C`.

### Record access

**[P]** The complete application-level paths are:

| Operation | Call chain |
|---|---|
| Read | `0x06CD7 → 0x0BDE1 → 0x0510A → 0x19143` |
| Write | `0x06CA8 → 0x0BE21 → 0x050E1 → 0x19143` |

**[P]** `0x0BE49` is the call instruction inside `0x0BE21` that invokes `0x050E1`. The corresponding read call is at `0x0BE09`. Both wrappers initialize/open the library through `0x0503C`, retry initialization after closing on failure, and close through `0x050C5` after the request (`0x0BDEA–0x0BE15`, `0x0BE2A–0x0BE54`).

**[P]** The six-byte library request has the following layout, established by `0x050E1–0x05132`, `0x1A25B–0x1A264` and `0x193BC–0x193C5`.

| RAM | Size | Contents |
|---|---:|---|
| `0xD3BC` | 2 | Application RAM buffer pointer |
| `0xD3BE` | 1 | Record ID |
| `0xD3BF` | 1 | Request option, set to `0xFF` |
| `0xD3C0` | 1 | Command |
| `0xD3C1` | 1 | Completion status, zero indicates success |

**[P]** Command 1 starts the library, 2 writes, 3 reads, and 6 is submitted before closing (`0x05070`, `0x050EF`, `0x05118`, `0x050C5`). Startup status `0x8A` causes command 5 followed by another startup attempt (`0x05086–0x050B4`).

**[I]** Command 5 is the format/recovery operation. Its dispatch reaches the block initialization sequence at `0x19462`, which traverses the configured blocks and invokes erase/program operations through `0x1994E` and `0x19D16`.

**[P]** The boot reader tests its return value at `0x06C00–0x06C03` without taking a substantive error-handling branch. The signature test determines whether application defaults are needed. The ordinary write task clears its pending timer before the flash request and shows no application-level retry on write failure (`0x06C6F–0x06C80`, `0x06CA8–0x06CB5`).

## 2.5. Renesas EEPROM emulation and flash layout

### Library identification

**[P]** The image contains two NUL-terminated version identifiers.

| ROM address | Identifier | Version accessor |
|---|---|---|
| `0x19E0A` | `ERL78T01R110GV110` | `0x191E2` |
| `0x1ABC4` | `DRL78T01R110GV110` | `0x1ABAA` |

**[I]** These identify the Renesas RL78 Type 01 EEPROM Emulation Library (EEL) and Data Flash Library (FDL), with matching `R110/GV110` identifiers. **[P]** The application initializes the lower layer at `0x1AA88`, the emulation layer at `0x190DC`, opens it at `0x19133`, and executes requests at `0x19143` (`0x0504A–0x0507A`).

### Physical organization

**[P]** The flash descriptor begins at `0x1909C`. The initialization code reads its fields at `0x1A3DD–0x1A424` and `0x1AC28–0x1AC8D`. The lower library converts word indices into byte addresses by shifting left twice and adding `0x0F1000` (`0x1AF0F–0x1AF30`).

| Parameter | Value | Evidence |
|---|---:|---|
| Data-flash start | `0xF1000` | `0x1909C`, `0x1AF24–0x1AF30` |
| Data-flash end | `0xF2FFF` | `0x190A8` |
| Total | 8,192 bytes | `0x1909C–0x190AF` |
| Block numbers | 0–7 | `0x190B6–0x190BD`, `0x1A3EA–0x1A3F2` |
| Block size | 1,024 bytes, 256 four-byte words | `0x190D2–0x190D7`, `0x1A408`, `0x1A43B` |
| EEL blocks | 8 | `0x190D7`, `0x1A40D` |
| Additional user-pool blocks | 0 | `0x190D8`, `0x1AC3D–0x1AC4C` |

**[P]** Block `n` consequently occupies `0xF1000 + n × 0x400` through `0xF13FF + n × 0x400`. These addresses belong to MCU data flash, outside the supplied 128 KiB code-flash image.

**[P]** The library manages an append-oriented record layout within each block.

| Block-relative area | Use | Evidence |
|---|---|---|
| Words 0–3, bytes `0x00–0x0F` | Block-state markers | `0x1A54C–0x1A5BA` |
| Word 4, bytes `0x10–0x13` | Checked block counter | `0x1A5EF–0x1A624`, `0x1A64D`, `0x199A3–0x199BD` |
| Word 5, bytes `0x14–0x17` | Checked block-link information | `0x19FA8–0x19FC6`, `0x1A66F–0x1A6AB` |
| Words 6–7, bytes `0x18–0x1F` | Reserved header space, including a word-7 startup/format check | `0x1964C–0x19660`, `0x19A1E–0x19A33` |
| Word 8 upward | Record descriptors and integrity words | `0x1A4B8–0x1A507`, `0x1A0BC–0x1A0CF`, `0x1A106–0x1A125` |
| Last word downward | Record payloads | `0x1A0DC–0x1A0FA`, `0x1A9A0–0x1A9AC` |

**[P]** The descriptor contains the payload word index, an XOR byte and the record ID (`0x1A7C1–0x1A7E2`). A second four-byte integrity word accumulates the descriptor and payload through XOR operations (`0x1A7EE–0x1A825`, `0x1A106–0x1A11E`). The reader checks the accumulated result at `0x1A0A7–0x1A0B1`.

**[P]** The current record location is looked up through an index table at `0x1A8CD`; successful writes update that index at `0x19F40–0x19F4E`. There is consequently no single permanent physical address for the volume byte or the settings signature.

### Record IDs and their actual sizes

**[P]** ROM `0x1906C–0x19093` contains ten four-byte descriptors followed by a zero terminator. Each descriptor supplies an ID, a four-byte-word count, a byte count and a final attribute byte of 1. The parser at `0x1A736` scans by ID. Initialization validates the word/byte count relationship at `0x1A18D–0x1A1E6`.

| ID | Descriptor | Payload bytes | Logical length selected by `0x0BD8A` | Observed application use |
|---|---|---:|---|---|
| `0x61` | `0x1906C` | 4 | Never selected | None found |
| `0x62` | `0x19070` | 8 | 0–8 | Update-completion flag |
| `0x63` | `0x19074` | 16 | 9–16 | None found |
| `0x64` | `0x19078` | 24 | 17–24 | None found |
| `0x65` | `0x1907C` | 32 | 25–32 | None found |
| `0x66` | `0x19080` | 40 | 33–40 | None found |
| `0x67` | `0x19084` | 48 | 41–48 | None found |
| `0x68` | `0x19088` | 56 | 49–56 | None found |
| `0x69` | `0x1908C` | 64 | 57–64 | None found |
| `0x6A` | `0x19090` | 128 | 65–255 | Main settings image |

**[P]** Only two direct callers each of `0x0BE21` and `0x0BDE1` were found. They supply lengths 90 and 4 (`0x06CA8`, `0x06CD7`, `0x06D33`, `0x06D4F`). Hotel settings, region and Bluetooth POWER occupy fields inside record `0x6A`. No separate library request for those settings or a Bluetooth pairing database was identified.

**[P]** Record `0x62` is written through `0x06D33` and read through `0x06D4F` with buffer `0xD5A8`. The MICOM update path displaying `M UPD` at `0x0A8D0` calls `0x062B4` to set the flag at `0x0A8F3`. After boot, `0x00571 → 0x062B9` reads it, clears it if set, clears the resume marker and displays `DONE` through `0x17A2C`.

### The extra 38 bytes in record `0x6A`

**[P]** The logical length passed to the wrappers selects an ID. It is absent from the six-byte EEL request. The actual transfer count comes from the descriptor's byte-count field, copied into library RAM at `0x1A766–0x1A769`.

**[P]** The write operation loads that count at `0x19F27`, then fetches application bytes through `0x1A7EE–0x1A815`. The read operation loads it at `0x1A067` and writes successive application bytes at `0x1A083–0x1A098`.

The resulting memory extent is significant for repair and dump interpretation.

| Record | Requested length | Actual transfer | RAM interval |
|---|---:|---:|---|
| `0x6A` | 90 | 128 | `0xD52A–0xD5A9` |
| `0x62` | 4 | 8 | `0xD5A8–0xD5AF` |

**[P]** Record `0x6A` therefore includes the timer at `0xD584`, the separate timer at `0xD586`, the arrays at `0xD588` and `0xD598`, and the first two bytes of the other record's RAM buffer. The boot path clears `0xD584` after reading and subsequently reads record `0x62` through `0x062B9`.

**[I]** These extra bytes appear to be incidental consequences of fixed-size records and adjacent RAM allocations. They should be excluded when interpreting the documented logical settings format. **[U]** The intended treatment of the overlapping RAM bytes is unknown.

## 2.6. External serial EEPROM and I²C address `0x50`

**[P]** The HDMI-side software I²C write routine `0x02608` sends its first argument directly through `0x0250E` at `0x02616`. The bit transmitter starts with mask `0x80` and sends all eight bits (`0x0251C–0x02529`, `0x02559–0x02576`). The read routine `0x0266D` generates the read address by OR-ing the supplied byte with 1 at `0x026BB`.

Consequently, these are eight-bit bus address bytes.

| Address byte | Seven-bit address | Observed role |
|---|---:|---|
| `0xC8` / `0xC9` | `0x64` | **[P]** HDMI register interface, `0x0CE9A`, `0x0D04B`, `0x0D155`, `0x0D2FB` |
| `0x50` | `0x28` | **[P]** Update writes, `0x150BB`, `0x15126`, `0x1515D` |
| `0xA0` / `0xA1` | `0x50` | **[U]** No MICOM transaction to a 24Cxx at these address bytes identified |

**[P]** The `0x50` writes occur in the update handler `0x14F87`, reached through `0x0A93C → 0x0A97F`. Its progress and completion strings include `H 00%%`, `H %.2d%%` and ` DONE` at `0x03D56`, `0x03D5D` and `0x03D66`.

| Call site | Address byte | Register | Data |
|---|---|---|---|
| `0x150F3` | `0xC8` | `0x0F` | `0x40` |
| `0x15126` | `0x50` | `0x01` | One byte from `0xE59A` |
| `0x1515D` | `0x50` | `0x41` | `0x10` followed by sixteen update bytes |
| `0x150BB` | `0x50` | `0x02` | `0x00` |

**[P]** `0x1500C–0x15029` sums a 256-byte input payload. `0x150FE` divides the payload into sixteen consecutive 16-byte transfers and sends each through the same `0x41` register (`0x1512C–0x15166`). The update-progress handler reports back through the MAIN message builders at `0x0B87F–0x0B8EC`.

**[I]** This is an HDMI-subsystem firmware programming interface. The H-prefixed display, the preparatory write to the normal HDMI device and the repeated data-port protocol support that identification. **[U]** The exact device part number and the location of the programmed storage cannot be established from these instructions alone.

**[P]** Other apparent `0xA0`/`0xA1` constants include payloads sent to device `0x84` at `0x16001–0x1603C`, CEC message data at `0x0E5E9` and `0x0E673`, and display commands at `0x170AD`. The other traced bus wrappers at `0x17E90`, `0x17ED5` and `0x17F1A` use device selectors `0x32`, `0x30` and `0xB0`, with the high selector bit removed on the alternate bus.

**[U]** No direct MICOM access to a conventional `0xA0/0xA1` serial EEPROM was found. The static evidence establishes internal storage for the settings image and update marker. It does not establish the contents or ownership of every external memory device on the board. For the I²C interfaces, see chapter 08.

## 2.7. INIT and the different reset paths

### The common defaults routine

**[P]** `0x05445` first tests the signature through `0x06CE5`. An invalid signature enters initialization regardless of the argument. With a valid signature, argument 1 forces initialization and argument 0 returns without changing the image (`0x05447–0x05450`).

The initialization sequence is as follows.

| Call site | Routine | Result |
|---|---|---|
| `0x05452` | `0x06DBF` | Region WORLD |
| `0x05456` | `0x0932A` | D.IN, fallback source 0, TV initialization flag set |
| `0x05469` | `0x0CC2F` | HDMI address bytes `10 00`, conditional on model feature |
| `0x0546D` | `0x0BD3B` | Offset `0x1B` cleared |
| `0x05471` | `0x09DB1` | Volume 20, woofer 6, audio mute-mask initialization |
| `0x05475` | `0x0B187 → 0x0C7D4` | Audio effects, synchronization, tone and parameter defaults |
| `0x05479` | `0x157A6` | Hotel disabled, volume limits and character fields reset |
| `0x0547D` | `0x1737F` | Shop disabled |
| `0x05481` | `0x053E0` | Power Link, AIRTRACK ON, Anynet+ and model flag defaults |
| `0x05485` | `0x086E4` | Bluetooth POWER disabled |
| `0x05489` | `0x084BA` | AUX Auto Power Down enabled |
| `0x05492` | `0x06D0A` | Signature restored |
| `0x05496` | `0x06D26` | Immediate whole-image flush |

**[P]** On HW-H600, this sequence assigns 56 of the 90 logical bytes. The remaining 34 consist of the resume marker and the 33 unassigned bytes. The normal user-facing reset wrappers separately clear the resume marker.

### Reset matrix

| Entry | Trigger and behavior | Bluetooth request | Resume marker | End of path |
|---|---|---|---|---|
| `0x05445(0)` | **[P]** Boot validation at `0x054BF`. Defaults only on bad signature. | None directly | Preserved | Returns to boot |
| `0x05445(1)` | **[P]** Forced common defaults | None directly | Preserved | Flush and return |
| `0x05585` | **[P]** Standby reset through `0x079CA` or `0x079D0 → 0x077A2` | No `0x0BCE9` call | Cleared at `0x05591` | INIT/OK via `0x17A9C`, restart trigger at `0x055A0` |
| `0x055A6` | **[P]** Service `51`, `0x14983 → 0x14986` | `0x055B8 → 0x0BCE9` | Cleared at `0x055B2` | INIT/OK via `0x17A5C`, restart trigger at `0x055C6` |
| `0x0625B(0)` | **[P]** Service `00`, `0x14971 → 0x1497C` | `0x06270 → 0x0BCE9` | Cleared at `0x06268` | INIT/OK, version display and subsequent standby |
| `0x0625B(1)` | **[P]** UART type `F2`, `0x13439 → 0x134FD → 0x13512` | `0x06270 → 0x0BCE9` | Cleared at `0x06268` | Calls `0x05800(11)` when on, otherwise returns |
| `0x062AF` | **[P]** MICOM update preparation at `0x0A8E7` | None directly | Common defaults preserve it | Sets separate completion marker and enters update path at `0x0A8F3–0x0A8F7` |

**[P]** The restart trigger `0x0556D` makes an indirect call to `0x0008C` at `0x0557F`. That target contains `FF`, the RL78 `BRK1` opcode. **[U]** The precise hardware reset sequence following this instruction was not established.

**[P]** Service `00` sets `0xEAD9` and starts the version state machine through `0x05FD7`. Its final stage at `0x061FA–0x0621C` checks that flag, clears it through `0x148F5` and calls `0x05800` with reason 13. The service-code dispatcher is `0x148FF`, see chapter 10.

**[HW]** On the observed unit, the short IR sequence `BF 85 85` produced `TEST`, `0`, `00`, `INIT`, `OK`, version screens and then `OFF` on three occasions. This agrees with the service `00` path. The attempted standby holds were inconclusive.

### Bluetooth pairing and TV SoundConnect

**[P]** The additional routine `0x0BCE9` constructs the two-byte MAIN message `7A 00` at `0x0BCEA–0x0BCF7`. It clears acknowledgment flag `0xDDC9`, services communications and checks the flag for up to 100 iterations (`0x0BCFC–0x0BD1F`). Receive command `0x7A` reaches `0x0AF70 → 0x0BD37`, which sets the flag.

**[P]** The dedicated BT INIT operation also sends `7A 00` through `0x0BD21` and displays `BT INIT` at `0x08841–0x0884C`, using ROM `0x036FC`. This independently connects the message to Bluetooth initialization. For MAIN transport, see chapter 09.

**[HW]** Service `00` erased the existing pairing on the observed unit. A fresh pairing was required.

**[I]** The shared `7A 00` request makes pairing removal likely for service `51` and UART-triggered `0x0625B(1)`. **[U]** Pairing survival after `0x05585`, bare `0x05445(1)` or invalid-image initialization has not been established.

**[P]** A separate mechanism affects TV SoundConnect. The source defaults routine calls `0x151C1` at `0x09351`, setting offset `0x1C` to one. `0x09807` conditionally calls `0x156A5` at `0x0987C`, which clears that field and sends `96 02` through `0x0B362 → 0x0B868`. Another clearing path at `0x15208–0x15219` sends `96 01` through `0x0B35D`.

**[U]** The precise relationship between those two commands, ordinary Bluetooth pairing and TV-specific pairing is unresolved. No pairing key or complete paired-device identifier has been located inside the logical settings image.

### Partial resets

These operations change subsets of persistent settings without executing the full defaults sequence.

- **[P]** `0x0C493` conditionally resets the preset, 3D mode, Surround, Smart Volume, Audio Sync and tone block. Shop timer expiry calls it at `0x173DD` and `0x173F9`, followed by woofer reset `0x0A43E`.
- **[P]** `0x0C560` saves default effect, 3D, Surround, Smart Volume, flag `0x2B` and tone values. Shop-related power-up branches call it at `0x0576F` and `0x0579A`, together with woofer reset `0x09DE7`. It leaves stored Audio Sync untouched.
- **[P]** `0x0C476` resets several working audio variables during selected shutdown paths at `0x0588E`. It makes no image update itself.
- **[P]** `0x156CF` restores the two Hotel character fields independently of the Hotel volume limits. `0x15A41` disables Hotel mode without resetting those fields. `0x15B52` only clears the working Hotel flag.
- **[P]** `0x17626` clears and immediately saves Shop mode at `0x17632–0x17638`.

## 2.8. What survives INIT and what is volatile

| State | Persistence and reset result |
|---|---|
| Source, volume, woofer, audio effects, sync and tone | **[P]** Persistent in ordinary operation. Replaced by `0x0932A`, `0x09DB1` and `0x0C7D4` during INIT. |
| Power Link, AIRTRACK ON and Anynet+ | **[P]** Persistent. Restored to 0, 1 and 1 respectively by `0x053E0`. |
| Bluetooth POWER | **[P]** Persistent. Cleared by `0x086E4`. |
| Hotel settings and Shop mode | **[P]** Persistent. Cleared or restored to defaults by `0x157A6` and `0x1737F`. |
| Region | **[P]** Persistent. Replaced with WORLD by `0x06DBF`. |
| Model identity | **[P]** Derived separately at `0x06D64`. INIT does not change the detected model index. |
| Unassigned image bytes | **[P]** Can retain previous values across INIT because `0x05445` uses selective setters. |
| Update-completion marker | **[P]** Separate record `0x62`, managed by `0x06D33` and `0x06D4F`. The common defaults routine does not explicitly clear that record. |
| Bluetooth pairing | **[HW]** Removed by service `00` on the observed unit. **[U]** Other reset variants require separate confirmation. |
| Dimmer | **[P]** Working byte `0xE6D6`, toggled at `0x178E2`, cleared at `0x17711` and `0x17779`. No image save. |
| Local mute | **[P]** Bit `0x02` of the working mask `0xD862`, controlled at `0x0A61D`, `0x0A55E` and `0x0A583`. No dedicated image field. |
| Source mute | **[P]** Separate runtime flags `0xD83C–0xD83D`, updated at `0x099AF` and `0x097A9–0x097B4`. No image save. |
| USB repeat | **[P]** Working byte `0xD7DC`, changed at `0x08E21`, cleared at `0x08D76` and `0x08E86`. No MICOM settings-image field found. |

**[P]** Volume zero is persistent through offset `0x24`. At startup `0x09D56–0x09D6E` derives a separate mute-mask bit from that stored value. A remembered zero volume can therefore produce silence after power-up even though the local mute button state itself is volatile.

**[HW]** After service `00`, the observed unit still had silent TV ARC while optical and Bluetooth playback worked. INIT is evidence of completing the settings-reset sequence, with no demonstrated repair of the HDMI fault.

## Open questions

- **[U]** The original purposes of the 33 unassigned bytes, audio byte `0x1B`, audio flag `0x2B` and stored model feature `0x3A` remain unresolved (`0x0BD3B`, `0x0C2E9`, `0x0541E`).
- **[U]** The fourteen-byte MAIN parameter block requires protocol-level interpretation beyond the transfer paths at `0x0AC6D` and `0x0BC30`.
- **[U]** The reasons for transferring 128 bytes from a 90-byte logical image and overlapping the second record's buffer are unknown (`0x19090`, `0x06D33`).
- **[U]** Actual record locations, flash wear, recovery behavior after interrupted programming and the contents of unused IDs require a data-flash capture. The code-flash image establishes the configured layout and algorithms.
- **[U]** The exact hardware behind I²C address byte `0x50`, the ownership of any separate serial EEPROM and the physical storage of Bluetooth pairings remain unverified (`0x150FE`, `0x0BCE9`).
- **[U]** Pairing behavior after service `51` and the standby reset still needs independent hardware confirmation.

## Verification anchors (CLAIMS)

```claims
XREF 054b2 06be9
XREF 054bf 05445
INS 06bf3 movw AX, #0xd52a
XREF 06bfc 06cd7
INS 06c8a cmpw AX, #0x5b
INS 06c9f movw AX, #0xc
INS 06ca2 movw [0xd584], AX
INS 12f5f cmpw AX, #0x29
INS 12f65 subw AX, #0x28
BYTES 06c7a 61 f8
XREF 06c7c 06ca8
XREF 06d2f 06ca8
INS 06ca8 movw AX, #0x5a
XREF 06caf 0be21
XREF 06cde 0bde1
INS 06cef movw AX, #0x58
INS 06cf9 cmp A, #0xc
INS 06cff cmp A, #0x22
INS 0bd91 movw BC, #0x62
INS 0bddc movw BC, #0x6a
XREF 0be49 050e1
XREF 0be09 0510a
XREF 050fa 19143
XREF 05123 19143
STR 19e0a "ERL78T01R110GV110"
STR 1abc4 "DRL78T01R110GV110"
BYTES 1906c 61 01 04 01 62 02 08 01 63 04 10 01 64 06 18 01
BYTES 1907c 65 08 20 01 66 0a 28 01 67 0c 30 01 68 0e 38 01
BYTES 1908c 69 10 40 01 6a 20 80 01 00 00 00 00 01 44 0a 00
BYTES 1909c 00 10 0f 00 00 10 0f 00 00 00 00 00 ff 2f 0f 00
BYTES 190d2 00 04 00 01 08 08 00 18 00 00
INS 19f27 mov A, [0x984]
INS 1a08c mov [HL+C], A
INS 1a808 mov A, [DE]
BYTES 031e8 01 00 01 00 00 01 07 00
INS 0538c movw HL, #0xd498
INS 0539c incw AX
INS 05c3d incw AX
INS 06dc0 oneb [0xd5b0]
INS 09db2 mov [0xd856], #0x14
INS 157bb mov [0xe60c], #0x32
INS 151c2 oneb [0xe5ee]
INS 0c8c9 add A, #0x48
XREF 1497c 0625b
XREF 14986 055a6
XREF 05598 05445
XREF 06270 0bce9
INS 0bcea mov [0xddaa], #0x7a
INS 1515b mov X, #0x50
XREF 1515d 02608
```
