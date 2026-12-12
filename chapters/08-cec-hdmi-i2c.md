# 08. CEC, HDMI chip and I2C

**Summary**

- **[P]** The MICOM implements CEC in software using P3.0, an edge interrupt and a timer. Received CEC frames do not come from the HDMI chip over I2C (`0x0DA2B`, `0x0DCFB`).
- **[P]** The normal CEC logical address is 5, Audio System. The firmware polls that address and advertises device type 5 (`0x0E2E5`, `0x0E6E5`).
- **[P]** CEC has two levels of opcode dispatch. The lower level handles discovery, standby and vendor-specific commands. The upper level handles audio, routing and ARC (`0x10565`, `0x11EF7`).
- **[P]** Vendor commands can change Hotel settings, sound presets and surround configuration (`0x1045F`, `0x11CA5`, `0x15B10`).
- **[P]** The HDMI interface uses I2C device byte `C8`. The normal ARC-enable transaction writes `A1 02` starting at register `10` (`0x0CE6C`).
- **[P]** The version display discards the HDMI read status. `H 0000` can represent either a returned zero or an unsuccessful transaction (`0x0D2EB`, `0x0266D`).
- **[HW]** One unit answered CEC power-status requests in standby while its ARC audio path remained faulty.

## 8.1. Scope and notation

This chapter covers MICOM firmware 1005.1 for the HW-H600 SoundStand, main board AH41-01708A. The analyzed image contains 131,072 bytes. Its SHA-256 is `f0fa44bca66cd651908a1348ead71fd336fa3e46ba7a9858cc0a6d59a0c8a355`.

**[P]** denotes behavior established from the image and disassembly. **[I]** denotes interpretation, including signal names, protocol terminology and estimated physical times. **[U]** identifies unresolved behavior. **[HW]** is limited to the supplied observations from one unit.

CEC frames and I2C transactions below use hexadecimal bytes in transmission order. `s` denotes the initiating logical address, so `5s` is a reply from logical address 5 to the initiator. `N` includes the CEC header byte. Event notation `3/0F(1)` means group 3, event ID `0F`, first argument 1. The event publisher is `0x051CC`.

**[P]** The disassembly sometimes prints conditional skips as `sk%c1`. The underlying instructions matter. In particular, bytes `61 F8` implement SKNZ and `61 E8` implement SKZ. The distinction changes the interpretation of speaker-route events at `0x09B73` and address allocation at `0x10387`.

## 8.2. CEC physical layer

### GPIO and timer

**[P]** The two relevant interrupt vectors and their handlers are as follows.

| Vector | Wrapper | Call site | Handler |
|---|---|---|---|
| `0x0000E` | `0x003C7` | `0x003DB` | `0x0DA2B`, CEC edge processing |
| `0x00032` | `0x00397` | `0x003AB` | `0x0DCFB`, CEC timer processing |

**[P]** The physical-layer initializer at `0x0E03B` calls `0x0D638`, `0x0D5EC` and `0x0D619`. The first masks the edge interrupt and clears its edge selection. The second configures timer channel 3, initially loading `0x0DC5` into `0xFFF66`. The third starts the channel.

| Register | Observed use |
|---|---|
| `0xFFF03` P3, bit 0 | **[P]** Read at `0x0DC74`, `0x0DCB5` and `0x0DE49`. Driven low at `0x0D838` and `0x0DE26`. |
| `0xFFF23` PM3, bit 0 | **[P]** Output selection at `0x0D831`, input/release at `0x0DD53`. |
| `0xFFF38`, `0xFFF39` | **[P]** Bit 3 selects opposite edge polarities at `0x0DA82–0x0DA8C` and `0x0DAE7–0x0DAF1`. **[I]** EGP0/EGN0, interrupt input INTP3. |
| `0xFFF66` TDR03 | **[P]** Timer reload value for receive measurement, transmitted pulses and ACK generation (`0x0D5F6`, `0x0D83B`, `0x0DB8F`). |
| `0xF0186` TCR03 | **[P]** Current timer count, read at `0x0DAB6`, `0x0DAF7` and `0x0DB43`. |
| `0xF01B2`, `0xF01B4` | **[P]** Channel 3 start/stop bits used at `0x0DA6D–0x0DA7F`. **[I]** TS0 and TT0. |

**[I]** P3.0 is consequently the MICOM's CEC signal pin. The firmware alternates between driving low and releasing the line, consistent with a wired-AND CEC bus. The external buffer, pull-up and connector wiring cannot be established from these instructions.

**[P]** Receive timing is measured by subtracting the live counter from the reload value and restarting the timer on edges (`0x0DAB3–0x0DAD5`, `0x0DAF4–0x0DB16`, `0x0DB40–0x0DB62`). This is software edge measurement using a timer.

### Time base

**[P]** Timer initialization at `0x065F8–0x06629` sets the timer prescaler register to 5 and loads channel 1 with 750. The scheduler increments counters, compares them against registered periods and invokes callbacks at `0x06765–0x067EE`. The main 40 ms callback is registered with period 40 at `0x054D2–0x054DB` and increments `0xD4B6` at `0x054A2`. See chapter 01.

**[I]** These settings give a nominal timer scale of approximately 750 counts per millisecond, or 1.333 µs per count, consistent with the independently recognizable CEC transmit pulse lengths. The following conversions divide timer counts by 750. They exclude instruction latency, oscillator error and timer reload conventions.

### Receive tolerances

**[P]** The receiver uses `0xEAAC` for the frame phase, `0xEABB` for alternating bit phases, `0xDEA4` for measured duration and `0xEAB0` for position within a byte (`0x0DA46–0x0DAB2`, `0x0D7EE–0x0D911`).

| Interval | Accepted timer counts **[P]** | Approximate time **[I]** | Decoder |
|---|---:|---:|---|
| Start low | ≥2550 | ≥3.400 ms | `0x0D74E` |
| Start high | ≥450 | ≥0.600 ms | `0x0D767` |
| Data 1 low | 296–599 | 0.395–0.799 ms | `0x0D780–0x0D799` |
| Data 0 low | 900–1274 | 1.200–1.699 ms | `0x0D79B–0x0D7B3` |
| High following a 1 | 937–1761 | 1.249–2.348 ms | `0x0D7BA–0x0D7E7` |

**[P]** The apparent second limits of 3075 and 750 in the two start checks are misleading. Both helpers return success immediately when the first comparison reaches its threshold. Their remaining branches both return zero (`0x0D757–0x0D766`, `0x0D770–0x0D77F`). There is no effective upper bound in either helper.

**[P]** A separate timer-expiry path resets an incomplete reception when the receive-state timer counter reaches 2, unless the ACK/error pulse handling intervenes (`0x0DD02–0x0DD86`). The ordinary reload is 3525 counts, approximately 4.7 ms. This timeout prevents treating the minimum-only start tests as unlimited acceptance of arbitrarily long pulses.

**[P]** A low duration outside the two data windows returns `F0` or `F1`. The high-duration check only applies when the previously decoded bit was 1. Its internal split at 1087 counts produces two different valid return values, both accepted by `0x0D851–0x0D85C`. Invalid high timing can cause an error pulse of 2625 counts, approximately 3.5 ms, at `0x0D85E–0x0D885`.

### Byte assembly and receive ACK

**[P]** At `0x0D8CC–0x0D911`, the firmware shifts the eight data bits into `0xEAAD`, most significant bit first. Position 8 supplies EOM, stored in `0xEAAE`. Position 9 is the ACK slot.

**[P]** After the first eight bits, `0x0D922–0x0D95C` compares the header's destination nibble with `0xEAC1`.

- A matching destination sets `0xEAB6=1`.
- Destination `F` also selects the frame and sets `0xFFE31.1`, suppressing the ordinary driven ACK.
- The special complete header `FE` is accepted with the same suppression.

**[P]** For an addressed frame requiring ACK, `0x0D808–0x0D84C` drives P3.0 low and loads 1200 counts, approximately 1.6 ms. The timer handler releases the line at `0x0DD4E–0x0DD76`.

**[P]** On completing ten positions, `0x0D95F–0x0D971` writes the assembled byte through the pointer at `0xDE9A` and increments `0xDE99`. A selected, error-free frame with EOM reaches `0x0D98A → 0x0E9B9`, which publishes the length in `0xEAC5`.

### Transmission, arbitration and retries

