# 01. Memory map, boot, scheduler and model table

## Summary

- **[P]** MICOM 1005.1 occupies a 128 KiB image. Its reset vector at `0x00000` points to `0x000D8`. The version string is at `0x030FB`.
- **[I]** The image fits a Renesas RL78/G13-class device with 128 KiB of code flash, approximately 12 KiB of RAM, 8 KiB of data flash and a 24 MHz system clock. The exact ordering code remains unconfirmed.
- **[P]** Startup initializes the stack at `0xD300`, copies 838 bytes from `0x1BA80` to `0xE7E6`, clears the working variables and enters the application at `0x0055F`.
- **[P]** Timer channel 1 drives an eight-slot callback scheduler at `0x06765`. Six registration sites exist, five of which apply to the HW-H600 configuration.
- **[P]** The 40 ms callback at `0x0549C` increments a pending-work counter. The foreground loop at `0x00575` consumes that counter through `0x05AF4`.
- **[P]** A separate software event system supports 20 queued messages and ten registered listeners. Eight listener registration sites exist at `0x053DA` through `0x1576A`.
- **[P]** Eleven model names and feature records are present. The hardware-selection routine at `0x06D64` selects only indices 4 and 5, corresponding to HW-H600 and HW-HM60.
- **[P]** HW-H600 selects seven source descriptors, a six-entry ordinary source cycle, the Anynet+ default of 1, the first display implementation and the seven-channel ADC configuration.

## 1. Image format and processor identification

### 1.1 Address space

**[P]** The decoded image contains exactly 131,072 bytes. Its SHA-256 digest is:

`f0fa44bca66cd651908a1348ead71fd336fa3e46ba7a9858cc0a6d59a0c8a355`

The following address conventions apply throughout this reference.

| Address form | Interpretation | Evidence |
|---|---|---|
| `0x00000–0x1FFFF` | **[P]** Code-flash image offsets, including executable code and ROM data. | `0x00107–0x0011A`, `0x004DA–0x004FB` |
| `0x03007` and similar low ROM addresses | **[P]** Read through the near-address mirror using a 16-bit pointer. | `0x05BB4–0x05BC0`, `0x1BA88` |
| `0xD496` and similar RAM addresses | **[P]** Near data addresses in segment `0xF`. | `0x0537D–0x05388`, `0x053E5` |
| `0xFFF00–0xFFFFF` | **[I]** Standard RL78 special-function and processor-register area. | `0x000DE–0x000E1`, `0x0048F–0x004B7` |
| `0xF0000–0xF0FFF` | **[I]** Extended peripheral registers and device-specific working areas. The listing frequently prints only the low 16 bits. | `0x065F8–0x06629`, `0x14E0E–0x14E78` |
| `0xF1000–0xF2FFF` | **[I]** Configured data-flash range, 8 KiB. | `0x1909C–0x190AF`, `0x1A3DD–0x1A3F4` |

**[P]** The disassembly is linear. It interprets embedded tables, strings and erased flash as instructions. It also prints several different conditional-skip instructions as `sk%c1`. The underlying opcodes resolve those cases. For example, `61 F8` means skip if nonzero, `61 E8` means skip if zero and `61 C8` means skip on carry. Relevant examples include `0x05AFE`, `0x06D82`, `0x0712C` and `0x09386`.

### 1.2 Probable processor

**[P]** The image uses RL78 register banks, CS and ES segment registers, the multiply/divide peripheral, the timer array unit, serial array unit, ADC and DMA controller. Representative instructions occur at `0x000D8`, `0x00184–0x001AE`, `0x00345–0x00353`, `0x065F8`, `0x14E0E`, `0x16E78` and `0x17D39`.

**[P]** Two library identification strings explicitly contain `RL78`.

| ROM | Identification string |
|---|---|
| `0x19E0A` | `ERL78T01R110GV110` |
| `0x1ABC4` | `DRL78T01R110GV110` |

**[I]** These identify the Renesas Type 01 EEPROM-emulation and data-flash libraries. The interrupt assignments, peripheral addresses and memory configuration are consistent with the RL78/G13 family, particularly a 128 KiB device in the R5F100xE class.

**[I]** The RAM layout is consistent with the approximately 12 KiB configuration. The stack starts at `0xD300`, ordinary initialized and zero-filled sections extend through `0xEB2F`, additional communication buffers reach `0xF90B`, and short-address variables occupy the upper RAM area (`0x000E1`, `0x00134–0x00177`, `0x0029F`, `0x00522`).

**[U]** The firmware establishes the memory layout it expects. It does not establish the exact installed package, physical RAM boundary, silicon revision or complete part number.

### 1.3 Option bytes and debug area

| ROM | Value | Interpretation |
|---|---:|---|
| `0x000C0` | `EF` | **[P]** Option byte 0. **[I]** Consistent with watchdog operation disabled on the RL78/G13 interpretation. |
| `0x000C1` | `FF` | **[P]** Option byte 1. **[I]** Low-voltage detector configuration. |
| `0x000C2` | `E0` | **[P]** Option byte 2. **[I]** High-speed oscillator configuration consistent with 24 MHz operation. |
| `0x000C3` | `84` | **[P]** Option byte 3. **[I]** On-chip debugging configuration. |
| `0x000C4–0x000CD` | Ten zero bytes | **[P]** Contents of the RL78 security-ID field. |
| `0x000CE–0x000D7` | Ten `FF` bytes | **[P]** Remaining bytes before the reset entry. |

**[U]** The precise low-voltage and debugger behavior requires the hardware manual for the installed part. No debugger or watchdog operation was tested on hardware.

## 2. Reset and interrupt vectors

### 2.1 Used vectors

**[P]** The following are all populated interrupt entries before the low-address executable routines beginning at `0x00034`. Vector words are little-endian.

Peripheral names are **[I]** from the RL78/G13-compatible register map. The handler addresses and operations are **[P]**.

| Vector | Handler | Function |
|---|---|---|
| `0x00000` | `0x000D8` | Reset entry. |
| `0x0000E` | `0x003C7` | INTP3. Calls `0x0DA2B` at `0x003DB`. CEC-related edge processing, see chapter 08. |
| `0x00010` | `0x0023A` | INTP4. GPIO communication receiver using `0xF804` and the callback at `0xD3E6`, see chapter 09. |
| `0x00014` | `0x00457` | Shared serial interrupt position. The handler consists of `RETI`. |
| `0x0001A` | `0x00459` | DMA0. Calls the far callback stored at `0xE634–0xE636` through `0x00475`. |
| `0x00020` | `0x003F7` | INTSR0. Calls UART receive routine `0x14F27` at `0x0040B`, see chapter 09. |
| `0x00022` | `0x00427` | INTSRE0. Calls UART error routine `0x14F45` at `0x0043B`, see chapter 09. |
| `0x0002E` | `0x00337` | INTTM01. Calls the periodic scheduler `0x06765` at `0x0034B`. |
| `0x00030` | `0x00367` | INTTM02. Calls IR capture decoder `0x07CC2` at `0x0037B`, see chapter 03. |
| `0x00032` | `0x00397` | INTTM03. Calls CEC timing routine `0x0DCFB` at `0x003AB`, see chapter 08. |

**[P]** The other words from `0x00002` through `0x00032` contain `FFFF`. The low-address region immediately following the last used timer vector requires special treatment.

### 2.2 Executable code inside the vector-address range

**[P]** Addresses `0x00034`, `0x00038`, `0x0003C` and `0x00040` are direct subroutine targets from `0x00667`, `0x00674`, `0x006E5` and `0x006BF`. Their first instructions load different values into register C before converging on common code.

**[P]** Another callable entry exists at `0x00076`, reached from `0x00749`. Erased bytes begin at `0x0008B`.

**[I]** These low-address routines belong to the flash-operation support code used by the alternate startup path. Reading every word in this area as an interrupt vector would produce fictitious handlers. For example, the apparent vector value `0452` at `0x00034` is part of an executable instruction.

**[P]** The ADC initialization at `0x17D62–0x17D6B` masks its interrupt. The conversion routine at `0x17DA7` polls the completion flag and reads the result directly at `0x17DD6`.

### 2.3 Interrupt context and callbacks

**[P]** The common interrupt wrappers save AX, BC, DE, HL, six words of compiler working storage beginning at `0xFED4`, and the current CS/ES values. They restore that context before `RETI`. The timer wrapper at `0x00337–0x00365` provides a complete example.

**[P]** The GPIO receive interrupt at `0x0023A` is more substantial. It reads P7.7, changes P7.6, receives bytes into `0xF804`, and conditionally invokes the callback at `0xD3E6–0xD3E8` through `0x00308`. The normal initializer installs `0x0B987` at `0x0BAB2–0x0BAB8` using `0x00991`.

**[P]** The DMA wrapper obtains its callback from another RAM location. The routines at `0x171A4` and `0x171CC` write `0xE634–0xE636`; `0x16E78–0x16E95` configures the DMA registers. **[U]** A normal HW-H600 boot path that installs this callback was not established.

## 3. Reset to the foreground loop

### 3.1 Runtime initialization

**[P]** Execution begins at `0x000D8` with register-bank selection and processor-mode setup. The stack pointer, SP at `0xFFFF8`, receives `0xD300` at `0x000E1`.

The startup sequence then performs the following operations.

