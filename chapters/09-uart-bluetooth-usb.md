# 09. MICOM ↔ MAIN UART, Bluetooth and USB

## Summary

- **[P]** The MICOM implements two distinct communications protocols. UART0 carries the `1F`-framed control protocol at `0x13373`. A separate GPIO transport at `0x00AA1` carries audio, Bluetooth, USB and firmware-update traffic.
- **[I]** The GPIO transport is the principal interface to MAIN. The UART command set resembles a factory or external control interface. **[U]** The physical UART peer remains unidentified.
- **[P]** UART0 uses SAU0 channels 0 and 1, configured at `0x14E0E` for approximately 9,600 baud. The receiver stores the trailing checksum without validating it.
- **[P]** The UART dispatcher recognizes eleven command types at `0x13406`, including service commands, simulated keys, source requests and identification queries.
- **[P]** The MICOM version is compiled into the image. The DSP version comes from a `50 DA` query and a `DA` response on the GPIO transport (`0x0AACD`, `0x0AD4D`).
- **[P]** Bluetooth and USB share transport-command builders at `0x0B7C7–0x0B826`. Their source handlers interpret different connection and playback states.
- **[P]** The MICOM contains an operationally significant self-programming path at `0x00771`. **[U]** No USB filesystem reader or update filename was identified in its firmware.

Throughout this chapter, **[P]** identifies static code or ROM evidence, **[I]** identifies interpretation, **[U]** identifies unresolved questions, and **[HW]** identifies observations from the documented physical unit. Command and payload bytes are hexadecimal. UI key numbers and service selections are decimal unless explicitly marked otherwise.

## 1. Two communications interfaces

**[P]** Initialization at `0x054A9` brings up the UART driver through `0x054E5 → 0x14E7C`, the audio communications subsystem through `0x054E9 → 0x0B175`, and the UART application through `0x054FD → 0x130C2`.

The following distinction is essential when interpreting a captured exchange.

| Property | UART control interface | Audio communications interface |
|---|---|---|
| Physical driver | `0x14E0E`, `0x14ECB`, `0x14F27` | `0x0095C`, `0x00AA1`, `0x0023A` |
| Application receiver | `0x133DD → 0x13373 → 0x13406` | `0x0B987 → 0x0BA21 → 0x0AC9B` |
| Transmit builder | `0x132DB` | `0x0B590` and individual command builders |
| Framing | `1F`, packed length/flags, command, payload, XOR | Handshaked bits, byte continuation markers, additive checksum |
| Typical traffic | `F1`, `F3`, `F6`, identification queries | Source `67`, volume `66`, BT/USB transport, update `FD/FE` |

**[P]** These paths converge at application functions. For example, a UART source command calls `0x0947F`, while the selected source subsequently calls `0x0B247`, which builds a GPIO message through `0x0B683`.

**[I]** Earlier analysis correctly located the UART controls. Calling the entire `1F` protocol the MICOM-to-MAIN audio protocol overstates the evidence. The audio transport has its own interrupt, framing, queue and parser.

## 2. UART0 hardware and timing

### 2.1 Configuration

**[P]** `0x14E0E` enables SAU0 and programs its transmit and receive channels.

| Address | Configuration |
|---|---|
| `0x14E0E` | Enables SAU0 through peripheral-enable bit 2. |
| `0x14E16–0x14E19` | SPS0 at `0xF0126` receives `0014`. |
| `0x14E2E–0x14E39` | SMR00 = `0022`, SCR00 = `8097`, SDR00 = `9A00`. |
| `0x14E3D–0x14E42` | Enables the receive noise-filter bit. |
| `0x14E45–0x14E57` | Clears channel-1 errors, sets SMR01 = `0122`, SCR01 = `4497`, SDR01 = `9A00`. |
| `0x14E5B–0x14E6C` | Enables the serial output and establishes its idle level. |
| `0x14E6F–0x14E75` | PM1 at `0xFFF21` configures P11 as input and P12 as output. P12 is driven high through P1 at `0xFFF01`. |
| `0x14DB9–0x14DE6` | Clears interrupt requests, unmasks receive/error interrupts and starts both channels. |

**[I]** The register configuration identifies UART0, using SAU0 channel 0 for TXD0 and channel 1 for RXD0, with eight data bits, no parity and one stop bit.

**[P]** The option byte at `0x000C2` is `E0`. The flash-library descriptor at `0x00620` contains `18`, decimal 24. The timer initialization at `0x065F8–0x0661C` independently uses a divider and count consistent with a nominal 24 MHz system clock.

**[I]** Using 24 MHz and the RL78 SAU divisors gives:

- CK00 = 24,000,000 / 2⁴ = 1,500,000 Hz.
- SDR bits 15–9 = `9A00 >> 9` = 77.
- Baud = 1,500,000 / (2 × (77 + 1)) = **9,615.38 baud**.

That is approximately +0.16% relative to 9,600 baud. The clock and serial format are register-derived estimates. No serial waveform was measured.

### 2.2 Interrupts and transmission

| Vector | Entry | Function |
|---|---|---|
| `0x00020` | `0x003F7 → 0x14F27` | **[P]** Receive interrupt. Reads RXD0 at `0xFFF12` and calls the registered callback at `0x14F41`. |
| `0x00022` | `0x00427 → 0x14F45` | **[P]** Receive error interrupt. Reads receive/status registers, clears errors, stops and restarts both channels, increments `0xEADC`. |

**[P]** The callback installer `0x14EB8` stores a far function pointer in `0xE592–0xE594`. The caller at `0x130CA–0x130D0` supplies `0x133DD`.

**[P]** Transmission is polled. `0x14ECB` walks the supplied buffer, clears request bit 5 of `0xFFFE1`, writes a byte to TXD0 at `0xFFF10`, and waits for that request bit to rise. The software loop also exits at count `0xF001` (`0x14EDE–0x14EFB`). There is no transmit completion callback in this path.

**[U]** The polling limit is an instruction-loop count. Its duration and the behavior of a peer receiving a truncated transmission have not been measured.

### 2.3 Application timebase

**[P]** `0x054D2–0x054DB` registers `0x0549C` with period `0x28`. The callback increments `0xD4B6`, consumed at `0x05AF4–0x05B03`. The main task calls the UART periodic handler at `0x05B5A`.

**[P]** Timer helper `0x12F57` subtracts 40 when the remaining count exceeds 40. Otherwise it clears a nonzero timer and reports expiry. Accordingly, a timer initialized with value *n* normally expires after `ceil(n / 40)` task invocations. The nominal task period is 40 ms. See chapter 01, scheduler entry `0x05AF4`.

## 3. The `1F` UART protocol

### 3.1 Frame layout

**[P]** The receiver `0x13373` and transmitter `0x132DB` implement the following layout.

| Byte | Meaning | Evidence |
|---|---|---|
| 0 | Lead byte `1F` | `0x1337B`, `0x132FF` |
| 1 | Header, bits 7–3 contain payload length *N* | `0x1338E–0x13392` |
| 1 | Bit 2 selects direction | `0x13395–0x1339A`, `0x133F2` |
| 1 | Bits 1–0 have no identified application use | `0x1338A–0x1339D` |
| 2 | Command | `0x133AA`, `0x1331C` |
| 3 through 2 + *N* | Payload | `0x133CE–0x133D8`, `0x1332D–0x13355` |
| 3 + *N* | XOR checksum | `0x1329C–0x132DA`, `0x133BF` |