**[P]** The transmit queue is `0xDECA`. `0x0E91B` takes a queued frame when `0xE07A` permits transmission. `0x0E8A6` limits the frame to 16 bytes and calls `0x0D6BF`. That helper returns status 6 for a disabled interface, 7 for excessive length and 8 for a null pointer (`0x0D6C7–0x0D6E7`).

**[P]** `0x0DFF2` copies the frame to `0xDEA8`, stores its length in `0xEAB4` and arms `0xEAB2`. `0x0DCFB` advances the transmit state machine.

| Phase | Low counts | Released counts | Nominal duration **[I]** | Code **[P]** |
|---|---:|---:|---|---|
| Start | 2775 | 150 + 450 | 3.7 + 0.8 ms | `0x0DE18–0x0DE7C` |
| Data 0 | 1125 | 675 | 1.5 + 0.9 ms | `0x0DB80–0x0DBC7` |
| Data 1 | 450 | 1350 | 0.6 + 1.8 ms | `0x0DBC8–0x0DC34` |

**[P]** `0x0DC35` starts with mask `80`, shifts toward the least significant bit, emits EOM only for the last byte and transmits a released 1 in the ACK position.

**[P]** The idle state tests `0xEAB8` against 4 for an ordinary start, 2 for a retry and 3 following receive state 6 (`0x0DDA1–0x0DDE7`). These are timer-handler passes, independent of the 40 ms application tick. The prolonged-low recovery routine samples P3.0 and eventually restarts address selection at a count of `FB` (`0x0DCB1–0x0DCF8`).

**[P]** Arbitration and error detection include three checks.

1. The released start pulse is sampled at `0x0DE49`. A low line selects failure state 5 at `0x0DE5E–0x0DE79`.
2. Before starting a data bit, an already-low line returns code 2 from `0x0DC74–0x0DC7E`. `0x0DF38–0x0DF52` converts that result to failure.
3. A delayed rising edge during a released data interval sets `0xFFE32.2` when the measured delay reaches 301 counts, approximately 401 µs (`0x0DA3D–0x0DA45`, `0x0D9E2–0x0D9F7`). The timer handler tests that flag at `0x0DED0`.

**[P]** The transmit ACK measurement begins in `0x0D9F8`. Destination `F` selects the inverted broadcast interpretation at `0x0DE89–0x0DEAA`.

| Destination | Sets ACK-success flag `0xFFE31.2` | Clears it | Code |
|---|---|---|---|
| Addressed | 450–1124 counts | Below 450 | `0x0D9BD–0x0D9E0` |
| Broadcast | Below 450 | 450–824 counts | `0x0D9A5–0x0D9BC` |

**[P]** Above the respective upper comparisons, these helpers leave the existing flag unchanged. A missing ACK can select failure state 5, with special treatment of one-byte polling frames (`0x0DEB0–0x0DECD`, `0x0DF06–0x0DF20`). Normal completion reports status 3 or 4 according to the ACK flag (`0x0DF55–0x0DF7F`).

**[P]** Failure increments `0xEAB7` and rearms transmission while the count is below 6. At six failures the pending flag clears (`0x0DF9D–0x0DFD9`). The associated completion handler at `0x0D57D` maintains another six-count failure counter and reports status 2 at `0x0D5C3`.

**[I]** This establishes a six-failure retry limit for this transmit state machine. Higher-level protocol requests can independently enqueue another frame.

## 8.3. Queues and software injection

**[P]** `0x0E0C0` initializes a pool of 20 records, each 18 bytes, beginning at `0xDED6`. The queue helpers include allocation at `0x0E164`, removal at `0x0E1B9` and transfer at `0x0E217`.

| Queue or buffer | Function and evidence |
|---|---|
| `0xDECE` | **[P]** Reserved physical receive buffer, prepared at `0x0EC27` and replenished at `0x0EBE0–0x0EBF1`. |
| `0xDEC2` | **[P]** Common input queue for physical and internally constructed packets (`0x0EBDB`, `0x10801`). |
| `0xDECA` | **[P]** Physical transmit queue (`0x105A0–0x105B7`, `0x0E91B`). |
| `0xDEC6` | **[P]** Packets forwarded to the application processor within the MICOM (`0x1053A`, `0x1016B`, `0x10649`). |
| `0xDEBE` | **[P]** Intermediate output queue for `0x0ECDF → 0x12CAF` (`0x1069B–0x106A7`). |

### Physical receive path

**[P]** The initializer at `0x0E2AD` registers callback `0x0E2CF` with period 5 and initial count 4. It calls `0x1083B` at `0x0E2D5`. **[I]** This is nominally a 5 ms callback under the scheduler time base described above.

**[P]** Its processing order is significant.

1. `0x0EBF9` handles transmit completions.
2. `0x106AD → 0x1061E` processes queued work.
3. `0x0E91B` starts pending transmission.
4. `0x0E344` advances logical-address polling.
5. `0x10818` performs housekeeping.
6. `0x0EC16 → 0x0EB7E` transfers a completed physical frame into `0xDEC2`.

**[P]** `0x0EBD4–0x0EBDB` performs the last transfer. Consequently, the normal frame reaches `0x10645 → 0x10565` on a subsequent pass. A header-only frame receives synthetic opcode `FE` at `0x0EBB6`.

**[P]** The queue record contains flags and the low-five-bit length at offset 0, the CEC header at offset 1 and opcode at offset 2. For ordinary received frames, bit 7 is set. `0x105E8–0x10612` dispatches destination 5 to `0x10196`, destination `F` to `0x0FDBC` and releases other destinations.

**[P]** Ordinary records with bit 7 clear are outgoing. `0x1059D–0x105E2` transfers them to `0xDECA` while its count is below eight. At capacity, an incoming `45` can replace a trailing `44`. Internal control records with class bits `40` reach `0x0FA41` at `0x10616`.

### Internally constructed packets

**[P]** The application queues action numbers through `0x12A19` or the priority insertion routine `0x12A31`. `0x12C31` dispatches the actions through `0x12A72` and `0x12AF5` to individual packet builders.

**[P]** `0x12EFE` normally requires a source nibble of 5 and `0xE087.6=1`, checked by `0x12EE2`. A nonzero control-class argument bypasses that ordinary-frame restriction. The software packet contains a `CE` prefix, flags/length, payload and XOR checksum (`0x12EAE–0x12EDC`).

**[P]** The call at `0x12EDC` delivers the packet to `0x0D4B9`. This parser requires `CE`, uses the low five length bits, waits for `N+3` bytes and verifies the XOR through `0x0D3D6`. Success sets `0xEA9D` and invokes `0x1080A → 0x107AD` at `0x0D55F–0x0D562`.

**[P]** `0x107AD` independently checks `N+2 < 18` and the prefix at `0x107C3`. It copies the record through queue `0xDEBA` into `0xDEC2` at `0x10801`.

**[U]** The demonstrated route is an internal software interface. Its existence does not establish that an external UART or the MAIN processor can inject arbitrary CEC packets. For the separate serial interfaces, see chapter 09, entry `0x130CA`.

## 8.4. Logical and physical addresses

### Logical-address allocation

**[P]** Initialization at `0x0E3DC–0x0E436` establishes vendor ID `00 00 F0`, standby state `0xE04A=1` and an Audio System candidate of 5 in `0xEAC1`. A second field, `0xEAC0`, accepts 4, 8 or `B` and otherwise defaults to 4.

**[P]** The allocation restart routine at `0x0E394` restores these candidate rules. `0x0E344` calls `0x0E2E5` while allocation is enabled and ready. For index zero, the latter waits for an empty transmit queue and builds a one-byte frame with header `55` (`0x0E2F1–0x0E33C`).

**[P]** The transmit layer tags a one-byte frame with `FE` at `0x0E8C5–0x0E8D3`. Completion passes through `0x0E973 → 0x0EBF9 → 0x0E9C4`. A synthetic `FC` record carries 1 for status 3 and 0 otherwise (`0x0EA47–0x0EA59`, `0x0EB5C–0x0EB6E`).

**[P]** The addressed `FC` case records the result through `0x0E378`, which shifts the result by the logical address and ORs it into `0xE044`. The SKZ at `0x10387` skips the clearing of `0xEAC1` for result zero. A nonzero result clears the candidate.

**[I]** An acknowledged self-poll means address 5 is occupied. An unacknowledged poll allows the MICOM to retain 5.

