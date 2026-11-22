# One firmware for every GPiBridge: the contract

*From firmware 0.6.0 (2026-11-21).* One image runs every board: GPiBridge and
GPiBridge Lite, rev A and rev B, and boards not yet drawn. The firmware decides
at every start what it is on, from the board itself. This file is what every
board keeps so that it can: old firmware keeps working on new boards, and new
firmware on old ones. Change a board's design against it only knowingly.

## What the firmware reads at start

Before it drives any pin (`hal_rp2350.c`, `board_id.c`):

1. **R21 on DC (GPIO19)**, on every board since rev A: 10 k to 3.3 V is
   **GPiBridge**, 1 k to ground is **GPiBridge Lite**. It decides which pin layer
   is safe: the transceivers', or the Lite's open-drain pins, which never drive a
   line high. Read twice, with the pad's pull-down and then its pull-up (about
   50 k each). R21 outvotes both; a pin that follows the pull has no R21.
2. **GP29 (ADC3)**, from rev B: a divider from +3V3 (the upper resistor) to
   ground (the lower one). Its ratio, lower / (upper + lower), names the board and
   its revision. Read through the ADC, its input buffer off (RP2350-E9), three
   times: with the pad's pull-up, with its pull-down, with neither. A divider
   (5 k or less seen from the pin, against the pad's 50-80 k) barely moves with
   the pull. A bare pin, as on rev A, goes from end to end. The ADC's reference is
   the same 3.3 V rail, so the ratio does not depend on the rail.

Together they take 1.5 ms of the start.

| R21 | GP29 | the firmware's name for it | on the bus? | rails read | 5 V checked |
|---|---|---|---|---|---|
| high | bare | GPiBridge rev A | yes | no | no |
| low | bare | GPiBridge Lite rev A | yes | no | - |
| high | 0.320 | GPiBridge rev B | yes | yes | yes |
| low | 0.680 | GPiBridge Lite rev B | yes | yes | - |
| high or low | a value this image does not know | GPiBridge (Lite) rev ? (ID 0.405) | **yes**, as R21 says | yes | **no** |
| high or low | odd (a resistor open, the pin shorted) | GPiBridge (Lite) rev ? (ID odd: 1.000) | yes, as R21 says | no | no |
| high or low | a known value that R21 contradicts | unknown (R21 and GP29 disagree) rev B | **no** | - | - |
| neither | anything | unknown (R21 not read) rev A, rev B, ... | **no** | - | - |

"On the bus? no" means: the red ERR LED stays lit, `++t status` says why
(`"refused"`), `++t selftest` and `++t raw` refuse, and every pin stays in the
layer that drives nothing high. USB, the settings, the console, firmware
updates and the bootloader all still work.

## The values

The ratio in thousandths, with 1 % resistors. A value never changes its meaning
once a board carries it. A new board takes the next reserved one, and gets a
line in `board_id.c`'s table and a row here.

| ratio | upper (from 3.3 V) | lower (to ground) | board |
|---|---|---|---|
| bare pin | - | - | rev A, both boards (they have nothing on GP29) |
| **0.320** | 10 k | 4.7 k | **GPiBridge rev B** (R27, R28) |
| **0.680** | 4.7 k | 10 k | **GPiBridge Lite rev B** (R27, R28) |
| 0.248 / 0.752 | 10 k / 3.3 k | 3.3 k / 10 k | reserved: rev C, GPiBridge / Lite |
| 0.405 / 0.595 | 10 k / 6.8 k | 6.8 k / 10 k | reserved: rev D |
| 0.180 / 0.820 | 10 k / 2.2 k | 2.2 k / 10 k | reserved: rev E |
| 0.107 / 0.893 | 10 k / 1.2 k | 1.2 k / 10 k | reserved: rev F |
| 0.500 | 10 k | 10 k | reserved: a third kind of board |
| below 0.050, above 0.950 | | | never: a resistor open or the pin shorted |

GPiBridge takes the value below 0.5, the Lite its mirror above. A resistor open
is caught by the ends, not by the swing: rev B's R28 open leaves R27 alone against
the pad's pulls, a swing of 17-25 % (pulls of 50-30 k: as much as a divider may
have), but the ratio with no pull reads 1.000, past 0.950: odd (`test_board`). Each value is
read within 25 thousandths. `test/test_board.c` reads every assigned and
reserved value at every corner of: the resistors 1 %, the pad's pulls 30-80 k,
the ADC's offset +-10 counts and gain +-1 %, the 3.3 V rail 3.23-3.37 V. The
worst is 14 thousandths off; no value is ever read as another. 5 % resistors
would not do (up to 27 thousandths off).

## Frozen for every future board

So that firmware written before a board still runs it:

- **The GPIO map** (`gen/pins.py`, `docs/PINOUT.md`): GPIO 0-7 the data byte,
  nibbles swapped; 8-15 EOI, DAV, NRFD, NDAC, IFC, REN, ATN, SRQ; 16-17 the UART;
  19 DC; 20 PE; 21 BUS_PWR_EN (high: the transceivers' 5 V on; the Lite: its BUS
  LED); 22 the USB LED; 23 the ERR LED; 24 TE_DATA; 25 TE_CTRL. GPIO 18 is spare:
  every firmware leaves it alone.
- **R21's meaning**, as above, and the pins the board holds while the RP2354A is in
  reset: TE_DATA, TE_CTRL and BUS_PWR_EN pulled down (10 k), DC by R21.
- **GP29**: bare (rev A only), or a divider whose ratio is in the table, and
  **no capacitor**: the firmware gives each of its three readings 0.5 ms to settle,
  which a few nanofarads on 3 k would not have.
- **GP26-28 on every board with a divider on GP29:** GP26 VBUS / 2 (100 k,
  100 k); GP27 +5V_GPIB / 2 on GPiBridge (100 k, 100 k), nothing on the Lite;
  GP28 +1V1 through 10 k. Firmware reads and shows them on any such board; it
  acts on them (the 5 V check below) only on a board whose value it knows.
- **A board that cannot keep the map** (a third kind of board, or a pin moved)
  must stop older firmware from driving it: it leaves DC with no R21 at all, so
  that every firmware since 0.4.5 reads it as unknown and stays off the bus.
  Firmware that knows it reads its GP29 (0.500 is kept for this).

## The transceivers' 5 V (GPiBridge rev B on)

- After switching the 5 V on, the firmware waits up to 50 ms for GP27 to read
  4.0 V or more (any USB port gives 4.4 V or more at the port). If it does not,
  it switches off again, stays off the bus, lights ERR (steady, until the bus is
  switched on or off again) and says so:
  `"refused":"the transceivers' 5 V did not come up when switched on: off the bus
  again"`. Nothing is driven into the unpowered transceivers on the way
  (`test_wire revb`, with the pin rules on).
- While on the bus it looks again about every 10 ms: from inside every wait on
  the bus (a read waiting for its answer, a write waiting for a listener), and
  from the main loop between transfers; and at once whenever a handshake goes
  wrong (no listener, a timeout), which is what transceivers losing their 5 V look
  like. Under 3.5 V twice running: it lets go of every line, switches off, ends
  the transfer under way (`GPIB_OFF`: no answer, no write), and says `"the
  transceivers' 5 V went away: off the bus"`. Off the bus, the pin layer drives
  nothing, whatever the code above it asks. It does not come back by itself:
  `++t power 1`, or a replug. (Until the reviewer's S1, 2026-11-21, only the main
  loop looked: a read with `++read_tmo_ms 3000` went on driving the lines into the
  unpowered transceivers for 3 s.)
- Rev A cannot see its 5 V; there a switch that never closes is what
  `++t selftest` finds. A board whose ID this image does not know is not refused
  on GP27's word.

## What each firmware does on each board

| firmware | rev A | rev B | a later board that keeps this contract |
|---|---|---|---|
| 0.4.5 to 0.5.0 | as designed | runs: same map, same R21. Calls itself "rev A", reads no rails, does not check the 5 V | runs, as on rev B |
| 0.6.0 to 0.6.3 | as 0.5.0 (GP29 is probed for 1.5 ms at start and then left an ADC input with no pull and its input buffer off) | as designed | runs, as the board R21 names; says "rev ?" and the ratio; reads the rails; does not act on them |
| before 0.4.5 | as designed | runs | runs; but a board with R21 missing is taken for GPiBridge |

## The saved settings

The settings in flash are `prologix_config` (`prologix.h`): 14 bytes, the same
layout in every firmware since 0.4.0 (`test_board.c` checks each field's place).
A board keeps them across an update in either direction, `++t autostart 0` among
them; a record that does not fit is dropped, and the board then starts on its
defaults, which take the bus when plugged in. So:

- never change the size;
- a new setting takes byte 7, the last free byte (padding; `prologix_defaults()`
  zeroes the struct, so records written so far should hold 0 there: a new setting
  must treat 0 as its default); then
- further settings go in a second record in the same flash sector, after the
  first 512 bytes, with its own magic number, size and check. Older firmware
  never reads it, and erases it when it saves its own; a newer one then finds
  that record gone and uses its defaults for those settings alone.

0.6.0 to 0.6.3 add no setting.

## USB IDs

Every firmware so far carries 1209:0001, pid.codes' test PID. The host side
finds a board by a list of IDs (`USB_IDS` in `tools/gpibridge.py`,
`tools/usbtmc_check.py`, `tools/gpib_report.py`, `bringup/adapter.py`). When
GPiBridge has a PID of its own: add it to those lists and to the udev rule
(`tools/60-gpibridge.rules`, and lab-instrument-control's copy, byte for byte),
then to the firmware. Boards still on older firmware keep the test PID and are
still found; a firmware update moves a board to the new one. `picotool reboot`
takes the ID the board's firmware carries (`--vid`, `--pid`).