**[P]** The total transmitted size is *N* + 4. The MICOM forms its outgoing header as `(N << 3) | 04` at `0x132E2–0x132F5`. Incoming frames with bit 2 set are rejected at `0x133F2–0x133F8`.

**[P]** The outgoing checksum is the XOR of the header, command and all payload bytes. The lead byte is excluded. `0x132A4` initializes the accumulator from the header, `0x132C2` XORs subsequent bytes, and `0x132D8` stores the result.

**[P]** An important asymmetry exists on reception. `0x133BF` stores the last byte in `0xE45C`, sets completion flag `0xE436`, resets the parser state and dispatches immediately at `0x133C8`. No comparison with a calculated XOR occurs in this parser.

For example, the following frames follow the code-derived format.

| Meaning | Complete frame |
|---|---|
| **[P]** Request speaker route 1 | `1F 10 F3 04 01 E6` |
| **[P]** Initial `F3` acknowledgement | `1F 0C F3 02 FD` |
| **[P]** Successful `F3` completion | `1F 0C F3 01 FE` |

**[P]** Receive state occupies `0xE437–0xE45C`. The command is at `0xE43B`, with payload starting at `0xE43C`. The five-bit length permits 0–31 payload bytes. There is no general per-command minimum-length check. Several handlers read fixed offsets regardless of the indicated payload length, including `0x1342F`, `0x135FB` and `0x140E9`.

**[U]** There is no identified inter-byte timeout, retransmission request or automatic resynchronization on a second `1F` inside a partially received frame. The error ISR resets the serial channels without explicitly clearing `0xE437` (`0x14F45–0x14F69`).

### 3.2 Session and power-state gates

**[P]** UART initialization at `0x1308D` clears the parser, timers and power-related flags, then sets `0xE51C = 1`. The session therefore starts enabled.

| Path | Effect |
|---|---|
| `0x0571E → 0x130DE` | **[P]** Sets `0xE520 = 1` during startup. |
| `0x059B8 → 0x130E2` | **[P]** If `0xE42C` is set, clears it and calls `0x1322A`. Otherwise calls `0x13234`, which clears `0xE51C`. |
| `0x0589E`, `0x05911 → 0x130F5` | **[P]** Clears `0xE520` on shutdown paths and calls `0x1322A`. |
| `0x133DD` | **[P]** Drops incoming bytes when `0xE520 = 1` and `0xE51C = 0`. |
| `0x133F9–0x13405` | **[P]** When the session is disabled, accepts only command `F1` from frames that reached the parser. |

**[P]** `0x1322A` and `0x13234` drive logical output `0E` low and high respectively. The output maps to P14.6 at `0x06A47–0x06A4A`. `0x14F04` separately controls the UART channels and P12.

**[I]** `0xE51C` acts as a host-session enable. The earlier analysis correctly identified this gate. Its interaction with `0xE520` matters because an `F1` frame cannot reopen a session while the byte callback itself is discarding data.

### 3.3 Reply conventions

**[P]** All identified `1F` replies use three helpers, each calling `0x132DB`.

| Builder | Payload |
|---|---|
| `0x13241` | One byte `02`, initial acknowledgement. |
| `0x1325D` | One byte `01` for a nonzero result, otherwise `00`. |
| `0x13283` | Caller-supplied data and length. |

**[P]** The listing contains 20 direct calls to `0x13241`, 21 to `0x1325D`, and 28 to `0x13283`. Their common builder has a single direct call to the UART writer at `0x13369`.

**[I]** In the tables below, **A** means the initial `02` reply, **S** means the final `01` or `00` status, and **D** means an intervening data reply. Each is a separate frame carrying the original command type. A successful status sometimes indicates only that the command handler ran.

## 4. Complete UART command dispatcher

**[P]** The subtract-and-branch switch at `0x13406–0x13492` recognizes the following eleven values. The final subtraction wraps modulo 256, producing command `50`.

| Command | Handler | Function | Normal reply |
|---|---|---|---|
| `50` | `0x138AF` | Identification queries | A, D, S |
| `9D` | `0x1414E` | Acknowledged without further action | A, S |
| `F1` | `0x13496` | Session control and wake | A, D, S |
| `F2` | `0x134FD` | Restore defaults | A, S |
| `F3` | `0x13518` | Direct controls and service operations | A, S, with exceptions |
| `F4` | `0x13751` | Test results, button and display tests | A, S |
| `F5` | `0x13E2E` | Source selection and USB test | A, optional D, S |
| `F6` | `0x13B8C` | Simulated key press | A, S |
| `F7` | `0x137D3` | Eight-byte scratch record | A, D, S |
| `F8` | `0x13F17` | Deferred subsystem tests | A, deferred S/D |
| `F9` | `0x13F57` | Multiple identification queries | Variable |

**[P]** Other command bytes return zero at `0x13492` without an identified reply.

### 4.1 Session, reset and simple commands

| Request | Effect |
|---|---|
| `F1 00` | **[P]** Sets `0xE51C = 1` and clears the Hotel flag through `0x15B52` (`0x134AB–0x134AE`). |
| `F1 01` | **[P]** Clears `0xE51C` at `0x134B9`. |
| `F1` other | **[P]** Leaves the session unchanged. The result variable remains successful (`0x1349C–0x134BC`). |
| `F2` | **[P]** Sends A and success before invoking `0x0625B(1)`. This calls `0x0BCE9`, restores defaults through `0x05445(1)`, and requests shutdown reason `0B` if already on (`0x06270–0x06286`). See chapter 10. |
| `9D` | **[P]** Sends A and success unconditionally (`0x14154–0x14164`). |

**[P]** `F1` normally returns data `00` followed by success (`0x134C1–0x134DD`). When `0xE520 = 0`, its common tail also sets `0xE42C`, submits key 0 with flag 0 and origin 2, and enables P5.4 through `0x13082` (`0x134E2–0x134F5`). This tail applies to all `F1` argument values.

### 4.2 `F3` direct-control commands

**[P]** The switch at `0x1352C–0x135C1` uses both equality and unsigned-range skips. Decoding the actual skip opcodes, including `61 D8` at `0x13568` and `0x13575`, gives the following complete selection.