**[P]** `0x0ECB0` constructs control notification `00 20` followed by `0xEAC0` and `0xEAC1`. `0x11FF7 → 0x11703` sets `0xE087.6` when the Audio System field is 5 and clears it otherwise. `0x110AE` can then enable normal application reception.

**[P]** The polling loop terminates at index 1 and clears `0xEAC0` (`0x0E353–0x0E368`). The normal receive dispatcher only accepts destinations 5 and `F` (`0x105F1–0x1060E`).

**[U]** Although secondary-address builders exist, I found no completed normal allocation sequence claiming 4, 8 or `B` on this model. The special `FE` receive-header case at `0x0D94A` does not establish ownership of logical address `E`.

### Physical address

**[P]** The HDMI status reader at `0x0D02E` reads four bytes starting at register `08`. It constructs the physical address from registers `0A` and `0B`, high byte first, at `0x0D051–0x0D05A`. A changed value other than `FFFF` updates `0xDE24` and invokes a callback at `0x0D083`.

**[P]** `0x0CBF5 → 0x0CCB0 → 0x0D011` registers the callback `0x0CBAE`. That function saves the address in `0xDE0C–0xDE0D`, writes settings offset `0C` and posts `5/19(low,high)` at `0x0CBD8`. Initialization also publishes the saved address at `0x0CC27`. See chapter 02, entry `0x06C81`.

**[P]** The CEC event handler rejects `FFFF`, `5555` and `8888` at `0x11431–0x11448`. A new accepted address goes to `0xE092` and `0x10F77`, which constructs four downstream addresses at `0xE094–0xE09A`.

| Local physical address | Downstream addresses | `0xE090` | Code |
|---|---|---:|---|
| Leading nibble zero | `1100`–`1400`, local address replaced by `1000` | 2 | `0x10FA5–0x10FD5` |
| `x000` | `x100`–`x400` | 2 | `0x10FD8–0x11005` |
| `xy00` | `xy10`–`xy40` | 3 | `0x11008–0x11038` |
| `xyz0` | `xyz1`–`xyz4` | 4 | `0x1103A–0x11069` |
| All four nibbles occupied | Four `FFFF` entries | 5 | `0x1106B–0x11084` |

**[P]** `0x11088–0x11099` queues actions `07`, `2F` and `30`. Their builders publish the address, request the TV's vendor ID and announce the bar's own vendor ID (`0x12218`, `0x12988`, `0x129B3`).

**[P]** The address-control packet updates `0xE051–0xE052` at `0x0FB18–0x0FB2B`. The builder at `0x0E6E5` produces **`5F 84 hi lo 05`**, Report Physical Address with device type Audio System. Another builder at `0x1281A` implements the same opcode in the application layer.

## 8.5. Two levels of CEC dispatch

**[P]** Earlier analysis stopped at the lower switches for some commands. In particular, its conclusion that `89` lacked a receive handler is incomplete. The ordinary forwarding path leads to a second switch at `0x11EF7`.

**[P]** The lower switches are `0x10196` for addressed and `0x0FDBC` for broadcast frames. Both call `0x0F8FE`. This common filter enforces the following restrictions.

| Opcode | Accepted addressing | Evidence |
|---|---|---|
| `82` | Broadcast. Source 0 additionally requires the first physical-address byte to be zero. | `0x0F957–0x0F97D` |
| `83`, `8C` | Addressed | `0x0F980`, `0x0F99C` |
| `85` | Broadcast | `0x0F98E` |
| `46`, `8F`, `9F`, `FF` | Addressed, initiator other than `F` | `0x0F93A–0x0F954`, `0x0F9AA–0x0F9FC` |

**[P]** In the tables below, **forward** means that the lower handler allows further processing through `0x1053A` or `0x1016B`. Delivery remains conditional.

**[P]** In standby, `0x10660–0x10693` releases forwarded records. Even its special `82` and `0D` test calls `0x0EC92`, which returns zero. Power state 2 holds the queue. Other states can pass records through `0x0ECDF`, which appends an XOR checksum and calls `0x12CAF`. That routine requires `0xE168` for ordinary frames and uses an internal `EC`-prefixed ring buffer (`0x12CB8–0x12D09`).

**[P]** The upper application task at `0x108D6` calls `0x12039` when `0xE088=0`, `0xE086.0=1` and `0xE086.4=1` (`0x10941`, `0x108F0–0x108FD`). It receives length in `0xE128`, header in `0xE129`, opcode in `0xE12A` and operands from `0xE12B`. `0x12013` accepts destinations 5 and `F`. The switch at `0x11EF7` additionally requires `0xE087.6`.

### Complete lower switches

**[P]** The following table covers the explicit cases at `0x101BB–0x1021A` and `0x0FDE5–0x0FE44`, including cases excluded by the preceding filter. Reply bytes describe constructed frames, subject to queue availability and transmission success.

| Opcode | Addressed handler | Broadcast handler | Effect, event or reply |
|---|---|---|---|
| `36` Standby | `0x10510` | `0x10134` | Forward only in power state 0. Otherwise consume. |
| `44` User Control Pressed | `0x103C1` | `0x1000D` | In standby, operands `40` and `6D` invoke the wake helper. Other operands are consumed. Otherwise forward. |
| `46` Give OSD Name | `0x10426` | `0x10072`, filtered | `0x0E707` builds `5s 47` followed by the configured name. |
| `70` System Audio Mode Request | `0x1051E` | Default | In standby with `N=4`, invoke the physical-address wake helper. Then forward. |
| `82` Active Source | `0x103B0`, filtered | `0x0FFFC` | Invoke the physical-address wake helper, then forward. |
| `83` Give Physical Address | `0x1021D` | `0x0FE47`, filtered | `0x0E6E5` builds `5F 84 hi lo 05`. The alternate broadcast builder at `0x0E47D` is unreachable through this filter. |
| `84` Report Physical Address | `0x1039F` | `0x0FFEB` | Pass the initiator and 1 to `0x0E378`, then forward. |
| `86` Set Stream Path | Default | `0x10142` | Broadcast physical-address comparisons converge on forwarding at `0x1016B`. |
| `8C` Give Device Vendor ID | `0x10285` | `0x0FEAF`, filtered | `0x0E6A9` builds `5F 87 00 00 F0` with the default vendor fields. |
| `8F` Give Device Power Status | `0x102B5` | `0x0FEDF`, filtered | `0x0E75C` builds `5s 90 p`, where `p=0xE04A`. |
| `91` Get Menu Language | `0x1024D` | `0x0FE77` | In nonzero power states, `0x0E4A5` sends `(EAC0<<4)\|F 32` and three language bytes. Otherwise forward. |
| `9F` Get CEC Version | `0x104D9` | `0x100FD`, filtered | `0x0E7BF` builds `5s 9E 05`. |
| `A0` Vendor Command With ID | `0x1045F` | `0x100AB` | Consume and process the vendor cases in section 8.8. |
| `FC` Internal polling result | `0x102F8` | `0x0FF22` | Update allocation state, record the result and conditionally notify the upper layer through `0x0ECB0`. |
| `FE` Synthetic polling opcode | `0x102EE` | `0x0FF18` | Release the record without an application event. |
| `FF` Abort | `0x103ED` | `0x10039`, filtered | `0x0E78C` builds `5s 00 FF 04`, Feature Abort with reason 4. |
| Other | `0x1053A` | `0x1016B` | Forward, subject to the preceding gates. |

**[P]** The normal OSD name is `SoundStand`. `0x122D4–0x1230D` constructs it character by character. The internal control handler `0x0FB73 → 0x0FA0A` copies it to `0xE055`, with length in `0xE075`. The reply builder copies exactly that length at `0x0E72E–0x0E757`.

**[P]** The language fields `0xE04B–0xE04D` can be set through `0x0FB5B`. The builder at `0x122A0` constructs the three letters `kor`. **[U]** I have not established that this builder is always executed before a language query.

### Standby wake decisions

**[P]** `0x0ED24` requires `0xE04A=1`. It uses the two nibbles of the first physical-address byte and, for one case, compares the upper nibble with `0xE051`.

| Trigger | Condition | Events |
|---|---|---|
| Broadcast `82` | Upper nibble nonzero, lower nibble `n` between 1 and 4 | `6/10(3+n)`, then `6/01(0)` at `0x0ED4F–0x0ED67` |
| `44 40` or `44 6D` | Standby | `6/10(0)`, then `6/01(0)` at `0x0ED6D–0x0ED79` |
| Addressed `70 hi lo` | Matching upper nibble and lower nibble 1–4 | `6/10(3+n)`, then `6/01(0)` at `0x0ED85–0x0ED9E` |
| Addressed `70 hi lo` | Different upper nibble | `6/10(0)`, then `6/01(0)` at `0x0EDA4–0x0EDAB` |