| Code | Operation |
|---|---|
| `0x000E5 → 0x0048F` | Configures P0.0 as an output and drives it high. |
| `0x000E9–0x000FA` | Initializes runtime bookkeeping at `0xD382`, `0xD384`, `0xD386`, `0xD398` and `0xD39A`. The last receives `0xD39C`. |
| `0x000FD–0x00105` | Clears 192 bytes at `0xFE20–0xFEDF`, two bytes per iteration. |
| `0x00107–0x0011A` | Copies ROM `0x1BA80–0x1BDC5` to RAM `0xE7E6–0xEB2B`. |
| `0x0011C–0x00132` | A second copy loop has identical initial and terminal source addresses, so it performs no copy. |
| `0x00134–0x00141` | Clears `0xD3BC–0xE7E5`, a total of 5,162 bytes. |
| `0x00143–0x00153` | Clears four bytes at `0xEB2C–0xEB2F` using ES segment `0xF`. |
| `0x00155–0x00168` | Another zero-length copy loop. |
| `0x0016A–0x00177` | Clears `0xFE20–0xFE23` again. |
| `0x00179` | Calls application entry `0x0055F`. |

**[P]** The initialized-data copy is particularly important when following pointers in later chapters. The source segment is set to 1 at `0x00107`, HL starts at `0xBA80`, DE starts at `0xE7E6`, and the comparison uses the exclusive endpoint `0xBDC6`.

The conversion is therefore:

`ROM offset = 0x1BA80 + (RAM address − 0xE7E6)`

**[P]** The loop copies `0x346` bytes. The destination of the final byte is `0xEB2B`.

**[P]** If the application ever returns, `0x0017E` calls runtime cleanup at `0x1B4B4`, followed by an infinite branch at `0x00182`. The ordinary application loop has no return path (`0x00575–0x0057B`).

### 3.2 Clock and initial peripheral configuration

**[P]** Application entry `0x0055F` disables interrupts, calls `0x004C8` and reenables interrupts at `0x00566`. The initialization wrapper invokes three routines in order.

| Entry | Register operations |
|---|---|
| `0x00496` | Sets bit 7 at extended register `0xF00F5` and clears extended registers `0xF0077`, `0xF02F0` and `0xF0078`. |
| `0x004A4` | Clears CMC at `0xFFFA0`, sets CSC bits 7 and 6 at `0xFFFA1`, clears CKC bits 4 and 6 at `0xFFFA4`, writes `0x10` to `0xF00F3`, then clears CSC bit 0. |
| `0x004BB` | Clears extended registers `0xF0060`, `0xF006C` and `0xF006E`, then writes 1 to `0xF0076`. |

**[I]** On the RL78/G13 interpretation, this selects the high-speed internal oscillator and stops the external main and subsystem oscillators. Register `0xF00F3` is consistent with OSMC, and `0xF0076` with ADPC.

Several independent code observations support **24 MHz** as the nominal `fCLK`.

- **[P]** The oscillator option byte is `E0` at `0x000C2`.
- **[P]** The flash initialization descriptor receives decimal 24 at `0x00620`. The initialization routine reads its second byte at `0x00C3D`.
- **[P]** The data-flash configuration contains another `18` hex value at `0x190D9`.
- **[P]** The scheduler sets the TAU prescaler to 5 and the channel-1 reload value to 750 at `0x065FC–0x0661C`.
- **[HW]** The observed IR protocol uses a 4,500 + 4,500 µs leader. **[I]** The capture thresholds at `0x07CEC–0x07CFA`, 6,451 through 7,051 counts, encompass the expected 6,750 counts for 9 ms at 750 kHz.

**[I]** These values agree with a 24 MHz clock divided by 32 for the relevant TAU clock. No direct clock-frequency measurement is available.

### 3.3 Startup integrity marker and alternate path

**[P]** After enabling interrupts, `0x00569` calls `0x004D4`. The latter checks 16 consecutive bytes starting at `0x1FC00`. Each byte must equal its zero-based position. The supplied image satisfies the entire check.

**[P]** The comparison loop at `0x004E6–0x0050B` records a mismatch in bit 0 of `0xFE20`. A clear bit at `0x00510` takes the normal return path.

**[P]** A mismatch instead reaches `0x00514–0x00559`. This path initializes the GPIO communication interface, changes several outputs, sets `0xF90B`, performs a delay, transmits a two-byte message through `0x00B6B`, and repeatedly calls `0x00771`.

**[I]** This is an alternate firmware-recovery or update environment. Its command processor and flash-related helper calls occupy much of `0x0057E–0x00E92`. The marker is a fixed sequence check. It does not constitute a checksum over the full 128 KiB image.

### 3.4 Application initialization order

**[P]** Normal startup proceeds through `0x0056D → 0x054A9`. The following table preserves the order of the calls in that routine. Subsystem names are **[I]** where the firmware provides no explicit name.

| Call site | Entry | Purpose |
|---|---|---|
| `0x054AA` | `0x062DD` | Capture reset-factor register RESF at `0xFFFA8` into `0xD493`, clear `0xD494`. |
| `0x054AE` | `0x06811` | Initial delay and power-related P0/P14 configuration. |
| `0x054B2` | `0x06BE9` | Clear and load the settings image, see chapter 02. |
| `0x054B6` | `0x06888` | Wrapper ending at the empty routine `0x06BE8`. |
| `0x054BA` | `0x06DA6` | Load region, identify model and configure model-dependent GPIO. |
| `0x054BF` | `0x05445` | Validate settings and initialize defaults if needed, see chapter 02. |
| `0x054C3` | `0x05133` | Initialize the application event queue and listener table. |
| `0x054C7` | `0x06653` | Initialize and start the timer scheduler. |
| `0x054DB` | `0x06690` | Register the foreground-work callback `0x0549C`. |
| `0x054E1` | `0x05351` | Load power-related settings and initialize power-state variables, see chapter 07. |
| `0x054E5` | `0x14E7C` | Initialize serial channel and clear its callback, see chapter 09. |
| `0x054E9` | `0x0B175` | Initialize the command interface and its periodic transmitter, see chapter 09. |
| `0x054ED` | `0x15732` | Load Hotel-related settings and register its event listener, see chapter 10. |
| `0x054F1` | `0x17356` | Load Shop/display-mode state, see chapter 10. |
| `0x054F5` | `0x09D40` | Initialize audio settings and register the audio listener, see chapter 06. |
| `0x054F9` | `0x13061` | Configure P5.4/P5.5 and register the fastest periodic callback. |
| `0x054FD` | `0x130C2` | Install UART receiver `0x133DD` and the UART event listener, see chapter 09. |
| `0x05501` | `0x143B2` | Clear service-active flag `0xE579` and counter `0xE580`, see chapter 10. |
| `0x05505` | `0x09318` | Construct the model-dependent source list and register its listener, see chapter 05. |
| `0x05509–0x0550F` | `0x06EF5 → 0x17726` | Select and initialize a display implementation, see chapter 04. |
| `0x05513–0x05519` | `0x06F25 → 0x17D39` | Configure the ADC using the model's channel count. |
| `0x0551D–0x05524` | `0x06F15 → 0x06F66` | Initialize panel input and IR reception, see chapters 03 and 04. |
| `0x05528–0x05537` | `0x0E2AD`, `0x10853`, `0x0CBF5` | Initialize the CEC and HDMI paths when `0x06ED4` returns 1, see chapter 08. |
| `0x05543` | `0x02AF1` | Empty routine in this build. |
| `0x05547–0x05563` | `0x176E0–0x176FE` | Check Shop modes 2–5 and conditionally call power-up entry `0x0574B`. |
| `0x05567` | `0x17E89` | Configure P1.3 as an output and drive it low. |

**[P]** The settings validation at `0x06CE5` expects bytes `0C 22` at offsets `0x58–0x59`. The boot caller passes zero to `0x05445`, which bypasses default initialization when that signature is valid (`0x05447–0x05450`).

**[P]** After `0x054A9` returns, the application calls `0x062B9` at `0x00571`. This checks a separate four-byte persistent item through `0x06D4F`. A nonzero first byte causes the item to be cleared, the power-related setting at offset 3 to be cleared and the `DONE` display routine `0x17A2C` to run.

### 3.5 Watchdog and restart

**[P]** No direct watchdog-refresh write to the expected WDTE register at `0xFFFAB` was identified in the executable regions. The main loop at `0x00575–0x0057B` contains no explicit watchdog service.

**[I]** This agrees with the watchdog-disabled interpretation of option byte `EF` at `0x000C0`.

**[P]** A deliberate restart-related routine exists at `0x0556D`. It constructs a segment-zero address of `0x0008C` and calls it indirectly at `0x0557F`. The byte there is `FF`, decoded as `BRK1`. The alternate startup code also calls `0x0008C` at `0x00915`.

**[U]** The exact reset mechanism following that instruction is unresolved. The restart-related service operations are covered in chapter 10.

## 4. Timer scheduler

### 4.1 Hardware time base

**[P]** Scheduler initialization at `0x06653` clears eight records, then calls `0x065F8` and `0x0662A`. These configure and start timer array unit 0, channel 1.