| Payload | Effect and evidence |
|---|---|
| `00` | Successful no-op, `0x135C4`. |
| `01` | With `0xE520 = 1`, sends success, sets `0xE430`, requests shutdown reason `0B`, then sets `0xE42C` (`0x135CD–0x135E9`). Otherwise fails. The standby handler consumes `0xE430` and requests wake at `0x05933–0x0593E`. |
| `02`, `08`, `0D–12`, `14–15`, `17`, `20` | Successful no-ops through `0x13648`. |
| `04 nn` | Calls `0x099AF(nn)` at `0x135FF`. `00` selects AVR speakers and `01` selects TV speakers. Other values bypass the setter. |
| `05 nn` | Calls `0x05DAB(nn)` at `0x13613`. `00` disables Anynet+, `01` enables it. The wrapper reports success even when the setter ignores another value. |
| `06 nn` | Calls `0x0A635` at `0x13627`. `00` requests unmute, `01` mute. Other values fail. |
| `09 nn` | Calls `0x0A2A2` at `0x1363B`, setting absolute volume with the limit applied at `0x0A1CB–0x0A1D6`. |
| `13 nn` | Passes the packed service selection to `0x143D6` at `0x13661`. |
| `22 00`, `22 01`, `22 02` | Calls `0x05DAB` with 1, 0 or 1 respectively (`0x1366E–0x136A8`). Other arguments fail. |
| `30`, `36` | Successful no-ops at `0x136AD`, `0x13651`. |
| `41` | Starts the deferred TV-source test through `0x14288` at `0x136B5`. |
| `43` | Starts the channel-output test through `0x18CD9` at `0x136BC`. |
| `46 nn` | Calls `0x143D6(35)`, then passes `nn` to `0x143FF` with counts 1 and 2 (`0x136C3–0x136E2`). |
| `47` | Calls `0x143D6(00)` and starts deferred status counter `0xE52C` (`0x136EF–0x136F5`). |
| `48` | Calls `0x143D6(50)` at `0x13710`, selecting service code 50. |
| `49` | Calls `0x143D6(35)` at `0x13701`. |
| All others | Data `FF`, followed by failure (`0x1371C–0x13748`). |

**[P]** The speaker setter writes both `0xD83D` and `0xD83C` at `0x099C5–0x099C8`, calls `0x098E5`, and displays the selected route through `0x09939`. The pointer table is RAM `0xEA3E`, initialized from ROM `0x1BCD8`, pointing to `AVR SPEAKER` and `TV SPEAKER` at `0x038FD` and `0x03909`.

**[P]** The Anynet+ setter writes `0xE7E8` and invokes `0x05C28` at `0x05DC9`. The commit can clear Power Link (`0x05C44–0x05C54`). See chapter 07, entry `0x05C28`.

**[P]** Service helper `0x143D6` splits the two nibbles, sets the digit count to two, enables service mode and calls `0x14ACC`. The latter ordinarily computes ten times the high nibble plus the low nibble at `0x14B14–0x14B25`. A pre-existing USB test can intercept the operation through `0x14D9C`. See chapter 10, dispatcher `0x148FF`.

**[P]** Service selection 35 has no matching case in `0x148FF–0x1496E`. Consequently, assigning a specific configuration purpose to `F3 46` or `F3 49` remains **[U]**.

**[P]** `F3 47` polls the service-version flag through `0x148F9`. It sends success when the flag clears, or failure when the counter reaches `01A9` (`0x1319F–0x131D1`). Starting at one, the timeout is approximately 424 × 40 ms = **16.96 seconds**.

**[P]** `F3 43` selects AUX, cycles output masks through `0x18B2D`, and displays `WO L`, `TW L`, `MI L`, `WO R`, `TW R`, `MI R` from `0x04FFA–0x05013`. Completion calls `0x1438B(1)`, which sends another `F3 02` followed by success, then requests source 0 (`0x18CB5–0x18CCB`).

### 4.3 `F4`, `F5` and `F7`

| Request | Effect and reply |
|---|---|
| `F4 01` | **[P]** Reports whether USB test flag `0xE434` equals one (`0x13775–0x13783`). |
| `F4 08 [nn]` | **[P]** Enters button test `0x14635`. When payload length is exactly two, timeout is `nn × 1000` in a 16-bit timer. Otherwise it is 10,000 (`0x13785–0x137A8`). |
| `F4 16` | **[P]** Displays six `1F` character codes through `0x145F7`, ROM `0x03C21`. |
| `F4 17` | **[P]** Displays six spaces through `0x14616`, ROM `0x03C28`. |
| Other `F4` | **[P]** Failure at `0x137C0`. |
| `F5 01` | **[P]** Requests AUX, source 1 (`0x13E6F`). |
| `F5 03` | **[P]** Requests D.IN, source 0 (`0x13E67`). |
| `F5 08 00` | **[P]** Requests HDMI, source 2, when `0x06ED4` returns one. Other arguments fail. Returns additional data `00` or `FF` (`0x13E77–0x13EA6`). |
| `F5 09 nn` | **[P]** Starts USB test counter `0xE432` and clears `0xE434`. `00` reports success, other values report failure, although the counter has already started (`0x13EAE–0x13ED5`). |
| `F5 14` | **[P]** Requests TV SoundConnect, source 4 (`0x13EDD`). |
| `F5 15` | **[P]** Requests Bluetooth, source 3 (`0x13EE6`). |
| `F5 16` | **[P]** When HDMI capability is present, calls `0x09A65(2)`, forcing the ARC source-state path (`0x13EEF–0x13EF8`, `0x09AAD–0x09ABA`). |
| Other `F5` | **[P]** Failure at `0x13F03`. |
| `F7 00` + eight bytes | **[P]** Copies the eight bytes to `0xE424–0xE42B`, then echoes the nine-byte request payload (`0x137FF–0x13830`). |
| `F7 02` | **[P]** Returns `02` followed by those eight RAM bytes (`0x1383D–0x13870`). |
| `F7 04`, `F7 05`, other | **[P]** Data `FF` and failure (`0x1387D–0x138A6`). |

**[P]** Button-test completion at `0x130FC` checks for the four-bit mask `0F` through `0x14519`. Expiry reports failure and exits the test through `0x14572`. A zero timeout bypasses this periodic check. See chapter 10, entry `0x14635`.

**[P]** Source requests use `0x0947F → 0x093E8`, where other state and Hotel-mode conditions can prevent a transition. See chapter 05. The `F7` validation functions `0x1416E` and `0x14170` simply return one. No persistence operation is present in those handlers.

### 4.4 `F6` simulated keys

**[P]** The handler at `0x13B8C` submits UI presses through `0x07A00`, with event flag 0 and origin 2. The following table gives every explicit mapping.

| `F6` byte | UI key | Identification | Handler |
|---|---:|---|---|
| `00` | 0 | Power | `0x13C27` |
| `02` | 22 | Play | `0x13C3D` |
| `03` | 21 | Stop | `0x13C4D` |
| `04` | 23 | Next | `0x13C5D` |
| `05` | 20 | Previous | `0x13C6D` |
| `06` | 22 | Play/Pause key again | `0x13C7D` |
| `08` | 5 | Mute | `0x13C8D` |
| `0F` | 8 | Volume + | `0x13C9D` |
| `10` | 9 | Volume − | `0x13CAD` |
| `16` | 18 | Dimmer/Anynet+ | `0x13CCA` |
| `19` | 16 | Repeat | `0x13CDA` |
| `1C` | 6 | Smart Volume | `0x13CEA` |
| `48` | 36 | Service entry, delayed | `0x13CBD` |
| `4F` | 17 | Alternate key | `0x13CFA` |
| `50` | 19 | Power Link | `0x13D09` |
| `51` | 2 | Sound Effect | `0x13D18` |
| `52` | 1 | Source | `0x13D27` |
| `53` | 14 | Audio Sync + | `0x13D35` |
| `54` | 15 | Audio Sync − / service digit 0 | `0x13D44` |
| `55` | 11 | Woofer + | `0x13D53` |
| `56` | 12 | Woofer − | `0x13D62` |
| `57` | 7 | Surround | `0x13D71` |