**[P]** `0x0EC5A` posts the source-selection event. `0x0EC94` conditionally changes the local power state to 2 and posts the wake event. The power consumer at `0x05F12–0x05F58` calls `0x0574B` for a permitted wake or `0x05800(8)` for a permitted shutdown. See chapter 07.

**[P]** No explicit Image View On (`04`) wake case exists in either lower switch or the upper opcode switch. An addressed `04` reaching the ordinary upper default receives Feature Abort. It does not take the demonstrated standby wake route (`0x10660–0x10693`, `0x11CEF`).

## 8.6. Application-level commands and System Audio Control

### Complete upper switch

**[P]** The explicit cases at `0x11F01–0x11FF6` are listed below. D means addressed to 5 and B means broadcast. Length restrictions belong to individual handlers.

| Opcode | Form | Handler | Effect, event or transmitted frame |
|---|---|---|---|
| `00` Feature Abort | D, `N=4` | `0x11B5D` | Resolve the pending operation identified by the first operand through `0x11579`. An unmatched `C0` queues physical-address action `29` at `0x11674`. |
| `36` Standby | `N=2` | `0x11B31` | Unless `0xE08D` is 1 or 7, post `3/01(1)` at `0x11B4B`. |
| `44` User Control Pressed | D, `N=3` | `0x11A93` | Conditional volume and mute events, described below. |
| `45` User Control Released | D, `N=2` | `0x11B26` | Checks destination and length, then returns. |
| `70` System Audio Mode Request | D, `N=2` or 4 | `0x11722` | Execute audio-route action 1 or `0C`, potentially posting `3/0F` and transmitting `72`. |
| `71` Give Audio Status | D, `N=2` | `0x1178F` | Queue action `0E`, transmitting `50 7A status`. |
| `7A` Report Audio Status | D, `N=3` | `0x117D9` | Also queue action `0E`. The received status is not applied here. |
| `7D` Give System Audio Mode Status | D, `N=2` | `0x117A3` | Queue `50 7E 00` or `50 7E 01` and conditionally initiate ARC. |
| `80` Routing Change | B, `N=6` | `0x11801` | Evaluate the new address. Conditional `3/10`, `3/18`, audio-route processing and `5F 80` or `5F 81` response. |
| `81` Routing Information | B, `N=4`, source 0 | `0x11866` | Queue action `1B`, transmitting Routing Information. |
| `82` Active Source | B, `N=4` | `0x118C8` | Resolve active-source wait, save or apply the address and select audio-route actions `09`, `0A` or `0B`. |
| `84` Report Physical Address | B, `N=5` | `0x119E1` | Update downstream logical-address associations beginning at `0xE09C`. |
| `86` Set Stream Path | B, `N=4` | `0x1187F` | Apply routing, possibly arm `0xE0A8`, execute action 9. |
| `87` Device Vendor ID | B, `N=5`, source 0 | `0x11C58` | Update vendor flags in `0xE087`. |
| `89` Vendor Command | D, `N=4`, source 0 | `0x11CA5` | Queue `50 89 87 01`. Conditional surround event `3/31`. |
| `8F` Give Device Power Status | D, `N=2` | `0x11A3A` | Secondary implementation selects actions `1C–1F`, transmitting `50 90 p`. Normally intercepted below. |
| `90` Report Power Status | D, `N=3` | `0x11A76` | Post `3/2A(1)` at `0x11A8C`, independently of the reported status byte. |
| `A0` Vendor Command With ID | Any | `0x11CEE` | Return immediately. The lower handler normally consumes this opcode. |
| `C1` Report ARC Initiated | D, `N=2` | `0x11BA9` | Conditional `3/12(1)` and ARC-active flag. |
| `C2` Report ARC Terminated | D, `N=2` | `0x11BED` | Conditional `3/12(0)` when a matching termination wait is removed. |
| `C3` Request ARC Initiation | D, `N=2` | `0x11C31` | Queue `50 C0` if ARC is permitted. |
| `C4` Request ARC Termination | D, `N=2` | `0x11C43` | Queue `50 C5` if ARC is permitted and active. |
| `FF` Abort | D, `N=2` | `0x11B52` | Only comparisons and return. Normally intercepted below. |
| Other | D or B | `0x11CEF` | Addressed frames queue action `19`, generating `50 00 opcode 00` at `0x123DE`. Broadcast frames return silently. |

**[P]** This last rule covers incoming `72`, `7E`, `C0` and `C5` when they reach this layer. Incoming broadcast `85` is allowed by the lower filter but has no dedicated upper response. The firmware does construct outgoing `72`, `7E`, `85`, `C0` and `C5`.

### System Audio Mode

**[P]** The state machine at `0x10A17` records the action, argument and current routing flags, then dispatches the action. Two bits serve different purposes. `0xE086.2` participates in the current audio-mode decision, while `0xE086.3` is updated and reported through `0x109E2`.

**[P]** The System Audio Mode Request handler behaves as follows.

- A two-byte request normally calls action 1 with argument 1 at `0x1174A`. If `0xE0A8` is nonzero, it instead calls action `0C` with argument zero and installs wait `36` (`0x11733–0x11748`).
- A four-byte request checks the state and `0xE087.7`, then passes its physical address to `0x11DBD`. It calls action 1 with argument 1 when `0xD4B2` is nonzero, otherwise with argument zero (`0x11759–0x1178B`).
- Action 1 normally copies the argument into `0xE086.2`, updates the route through `0x109E2` and invokes `0x1113D` (`0x10B23–0x10B47`). State 7 takes the special forced-off branch at `0x10B09`.
- Action `0C` sets the off state, updates the stored route without immediate notification and requests an off announcement (`0x10B4A–0x10B5B`).

**[P]** The relevant transmit builders are:

| Action | Frame | Builder |
|---|---|---|
| `20` | `5F 72 01` | `0x12679` |
| `21` | `5F 72 00` | `0x126A7` |
| `22` | `50 72 01` | `0x126D5` |
| `23` | `50 72 00` | `0x12703` |
| `24` | `50 7E 01` | `0x12731` |
| `25` | `50 7E 00` | `0x1275F` |

**[P]** `0x1113D` chooses the broadcast on/off announcement. `0x11110` can choose a directed on request and install wait `72`. Expiry with internal result `64` queues the broadcast on announcement at `0x11622–0x1162B`.

**[P]** For `7D`, source states 1 and 7 force an off reply. Otherwise `0x110FA` selects according to `0xE086.3`. When replying on, vendor flag `0xE087.2` additionally causes a `5F 72 01` announcement at `0x12BAD–0x12BB3`.

**[P]** A `7D` query with `0xE0AA=0` loads that counter with 100 and calls `0x10989(1)` at `0x117C8–0x117D4`. `0x108E7–0x108ED` decrements it on the 40 ms task. **[I]** This gives a nominal four-second gate on that ARC initiation path.

### Who posts speaker-route event `0F`?

**[P]** Earlier analysis reversed the group filter at `0x09B73`. The bytes there compare the event group with 4, execute SKNZ and branch to the exit at `0x09C6E`. **Group 4 is excluded by this consumer.**

The two directions are distinct.

| Direction | Producer | Consumer |
|---|---|---|
| Local speaker route → CEC | **[P]** `0x098E5` posts `4/0F(0)` at `0x0990A` or `4/0F(1)` at `0x09930` when notification is requested. | `0x1129E → 0x113BE` invokes action 3 or updates the route flags. |
| CEC → local speaker route | **[P]** `0x109E2` posts `3/0F(route)` at `0x10A0F` when its notification argument is 1. | `0x09B6D → 0x09C11` checks committed Anynet+ through `0x05DCF` and calls `0x099F5` with notification disabled. |

**[P]** Local route 0 selects the bar speakers and route 1 selects TV speakers (`0x098E5–0x09936`, `0x09939–0x09947`). The applied and requested values are `0xD83C` and `0xD83D`. `0x099F5` applies source-dependent capability checks.

**[I]** The opposing group exclusions and notification argument prevent an ordinary route update from being echoed indefinitely. See chapter 06, entry `0x098E5`, and chapter 07, entry `0x05C28`.