| Register | Configuration | Code |
|---|---|---|
| PER0, `0xF00F0` | Enable TAU0 | `0x065F8` |
| TPS0, `0xF01B6` | `0x0005` | `0x065FC–0x065FF` |
| TT0, `0xF01B4` | Set channel-1 stop trigger during configuration | `0x06602–0x06609` |
| TMR01, `0xF0192` | `0x0000` | `0x06618–0x06619` |
| TDR01, `0xFFF1A` | `0x02EE`, decimal 750 | `0x0661C` |
| Interrupt mask, `0xFFFE6` | Clear bit 5 to enable channel 1 | `0x0662A–0x0662D` |
| TS0, `0xF01B2` | Set channel-1 start trigger | `0x06630–0x06637` |

**[I]** With `fCLK = 24 MHz`, the selected prescaler gives 750 kHz. A reload value of 750 corresponds to a nominal 1 ms interrupt. Under the usual inclusive TAU interval-timer count, the calculated interval is approximately 1.00133 ms.

**[I]** This chapter uses the firmware's nominal millisecond units. A 40-count task therefore runs at approximately 40 ms. The corresponding inclusive-count estimate is 40.053 ms, before oscillator tolerance and interrupt latency.

**[P]** The scheduler interrupt enters through vector `0x0002E`, reaches `0x00337` and calls `0x06765`. The software maintains an additional 32-bit interrupt counter at `0xE81A/0xE81C`, incremented at `0x06803–0x0680C`.

### 4.2 Registration records

**[P]** The scheduler table occupies `0xD4C6–0xD525`. There are eight records of 12 bytes each. The address calculation at `0x066A1–0x066AA` multiplies the slot index by 12.

| Record offset | Size | Meaning | Evidence |
|---|---:|---|---|
| `+0x00` | 2 | Callback address, low word | `0x066C6–0x066C8` |
| `+0x02` | 1 | Callback segment | `0x066C2–0x066CB` |
| `+0x03` | 1 | Padding or unused byte | `0x06667–0x06681` |
| `+0x04` | 4 | Period in scheduler counts | `0x066D7–0x066DF` |
| `+0x08` | 4 | Current elapsed count, initialized by the caller | `0x066EB–0x066F3` |

**[P]** Registration entry `0x06690` searches for the first null callback, installs the three fields and returns success in BC. If all eight slots are occupied, it returns zero at `0x06700–0x06704`.

**[P]** Callback removal by matching address exists at `0x06708`. No direct application caller of this removal routine was found.

**[P]** The dispatcher `0x06765` scans all eight slots in ascending order. For each occupied slot it increments the 32-bit elapsed count, compares it with the period, calls the far callback at `0x067EE` when due, and clears the elapsed count at `0x067FA–0x067FD`.

**[P]** The callbacks execute inside the timer interrupt. The foreground functions that consume their results execute separately.

### 4.3 Registered periodic tasks

**[P]** Six direct calls to `0x06690` exist in the executable image. The following table includes the caller-supplied initial elapsed count, which determines the first firing time.

Periods and first firings are **[I]** nominal milliseconds using the time base above.

| Registration | Callback | Period | Initial count | First firing | Function |
|---|---|---:|---:|---:|---|
| `0x054DB` | `0x0549C` | 40 ms | 0 | 40 ms | Increment foreground-work counter `0xD4B6`. |
| `0x0BAE5` | `0x0B54E` | 10 ms | 7 | 3 ms | Service the outgoing command queue through `0x00B6B`. |
| `0x1307B` | `0x13042` | 1 ms | 0 | 1 ms | While powered on, copy the sampled P5.5 level to P5.4. |
| `0x02B5D` | `0x02D07` | 10 ms | 3 | 7 ms | Alternate ADC-based panel sampler through `0x02CBC`. |
| `0x07BC6` | `0x07C4F` | 40 ms | 35 | 5 ms | Process captured IR frames, repeats and release timeouts. |
| `0x0E2C5` | `0x0E2CF` | 5 ms | 4 | 1 ms | Call the CEC processing sequence at `0x1083B`. |

**[P]** The period and initial-count arguments are visible immediately before each call at `0x054CF–0x054DB`, `0x0BAD5–0x0BAE5`, `0x1306F–0x1307B`, `0x02B4D–0x02B5D`, `0x07BB6–0x07BC6` and `0x0E2B5–0x0E2C5`.

**[P]** HW-H600 normally installs five of these tasks. Its feature byte at `0x031ED` is 1, so `0x06F66` selects `0x15EB0` through `0x06F92` instead of the alternate ADC key driver at `0x02B37`. IR setup still occurs at `0x06FA1`. The CEC task is included because `0x031E8` is 1 and `0x0552D` permits the call to `0x0E2AD`.

**[P]** This corrects a shorthand in earlier analysis. The registration at `0x054DB` installs a counter incrementer. The standby handler itself is called later at `0x05B86` by the foreground dispatcher.

## 5. Foreground loop and software timers

### 5.1 The main loop

**[P]** The permanent foreground loop is only four instructions long, beginning at `0x00575`.

```asm
00575 clrw AX
00576 movw BC, AX
00577 call !0x5af4
0057b br $0x575
```

**[P]** Entry `0x05AF4` tests the 16-bit pending-work counter `0xD4B6`. A zero count immediately returns through `0x05B9C`. Otherwise, `0x05B03` decrements it once and proceeds with a foreground pass.

**[P]** The scheduler callback `0x0549C` contains the corresponding increment at `0x054A2`. Multiple pending ticks can therefore accumulate. The application also deliberately discards accumulated work in some circumstances. The power-up transition clears the counter at `0x059EC`, and the busy-delay routine limits it to one at `0x13005–0x1300E`.

### 5.2 Work performed on an eligible pass

**[P]** The principal call sequence in `0x05AF4` is:

| Call site | Entry | Work |
|---|---|---|
| `0x05B0B` | `0x12F57` | Decrement `0xD4B4`. |
| `0x05B10` | `0x06533` | Power-related ADC sampling and checks. |
| `0x05B14` | `0x0643D` | Conditional automatic power cycling using `0xE812` and `0xD4BE`. |
| `0x05B18` | `0x0B231` | Command-interface and audio-related background processing. |
| `0x05B21` | `0x12F57` | Decrement the startup timer at `0xE7EC`. |
| `0x05B2F` | `0x0574B` | Conditional power-up on startup-timer expiry when `0xD4AC` is 1. |
| `0x05B33` | `0x0638B` | Process a conditional startup/transition sequence. |
| `0x05B46` | `0x1441B` | Service-mode processing, see chapter 10. |
| `0x05B4A` | `0x14EA1` | Serial-interface timeout processing, see chapter 09. |
| `0x05B4E` | `0x0687E` | Poll the GPIO condition that can set `0xD528`. |
| `0x05B52` | `0x1308C` | Empty hook in this build. |
| `0x05B56` | `0x05193` | Dispatch one queued application event. |
| `0x05B5A` | `0x131F3` | UART-related foreground processing, see chapter 09. |
| `0x05B65` | `0x10859` | Model-gated CEC processing, see chapter 08. |
| `0x05B69` | `0x0E2CE` | Empty hook in this build. |
| `0x05B75` | State switch | Dispatch according to `0xD49A`. |

**[P]** Two early exits affect the latter part of this sequence. A return value of 1 from `0x0638B` calls `0x06FDC` and exits at `0x05B3E`. A value of 1 in `0xD49B` bypasses the remaining work at `0x05B40–0x05B44`.

**[P]** The startup timer at `0xE7EC` is initialized from ROM `0x1BA86` to decimal 100. It expires after three calls to the 40-unit countdown helper. **[I]** This represents a nominal 120 ms of eligible foreground work.

### 5.3 Power-state dispatch

| `0xD49A` | State | Call site | Handler |
|---:|---|---|---|
| 0 | Standby | `0x05B86` | `0x05933` |
| 1 | Power-up transition | `0x05B8C` | `0x0595D` |
| 2 | On | `0x05B92` | `0x05A49` |
| 3 | Power-down transition | `0x05B98` | `0x05AB9` |

**[P]** The switch is at `0x05B75–0x05B9B`. Corresponding state writes occur at `0x05352`, `0x056BF`, `0x059EF`, `0x0580C` and `0x05AD3`. See chapter 07.

**[P]** The normal on-state path at `0x05A49` calls the display update at `0x17786`, version state machine at `0x05FE1`, source processing at `0x09784`, panel processing at `0x06FDC`, automatic power-off at `0x0560A`, audio processing at `0x0A083`, pending settings flush at `0x06C6F` and Shop-mode processing at `0x173C5`. Several intervening tests can end that pass early (`0x05A4D–0x05A83`).

### 5.4 Countdown helpers

**[P]** Two widely used helpers implement the same countdown algorithm at different widths.

| Entry | Counter width | Subtraction | Expiration |
|---|---:|---|---|
| `0x12F57` | 16 bits | `0x12F5F–0x12F68` | `0x12F6C–0x12F7C` |
| `0x12F80` | 32 bits | `0x12F87–0x12FAB`, using `0x001F6` | `0x12FAE–0x12FC7` |

**[P]** Both take a pointer and a second argument governing the return value for an already-zero timer. Their equivalent behavior is:

```text
if counter >= 41:
    counter = counter - 40
    return 0
if counter != 0:
    counter = 0
    return 1
return supplied_zero_result
```

**[I]** When called once per eligible 40 ms foreground pass, the nominal duration is:

`ceil(initial value / 40) × 40 ms`