**[P]** With service mode active, `0x13D7E–0x13E1D` adds ten delayed mappings.

| UART byte | `32` | `33` | `34` | `35` | `36` | `37` | `38` | `39` | `3A` | `3B` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| UI key | 9 | 7 | 12 | 2 | 14 | 18 | 20 | 22 | 23 | 15 |
| Service digit | 1 | 2 | 3 | 4 | 5 | 6 | 7 | 8 | 9 | 0 |

**[P]** Delayed keys occupy a single slot at `0xE51D` with timer `0xE51E = 00C8`. `0x131D2` delivers the press after five nominal ticks, or 200 ms. A later delayed command can replace a pending key.

**[P]** Unrecognized `F6` values reach the common success reply at `0x13E20`. The key dispatcher can independently reject or consume a simulated key. For example, key 19 still passes through the routing decision at `0x07610` and the Power Link conditions at `0x05BD2`. See chapters 03 and 07.

### 4.5 `F8` deferred tests

**[P]** `F8 06` starts a TV-source test at `0x1426B`. `F3 41` starts its alternate form at `0x14288`. Both request source 4, initialize `0xE52E = 3A98` and start a 1,000-unit delay.

The state machine at `0x142A7` waits for a nonzero TV state, sends `96 01` through `0x0B35D`, and then sends either `C6 09 01` or `C6 09 04` through `0x0B372` or `0x0B379`. The second delay is initially written as 2,000 and immediately overwritten with 100 at `0x142F6–0x142FF`.

**[P]** Status `0xD87B = 2` means success and 3 means failure (`0x14326–0x14342`). The overall timeout is nominally 15 seconds. The normal completion path chooses `F8` or `F3` according to `0xE534` (`0x1435A–0x14382`). An alternate branch stores the result locally when `0xEAD7 = 1` (`0x14345–0x14355`).

**[P]** `F8 08` posts event group `0D`, event `2A`, and starts a five-second timer (`0x14190`). The callback at `0x1422E` records three conditions:

- Group 3, event `2A` sets `0xE521`.
- Group 5, event `13` increments `0xE522`.
- Group 5, event `2B` supplies `0xE523`.

**[P]** Success returns four data bytes comprising `08`, `0x30 + E521`, `0x30 + E523`, and ASCII `1` if `E522 ≥ 2`, otherwise ASCII `0` (`0x141DA–0x14212`). Timeout sends failure at `0x14219–0x14225`. Other `F8` selections fail at `0x13F43`.

**[I]** This appears to exercise HDMI/CEC-related behavior. The corresponding event producers include `0x11A76`, `0x0CD64` and `0x0CBE0`. See chapter 08.

## 5. Identification and firmware versions

### 5.1 UART identification replies

**[P]** Command `50` accepts a one-byte selector. Successful data frames contain the selector followed by the formatted text, without its terminating NUL. Length is computed through `0x1B60A`.

| Selector | Returned content | Builder |
|---|---|---|
| `00` | Model string from `0x06E38`, `HW-H600` at `0x03160` | `0x138F7` |
| `01` | `ZA`, ROM `0x03B64` | `0x13934` |
| `02` | `HMS-H550WWB-` plus DSP version | `0x13970` |
| `03` | MICOM identification from `0x06EB6` | `0x139C9` |
| `05` | `B/01`, ROM `0x03B74` | `0x13A01` |
| `21` | Six-byte peer identifier formatted by `0x0AB63` | `0x13A38` |
| `22` | `HMS-H550WWT-%s`, value from `0x15F00` | `0x13A75` |
| `24` | `HMS-H550WWH-%04d`, value from `0x0CCAA` | `0x13AB2` |
| `25` | `HMS-H550WWTX-%s`, null argument | `0x13AEF` |
| `26` | `HMS-H550WWRX-%s`, null argument | `0x13B28` |

**[P]** Unknown selectors and a failed DSP-version query return data `FF` and failure through `0x13B61–0x13B83`. The hardcoded H550 prefixes are present in the H600 image. **[U]** The exact rendered result of the two null string arguments is unresolved.

**[P]** `F9 A0` accepts seven independent request flags. Each flag equal to `01` produces a separate data reply.

| Flag position after `A0` | Returned field | Builder |
|---:|---|---|
| 1 | `A0 01` + model | `0x13F76` |
| 2 | `A0 02` + `ZA` | `0x13FB0` |
| 3 | `A0 03` + DSP identification, with `XXXX` fallback | `0x13FE9` |
| 4 | `A0 04` + MICOM identification | `0x14049` |
| 5 | `A0 05` + `None` | `0x1407E` |
| 6 | `A0 06` + `B/01` | `0x140B2` |
| 7 | Peer identifier text | `0x140E6` |

**[P]** The seventh builder does not explicitly set the field-number byte before transmitting. It can retain the preceding selected field number. `F9 A2` proceeds directly to success. Other non-`A0` selectors send `FF` and failure (`0x1411F–0x14144`).

### 5.2 Front-display version screens

**[P]** Reset copies ROM `0x1BA80–0x1BDC5` into RAM beginning at `0xE7E6` (`0x00107–0x0011A`). The complete initialized MICOM version string starts at ROM `0x1BA9E`, RAM `0xE804`, and contains `" 1005.1"`.

The service display deliberately starts three characters later.

| Screen | Source |
|---|---|
| Ordinary MICOM version | **[P]** ROM `0x030FB`, `" 1005.1"`, formatted with `M%s` at `0x03103` (`0x0601C–0x06027`). |
| Service MICOM version | **[P]** RAM `0xE807`, initialized from ROM `0x1BAA1`, containing `"05.1"`. Format `M %s` at `0x03107` (`0x0602F–0x06039`). |
| DSP version | **[P]** Buffer `0xD87D`, full or shortened through `0x0AA3E` and `0x0AA42` (`0x06077–0x060A5`). Failure prints `D ERR` from `0x03116`. |
| HDMI version | **[P]** `0x0CCAA → 0x0CD5E → 0x0D2EB`, reading register `04` through `0x0266D`. Format `H %04d` at `0x0311C`. See chapter 08. |
| T version | **[P]** `0x15F00` reads four bytes through `0x02778`, then formats the nibbles of `0xE61B` using `00%d%d` at `0x03EC1`. The caller is `0x061C5`. |

**[P]** The DSP query path is particularly informative. `0x0AACD` returns immediately if `0xD887 = 1`. Otherwise it calls `0x0A9C2` with selector `DA` and expected result 5. `0x0B8EF` builds `50 DA`. The polling helper tries up to 200 iterations, then submits the query again and polls another 200 iterations (`0x0A9C9–0x0AA30`).

**[P]** Incoming GPIO command `DA` reaches `0x0AD4D → 0x0AA69`. The handler initializes the version buffer, rejects an all-zero leading data field, copies up to nine characters from offset 2 using the count at offset 1, and sets `0xD887 = 1`. The function returns 5 on success.

**[P]** `0x0AA42` searches for the decimal point and can return a pointer two characters before it. The MICOM image contains no literal ASCII `1004`. **[I]** A displayed DSP version corresponding to MAIN 1004.0 therefore depends on the peer supplying that value.