### Volume, mute and status

**[P]** `0x11A93` accepts three-byte addressed User Control Pressed frames only when `0xE086.2` is clear and `0xE08D` is neither 1 nor 7.

| Operand | Event | Local status update |
|---|---|---|
| `41` Volume Up | `3/03(0)` at `0x11AC4` | Increment `0xE089`, cap at decimal 50 (`0x11ACA–0x11AD3`). |
| `42` Volume Down | `3/04(0)` at `0x11AE6` | Decrement `0xE089`, set mute on reaching zero (`0x11AEC–0x11AF7`). |
| `43` Mute | `3/0A(0)` at `0x11B0B` | Toggle `0xE086.5`, subject to the zero-volume guard (`0x11B11–0x11B25`). |

**[P]** Audio events also refresh the CEC volume and mute shadows at `0x1137F–0x113B7`. The Report Audio Status builder at `0x12358–0x12377` sends `50 7A 80` when muted and `50 7A v` otherwise, with `v=0xE089`.

**[P]** The local audio event consumer is `0x0A651`. See chapter 06.

## 8.7. Routing, ARC and Anynet+

### Routing and Active Source

**[P]** `0x11D0A` rejects `5555`, `FFFF` and the exact local physical address. Address zero is class 6. The four downstream addresses map to classes 2–5. The routine can mask deeper address components and compare again before defaulting to class 6 (`0x11D6A–0x11DB4`).

**[P]** `0x11DBD` can convert class 6 into class 7 according to the existing source, ARC and route flags. It updates the previous and current classes in `0xE08D–0xE08F`, and can post these events.

| Route class | Event | Evidence |
|---|---|---|
| 2–5 | `3/10(4–7)` | `0x11E6D–0x11EBF` |
| 6 | `3/10(0)` | `0x11E3D–0x11E50` |
| 7 | `3/10(9)` | `0x11E54–0x11E69` |
| Route refresh | `3/18(value of E087.3)` | `0x11EDC → 0x10E81 → 0x10ECA` |

**[P]** The soundbar's source consumer accepts groups 3 and 6 at `0x09AD8`. Its small conversion function `0x09AC0` maps argument 4 to source index 2 and other values to index 0. Hotel mode and `0xD4B2` can inhibit a selection (`0x09AEA–0x09AFA`). **[I]** These are the HDMI and D.IN selections on this model. See chapter 05, entry `0x0944D`.

**[P]** Routing Change (`80`) compares the new address against the local one. A different address can invoke route action 9 and queue action `1A`. An equal address queues action `1B` (`0x1183C–0x1185E`). The builders are `0x124EA`, producing `5F 80 oldPA newPA` conditionally, and `0x12554`, producing `5F 81 currentPA`. The `80` builder masks the low nibble of the old address's high byte at `0x12522–0x12526`.

**[P]** Active Source (`82`) clears wait `18` and resets `0xE08B` at `0x118FA–0x11904`. A source-zero message with vendor flag `0xE087.1` and selected source states can be saved in `0xE0A4` for later processing (`0x11907–0x11923`). Other branches apply the address and choose actions 9, `0A` or `0B` according to the prior wait and route state (`0x11926–0x119DA`).

**[P]** Set Stream Path (`86`) and an unsolicited Active Source can set `0xE0A8=25` for class 2 (`0x118AC–0x118B8`, `0x11996–0x119A4`). **[I]** At 40 ms per decrement, this is a one-second System Audio request window.

**[P]** The Request Active Source builder at `0x12395` constructs `5F 85`. It transmits on counter values 1, 3, 5 and 7, installs wait `18`, and clears the counter at 8 (`0x123A9–0x123DC`). The wait handler at `0x11631` queues another attempt.

### ARC negotiation

**[P]** The common ARC receive validator at `0x11B79` requires destination 5 and `N=2`. It then requires `0xE090=2` and `0xE086.6=1`. A topology or capability failure queues Feature Abort with reason 1 at `0x11B95–0x11BA1`. Destination and length failures return without that reply.

**[P]** The capability flag is controlled by `0x11470 → 0x11163`, reached through event ID `11`. The independent initiation path `0x10989(1)` also requires the conditions checked by `0x10950` and `0x10979`, including the enabled and connected flags.

| Received opcode | Action and response |
|---|---|
| `C0` Initiate ARC | **[P]** No dedicated receive case. Ordinary addressed default at `0x11CEF`. The bar itself builds this opcode at `0x1285B`. |
| `C1` Report ARC Initiated | **[P]** `0x11BA9` cancels wait `C1`, clears the attempt counter, can change source state 7 to 6, posts `3/12(1)` at `0x11BE2`, then sets `0xE086.7`. |
| `C2` Report ARC Terminated | **[P]** `0x11BED` requires successful removal of wait `C5`. If active, it posts `3/12(0)` at `0x11C0D` and clears `0xE086.7`. |
| `C3` Request ARC Initiation | **[P]** `0x11C31` clears `0xE08A` and queues action `2A`, which builds `50 C0` at `0x1285B`. |
| `C4` Request ARC Termination | **[P]** `0x11C43` queues action `2C` only if active. `0x128D1` posts `3/12(0)`, clears the active flag and sends `50 C5`. |
| `C5` Terminate ARC | **[P]** No dedicated receive case. Ordinary addressed default at `0x11CEF`. The bar builds the opcode at `0x128D1` and `0x1292B`. |

**[P]** `0x1286F–0x1288A` checks for an existing `C1` wait and increments the initiation attempt counter. Values 1–3 install the wait and proceed to transmission. Reaching 4 clears the counter and exits. The wait expiry handler at `0x115E8` can queue another `2A` when ARC remains inactive.

**[P]** The general wait service at `0x11685` expires an entry at 29 eligible passes. **[I]** At 40 ms per pass, this is nominally 1.16 seconds. The application gates and delay counter at `0x108F0–0x1090D` can extend the elapsed time.

**[P]** The source consumer receives event `12` at `0x09BEF` and calls `0x09A65`. It latches ARC availability in `0xD842`, requests index 6 when entering from index 0 and requests index 0 when leaving index 6 (`0x09A67–0x09AAB`). See chapter 05.

**[U]** I did not establish a normal installation of wait `C5` corresponding to the `C2` handler. The direct termination builder already clears the local active state before sending `C5`.

### Anynet+ ON and OFF

**[P]** `0x05C28` commits the requested Anynet+ byte at `0xE7E8` (initialized from ROM `0x1BA82`) into `0xD497`. It posts `4/0D` at `0x05C74`. Initialization posts `4/0E` at `0x05FA3`. The CEC consumer reaches `0x10DC6` through `0x1132F` or `0x11343`. See chapter 07.

| State | Observed firmware behavior |
|---|---|
| ON | **[P]** Set `0xE086.0`, enqueue actions `00`, `0D` and `09`, and set `0xE0A7=1` (`0x10DD8–0x10DEF`). These construct interface enable, allocation restart and control request `20` (`0x12082`, `0x120D6`, `0x1227B`). |
| OFF during initialization | **[P]** Queue action 1 and clear `0xE086.0` at `0x10DFC–0x10E06`. Action 1 constructs the disable control packet at `0x120AC`. |
| OFF during operation | **[P]** `0x10D5C` can close ordinary application reception, reset pending waits and request ARC teardown. `0x10E0C` installs wait 1. Its completion queues action 1 and clears `0xE086.0` at `0x11653–0x11658`. |

**[P]** Lower control handler `0x0FAC5–0x0FAF4` updates `0xE048` and calls `0x0D68F`. Disabling sets `0xFFE30.3`. Enabling can reinitialize the physical interface through `0x0D651`. The receive interrupt tests `0xE048` at `0x0DA46`. When disabled and in a nonzero power state, `0x10824–0x10836` also discards pending transmit records.

**[I]** Anynet+ OFF therefore affects the physical CEC interface, application reception, speaker-route acceptance and ARC management. The runtime transition is deferred and can depend on the application task being eligible to service its waits.

**[P]** The lower power-state field is maintained separately through internal control `03` at `0x0FB50`, with builders for values 0–3 at `0x12101`, `0x1214E`, `0x12182` and `0x121B7`. **[I]** These correspond to on, standby, starting and stopping.

**[HW]** The observed unit answered Give Device Power Status in standby as logical address 5 with standby status. This agrees with the independent lower reply path `0x102B5 → 0x0E75C`. The observation does not establish the behavior of a fully completed Anynet+ OFF transition.