| Initial value | Calls until expiration | Nominal duration | Example |
|---:|---:|---:|---|
| `0x0064` | 3 | 120 ms | Startup timer, `0x1BA86`, `0x05B21` |
| `0x03E8` | 25 | 1 s | Anynet+ commit, `0x05D5A–0x05D5D`, `0x05C81` |
| `0x07D0` | 50 | 2 s | Optical standby detector, `0x05678`, `0x0568D` |
| `0x1B58` | 175 | 7 s | Power-related countdown, `0x053CE`, `0x05A55` |
| `0x0016E360` | 37,500 | 25 min | Source inactivity timer, `0x05618–0x0562A` |

**[P]** These helpers advance when called. Conditional paths and early returns can suspend a countdown. The busy-delay routine at `0x12FCB` instead executes nested instruction loops and adjusts the pending-work count before returning. The shorter delay at `0x13015` uses a separate loop.

## 6. Application events and message queues

### 6.1 The shared event queue

**[P]** Initialization entry `0x05133` clears both the event queue and the independent listener table.

| RAM | Size | Purpose |
|---|---:|---|
| `0xD3EE–0xD465` | 120 bytes | 20 event records of six bytes each |
| `0xD466` | 1 byte | Number of pending events |
| `0xD468–0xD48F` | 40 bytes | Ten four-byte listener slots |
| `0xD490` | 1 byte | Number of registered listeners |

**[P]** Listener registration at `0x05197` rejects a null callback and rejects registrations once the count reaches ten. It stores the low address word and segment, then increments `0xD490` at `0x051C4`.

**[P]** The event-posting routine is `0x051CC`. It checks queue capacity at `0x051D1`, validates the first two arguments at `0x051DA–0x051F9`, and appends a record at `0x051FC–0x0523F`. It returns 1 for success and 0 for rejection.

| Event offset | Size | Meaning |
|---|---:|---|
| `+0` | 1 | Group or originating subsystem, accepted values 1–13 |
| `+1` | 1 | Event ID, accepted values 1–49 |
| `+2` | 1 | First byte argument |
| `+3` | 1 | Second byte argument |
| `+4` | 2 | Additional word or near pointer |

**[P]** Field stores occur at `0x05204`, `0x05213`, `0x05221`, `0x0522F` and `0x0523D`. The group arrives in AX, with the remaining four arguments on the stack.

### 6.2 Dispatch behavior

**[P]** The foreground call at `0x05B56` reaches `0x05193 → 0x05246`. If both counts are nonzero, the dispatcher passes the oldest event to every registered listener in registration order (`0x05257–0x0528E`).

**[P]** The indirect call occurs at `0x05289`. Listener return values do not terminate the broadcast. Afterward, `0x05290–0x05313` moves the remaining records down by one position, clears the old tail and decrements `0xD466` at `0x0534C`.

**[P]** Only one queue entry is removed per dispatcher call. A listener can post additional messages while handling the current one. For example, event ID 12 reaches the power listener at `0x05F6E` and the source listener at `0x09BB3`, both of which generate further events.

**[I]** The nominal maximum drain rate is therefore 25 events per second when the foreground dispatcher runs every 40 ms. Other foreground gates can reduce that rate.

### 6.3 Registered listeners

**[P]** Eight registration sites were identified. The following table lists the event IDs explicitly recognized by their switches, in decimal. Names are inferred from the operations and associated strings.

| Registration | Listener | Subsystem | Recognized IDs and filters |
|---|---|---|---|
| `0x053DA` | `0x05F12` | Power and system state | Ignores group 4. IDs 1, 12, 45, 47, 49. |
| `0x1576A` | `0x15B10` | Hotel-related functions | Ignores groups 1 and 4. IDs 33, 34, 44. |
| `0x09DAB` | `0x0A651` | Volume and mute | Ignores groups 4 and 9. IDs 2, 3, 4, 5, 10. |
| `0x130DA` | `0x1422E` | UART status and deferred replies | Group 3 ID 42, group 5 IDs 19 and 43. Ignores group 13. |
| `0x086DE` | `0x08A2E` | Bluetooth | Ignores group 8. IDs 36, 37, 38. |
| `0x151BB` | `0x1560A` | TV SoundConnect | Ignores group 11. IDs 36, 37, 38. |
| `0x09326` | `0x09B6D` | Source manager | Ignores group 4. IDs 12, 15, 16, 18, 24, 40, 41, 46, 48. |
| `0x108B3` | `0x1129E` | CEC application layer | IDs 1, 2, 10, 13–17, 19–22, 25–27, 39, 42. Additional group checks apply. |

**[P]** The two source-specific listeners are registered by the constructors at `0x086AB` and `0x1518A`. Both constructors appear in the HW-H600 source list at `0x1BBFC–0x1BC17`. The CEC listener is installed through the model-gated call at `0x05533`.

**[P]** An unusual group test appears at `0x112A4–0x112B0`. The first comparison branches directly to ID decoding for any group other than 3. The subsequent comparison against 10 is reached only for group 3. Consequently, group 3 is excluded at entry, while group 10 reaches the ID switch.

### 6.4 Event producers

**[P]** A static census of the 101 direct calls to `0x051CC` produced the following group and ID assignments. Counts are call sites, not measured message frequencies.

| Group | Sites | IDs posted, decimal | Representative call sites |
|---:|---:|---|---|
| 3 | 25 | 1, 3, 4, 10, 12, 15, 16, 18, 24, 33, 34, 42, 44, 49 | `0x0E44D`, `0x108CC`, `0x11AC4`, `0x11CD3` |
| 4 | 25 | 1, 13, 14, 15, 16, 17, 27, 39 | `0x056CC`, `0x05C74`, `0x05FA3`, `0x09BC7` |
| 5 | 9 | 19, 20, 21, 25, 43 | `0x0CBD8`, `0x0CBED`, `0x0CD9F`, `0x0CEA9` |
| 6 | 3 | 1, 16 | `0x0EC74`, `0x0EC8A`, `0x0ECA9` |
| 7 | 2 | 35 | `0x087A2`, `0x087FA` |
| 9 | 19 | 2, 8, 10, 11 | `0x09D20`, `0x0A022`, `0x0A572`, `0x0A68F` |
| 10 | 16 | 1–5, 10, 36–38, 41, 45, 47, 48 | `0x0ABCA`, `0x0AC1B`, `0x0AEB4`, `0x0AF38` |
| 11 | 1 | 46 | `0x1569E` |
| 13 | 1 | 42 | `0x14199` |

Several event meanings can be established from both ends of the exchange.

| ID | Interpretation and evidence |
|---:|---|
| 1 | **[P]** Power command/status. `0x05F3A–0x05F58` handles wake and shutdown requests. Group 4 posts transition and stable-state values at `0x056CC`, `0x05823`, `0x059C9` and `0x05ADE`. |
| 2 | **[I]** Absolute volume. `0x0A697–0x0A69B` passes the byte to `0x0A295`. The CEC listener updates `0xE089` at `0x1137F–0x113A9`. |
| 3, 4 | **[I]** Volume up and down. CEC key values `0x41` and `0x42` generate them at `0x11AC4` and `0x11AE6`. The audio listener calls `0x0A2D9` and `0x0A314`. |
| 10 | **[I]** Mute command/status. The audio listener calls `0x0A61D` and posts a group-9 response at `0x0A681–0x0A68F`. |
| 12 | **[I]** Request for initial system state. Posted at `0x108CC` and answered by the power and source listeners at `0x05F6E` and `0x09BB3`. |
| 13, 14 | **[P]** Anynet+ change and initial-state reports, carrying `0xD497` and the result of `0x0A0A9`, at `0x05C64–0x05C74` and `0x05F93–0x05FA3`. |
| 16 | **[I]** Source notification. Source constructors and transitions post it at `0x08418`, `0x0854A`, `0x087B3`, `0x08B50`, `0x08CA8`, `0x08DCD` and `0x15286`. |
| 36–38 | **[I]** Bluetooth-link events shared between the Bluetooth and TV SoundConnect listeners. IDs 37 and 38 pass the final word to their handlers at `0x08A50–0x08A5A` and `0x1562C–0x15636`. |
| 39 | **[P]** Report of the `AIRTRACK ON` setting at `0xD498`, posted at `0x05E1E`, `0x05EA1` and `0x05FB5`. |

**[U]** Several posted IDs have no matching case in the eight identified listener switches. Their presence establishes message generation but does not establish a resulting action.

### 6.5 Other queues

The shared event system is only one of the firmware's communication mechanisms.

| RAM | Mechanism | Evidence |
|---|---|---|
| `0xDCE8–0xDDA9` | **[P]** Outgoing command buffer with ten 18-byte slots, lengths at `0xDD9C`, write/read indices at `0xDDA6/0xDDA7`, and count at `0xDDA8`. Enqueue at `0x0B590`, transmit at `0x0B54E`. Reaching count ten calls the clearing routine `0x0B53E`. | `0x0B53E–0x0B5D8`, see chapter 09 |
| `0xDEBA–0xDED5` | **[P]** Seven four-byte CEC queue descriptors initialized at `0x1075B`. Their first three bytes hold head, tail and count. | `0x0E126`, `0x0E164`, `0x0E1B9`, see chapter 08 |
| `0xDED6–0xE03D` | **[P]** Shared pool of twenty 18-byte linked records. The first byte links records, and the remainder holds message data. | `0x0E0C0–0x0E111`, `0x0E18B–0x0E1B4` |
| `0xE13C–0xE150` | **[P]** CEC action count and nominal 20-byte action list. Append at `0x12A19`, insert at the front at `0x12A31`, dispatch at `0x12C31`. | `0x12A19–0x12A71`, `0x12C31–0x12C6F` |
| `0xE51D–0xE51F` | **[P]** A deferred key value and its countdown. Expiration invokes `0x07A00` with input source 2. | `0x131D2–0x131F2`, see chapters 03 and 09 |