**[HW]** Service reset on the documented unit produced `M ...`, `D ...`, `H 0000`, `T 0002`, followed by standby. The final firmware transition clears `0xEAD9` and calls `0x05800(0D)` at `0x06215–0x0621C`.

## 6. The audio processor communications transport

### 6.1 Physical signaling and queues

**[P]** `0x0B175` supplies application callback `0x0AC9B` to `0x0BAA4`. This installs receive-queue callback `0x0B987` through `0x00991` and registers the transmit worker `0x0B54E` through `0x06690`.

**[P]** GPIO initialization at `0x0095C` and the bit routines identify four signals.

| Pin | Observed operation |
|---|---|
| P31, `0xFFF03`.1 | Input sampled for incoming data and handshake, `0x00B92`, `0x00BC5`, `0x00B41`. |
| P63, `0xFFF06`.3 | Output driven for transmitted bits, `0x00A3B–0x00A40`. |
| P76, `0xFFF07`.6 | Output toggled during bit transfer, `0x00A43–0x00A4C`. |
| P77, `0xFFF07`.7 | Input sampled for a change by `0x00934`. |

**[P]** `0x00A0F` transmits eight bits, most significant first. `0x00AA1` adds each data byte into an eight-bit checksum, sends a zero continuation bit after each data byte, then sends the checksum and a one end marker (`0x00AE4–0x00B0F`). `0x00934` bounds the handshake wait at 3,000 loop iterations.

**[P]** Vector `0x00010` points to ISR `0x0023A`. The receiver assembles bytes through `0x00B7D`, reads the additional marker through `0x00BBA`, and collects the message at `0xF804` with a `0x106`-byte limit. Normal reception calls the installed callback at `0x00308`. Update mode instead leaves the message for the programming loop (`0x002E5–0x00319`).

**[P]** The transmit queue has ten 18-byte slots at `0xDCE8`, lengths at `0xDD9C`, and indices/count at `0xDDA6–0xDDA8`. `0x0B590` enqueues a body. Reaching count ten clears the queue and increments a diagnostic counter (`0x0B5BF–0x0B5D5`). `0x0B54E` advances the queue only when `0x00B6B` reports success.

**[P]** Incoming messages use buffer `0xD8A4`, an offset table at `0xDCBC`, and twenty queue positions managed by `0x0B987` and `0x0BA21`. The filter at `0x0B946` suppresses some repeated `87` messages.

### 6.2 Complete outgoing audio command-builder inventory

**[P]** The following inventory accounts for all 42 direct calls to the normal queue writer `0x0B590`. The listed bytes exclude the GPIO transport checksum. A builder's presence establishes the implemented message format. It does not establish that every model or operating mode calls it.

| Message body | Builder | Meaning or caller |
|---|---|---|
| `95 01` | `0x0B5DB` | TV-source shutdown wrapper `0x151D6`. |
| `64 mm 00` | `0x0B5EE` | Model configuration. HW-H600 model index 4 produces `mm=04`. |
| `6A 82 nn` | `0x0B650` | Configuration byte `0xD87C`, startup at `0x0B118`. |
| `20 nn` | `0x0B66C` | Power/source transition commands `00–04`, `0x0B2AD–0x0B303`. |
| `67 ss` | `0x0B683` | Source selection, `0x0B247`. |
| `66 00 vv` | `0x0B69A` | Volume, limited by `0xDDC0`, `0x0A157`, `0x0A1FD`. |
| `6E 01`, `6E 02` | `0x0B6CE` | Mute and unmute respectively, `0x09D2A`, `0x09D0A`. |
| `6C nn` | `0x0B6FA` | Configuration through `0x0C2DB`, including `02` at `0x0C6EF`. |
| `6B nn` | `0x0B711` | Audio Sync in 25-unit steps, `0x0C37E–0x0C387`. |
| `72 nn` | `0x0B728` | Sound Effect, with value 3 remapped to `0A`. Service PEQ-off uses `08` through `0x0B3EA`. |
| `83 nn` | `0x0B748` | Smart Volume, `0x0C0BD`. |
| `73 nn` | `0x0B75F` | Surround, `0x0C667`. |
| `6F nn` | `0x0B77C` | Alternate 3D Sound setting, `0x0C62B`. |
| `D4 nn` | `0x0B793` | **[U]** No direct caller identified. |
| `6D nn` | `0x0B7AA` | Woofer level, `0x0A42E`. |
| `02 00` | `0x0B7C7` | Play/resume, `0x0B32D`. |
| `03 00` | `0x0B7DA` | Stop, `0x0B331`. |
| `04 00` | `0x0B7ED` | USB pause, `0x0B335`. |
| `05 00` | `0x0B800` | Next, `0x0B339`. |
| `06 00` | `0x0B813` | Previous, `0x0B33D`. |
| `19 nn` | `0x0B826` | USB repeat mode, `0x0B341`. |
| `97 01 03`, `97 02`, `97 03` | `0x0B83D` | Wrappers `0x0B34B`, `0x0B350`, `0x0B356`. **[U]** Normal use unresolved. |
| `96 01`, `96 02` | `0x0B868` | TV connection/reset control, `0x0B35D`, `0x0B362`. |
| `FE 01` | `0x0B87F` | Update exchange, `0x15005`, `0x163C4`. |
| `FE 03 00 cc` | `0x0B892` | Update block checksum, `0x15065`, `0x16417`. |
| `FE 07` | `0x0B8B1` | Update progress response, `0x15094`, `0x16446`. |
| `FE 08` | `0x0B8C5` | Update response, `0x150A8`, `0x1645A`. |
| `FE 06` | `0x0B8D9` | Update completion response, `0x150C1`, `0x1646C`. |
| `50 qq` | `0x0B8EF` | Query selector `8C`, `8D`, `8E`, `CF`, `D0`, `DA` or `46`. |
| `B5 24 03` or `B5 E4 03` | `0x0BB88` | Service input check. H600 uses `E4 03` (`0x14CCF`). |
| `C6 08 nn` | `0x0BBB9` | Wrapper `0x0B368`, purpose **[U]**. |
| `C6 09 01` | `0x0BBD5` | TV-source test, `0x14316`. |
| `C6 09 04` | `0x0BBED` | Alternate TV-source test, `0x1431C`. |
| `7D 00` | `0x0BC06` | Wrapper `0x0B3F1`, purpose **[U]**. |
| `76 nn` | `0x0BC19` | Wrapper `0x0B3A0`, purpose **[U]**. |
| `B1 03 00` + 14 bytes | `0x0BC30` | Stored data at `0xDDE0`, `0x0C2D3`, `0x0C8E5`. |
| `90 nn` | `0x0BC63` | Wrapper `0x0B3BA`, values 0 and 1. **[U]** Exact mode. |
| `B4 a b c` | `0x0BC7A` | Three tone-setting bytes at `0xDDDB`, `0x0C616`, `0x0CB1D`. |
| `B6` + seven bytes | `0x0BC9C` | **[U]** No direct caller identified. |
| `C5 nn` | `0x0BCD2` | Status from three monitored inputs, `0x18969–0x189AD`. |
| `7A 00` | `0x0BCE9`, `0x0BD21` | Reset/BT initialization. The first waits for a response, the second pumps communications once. |

**[P]** Audio settings and their local persistence are covered in chapter 06, entry `0x0C698`, and chapter 02, entry `0x06C81`.