## 8.8. Vendor-specific commands

### Vendor identification

**[P]** The default vendor bytes are `00 00 F0` at `0x0E3FD–0x0E406`. Discovery uses `50 8C` at `0x12988` and `5F 87 00 00 F0` at `0x129B3`.

**[P]** `0x11C58` processes broadcast Device Vendor ID only when the initiator is logical address 0 and the complete length is five bytes.

| Reported vendor ID | Result | Evidence |
|---|---|---|
| `00 00 F0` | Set `0xE087.1`, clear `.2` | `0x11C69–0x11C81` |
| `00 80 45` | Clear `.1`, set `.2` | `0x11C82–0x11C9B` |
| Other | Clear both | `0x11C9C–0x11CA4` |

**[P]** Flag `.1` changes Active Source processing at `0x1190C` and enables the additional `89` behavior at `0x11CC0`. Flag `.2` adds a System Audio announcement at `0x12BAD`.

### Vendor Command With ID (`A0`)

**[P]** The addressed handler at `0x1045F` checks all three vendor bytes for `00 00 F0`. It then inspects the subcommand at record offset 6. There is no preceding test of `0xE087.1` or of the initiating logical address in this handler.

| Addressed payload after `A0` | Effect |
|---|---|
| `00 00 F0 21` | **[P]** `0x10478–0x1049D → 0x0E653` queues `5s A0 00 00 F0 22 01 40 00 88 00`. |
| `00 00 F0 82 a b c` | **[P]** `0x1049F–0x104BA → 0x0E437` posts `3/22(b,c)` followed by `3/21(a)`. |
| `00 00 F0 84 x` | **[P]** `0x104BE–0x104CB → 0x0E468` posts `3/2C(x)`. |
| Other | **[P]** Release the record at `0x104CF`, without a generic abort reply. |

**[P]** The broadcast handler is less restrictive. `0x100AB–0x100B8` checks only record offset 5 for `F0` and offset 6 for `21`. It does not compare the first two vendor bytes. `0x100DF → 0x0E5C3` builds the same `22 01 40 00 88 00` response using the secondary source-address field `0xEAC0`. The broadcast handler has no `82` or `84` subcommand action.

**[P]** A separate builder at `0x12445` contains `50 A0 00 00 F0 22 01 3A 00 84 00`. **[U]** I found no direct call to this builder. The verified lower `21` replies use `40 00 88 00`.

### Hotel settings and sound presets

**[P]** The event handler at `0x15B10` accepts the vendor-generated group-3 events. It excludes groups 1 and 4. The three cases reach `0x15AD6`, `0x15AC3` and `0x15AF9` at `0x15B31`, `0x15B40` and `0x15B4B`.

| Event | Firmware effect |
|---|---|
| `3/22(b,c)` | **[P]** `0x15AC3` passes `b` to `0x15831` and `c` to `0x158D8`. The stored values are capped at decimal 50 and 20 respectively, in `0xE60C` and `0xE60E`, settings offsets `19` and `1A`. |
| `3/21(1)` | **[P]** `0x15ADC` calls `0x0944D(0)`, then enables Hotel mode through `0x157E5(1)`. |
| `3/21(2)` | **[P]** `0x15AEE` calls `0x157E5(0)`, disabling Hotel mode. |
| Other `3/21` argument | **[P]** No Hotel mode change at `0x15AE9–0x15AF6`. The preceding `3/22` has its own consumer. |
| `3/2C(x)` | **[P]** Requires `0xE5F7` nonzero and `1 ≤ x ≤ 5`, then calls `0x0BF2E` at `0x15B0A`. |

**[I]** The two `82` configuration bytes are the Hotel maximum and initial-volume settings. The mode byte is stored at settings offset `18` (`0x157EB–0x1580D`). See chapter 10, entry `0x157E5`.

**[P]** `0x0BF2E–0x0BF81` maps vendor preset numbers to the internal sound-effect field `0xDDCE` and saves settings offset `28`.

| Vendor value | Internal value | Display label |
|---:|---:|---|
| 1 | 0 | `STANDART` |
| 2 | 1 | `MUSIC` |
| 3 | 4 | `MOVIE` |
| 4 | 2 | `CLEAR VOICE` |
| 5 | 3 | `AMPLIFY` |

**[P]** The label pointers are initialized from ROM `0x1BCFE` into RAM `0xEA64`. The strings begin at `0x03A46`, `0x03A4F`, `0x03A55`, `0x03A5B` and `0x03A67`. The spelling `STANDART` is present in ROM.

### Vendor Command (`89`)

**[P]** The ordinary addressed `89` path reaches `0x11CA5` through `0x11FDE`. It requires `N=4`, destination 5 and initiator 0. It queues action `2E` before testing the vendor flag. The builder begins at `0x12956`, with opcode `89` written at `0x12962`, and sends **`50 89 87 01`**.

**[P]** If `0xE087.1` is set, `0x11CC3–0x11CEB` interprets the second operand as follows.

| Second operand | Event | Result |
|---|---|---|
| `02` | `3/31(1)` | `0x05FBD → 0x0C1C4(0)`, Surround Sound Auto |
| `00` | `3/31(0)` | `0x05FC9 → 0x0C1C4(2)`, Surround Sound Off |

**[P]** The handler does not compare the first operand. `0x0C1C4` stores the setting at offset `31`. The display pointer table at RAM `0xEA72`, initialized from ROM `0x1BD0C`, references the Auto, On and Off strings at `0x03A92`, `0x03AA7` and `0x03ABA`.

**[I]** A TV from another manufacturer can construct qualifying `A0` frames because the addressed handler checks the vendor bytes carried in the command itself. The `89` surround action additionally requires the source-zero vendor announcement to have selected `00 00 F0`. The firmware supplies no independent manufacturer authentication in these paths.

**[U]** Whether a particular TV implements or permits sending those frames is outside the MICOM image. No demonstrated vendor-command branch here directly enables Power Link.

## 8.9. HDMI interface at I2C device byte `C8`

### Register inventory

**[P]** The HDMI interface uses write byte `C8` and read byte `C9`, corresponding to seven-bit address `64`. There are seven direct, constant-address transactions through the shared register-access helpers.

| Register | Direction | Length | Call site | Function |
|---|---|---:|---|---|
| `04` | Read | 1 | `0x0D2FB` | Version-display byte |
| `08–0B` | Read | 4 | `0x0D04B` | Status, format field and physical address |
| `0F` | Write | 1 | `0x150F3` | Write `40` in the programming path |
| `10` | Write | 1 | `0x0CE9A` | Interface-disabled control value `20` |
| `10` | Write | 1 | `0x0CEFD` | Other modes, control value `20` |
| `10–11` | Write | 2 | `0x0CF1A` | HDMI input selection and ARC control |
| `22` | Read | 1 | `0x0D155` | Additional status bit |

### Control and ARC enable

**[P]** The source-facing selector is `0x0CC6D`, which translates source arguments before calling `0x0CD15`. The latter updates `0xDE11.0` through `0x0CFF7` and schedules a mode through `0x0CE33`.

| Source path | Selector argument | Internal mode | Normal enabled-interface write |
|---|---:|---:|---|
| D.IN, `0x08B36` | 0 | 5 | `C8 10 A0 02` |
| TV ARC, `0x083EF` | 1 | 5 | `C8 10 A1 02` |
| HDMI, `0x08C8C` | 2 | 3 | `C8 10 A0 00`, subject to the format-field modification |

**[P]** For TV ARC, `0x0CC88–0x0CC8A` selects argument 2 for `0x0CD15`. `0x0CD1D` sets the ARC request and `0x0CD3E` selects mode 5. `0x0CE33` stores it in `0xDE1B`, sets `0xDE10.0` and schedules state 2 in `0xDE1A`.

**[P]** The periodic control writer is `0x0CE6C`, reached at `0x0CFE9`. It starts with `0xDE12=20` and `0xDE13=00`. For mode 5 with `0xDE1C` nonzero, `0x0CEDF` copies the requested bit into the first byte, `0x0CEED` ORs in `A0`, and `0x0CE44–0x0CE67` supplies mode value `02` for the second byte. `0x0CF1A` sends both bytes.

**[P]** For modes 3 and 4, `0x0CEBF–0x0CED7` constructs first byte `A0` and can place the low nibble of status register `09` into the high nibble of the second byte when `0xDE10.3` is set. The mode mapping at `0x0CE44` supplies low values 0, 1, 2 and 3 for modes 3–6 respectively. The normal two-byte writer takes modes 3–5.