**[P]** The CEC action-list append routine writes the new byte before limiting the count to 20 (`0x12A1B–0x12A2B`). Its count limit alone does not establish how repeated posts at capacity are handled.

## 7. Model identification and feature configuration

### 7.1 Selecting the board variant

**[P]** Model initialization begins at `0x06DA6`. It reads the region byte from settings offset `0x20` into `0xD5B0`, calls the hardware selector at `0x06D64`, and then calls the model-specific GPIO initializer at `0x162F2`.

**[P]** The hardware selector configures two inputs through `0x0698C` and reads them through `0x06A77`.

| Selector | Direction configuration | GPIO read |
|---:|---|---|
| 0 | `0x068C4`, PM7.3 input | `0x06AE0`, P7.3 |
| 1 | `0x068C9`, PM7.2 input | `0x06AF2`, P7.2 |

**[P]** The first sample supplies bit 0 and the second bit 1 of a temporary value (`0x06D7C–0x06D90`). The actual selection logic is at `0x06D92–0x06DA4`.

| P7.3 | P7.2 | Temporary value | `0xD5B1` | Model |
|---:|---:|---:|---:|---|
| 0 | 0 | 0 | 5 | HW-HM60 |
| 1 | 0 | 1 | 4 | HW-H600 |
| 0 | 1 | 2 | 4 | HW-H600 |
| 1 | 1 | 3 | 4 | HW-H600 |

**[P]** The subtraction at `0x06D96` does not control a conditional branch. Every nonzero combination reaches the store of 4 at `0x06DA0`.

**[I]** The two pins are board-variant identification inputs. **[U]** Their physical strap components and actual levels on an individual unit have not been measured.

### 7.2 Model names and pointers

**[P]** `0x06DD6` returns the current model index. `0x06E38` multiplies it by two and reads the corresponding name pointer from RAM `0xE820`, initialized from ROM `0x1BABA`.

| Index | Pointer in ROM | Pointer in RAM | String in ROM | Model |
|---:|---|---|---|---|
| 0 | `0x1BABA` | `0xE820` | `0x03140` | HW-H350 |
| 1 | `0x1BABC` | `0xE822` | `0x03148` | HW-H355 |
| 2 | `0x1BABE` | `0xE824` | `0x03150` | HW-H450 |
| 3 | `0x1BAC0` | `0xE826` | `0x03158` | HW-H550 |
| **4** | **`0x1BAC2`** | **`0xE828`** | **`0x03160`** | **HW-H600** |
| 5 | `0x1BAC4` | `0xE82A` | `0x03168` | HW-HM60 |
| 6 | `0x1BAC6` | `0xE82C` | `0x03170` | HW-H530 |
| 7 | `0x1BAC8` | `0xE82E` | `0x03178` | HW-H570 |
| 8 | `0x1BACA` | `0xE830` | `0x03180` | HW-H500 |
| 9 | `0x1BACC` | `0xE832` | `0x03188` | HW-H7500 |
| 10 | `0x1BACE` | `0xE834` | `0x03191` | HW-H430 |

**[P]** Service code 99 uses `0x06E38` at `0x149B3` and advances the returned pointer by three at `0x149B9`. The HW-H600 display therefore receives `H600`. See chapter 10.

**[P]** Separate firmware-identification strings also exist. `0x06EB6` formats `HMS-H600WWM-%s` from `0x03228` with the version at `0x03220`. Other embedded identification formats include `HMS-H550WWB-`, `HMS-H550WWT-%s`, `HMS-H550WWH-%04d`, `HMS-H550WWTX-%s` and `HMS-H550WWRX-%s` at `0x03B67–0x03BB8`.

**[I]** The latter strings are shared component or firmware-reporting identifiers. They are separate from the eleven product-name entries.

### 7.3 Eight-byte feature records

**[P]** The fixed ROM table at `0x031C8–0x0321F` contains eleven eight-byte records. The accessors place the model index in A, clear X, shift AX right by five and add `0x31C8`. For the valid indices this computes `0x031C8 + 8 × index` (`0x06ED4–0x06EDD`).

All values below are decimal. The column headings are byte offsets within each record.

| Index | Model | ROM | +0 | +1 | +2 | +3 | +4 | +5 | +6 | +7 |
|---:|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | HW-H350 | `0x031C8` | 0 | 0 | 0 | 0 | 0 | 1 | 2 | 0 |
| 1 | HW-H355 | `0x031D0` | 0 | 0 | 1 | 0 | 0 | 1 | 2 | 0 |
| 2 | HW-H450 | `0x031D8` | 1 | 1 | 1 | 0 | 0 | 1 | 4 | 0 |
| 3 | HW-H550 | `0x031E0` | 1 | 1 | 1 | 1 | 0 | 1 | 4 | 0 |
| **4** | **HW-H600** | **`0x031E8`** | **1** | **0** | **1** | **0** | **0** | **1** | **7** | **0** |
| 5 | HW-HM60 | `0x031F0` | 0 | 0 | 1 | 0 | 0 | 1 | 7 | 0 |
| 6 | HW-H530 | `0x031F8` | 1 | 0 | 0 | 1 | 0 | 1 | 4 | 0 |
| 7 | HW-H570 | `0x03200` | 1 | 1 | 1 | 1 | 0 | 1 | 4 | 0 |
| 8 | HW-H500 | `0x03208` | 0 | 0 | 1 | 3 | 0 | 1 | 7 | 0 |
| 9 | HW-H7500 | `0x03210` | 1 | 1 | 1 | 1 | 0 | 0 | 1 | 0 |
| 10 | HW-H430 | `0x03218` | 1 | 1 | 0 | 0 | 0 | 0 | 4 | 0 |

### 7.4 Meaning of the feature bytes

| Offset | Accessor | HW-H600 | Decoded use |
|---|---|---:|---|
| `+0` | `0x06ED4` | 1 | **[P]** Default Anynet+ value at `0x053F5–0x053FA`. Enables HDMI/CEC initialization at `0x05528–0x05537` and periodic processing at `0x05B5E–0x05B69`. |
| `+1` | No accessor established | 0 | **[U]** Varies between models. The adjacent routine `0x06EE3` returns a constant zero. |
| `+2` | `0x06EE5` | 1 | **[P]** Default for `0xD498` at `0x0540A–0x05418`. Its messages are `AIRTRACK ON DISABLE` and `AIRTRACK ON ENABLE` at `0x030D2` and `0x030E7`. Also affects source-key behavior at `0x07299` and `0x09875`. |
| `+3` | `0x06EF5` | 0 | **[P]** Display implementation selector at `0x05509–0x0550F`. Also controls Dimmer availability at `0x07282`, combined-message style at `0x05CCA`, and power sequencing delays at `0x0682F–0x0684A`. |
| `+4` | `0x06F05` | 0 | **[P]** Initializes `0xD499`, saved at settings offset `0x3A` (`0x0541E–0x0542E`). Gates another feature test at `0x0BF1B`. **[U]** Functional name unresolved. All eleven records contain zero. |
| `+5` | `0x06F15` | 1 | **[P]** Panel input implementation selector at `0x0551D–0x05524` and `0x06F66–0x06F96`. Also affects the shutdown delay at `0x0684F`. |
| `+6` | `0x06F25` | 7 | **[P]** ADC channel-count parameter passed to `0x17D39`. Stored at `0xE77C`; conversion requests are bounded against it at `0x17DAD–0x17DB9`. |
| `+7` | No accessor established | 0 | **[U]** All records contain zero. Possibly padding. |

**[P]** Hardware-derived model selection and stored user preferences are distinct. The default-setting routine `0x053E0` clears Power Link at `0x053E5` independently of the feature record. It obtains the default Anynet+ value from `0x06ED4` and stores it at `0xD497`. See chapter 07.

**[P]** The `AIRTRACK ON` value at `0xD498` is distinct from the setting read by `0x08A94` at `0xE8F6`, whose displayed labels at `0x03292` and `0x032A6` explicitly say `BLUETOOTH POWER`.

### 7.5 Additional model predicates

**[P]** Several model-dependent decisions use direct arithmetic comparisons against `0xD5B1`. They do not read the feature record.

| Entry | Indices returning 1 | HW-H600 | Evidence of use |
|---|---|---:|---|
| `0x06DDD` | 4, 5, 8, 9 | 1 | Membership comparisons at `0x06DDD–0x06E04`. No direct caller identified. |
| `0x06E05` | All except 6 | 1 | Key and audio paths at `0x07222`, `0x0722E`, `0x072B9`, `0x0CA6D`. |
| `0x06E12` | 1, 3, 6, 7 | 0 | Key and audio paths at `0x0717D`, `0x07195`, `0x071AD`, `0x071EB`, `0x0CA7D`. |
| `0x06F35` | 0, 1, 3, 7 | 0 | Anynet+ hold handling at `0x05D66`. |
| `0x06F47` | All except 4 and 5 | 0 | Combined Anynet+/Power Link behavior at `0x05D6D–0x05D98`. |
| `0x06F54` | 2, 4, 5 | 1 | Anynet+ hold eligibility at `0x07127–0x0712E`. |