The source mapping at `0x0B247–0x0B2A3` is:

| Source ID | Input | `67` argument |
|---:|---|---|
| 0 | D.IN | `00` |
| 1 | AUX | `02` |
| 2 | HDMI | `04` |
| 3 | BT | `07` |
| 4 | TV SoundConnect | `11` |
| 5 | USB | `09` |
| 6 | TV ARC | `06` |
| 7 | Additional source type, **[U]** | `12` |

**[P]** The H600 source initializer list is at ROM `0x1BBFC`, RAM `0xE962`. The seven entries cover source types 0–6. See chapter 05, entry `0x092A3`.

### 6.3 Incoming audio messages

**[P]** The independent application switch at `0x0AC9B` recognizes 23 command bytes. The offsets below are relative to the command byte at offset zero.

| Command | Handling |
|---|---|
| `40` | USB text from offset 1 through `0x09074`, or USB test success (`0x0ADBE`). |
| `46` | USB playback-state fields from offset 1 through `0x09176` (`0x0ADF5`). |
| `47` | Passes offset 1 to the empty handler `0x0922D` (`0x0AE02`). |
| `66` | Posts an audio event with byte 2 (`0x0AF28`). |
| `74` | Service-check result using bytes 2–3, `0x0AD82 → 0x14BCB`. |
| `7A` | Sets reset-response flag `0xDDC9` through `0x0BD37` (`0x0AF70`). |
| `82` | USB elapsed-time data from offset 2, or USB test success (`0x0ADD9`). |
| `87` | Stores byte 1 at `0xD879`, counts set bits of byte 2 and examines byte 3 (`0x0AD59 → 0x0AAE8`). |
| `8C` | Returns internal result 4 (`0x0AD47`). |
| `8D` | Sets readiness flag `0xD877`, examines byte 3 for reinitialization (`0x0AD65 → 0x0AB19`). |
| `8E` | Sets binary flag `0xD87A` from byte 2 (`0x0AD71 → 0x0AB01`). |
| `97` | Dispatches connection/power events through `0x0ABEB` (`0x0AF12`). |
| `B1` | Subtype 3 copies 14 bytes through `0x0C2B1`, settings offset `48` (`0x0AF4F`). |
| `B2` | Posts event `29` through `0x0AC82` (`0x0AF5B`). |
| `B3` | Calls `0x0AC92 → 0x02AFA`, an empty endpoint (`0x0AF64`). |
| `C5` | Subtype `80` sets monitor flags through `0x189BE` (`0x0AF79`). |
| `C6` | Subtype `09` supplies test result `0xD87B` through `0x0AC5F` (`0x0AF43`). |
| `CF` | USB device status through `0x09034` (`0x0AD99`). |
| `D0` | Formats a six-byte identifier, posts event `26`, returns 6 (`0x0AEF4`). |
| `DA` | DSP version response, `0x0AD4D → 0x0AA69`. |
| `DC` | BT/TV connection state and wake requests (`0x0AE0F`). |
| `DD` | Peer-supplied name/text event `25` (`0x0AEC0`). |
| `FD` | Firmware-update dispatcher `0x0A93C` (`0x0AD3B`). |

**[P]** The startup sequence `0x0AFC7` sends `50 8D` and a mute request at `0x0B07F–0x0B087`. It checks `0xD877`, counts unsuccessful cycles to `1F`, and permits three outer attempts before disabling the transmit worker through `0x0BB80` (`0x0B098–0x0B0DC`).

**[P]** These retries belong to the audio interface. No comparable general retry engine was identified for UART0.

## 7. Bluetooth

### 7.1 Connection states and displayed text

**[P]** The BT descriptor at `0x036B2` contains source entry `0x08750`, periodic handler `0x08705` and key handler `0x08815`. Entry normally requests source 3 through `0x0B247`, producing `67 07`.

**[P]** Incoming `DC` messages normally post event `24` through `0x0AEB4`. The BT event callback at `0x08A2E` forwards this to `0x088E0`. With BT active (`0xD7AD` nonzero), the handler establishes the following state mapping.

| `DC` argument | `0xD7AC` | State string | ROM |
|---|---:|---|---|
| `00` | 0 | ` WAIT ` | `0x03704` |
| `02` | 1 | `BT READY` | `0x0370B` |
| `04` | 2 | `BT CONNECTED` | `0x03714` |
| `08` | 3 | `BT DISCONNECTED` | `0x03721` |

**[P]** The string-pointer table is RAM `0xE8F8`, ROM `0x1BB92`. The display helper `0x088BA` also loads a duration from ROM `0x03732`. State 3 is accepted only from state 2 (`0x08919–0x08921`). The periodic display logic eventually restores state 1 after disconnection (`0x089E4–0x089F7`).

**[P]** State 2 clears audio mute reason `1000` at `0x08938`. The handler does not immediately call the state-string renderer on that branch. The regular connected display ultimately uses `BT` at `0x03741` (`0x089D7–0x089DD`).

**[P]** A received `DD` message posts event `25` with a pointer to its payload (`0x0AEC0–0x0AECC`). `0x08957` prefixes two spaces, copies up to 17 characters into `0xD7B4`, and displays the buffer beginning at `0xD7B2`. The name timer is set to `120 × string length + 1200` at `0x08980–0x08993`.

**[I]** This is the connected-device-name path. **[U]** A whole-image ASCII search found no `BT PAIRING` or `PAIRING` literal. The ROM establishes a ready/connected/disconnected UI, without establishing a separate pairing screen.

### 7.2 Playback and initialization

**[P]** The connected-state branch at `0x08866` requires `0xD7AC = 2` and a new press. The four key actions are:

| UI key | IR | Message | Path |
|---:|---|---|---|
| 20 | `8B` | `06 00` | `0x0888C → 0x0880D → 0x0B33D` |
| 21 | `8D` | `03 00` | `0x08886 → 0x08806 → 0x0B331` |
| 22 | `8A` | `02 00` | `0x08880 → 0x08802 → 0x0B32D` |
| 23 | `8C` | `05 00` | `0x08892 → 0x08811 → 0x0B339` |

**[I]** Previous, stop, play and next are supported by the shared USB command mappings. The exact behavior of a remote playback device remains unverified.

**[P]** In state 1, a repeated key 16 (`89`) can expire the `05BA` hold timer and invoke `0x0BD21` at `0x08841`. The MICOM sends `7A 00` and displays `BT INIT` from `0x036FC`, with a nominal three-second display timer (`0x08845–0x08859`). The hold timer requires 37 accepted timer decrements. See chapter 03, repeat handling at `0x075E4`.

**[P]** The factory-default path uses the related `0x0BCE9`, which sends `7A 00`, pumps communications up to 100 times and checks `0xDDC9` for the `7A` response (`0x0BCFC–0x0BD1C`).

**[HW]** The documented unit lost its Bluetooth pairing after service INIT and required pairing again. Bluetooth audio subsequently worked, and the observed codec was SBC.

### 7.3 Bluetooth POWER and wake

**[P]** Bluetooth POWER is stored at `0xE8F6`, initialized from ROM `0x1BB90`, then loaded from settings offset `38` at `0x086CA–0x086D2`. `0x08A77` saves the value and flushes settings through `0x06D26`.