**[P]** When `0xDE1C=0`, the single-byte branch at `0x0CE8A–0x0CEAD` writes `20` and posts `5/15(0)`. The shutdown routine at `0x0CCF6` requests mode zero, runs the writer and then disables the interface through `0x0CE26`.

**[P]** At `0x0CF20–0x0CF24`, a successful two-byte write calls `0x0CE2E`, setting `0xDE10.0`. A nonzero return skips that call. Neither single-byte branch checks the return code. The ARC source can display its name at `0x08407` before the scheduled I2C operation completes.

**[I]** `TV ARC` on the display establishes local source selection. It cannot confirm an acknowledged `A1 02` transaction or successful ARC audio reception.

### Connection and status detection

**[P]** There are two separate sources of HDMI-related information.

**GPIO input.** `0x0CCB6` configures P0.5 as input through PM0 at `0xFFF20`. `0x0CD64` samples P0 at `0xFFF00`, bit 5. A changed sample must persist for 38 calls before the stored state changes and `5/13(level)` is posted at `0x0CDC7`.

**[P]** A low transition also posts `5/14(0)` at `0x0CDE2`. A high transition starts another counter, initially 1. Reaching 38 posts `5/14(1)` and repeats `5/13(1)` at `0x0CD8D` and `0x0CD9F`.

**[P]** These events reach `0x11362 → 0x10F1F` and `0x1136D → 0x10E81`. The first updates `0xE086.1`, requests address discovery on assertion and can initiate teardown on deassertion. The second updates `0xE087.3` and posts `3/18`.

**[I]** P0.5 is a strong candidate for HDMI connection or hot-plug indication. The two qualification intervals are nominally 1.52 seconds and another 1.48 seconds at 40 ms per serviced call.

**I2C status.** **[P]** The HDMI periodic entry is `0x0CC69 → 0x0CD11 → 0x0CFCB`, called from standby at `0x05949` and the normal running task at `0x05A90`. `0x0CF2A` increments `0xDE2F` while the interface is enabled and requests a status read after 63 calls. `0x0CDF6–0x0CE18` can request an additional immediate read.

**[I]** The nominal periodic polling interval is 63 × 40 ms = 2.52 seconds, subject to task eligibility and additional reads.

**[P]** The register decoder at `0x0D02E` populates the following fields.

| Hardware field | MICOM destination | Code |
|---|---|---|
| `08.7` | `0xDE1F.0` | `0x0D086–0x0D09A` |
| `08.6` | `0xDE1F.1` | `0x0D09B–0x0D0AE` |
| `08.3 AND 08.5` | `0xDE1F.2` | `0x0D129–0x0D146` |
| `08.4` | `0xDE1F.3` | `0x0D0AF–0x0D0C2` |
| `08.3` | `0xDE1F.4` | `0x0D0C3–0x0D0D6` |
| `08.1` | `0xDE1F.5` | `0x0D0D7–0x0D0EA` |
| `22.5` | `0xDE1F.6` | `0x0D14A–0x0D16A` |
| `09` low nibble | Decoded value in `0xDE20` | `0x0D16E–0x0D1C5` |
| `0A`, `0B` | Physical address in `0xDE26`, cached at `0xDE24` | `0x0D051–0x0D083` |

**[P]** Changes in the inverse of `08.6` invoke the second registered callback at `0x0D127`. `0x0CBE0` posts `5/2B(value)` at `0x0CBED`.

**[P]** Register `09` low-nibble values `4,5,6,7,8,9,A,B` map respectively to `3,0,2,8,A,C,E,9`. Other values map to 1. The later state logic at `0x0D217–0x0D2E6` uses `08.4` as a gate, tracks additional changes in `0xDE1E`, updates `0xDE21` and derives `0xDE23` from the supplementary status and decoded format.

**[I]** These fields are consistent with HDMI signal and audio-format detection. **[U]** The binary alone does not reliably distinguish TMDS presence, receiver lock, audio validity and ARC carrier detection among them. The CEC-active flag `0xE086.7` comes from protocol handling at `0x11BA9`, so it is not an independently demonstrated audio-lock indicator.

### The `H 0000` ambiguity

**[P]** `0x060DF–0x060F2` checks the HDMI feature and calls `0x0CCAA → 0x0CD5E → 0x0D2EB`. The display uses ROM `0x0311C`, `"H %04d"`. The number is decimal.

**[P]** `0x0D2EB` requests one byte from register `04` of device `C8`. `0x0266D` first clears every destination byte, including the instruction at `0x02680`. Address, register or read-address failure returns status 1 at `0x02698`, `0x026A7` or `0x026C7`.

**[P]** The caller at `0x0D301–0x0D305` replaces that status with the buffer byte. The following outcomes therefore converge.

| Transaction result | Possible display |
|---|---|
| Successful read returning `00` | `H 0000` |
| Failure before a data byte is received | `H 0000` |
| Data-byte clock timeout returning `BC=1` from `0x0249B` | `H 0001` |
| Successful read returning `01` | `H 0001` |

**[P]** The data-timeout case follows from `0x024D6`, the unconditional store of register C at `0x026D9–0x026E3`, and the eventual success return at `0x02706`. The version code receives no separate data-valid indication.

**[HW]** On the observed faulty unit, three service-reset sequences displayed `H 0000` and `T 0002`. ARC remained silent despite an established ARC indication at the other end. Optical and Bluetooth playback worked.

**[I]** The decisive distinction for `H 0000` is whether device bytes `C8` and `C9` and register byte `04` were acknowledged, followed by a valid zero byte. The working CEC response does not resolve this question because the CEC physical layer is separate.

**[P]** The `T` display uses the front-panel controller at `0x15F00`, with its own read helper and pins. See chapter 04. The version-display state machine starts at `0x05FE1`, see chapter 10.

## 8.10. I2C buses and device inventory

### Bus implementations

**[P]** Four software-driven pin pairs appear in the identified transaction paths. These implementations toggle GPIO direction and output registers and sample input levels directly.

| Bus | SCL | SDA | Register pair | Driver evidence |
|---|---|---|---|---|
| HDMI and programming | P7.0 | P7.1 | `0xFFF07`, `0xFFF27` | `0x023B8–0x023DA`, `0x0270B` |
| Front panel and its programming interface | P7.5 | P7.4 | `0xFFF07`, `0xFFF27` | `0x02769`, `0x02835`, `0x02863`, `0x028A0`, `0x02A47` |
| Audio-device bus A | P1.5 | P1.4 | `0xFFF01`, `0xFFF21` | `0x18D04`, `0x18F40`, `0x18FA5` |
| Audio-device bus B | P6.0 | P6.1 | `0xFFF06`, `0xFFF26` | `0x02000–0x02032`, `0x022A2`, `0x0230D` |

**[I]** The signal names follow the clock-generating and data-sampling operations. **[P]** These transaction chains are bit-banged. They do not use an IICA transfer engine.

### HDMI-bus helpers

| Entry | Function |
|---|---|
| `0x023E4` | **[P]** Generate START. |
| `0x02416` | **[P]** Generate STOP, including a bounded clock wait. |
| `0x0245C`, `0x0247D` | **[P]** Master ACK and final NACK following a received byte. |
| `0x0249B` | **[P]** Receive one byte. Clock timeout returns `BC=1` at `0x024D6`. |
| `0x0250E` | **[P]** Send one byte and check ACK. Clock waits can fail at `0x02549` and `0x025BE`. ACK polling and failure handling are at `0x025DB–0x02603`. |
| `0x02608` | **[P]** Register write. Send device byte, register byte and payload through `0x0250E` at `0x02616`, `0x02625` and `0x02647`, followed by STOP at `0x02664`. |
| `0x0266D` | **[P]** Register read. Clear buffer, send device and register, issue STOP then START at `0x026AA–0x026AE`, send device OR 1, receive data and finish with STOP. |
| `0x02728`, `0x0274B` | **[P]** Additional parameterized read wrappers around `0x0266D`, at `0x0273C` and `0x02760`. |

**[P]** The HDMI read uses a STOP/START pair between register selection and the read address. Per-byte receive ACK and NACK are selected at `0x026EC` and `0x026F2`. The final status limitations described in section 8.9 apply to this helper generally.

### Front-panel helpers