**[P]** Model 4 therefore takes the simple Anynet+ display path during the hold operation at `0x05D3E`. The combined setting behavior is bypassed by the result of `0x06F47`.

**[P]** GPIO setup also includes model-specific code. `0x162F2` routes index 4 through `0x1631C` to `0x162A3`, which configures outputs on ports 0, 1, 2, 5 and 14. The corresponding dispatch for indices 0–1, 2 and 3 uses `0x16174`, `0x16211` and `0x16260` respectively.

### 7.6 Region selection

**[P]** Region is maintained separately at `0xD5B0`. `0x06DA6` loads it from settings offset `0x20`, `0x06DBF` sets the default to 1, and `0x06E4C` accepts new values below 4.

Two parallel string-pointer tables are initialized from ROM `0x1BAD0` and `0x1BAD8` into RAM `0xE836` and `0xE83E`.

| Region value | `0x06E6A` string | `0x06E90` string | Text |
|---:|---|---|---|
| 0 | `0x03199` | `0x031B0` | `NONE` |
| 1 | `0x031AA` | `0x031C1` | `WORLD` |
| 2 | `0x0319E` | `0x031B5` | `CHINA` |
| 3 | `0x031A4` | `0x031BB` | `KOREA` |

**[P]** The order is established by the switches at `0x06E6B–0x06E8C` and `0x06E91–0x06EB2`. The two routines map unrecognized values to `NONE`. Service-mode display and setting calls occur at `0x149A3`, `0x14AA3` and `0x14AAA`, see chapter 10.

### 7.7 Per-model source configuration

**[P]** A second model table begins at ROM `0x1BCA4`, copied to RAM `0xEA0A`. It consists of eleven four-byte records. `0x092A3` copies the selected record to `0xD836–0xD839`.

The fields are:

- **[P]** `+0`, number of source constructors, used at `0x092BF`.
- **[P]** `+1`, ordinary source-cycle limit, used at `0x09383`.
- **[P]** `+2`, pointer to a RAM list of four-byte far-function entries, used at `0x092C7`.

The source abbreviations below follow the descriptor names and IDs established by the constructors.

| Index | Model | Count | Cycle | List ROM | List RAM | Source IDs in list order |
|---:|---|---:|---:|---|---|---|
| 0 | HW-H350 | 3 | 3 | `0x1BBA4` | `0xE90A` | 0, 1, 5 |
| 1 | HW-H355 | 5 | 5 | `0x1BBB0` | `0xE916` | 0, 1, 3, 4, 5 |
| 2 | HW-H450 | 7 | 6 | `0x1BBC4` | `0xE92A` | 0, 1, 2, 3, 4, 5, 6 |
| 3 | HW-H550 | 7 | 6 | `0x1BBE0` | `0xE946` | 0, 1, 2, 3, 4, 5, 6 |
| **4** | **HW-H600** | **7** | **6** | **`0x1BBFC`** | **`0xE962`** | **0, 1, 2, 3, 4, 5, 6** |
| 5 | HW-HM60 | 5 | 5 | `0x1BC18` | `0xE97E` | 0, 1, 3, 4, 5 |
| 6 | HW-H530 | 6 | 5 | `0x1BC2C` | `0xE992` | 0, 1, 2, 3, 5, 6 |
| 7 | HW-H570 | 7 | 6 | `0x1BC44` | `0xE9AA` | 0, 1, 2, 3, 4, 5, 6 |
| 8 | HW-H500 | 5 | 5 | `0x1BC60` | `0xE9C6` | 0, 1, 3, 4, 5 |
| 9 | HW-H7500 | 7 | 6 | `0x1BC74` | `0xE9DA` | 0, 1, 2, 3, 4, 5, 6 |
| 10 | HW-H430 | 5 | 5 | `0x1BC90` | `0xE9F6` | 0, 1, 3, 4, 5 |

**[P]** The HW-H600 record at `0x1BCB4` contains `07 06 62 E9`. Its constructor list produces the following descriptors.

| ID | Source | Constructor | Descriptor ROM |
|---:|---|---|---|
| 0 | D.IN | `0x08AC9` | `0x03774` |
| 1 | AUX | `0x084CE` | `0x03642` |
| 2 | HDMI | `0x08C24` | `0x037D8` |
| 3 | BT | `0x086AB` | `0x036B2` |
| 4 | TV SoundConnect | `0x1518A` | `0x03D7A` |
| 5 | USB | `0x08D50` | `0x0383C` |
| 6 | TV ARC | `0x08393` | `0x035DE` |

**[P]** `0x092BC–0x092EB` invokes each constructor with the address of its destination slot in `0xD822`. The source ID is at descriptor offset `0x32`, read by `0x0939E`.

**[P]** Model 6 has an additional special-case constructor call at `0x092ED–0x09314` that writes the final constructor's result to `0xD82E`.

For source selection and ARC behavior, see chapter 05.

## 8. Memory map

### 8.1 Code-flash organization

**[I]** The following ranges describe the dominant function of each region. Several contain common helpers, embedded constants or routines belonging to neighboring subsystems. The entry addresses provide the supporting code references.

| Approximate ROM range | Principal contents and entry points |
|---|---|
| `0x00000–0x000D7` | Reset and interrupt vectors, low-address flash support, option bytes and security ID. |
| `0x000D8–0x00239` | Runtime startup and arithmetic helpers, `0x000D8`, `0x00184`, `0x001F6`. |
| `0x0023A–0x0048E` | GPIO, timer, serial and DMA interrupt handlers. |
| `0x0048F–0x0057D` | Initial GPIO, oscillator configuration, marker validation and main loop. |
| `0x0057E–0x00E92` | Alternate startup protocol, GPIO transport and flash-support routines, `0x00771`, `0x0095C`, `0x00C04`. |
| `0x02000–0x02AF3` | Software-controlled serial buses and supporting routines, `0x02000`, `0x022A2`, `0x0230D`, `0x02769`, `0x02778`. |
| `0x02AF4–0x02D18` | Alternate ADC/panel input implementation, `0x02B37`, `0x02CBC`. |
| `0x03000–0x05017` | ROM constants, names, strings, display data, source descriptors and audio tables. |
| `0x05018–0x05132` | Data-flash library wrappers, `0x0503C`, `0x050E1`, `0x0510A`. See chapter 02. |
| `0x05133–0x05350` | Shared event framework. |
| `0x05351–0x065F7` | Application initialization, power states, system settings, version display, ADC monitoring. See chapter 07. |
| `0x065F8–0x06810` | Timer hardware and scheduler. |
| `0x06811–0x06BE8` | Power-related GPIO and abstract GPIO selector functions, `0x0698C`, `0x069BB`, `0x06A77`. |
| `0x06BE9–0x06D63` | Settings image, signature, persistence and auxiliary record. See chapter 02. |
| `0x06D64–0x06F65` | Model detection, region strings and feature accessors. |
| `0x06F66–0x07E34` | Panel callbacks, key dispatch, standby keys and IR decoder. See chapters 03 and 04. |
| `0x07E35–0x08392` | Display buffers, glyph rendering and low-level display output. See chapter 04. |
| `0x08393–0x09CB4` | Source implementations and source manager, including `0x09318` and `0x09784`. See chapter 05. |
| `0x09CB5–0x0A7A3` | Audio state, volume and mute functions, `0x09D40`, `0x0A083`, `0x0A61D`. See chapter 06. |
| `0x0A7A4–0x0BD85` | Update progress, command parsing and communication with the audio side, `0x0AC9B`, `0x0B175`, `0x0B590`, `0x0B987`. See chapter 09. |
| `0x0BD86–0x0BE80` | Persistent-record selection and read/write wrappers, `0x0BD8A`, `0x0BDE1`, `0x0BE21`. See chapter 02. |
| `0x0BE81–0x0CBF4` | Sound settings and audio command helpers, `0x0BF1B`, `0x0C1BD`, `0x0C71F`. See chapter 06. |
| `0x0CBF5–0x0E03A` | HDMI-device control, serial transactions and CEC physical timing, `0x0CC69`, `0x0D049`, `0x0DA2B`, `0x0DCFB`. See chapter 08. |
| `0x0E03B–0x12F56` | CEC queues, packet handling, application logic and transmit builders, `0x0E2AD`, `0x10565`, `0x10853`, `0x12A19`. See chapter 08. |
| `0x12F57–0x1308C` | Countdown helpers, busy delays and P5 periodic callback. |
| `0x1308D–0x143B1` | UART parser, protocol handlers and deferred operations, `0x130C2`, `0x13373`, `0x133F2`. See chapter 09. |
| `0x143B2–0x14DB8` | Service menu and test routines, `0x14523`, `0x14579`, `0x148FF`. See chapter 10. |
| `0x14DB9–0x14F69` | UART hardware driver, `0x14E0E`, `0x14F27`, `0x14F45`. See chapter 09. |
| `0x14F6A–0x15189` | Additional update/progress handling, including the `H` progress strings at `0x14FB7` and `0x15081`. |
| `0x1518A–0x156C1` | TV SoundConnect source implementation. See chapters 05 and 09. |
| `0x156C2–0x15EAF` | Hotel-mode settings, events and displays, `0x15732`, `0x1597E`, `0x15B10`. See chapter 10. |
| `0x15EB0–0x16320` | External panel communication, button translation and model GPIO setup, `0x16046`, `0x162F2`. See chapter 04. |
| `0x16321–0x17355` | Additional peripheral/update, serial-display and DMA support, `0x16483`, `0x16E78`, `0x171A4`. |
| `0x17356–0x17710` | Shop/demo modes, `0x17356`, `0x173C5`, `0x17411`. See chapter 10. |
| `0x17711–0x17E88` | Display abstraction, timed screens, Dimmer, ADC and auxiliary timers, `0x17726`, `0x177F4`, `0x1792C`, `0x17D39`. See chapter 04. |
| `0x17E89–0x1906B` | Audio-device register operations, parameter loading, protection checks and software serial bus, `0x17E90`, `0x18010`, `0x189B8`, `0x18F40`. See chapter 06. |
| `0x1906C–0x190DB` | EEPROM-emulation record definitions and flash configuration. |
| `0x190DC–0x1B049` | Renesas storage-library code and flash-support routines. See chapter 02. |
| `0x1B04A–0x1BA7F` | Formatting, memory-copy, string, arithmetic and runtime support, `0x1B04A`, `0x1B4B4`, `0x1B562`, `0x1B60A`. |
| `0x1BA80–0x1BDC5` | Initialized RAM image, 838 bytes. |
| `0x1FC00–0x1FC0F` | Startup validity marker. |