**[P]** The on-state handler `0x0774B` toggles only when display state `26` is already active. Otherwise it displays the current setting. The pointer table at RAM `0xE84C`, ROM `0x1BAE6`, selects `BLUETOOTH POWER OFF` or `BLUETOOTH POWER ON` at `0x03292` and `0x032A6`. The standby Source hold reaches `0x07721` through `0x07999`.

**[P]** With Bluetooth POWER enabled, shutdown calls `0x0B2D5` at `0x05862`. That sequence can issue `20 04`, `20 03` and `67 07`. The incoming `DC 10` path can request source 3 and post event `2F` (`0x0AE0F–0x0AE3E`). Its standby consumer `0x05EF7` checks the saved setting before calling `0x0569B(1)`. See chapter 07.

**[I]** Bluetooth is controlled through the same GPIO peer as audio and USB. No independent BT-module UART driver was established. **[U]** Whether the radio is physically integrated with MAIN or connected downstream remains a board-level question.

## 8. TV SoundConnect

**[P]** TV SoundConnect has its own source descriptor at `0x03D7A`. Source entry `0x1521F` displays `TV SOUNDCONNECT` from `0x03DB2` and requests source 4, producing `67 11` at `0x15274–0x15277`.

**[P]** The event callback `0x1560A` consumes the same `24`, `25` and `26` events as BT. State handler `0x153A9` translates connection events into `0xE5D1`.

| Incoming state | Local state | Text |
|---|---:|---|
| `01` | 0 | `TV WAIT` |
| `02` | 1 | `TV READY` |
| `20` | 2 | `SEARCH` |
| `21` | 3 | `TV REQUEST` |
| `22` | 4 | `TV CANCEL` |
| `04` | 5 | `TV CONNECTED` |
| `08` | 6 | `TV DISCONNECTED` |
| Local reconnect request | 7 | `TV RECONNECT` |

**[P]** The string table is RAM `0xEAE0`, ROM `0x1BD7A`. Strings occupy `0x03DCE–0x03E18`. State display uses `0x152F7`. A supplied device name is copied to `0xE5DC` with a 15-character limit at `0x1547C–0x15497`.

**[P]** A hold of UI key 22 in eligible TV states counts down `0320`, nominally 800 ms of accepted timer decrements, then calls `0x0B35D` and enters reconnect state 7 (`0x15341–0x15378`). This produces `96 01`. The saved flag at settings offset `1C` can also cause `96 02` through `0x156A5–0x156BC`.

**[I]** The shared `DC/DD` event paths support a common wireless subsystem for BT and SoundConnect. They do not establish the radio protocol used beyond the MICOM.

## 9. USB playback and diagnostics

### 9.1 Enumeration and playback state

**[P]** USB uses source descriptor `0x0383C`. Entry `0x08DAD` requests source 5, producing `67 09`, displays `USB` from `0x0382E`, and initializes playback state through `0x08D6D`.

Incoming command `CF` drives device state at `0x09034`. Command `46` supplies additional status at `0x09176` when `0xD7DB = 2`.

| Incoming data | MICOM action |
|---|---|
| `CF 00` | **[P]** Clears device state and repeat, selects display state 1, `NO USB` (`0x09043`). |
| `CF 01` | **[P]** Selects state 2, `READ` (`0x0904E`). |
| `CF 02` | **[P]** Sets device state 2 and signals a pending USB test (`0x09057–0x0906B`). |
| `CF 03` | **[P]** Selects state 5, `ERROR` (`0x0905D`). |
| `46 00–04` | **[P]** Selects display states 1–5 respectively, including `NODATA` and active playback (`0x0918B–0x091BB`). |
| `46 03 rr` | **[P]** Low nibble selects stopped, playing or paused. High nibble updates repeat mode (`0x091C5–0x09214`). |
| `40 text` | **[P]** Copies up to 39 characters into `0xD7F6` and displays them when playback display state is 4 (`0x09074–0x090C9`). |
| `82 xx hh mm ss` | **[P]** Converts packed decimal fields into elapsed minutes and seconds, limiting minutes to 999 (`0x090D0–0x09171`). |

**[P]** Display routine `0x08FA4` selects strings at `0x038A8–0x038D3`, including `STOP`, `PAUSE`, `NO USB`, `READ`, `NODATA`, `ERROR` and `ERROR TRACK`. Active playback uses a formatted time buffer at `0xD7EB`.

### 9.2 Keys and repeat modes

**[P]** USB key handler `0x08EEC` requires display state 4 and a new press.

| Key | Action |
|---|---|
| 16 | Repeat selection through `0x08E21`. |
| 20 | Previous, `06 00`, through `0x08E9E`. |
| 21 | Stop, resetting repeat with `19 00` before `03 00`, through `0x08E7E`. |
| 22 | Play/resume `02 00` or pause `04 00`, through `0x08E41`. |
| 23 | Next, `05 00`, through `0x08EC5`. |

**[P]** Next and previous while paused additionally issue play and start a 200-unit timer (`0x08EAE–0x08EBD`, `0x08ED5–0x08EE4`).

**[P]** Repeat mode `0xD7DC` indexes RAM `0xE900`, initialized from ROM `0x1BB9A`.

| Value | Message | ROM string |
|---:|---|---|
| 0 | `19 00` | ` REPEAT OFF`, `0x03874` |
| 1 | `19 01` | ` REPEAT FILE`, `0x03880` |
| 2 | `19 02` | ` REPEAT ALL`, `0x0388D` |
| 3 | `19 03` | ` REPEAT RANDOM`, `0x03899` |

**[P]** The first press requests the existing mode. `0x08E21` increments and wraps the selection only while `0xD7F4 = 1`. A responding `46` message clears pending flag `0xD7F5`, sets `0xD7F4`, and calls `0x08E03` to display the reported mode for nominally three seconds (`0x09214–0x09225`, `0x08E19`).

### 9.3 USBTST

**[P]** Service code 17 reaches `0x149DD → 0x14856`, displays `USBTST` from `0x03C6E`, then calls `0x14188` to start the same counter used by `F5 09`.

**[P]** The periodic test at `0x13135` raises logical output `0E` and requests USB when the counter reaches seven. At 250 it lowers the output and reports failure. The counter starts at one, giving nominal delays of six ticks (240 ms) and 249 ticks (9.96 seconds).

**[P]** A `CF 02` message can set success flag `0xE434` through `0x13195`. Success lowers the output and calls `0x14866(1)`. In service mode, that function displays `USB OK` or `USB NG` from `0x03C75` and `0x03C7C`.

**[P]** Service code 98 uses a separate `U TEST` path at `0x14B40`. Incoming `40` or `82` messages can satisfy that test through `0x14B35`, while device removal can supply a failure result (`0x0AD99–0x0ADEF`). See chapter 10.

## 10. Firmware update over USB

The MICOM participates in firmware updates at three distinct levels.

### 10.1 Update status display

**[P]** Incoming GPIO command `FD` reaches `0x0A93C`. Its second byte selects the update target or handler.

| Second byte | Handler |
|---|---|
| `00`, `80` | DSP/update status, `0x0A7C1` |
| `01` | MICOM update entry, `0x0A8D0`, except status `05` |
| `02` | H update, `0x14F87` |
| `03`, `04` | Alternate handlers `0x0A8FB`, `0x0A920` |
| `10` | T update through `0x1633E`, subject to `0x06F15` |