**[P]** `0x02778` performs a direct read using the supplied address OR 1 at `0x02794–0x0279A`. It receives bytes through `0x02A47` and sends ACK or NACK through `0x02AB8` or `0x02AD6`. It can force the requested length to one when the existing destination byte at offset 3 is nonzero (`0x0277E–0x02787`).

**[P]** `0x027E5` is the corresponding write helper. The bus uses `0x02835` for START, `0x02863` for STOP and `0x028A0` for byte transmission.

**[P]** The normal version reader at `0x15F00` clears the fourth destination byte, requests four bytes from device `84` and retries once on failure (`0x15F1D`, `0x15F38`). The second received byte supplies the displayed version digits. See chapter 04.

### Device-address inventory

**[P]** The table distinguishes actual first bytes on each bus from internal selectors. Seven-bit values are the address byte shifted right by one. The programming-interface rows include first-byte command selectors whose electrical framing resembles I2C addressing.

| Bus | Device bytes | Seven-bit | Verified call sites and interpretation |
|---|---|---:|---|
| P7.0/1 | `C8/C9` | `64` | HDMI interface. Writes `0x0CE9A`, `0x0CEFD`, `0x0CF1A`, `0x150F3`. Reads `0x0D04B`, `0x0D155`, `0x0D2FB`. |
| P7.0/1 | `50` | `28` | Programming writes at `0x150BB`, `0x15126`, `0x1515D` to registers `02`, `01`, `41`. |
| P7.5/4 | `84/85` | `42` | Normal front-panel controller. Reads `0x15F1D`, `0x15F38`, `0x16066`. Writes `0x15FB0`, `0x15FCF`, `0x1600C`, `0x1603C`. |
| P1.5/4 | `30/31` | `18` | Audio-device initialization at `0x1806C`, `0x1827A`. Reads at `0x18334`, `0x18876`, `0x18940`. |
| P1.5/4 | `32/33` | `19` | Audio-device initialization at `0x1801E`, `0x1824F`. Reads at `0x18327`, `0x1885D`, `0x18927`. |
| P6.0/1 | `30/31` | `18` | Internal selector `B0`, masked before transmission. Initialization at `0x180BD`, `0x182A5`. Reads at `0x18340`, `0x1888F`, `0x18958`, `0x18CEB`. |

**[P]** The audio-device wrappers at `0x17E90`, `0x17ED5` and `0x17F1A` test selector bit 7. A clear bit selects `0x18F40` or `0x18FA5`. A set bit is stripped with `7F` before calling `0x022A2` or `0x0230D` (`0x17EB5–0x17ECB`, `0x17EFA–0x17F10`, `0x17F3D–0x17F51`). Thus the `B0` constant selects another bus carrying device byte `30`.

**[P]** The audio block writers at `0x17F97` and `0x17FCB` pass their selected device through to those wrappers at `0x17FBC` and `0x17FEE`. See chapter 06.

**[P]** The programming path at `0x150DB` writes `40` to `C8` register `0F`. At `0x150FE–0x15165`, device `50` receives a register `01` selector and repeated register `41` blocks containing a leading length byte `10` and 16 payload bytes. The completion path writes zero to register `02` at `0x150AE–0x150BB`. See chapter 09, entry `0x14F87`.

**[U]** The functional association of `50` with programming is clear from the call sequence. Whether it is a separate physical IC or another endpoint of the programmed subsystem requires hardware identification.

### Additional front-panel programming selectors

**[P]** The panel programming code is reached through `0x0A9A7 → 0x1633E`. It uses the P7.5/P7.4 byte-level helpers directly. The indexed write routines `0x16A2F` and `0x16A86` normally construct `C0 + 2 × index`, while `F8` passes through unchanged (`0x16A40–0x16A57`, `0x16A99–0x16AAE`). The read wrapper at `0x167F9` constructs `C1 + 2 × index`.

| First byte | Seven-bit equivalent | Example call or construction sites |
|---|---:|---|
| `C0/C1` | `60` | `0x16903`, `0x16995`, `0x16560`, `0x16675`, `0x1680F` |
| `C2` | `61` | `0x168C0`, `0x1692D` |
| `C4` | `62` | `0x168E1`, `0x1694F` |
| `C6` | `63` | `0x16972` |
| `C8` | `64` | `0x16507`, `0x165FA` |
| `CA` | `65` | `0x16518`, `0x1660C` |
| `D0` | `68` | `0x16A04` |
| `D2` | `69` | `0x169C6` |
| `D9` | `6C` | `0x167C2–0x167C5 → 0x167F9`, in the additional routine beginning at `0x166D4` |
| `F8` | `7C` | `0x16498`, `0x164F7`, `0x165E9` |

**[I]** These values are best treated as a programming protocol with address-like command selectors. Their appearance does not establish the presence of ten independent panel devices. The panel-side `C8` is on a different physical bus from the HDMI `C8`.

**[U]** I found no normal caller for the additional `0x166D4` routine containing the `D9` read, or for the generic raw-address wrapper at `0x16ADD`. The inventory records the identified constant and calculated transaction bytes. Unresolved indirect callers could expand it.

## Open questions

- **[U] HDMI chip identity.** The combination of seven-bit address `64`, version register `04`, status block `08–0B`, control `10–11` and programming command `0F=40` establishes a specific host interface (`0x0D02E`, `0x0CE6C`, `0x150DB`). I cannot assign a chip family confidently from this register subset. A board marking or matching register manual is needed.
- **[U] HDMI status semantics.** The mapping at `0x0D086–0x0D2E6` is established. The exact TMDS, audio-lock and ARC-detection meanings remain unresolved.
- **[U] Secondary logical address.** The fields and alternate reply builders exist at `0x0E394–0x0E436` and `0x0E47D–0x0E652`. Successful secondary-address allocation on the HW-H600 remains unverified.
- **[U] ARC termination acknowledgment.** The `C2` consumer at `0x11BED` requires a pending `C5` wait. Its ordinary producer remains unidentified.
- **[U] Physical fault isolation.** The observed `H 0000` cannot distinguish a failed address phase from a valid zero version (`0x02680`, `0x0D301`). No I2C capture, CEC waveform, HDMI register trace or confirmed ARC audio-lock measurement was available.
- **[U] Timing accuracy.** Timer constants are verified. The converted microsecond values, edge latency and retry spacing have not been measured on hardware.

## Verification anchors (CLAIMS)

```claims
BYTES 0000e c7 03
BYTES 00032 97 03
XREF 003db 0da2b
XREF 003ab 0dcfb
INS 0db40 movw AX, [0xfff66]
INS 0d786 cmpw AX, #0x128
INS 0d7aa cmpw AX, #0x4fb
INS 0d83b movw [0xfff66], #0x4b0
INS 0dc74 mov1 cy, [0xfff03].0
INS 0dfb8 cmp [0xeab7], #0x6
XREF 0db62 0d914
XREF 0d98a 0e9b9
XREF 0ebdb 0e217
XREF 105f7 10196
XREF 10605 0fdbc
XREF 12edc 0d4b9
INS 107c3 cmp [0xde7c], #0xce
INS 0e312 mov [HL+0x3], #0x5
INS 10389 clrb [0xeac1]
INS 0e6f2 mov [DE+0x1], #0x84
INS 0e6ff mov [DE+0x4], #0x5
INS 0e77c mov [DE+0x1], #0x90
XREF 12029 11ef7
XREF 11f7f 11722
XREF 11fc5 11ba9
XREF 11fde 11ca5
INS 12364 mov [0xe156], #0x7a
INS 12685 mov [0xe156], #0x72
INS 12867 mov [0xe156], #0xc0
INS 128dd mov [0xe156], #0xc5
INS 12962 mov [0xe156], #0x89
BYTES 09b73 4c 04 61 f8 ee f4 00
INS 10a0a mov X, #0xf
INS 10a0d mov X, #0x3
XREF 104b6 0e437
XREF 104cb 0e468
XREF 15b31 15ad6
XREF 15b40 15ac3
XREF 15b4b 15af9
INS 11c79 set1 [0xe087].1
INS 11cc3 cmp [0xe12c], #0x2
INS 0cedf set1 [0xde12].0
INS 0ceed or A, #0xa0
INS 0ce61 mov L, #0x2
XREF 0cf1a 02608
XREF 0d04b 0266d
XREF 0d155 0266d
XREF 0d2fb 0266d
INS 02680 mov [DE], #0x0
STR 0311c "H %04d"
```