**[P]** The long erased regions, established by scanning the image for consecutive `FF` bytes, are `0x00E93–0x01FFF`, `0x02D19–0x02FFF`, `0x1BDC6–0x1FBFF` and `0x1FC10–0x1FFFF`.

### 8.2 Principal fixed ROM tables

| ROM | Size | Contents and references |
|---|---:|---|
| `0x03000–0x0313F` | 320 bytes | **[P]** Protection, power, Anynet+, version and diagnostic strings. `0x05A23`, `0x05BB9`, `0x0602F`, `0x062EC`. |
| `0x03140–0x03198` | 89 bytes | **[P]** Eleven product-name strings. `0x06E38`. |
| `0x03199–0x031C7` | 47 bytes | **[P]** Two copies of the four region strings and alignment. `0x06E6A`, `0x06E90`. |
| `0x031C8–0x0321F` | 88 bytes | **[P]** Eleven eight-byte model records. `0x06ED4–0x06F34`. |
| `0x03220–0x03237` | 24 bytes | **[P]** MICOM version and formatted identification string. `0x06EB6`. |
| `0x03238–0x03281` | 74 bytes | **[P]** Thirty-seven two-byte key translation records. `0x07035`, `0x0704F`. |
| `0x03282–0x03291` | 16 bytes | **[P]** Two four-entry panel key mappings. `0x0708E`, `0x070D2`. |
| `0x03292–0x032B9` | 40 bytes | **[P]** Bluetooth POWER display strings and alignment. `0x07777`, `0x1BAE6`. |
| `0x032BA–0x03539` | 640 bytes | **[P]** Five-byte glyph records indexed at `0x081DA–0x081DE`. |
| `0x0353A–0x035CF` | 150 bytes | **[P]** Five 30-byte display masks, indexed at `0x08206–0x0820C`. |
| `0x035DE`, `0x03642`, `0x036B2`, `0x03774`, `0x037D8`, `0x0383C`, `0x03D7A` | 56 bytes each | **[P]** Source descriptor records. Callback fields and strings, see chapter 05. |
| `0x03874–0x03B63` | 752 bytes | **[P]** USB, audio, update, sound-effect and tone-control strings. `0x08E0B`, `0x0A0CA`, `0x0BF03`. |
| `0x03B64–0x03FDB` | 1,144 bytes | **[P]** Component identifiers, service, SoundConnect, Hotel and Shop strings, with embedded descriptor and configuration data. `0x13985`, `0x14523`, `0x15985`, `0x1741F`. |
| `0x03FDC–0x0403B` | 96 bytes | **[P]** Two 48-byte display callback tables selected by `0x17726`. |
| `0x0422C` | 30 bytes per frame | **[P]** Display animation data indexed at `0x17BC1–0x17BCA`. |
| `0x043F4–0x04F5D` | 2,922 bytes | **[P]** Audio-device register/value and coefficient tables loaded by `0x17F97`, `0x17FCB` and `0x18010–0x1822A`. |
| `0x04F5E–0x05017` | 186 bytes | **[P]** Additional audio lookup tables, register lists and channel labels. `0x1846B`, `0x1852B`, `0x1878E`, `0x18C15`. |
| `0x1906C–0x19093` | 40 bytes | **[P]** Ten four-byte persistent-record definitions, IDs `0x61–0x6A`. Read at `0x1A190–0x1A1D4`. |
| `0x1909C–0x190DB` | 64 bytes | **[P]** Storage configuration referenced at `0x0504A` and `0x1A3E4`. |

### 8.3 Initialized-data block

**[P]** This table accounts for the complete 838-byte startup copy. Sizes include alignment and scalar state between the named tables.

| ROM start | RAM start | Bytes | Contents |
|---|---|---:|---|
| `0x1BA80` | `0xE7E6` | 8 | Storage-initialization state, pending Anynet+/Airtrack values and startup timer. `0x05019`, `0x053C2`, `0x05B1E`. |
| `0x1BA88` | `0xE7EE` | 18 | Nine Power Link and Anynet+ display pointers. `0x05BB9`, `0x05CAF`, `0x05CD6`, `0x05CEA`. |
| `0x1BA9A` | `0xE800` | 4 | Two `AIRTRACK ON` message pointers. `0x05DDC`. |
| `0x1BA9E` | `0xE804` | 8 | NUL-terminated ` 1005.1` string. `0x0602F` uses its substring at `0xE807`. |
| `0x1BAA6` | `0xE80C` | 20 | Transition state, ADC monitoring, interrupt counter and auxiliary state. `0x0638B`, `0x0643D`, `0x06533`, `0x06803`. |
| `0x1BABA` | `0xE820` | 22 | Eleven model-name pointers. `0x06E38`. |
| `0x1BAD0` | `0xE836` | 16 | Two sets of region pointers. `0x06E6A`, `0x06E90`. |
| `0x1BAE0` | `0xE846` | 12 | Key-related state, Bluetooth POWER message pointers at `0xE84C`, repeat counter at `0xE850`. `0x07109`, `0x07777`, `0x07A35`. |
| `0x1BAEC` | `0xE852` | 148 | Thirty-seven four-byte IR records. `0x07BE4–0x07C2C`. |
| `0x1BB80` | `0xE8E6` | 36 | IR and display state, AUX auto-power-down messages, Bluetooth state strings and USB repeat strings. `0x07C5E`, `0x08686`, `0x088C0`, `0x08E0B`. |
| `0x1BBA4` | `0xE90A` | 256 | Sixty-four four-byte source-constructor entries distributed over eleven lists. `0x092BC–0x092EB`. |
| `0x1BCA4` | `0xEA0A` | 44 | Eleven source-list selection records. `0x092A3`. |
| `0x1BCD0` | `0xEA36` | 36 | Source mapping, speaker-selection messages and audio/communication state. `0x09940`, `0x09D26`, `0x0B028`. |
| `0x1BCF4` | `0xEA5A` | 48 | Twenty-four audio display pointers covering effects, Smart Volume, surround and tone settings. `0x0BF03`, `0x0C0EA`, `0x0C1AC`, `0x0C97D`. |
| `0x1BD24` | `0xEA8A` | 86 | HDMI, CEC, UART and service-related state. `0x0CD6A`, `0x0D018`, `0x0DCFF`, `0x1329D`, `0x14974`. |
| `0x1BD7A` | `0xEAE0` | 16 | Eight TV SoundConnect message pointers. `0x152FD`. |
| `0x1BD8A` | `0xEAF0` | 8 | Panel state and translation values including `53 52 51 50` at `0x1BD8B`. `0x15F75`, `0x16050`. |
| `0x1BD92` | `0xEAF8` | 36 | Shop-mode message pointers and state. `0x1741F`, `0x1748E`, `0x1750E`. |
| `0x1BDB6` | `0xEB1C` | 16 | Dimmer and ON/OFF pointers, ADC-sampler and audio-related state. `0x178C7`, `0x179FF`, `0x02CC8`, `0x185AB`. |

**[P]** The complete version string begins at `0xE804`. Earlier analysis correctly identified the pointer `0xE807` used by the service display. That pointer selects the substring `05.1`, three bytes into the initialized string (`0x1BA9E–0x1BAA5`, `0x0602F–0x06039`).

### 8.4 Important RAM variables

The following catalogue uses **[P]** for the observed storage and references. Descriptive names are **[I]** where their exact original names are unavailable.