**[P]** `0x0A7C1` displays `UPDATE` from `0x0393E` on first entry and sets an update-related gate through `0x06224`. Subsequent status values select these strings.

| Status | Text | ROM |
|---|---|---|
| `00` | `D 00%%` | `0x03945` |
| `01` | ` READING_FILE_FROM_DISC` | `0x0394C` |
| `02` | ` ERASING_FLASH` | `0x03964` |
| `03` | ` WRITE_FILE_TO_FLASH` | `0x03973` |
| `04` | ` DONE` | `0x03988` |
| `05` | ` FILE INVALID` | `0x0398E` |
| `06` | ` READ_ERROR` | `0x0399C` |
| `07` | ` ERASE_ERROR` | `0x039A8` |
| `08` | ` WRITE_ERROR` | `0x039B5` |
| `09` | ` FLASH_UPDATE_FAILED` | `0x039C2` |
| `10` | `D %.2d%%`, using byte 3 | `0x039D7` |

**[P]** The successful completion path clears the DSP version-valid flag at `0x0A84D`, permitting a fresh version query.

### 10.2 MICOM self-programming

**[P]** `0x0A8D0` displays `M UPD` from `0x039E0`, calls the shutdown/preparation routines, invokes forced defaults through `0x062AF`, sets `0xF90B = 1`, and branches directly to `0x00771` at `0x0A8F7`.

**[P]** A second entry exists at boot. `0x004D4` checks the 16-byte ascending sequence `00…0F` at `0x1FC00`. On mismatch it initializes the GPIO transport, sends `67 09` at `0x00543–0x00550`, and enters the programming loop through `0x00555`. See chapter 01.

**[P]** The programming loop uses the receive buffer `0xF804` directly. `0x005B2` recognizes `FD` messages and interprets their subtype. The loop at `0x00771–0x0091F` implements a separate exchange with its peer.

| Received operation | MICOM behavior |
|---|---|
| `FD 01 00` | Sends `FE 01` (`0x007D9–0x007E3`). |
| `FD 01 01` | Reads the two-byte block index, sums 256 data bytes at `0xF809`, returns `FE 03 00 cc` (`0x005EE–0x005FF`, `0x007EB–0x00811`). |
| `FD 01 02` | Performs block preparation, programming and periodic verification. Returns `FE 07` or an error response (`0x00819–0x008D5`). |
| `FD 01 03` | Clears the receive buffer and returns `FE 08` (`0x008DC–0x008E6`). |
| Nonzero target, subtype `04` | Returns `FE 06` and performs the finalization/restart path (`0x005BC–0x005C7`, `0x008FA–0x00915`). |
| `FD 01 05` | Returns `FE 06` (`0x008ED–0x008F3`). |

**[P]** Flash wrappers `0x00655`, `0x00688` and `0x006D3` invoke the low-address flash-library entries. The programming descriptor at `0x0069C–0x006BF` points to `0xF809`, derives the target address from the block index shifted by eight, and supplies count `40`. The caller groups four 256-byte transfers per larger block (`0x00819–0x008B4`).

**[I]** This is strong evidence that the MICOM can rewrite its own firmware from data supplied over the audio communications link. It goes substantially beyond displaying update progress.

### 10.3 Other update targets and file handling

**[P]** The H and T handlers independently sum 256-byte blocks at `0x1500C–0x15027` and `0x163CB–0x163E6`. They pass update data to `0x150FE` and `0x16584` respectively, and use the common `FE` response builders. The H writer subdivides a block into sixteen 16-byte transfers through `0x02608` (`0x1512C–0x15166`). See chapter 08 for that peripheral interface.

**[P]** The 131,072-byte MICOM image contains the status strings above. A case-insensitive ASCII search found no literal update filename with `.bin`, `.hex`, `.rom`, `.img`, `.fw`, `.dat`, `.zip` or `.msd` extension.

**[I]** The division of labor most consistent with `0x0AD3D`, `0x0A93C` and `0x00771` is that the peer locates the update on USB and supplies target-specific blocks or status messages. The MICOM manages its own programming and coordinates additional targets.

**[U]** The filename rules, filesystem implementation, package validation and exact selection of update images cannot be established from these MICOM paths alone.

## Open questions

- **[U]** Which physical device or connector terminates UART0? Neither `0x14E0E` nor the control dispatcher `0x13406` identifies the peer electrically.
- **[U]** Does the GPIO peer implement Bluetooth internally or relay commands to a separate radio module? The shared transport at `0x0B590` establishes only the MICOM-facing boundary.
- **[U]** Which optional builders without identified callers are enabled in related models, particularly `0x0B793`, `0x0B83D` and `0x0BC9C`?
- **[U]** Is the missing field assignment in the seventh `F9 A0` reply at `0x140E6` an actual interoperability defect?
- **[U]** What precise update package and validation rules precede the `FD` messages accepted at `0x0A93C`?
- **[HW]** The available observations contain no UART or GPIO logic-analyzer capture. Physical baud rate, message traffic, peer identity and update execution remain unverified on hardware.

## Verification anchors (CLAIMS)

```claims
BYTES 00020 f7 03 27 04
BYTES 000c0 ef ff e0 84
INS 00620 mov [0xeb2d], #0x18
INS 14e16 movw AX, #0x14
INS 14e39 movw [0xfff10], #0x9a00
INS 14e57 movw [0xfff12], #0x9a00
XREF 0040b 14f27
XREF 0043b 14f45
INS 130ca movw AX, #0x33dd
INS 14f37 mov A, [0xfff12]
INS 14eea mov [0xfff10], A
XREF 133ec 13373
INS 1337b cmp A, #0x1f
INS 1338e and A, #0xf8
INS 133bf mov [0xe45c], A
INS 132c2 xor L, A
XREF 13369 14ecb
INS 130a9 oneb [0xe51c]
INS 1323d clrb [0xe51c]
INS 134ab oneb [0xe51c]
INS 134b9 clrb [0xe51c]
XREF 135ff 099af
XREF 13613 05dab
XREF 13661 143d6
XREF 136f0 143d6
INS 13cbd mov [0xe51d], #0x24
INS 13d0e mov X, #0x13
INS 13d49 mov X, #0xf
INS 13f65 cmp A, #0xa0
XREF 13471 138af
INS 0b17d movw AX, #0xac9b
INS 0bab2 movw AX, #0xb987
XREF 0b572 00b6b
XREF 00b74 00aa1
INS 00aeb add A, [HL+0x1]
INS 0b685 mov [0xddaa], #0x67
INS 0b7c7 mov [0xddaa], #0x2
INS 0b813 mov [0xddaa], #0x6
BYTES 1bb92 04 37 0b 37 14 37 21 37
XREF 08841 0bd21
INS 0b828 mov [0xddaa], #0x19
BYTES 1bb9a 74 38 80 38 8d 38 99 38
STR 1baa1 "05.1"
STR 03107 "M %s"
INS 0aad9 mov X, #0xda
XREF 0ad4f 0aa69
XREF 0ad3d 0a93c
STR 039e0 "M UPD"
XREF 0a8f7 00771
XREF 006bf 00040
```