| RAM | Meaning | Principal reference |
|---|---|---|
| `0xD300` | Initial stack-pointer value, downward-growing stack | `0x000E1` |
| `0xD382–0xD39B` | Runtime bookkeeping | `0x000E9–0x000FA` |
| `0xD3BC–0xD3C1` | Storage-library request structure | `0x0503C`, `0x050E1`, `0x0510A` |
| `0xD3E6–0xD3E8` | GPIO receive callback | `0x00991`, `0x00308` |
| `0xD3EE–0xD490` | Application events and listeners | `0x05133` |
| `0xD492` | One-shot power-up diagnostic request | `0x059CF–0x059D8`, `0x062E8` |
| `0xD493` | Captured reset factor | `0x062DD–0x062E0` |
| `0xD494` | Power-transition reason | `0x05806`, `0x0630C` |
| `0xD496` | Power Link | `0x053E5`, `0x05659`, see chapter 07 |
| `0xD497` | Committed Anynet+ | `0x053FA`, `0x05DCF` |
| `0xD498` | Committed `AIRTRACK ON` setting | `0x0540F`, `0x05E03` |
| `0xD499` | Model-derived setting at persistent offset `0x3A` | `0x05423–0x0542E` |
| `0xD49A` | Power state | `0x05B75`, `0x05BA0` |
| `0xD49B` | Foreground and key-dispatch inhibit | `0x05B40`, `0x0622A`, `0x07A05` |
| `0xD49C–0xD49F` | 32-bit inactivity countdown | `0x05618–0x0562A` |
| `0xD4A0` | Optical wake countdown | `0x05675–0x05690` |
| `0xD4A2` | Optical detector inhibit/rearm flag | `0x0566E`, `0x0568A`, `0x05802` |
| `0xD4A4`, `0xD4A6` | Deferred setting timers | `0x05D5D`, `0x05EAE` |
| `0xD4AA` | Version-display state | `0x05FD7`, `0x05FE1` |
| `0xD4AC` | Stored power-related startup flag | `0x053B3`, `0x05B29`, `0x062C6` |
| `0xD4B6` | Pending 40 ms foreground passes | `0x054A2`, `0x05B03` |
| `0xD4C0–0xD4C5` | ADC samples for channels 1, 3 and 6 | `0x06562–0x0658C` |
| `0xD4C6–0xD525` | Periodic callback table | `0x06653`, `0x06765` |
| `0xD528` | Latched GPIO power-related condition | `0x06872–0x06882` |
| `0xD52A–0xD583` | 90-byte settings image | `0x06BE9`, `0x06CA8`, see chapter 02 |
| `0xD584` | Pending settings-write countdown | `0x06C6F`, `0x06CA2` |
| `0xD5A8–0xD5AB` | Auxiliary four-byte persistent item | `0x06D33`, `0x06D4F` |
| `0xD5B0` | Region index | `0x06E45`, `0x06E4C` |
| `0xD5B1` | Model index | `0x06D9A`, `0x06DA0`, `0x06DD6` |
| `0xD5B2` | Formatted firmware-identification buffer | `0x06EC4` |
| `0xD5D2` | Panel-input implementation selector | `0x06F69` |
| `0xD5D8` | Key-hold countdown | `0x07638`, `0x07688`, see chapter 03 |
| `0xD5DC–0xD626` | IR decoding, repeat tracking and callback state | `0x07B81`, `0x07C4F`, `0x07CC2` |
| `0xD62A–0xD705` | Two display work records, 110 bytes each | `0x07E59–0x07E62`, `0x081CD` |
| `0xD706`, `0xD725` | 31-byte display buffers | `0x07E35–0x07E4D`, see chapter 04 |
| `0xD822` | Runtime source-descriptor pointer array | `0x092CF`, `0x093A3` |
| `0xD836–0xD839` | Active source-list configuration | `0x092B5` |
| `0xD83A`, `0xD83B` | Current and pending source-list indices | `0x09258–0x09278`, `0x0937D` |
| `0xD83C` | Source-mute-related state | `0x099C8`, `0x09A50`, see chapter 05 |
| `0xD856` | Volume level | `0x09D49`, `0x0A005`, `0x0A0A9`, see chapter 06 |
| `0xDCE8–0xDDA9` | Outgoing command queue | `0x0B53E`, `0x0B590` |
| `0xDEBA–0xE03E` | CEC queue descriptors and packet pool | `0x1075B`, `0x0E0C0` |
| `0xE086–0xE0AA` | CEC application flags, volume copy, address and timers | `0x1085D`, `0x1137F`, `0x11450` |
| `0xE13C–0xE150` | CEC action list and count | `0x12A19`, `0x12C31` |
| `0xE437` | UART receive-parser state | `0x13373` |
| `0xE43B`, `0xE43C` | UART command and payload base | `0x133AA`, `0x133D5`, see chapter 09 |
| `0xE568` | Service function number | `0x143C0`, `0x143E1` |
| `0xE579` | Service-active flag | `0x143B2`, `0x143BA`, `0x143EF`, see chapter 10 |
| `0xE57B–0xE57D` | Service digit count and two digits | `0x143E6–0x143F5` |
| `0xE592–0xE594` | UART receive callback | `0x14EBE–0x14EC4`, `0x14F27` |
| `0xE5F7`, `0xE5F8` | Hotel-related setting and temporary control state | `0x15732`, `0x1597E` |
| `0xE616–0xE618` | Panel callback | `0x15ECC–0x15ED1` |
| `0xE634–0xE636` | DMA callback | `0x171C0–0x171C5` |
| `0xE6BC` | Shop/demo mode | `0x17359`, `0x176D6–0x17710` |
| `0xE6CC` | Current display state ID | `0x1793C`, `0x17969` |
| `0xE6D6` | Dimmer state | `0x178E2–0x178FB` |
| `0xE6D8–0xE707` | Selected display callback table, 48 bytes | `0x17736–0x17752` |
| `0xE77C` | Enabled ADC channel count | `0x17D54`, `0x17DB4` |
| `0xE7E6–0xEB2B` | Initialized application data | `0x00107–0x0011A` |
| `0xF800–0xF90B` | GPIO transport status, receive buffer and mode flag | `0x0029F–0x00319`, `0x00522` |
| `0xFE20–0xFEDF` | Short-address storage including compiler working registers | `0x000FD–0x00105`, `0x0033F`, `0x00355` |

## Open questions

- **[U]** The exact RL78 part number and physical RAM capacity require confirmation from the installed IC. The firmware evidence at `0x000C0–0x000C3`, `0x065F8` and `0x1909C` supports the G13-class identification.
- **[U]** The exact oscillator frequency, interrupt period, watchdog configuration and debugger behavior have not been measured. The nominal 24 MHz interpretation is supported by `0x00620`, `0x065FC`, `0x0661C` and `0x07CEC`.
- **[U]** The physical wiring of the model inputs P7.3 and P7.2 remains unknown. The selection algorithm itself is established at `0x06D64`.
- **[U]** Feature-record byte `+1` varies between products, but no corresponding active accessor was established. The purpose of bytes `+4` and `+7` also remains incomplete (`0x031C8–0x0321F`, `0x06EE3`, `0x06F05`).
- **[U]** No normal startup route was established for all eleven model indices. Only indices 4 and 5 have direct stores in the identified selector at `0x06D9A` and `0x06DA0`.
- **[U]** Some posted event IDs lack an identified active consumer. The static census at `0x051CC` establishes their producers, while the registered listeners establish only the cases listed above.
- **[U]** The production use of the DMA callback path at `0x00459` and the precise mechanism following the restart call at `0x0557F` remain unresolved.

## Verification anchors (CLAIMS)

```claims
BYTES 00000 d8 00 ff ff ff ff ff ff ff ff ff ff ff ff c7 03
BYTES 00010 3a 02 ff ff 57 04 ff ff ff ff 59 04 ff ff ff ff
BYTES 00020 f7 03 27 04 ff ff ff ff ff ff ff ff ff ff 37 03
BYTES 00030 67 03 97 03 52 04 ef 0a 52 00 ef 06 52 02 ef 02
XREF 00667 00034
BYTES 000c0 ef ff e0 84 00 00 00 00 00 00 00 00 00 00 ff ff
INS 000e1 movw [0xffff8], #0xd300
INS 00109 movw HL, #0xba80
INS 0010c movw DE, #0xe7e6
INS 00117 cmpw AX, #0xbdc6
INS 00134 movw HL, #0xd3bc
XREF 00179 0055f
INS 004b7 clr1 [0xfffa1].0
BYTES 1fc00 00 01 02 03 04 05 06 07 08 09 0a 0b 0c 0d 0e 0f
XREF 0056d 054a9
XREF 00577 05af4
XREF 0034b 06765
INS 065fc movw AX, #0x5
INS 0661c movw [0xfff1a], #0x2ee
INS 0669a cmpw AX, #0x8
INS 06778 addw AX, #0xd4c6
INS 067ee call DE
INS 054a2 incw [0xd4b6]
INS 054d2 mov X, #0x28
XREF 054db 06690
XREF 02b5d 06690
XREF 07bc6 06690
XREF 0bae5 06690
XREF 0e2c5 06690
XREF 1307b 06690
INS 05b03 decw [0xd4b6]
XREF 05b56 05193
INS 05b75 mov A, [0xd49a]
INS 12f65 subw AX, #0x28
INS 12f9c movw [0xffedc], #0x28
INS 0519d cmp [0xd490], #0xa
INS 051d1 cmp [0xd466], #0x14
INS 05289 call DE
XREF 108cc 051cc
INS 06ae0 mov1 cy, [0xfff07].3
INS 06af2 mov1 cy, [0xfff07].2
INS 06d9a mov [0xd5b1], #0x5
INS 06da0 mov [0xd5b1], #0x4
INS 06e3e addw AX, #0xe820
BYTES 1bac2 60 31
STR 03160 "HW-H600"
INS 06eda addw AX, #0x31c8
BYTES 031e8 01 00 01 00 00 01 07 00
BYTES 1bcb4 07 06 62 e9
BYTES 1bbfc c9 8a 00 00 ce 84 00 00 24 8c 00 00 ab 86 00 00
```
