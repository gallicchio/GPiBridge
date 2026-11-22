# GPiBridge

*By Jason Gallicchio <jason@hmc.edu> and Claude. GPIB with a lowercase i, for the Pi.
Home: [github.com/gallicchio/GPiBridge](https://github.com/gallicchio/GPiBridge).*

**How it was made:** Jason and Claude designed it in a Claude Code conversation, recorded
prompt by prompt in **[CLAUDE_CODE_CHAT.md](CLAUDE_CODE_CHAT.md)**. Claude wrote the
generators that draw the schematic, the board and the housing, the firmware and these
documents; [CLAUDE_PCB.md](CLAUDE_PCB.md) holds the lessons from earlier boards that it
followed.

**An open USB-C to GPIB (IEEE-488) adapter.** It plugs straight into an instrument's
GPIB socket, in a housing the size of a GPIB cable's hood. To the computer it is a
**Prologix-compatible controller**: one USB serial port that speaks the publicly
documented "++" commands, with the drivers built into Linux, macOS and Windows 10/11.
Programs written for a Prologix need only the new port name
([`COMPATIBILITY.md`](COMPATIBILITY.md) says which have been run):
[lab-instrument-control](https://github.com/QuantumQuasars/lab-instrument-control)'s
drivers run through it at the bench, and PyVISA (pyvisa-py's
`PRLGX-ASRL0::<port>::INTFC`), PyMeasure and prologix-gpib-async run against its firmware
on a simulated board. On Windows 10, KE5FX's GPIB Toolkit, PyVISA and PyMeasure ran on real
instruments and EZGPIB found the adapter, with nothing installed for it and, from firmware
0.6.1, nothing to set. From
firmware 0.5.0 it can also be a standard **USB test-and-measurement instrument**
(USBTMC/USB488, `++t usbtmc 1`), so that a VISA sees the instrument itself: run so far
with Linux's usbtmc driver, python-usbtmc and PyVISA with the bus off, not yet with an
instrument or a vendor's VISA.

**Why** (Jason): I want older, high-quality test equipment to stay in use. It saddens
me when perfectly good instruments become e-waste. Counters, synthesizers, generators
and power supplies that still work as they should sell used for a few hundred dollars
([the ones driven so far](#instruments-it-has-driven)), and for many of them GPIB is
the only way in from a computer. In the age of AI, a completely
open hardware and software stack is the ideal way to get the most out of them: the
schematic, the board, the firmware, the host code and the record of how each was made
are here to read and to change, and the adapter can record its own bus. A coding agent,
or a person, can follow a command from the script to the instrument's pins with no
black box in between.

![the board in its housing](docs/images/housing_closed.png)

| | |
|---|---|
| ![top](docs/images/board_iso.png) | ![open](docs/images/housing_open.png) |

**Three of them at work** (2026-11-19). A GPiBridge sets an HP 3325B synthesizer to
12,345,678.9 Hz, pi MHz, the caesium second and other numbers. A second GPiBridge and a
GPiBridge Lite read each number back from an HP 5316B counter and an HP 5370B time
interval counter, live on their displays
([`examples/fun_numbers.py`](examples/fun_numbers.py);
[the 29 s video](docs/video/fun_numbers.mp4)):

| the front: the 3325B sets, the counters read | the back: a GPiBridge on each, green LEDs lit (15 s in) |
|---|---|
| <a href="docs/video/fun_numbers.mp4"><img src="docs/images/fun_numbers.gif" width="270" alt="The fun-numbers demo: an HP 3325B and two HP counters, each on its own GPiBridge, showing the same frequencies"></a> | <a href="docs/images/three_gpibridges.jpg"><img src="docs/images/three_gpibridges.jpg" width="270" alt="The backs of the three instruments, a GPiBridge plugged into each one's GPIB socket, their USB cables meeting at a hub"></a> |

Inside:
- An **RP2354A** (RP2350 with 2 MB of flash in the package). It runs the bus and USB,
  and takes new firmware over the same USB cable: `picotool` reboots it into its ROM
  bootloader from software, so nobody presses a button.
- **Real IEEE-488 transceivers**, TI's SN75160B (data) and SN75161B (control). They give
  48 mA sinks, the bus terminations and receiver hysteresis, and no load on the bus when
  unpowered. Their 5 V is switched on only after the firmware has every line released
  and the USB host has agreed to the current, so plugging the adapter into a live bus
  cannot disturb it.
- One USB-C receptacle out of the end of a thin board, three LEDs (USB, BUS, ERR), a
  BOOT button behind a pinhole, and two Raspberry Pi debug connectors (SWD and a UART
  console) under openings in the lid.
- **Its own logic analyser.** The RP2354A's second core can record all 16 bus lines
  during a transaction, at 83 ns resolution. The record goes out as a VCD, which
  PulseView decodes as GPIB (`++t capture`).

## GPiBridge Lite

The same adapter without the transceivers, for one instrument (or a few on a short
cable). Its RP2354A's pins meet the bus through 100 R each and drive it open-drain:
low to assert, let go to release, with the pads' output forced low in hardware so no
pin can ever drive a line high. It is the same size, fits the same housing (its own
lid says "Lite"), and runs the same firmware image, which reads which board it is on
at start-up (R21 on DC: 10 k up on GPiBridge, 1 k down on the Lite).

| | GPiBridge | GPiBridge Lite |
|---|---|---|
| bus drivers | SN75160B + SN75161B: 48 mA sinks, terminations, hysteresis | the RP2354A's pins, through 100 R: 12 mA sinks |
| instruments | a full bus | one, or a few on a short cable |
| unpowered (USB unplugged) | no load on the bus (TI's transceivers) | nearly none: the RP2350's pins tolerate 3.63 V unpowered; a standard bus idles at about 3.4 V |
| USB current | up to 270 mA with the drivers active | about 40 mA |
| 5 bare boards, 2 assembled (JLCPCB's quote, 2026-10-06) | $24.80 + $60.56 assembly = $85 | $25.85 + $40.18 assembly = $66 |

![GPiBridge Lite in its housing](docs/images/lite_housing_closed.png)

`DESIGN_NOTES.md` §7 has the Lite's design and its limits.

**Status: rev A of both boards has arrived from JLCPCB (5 boards of each, 2 of them
assembled, ordered 2026-10-06) and is being brought up. Three run now: two GPiBridges
(A1, A2) and a GPiBridge Lite (L1). From 2026-11-16 to 19 they passed the firmware, USB,
5 V switch, receive paths, settings, failsafe and plug stages (A1 also the rails, by
meter and scope, and stage 4 on two HP 33120A generators), and between them drove the
six instruments [below](#instruments-it-has-driven). Still to do: two boards on one
bus, and the side-by-side with a Prologix.**
[`bringup/STATUS.md`](bringup/STATUS.md) says where the bring-up stands,
[`BRINGUP.md`](BRINGUP.md) is its plan, and [`bringup/REVB.md`](bringup/REVB.md) what
rev B should change. Both boards pass every check
(schematic ERC 0, DRC 0 at every severity with schematic parity); their JLCPCB releases
are in `mfg/release/` and `mfg/release-lite/`, and the housing (one base, a lid for each)
in `enclosure/out/`. The firmware builds and passes its host tests against a simulated
instrument, for both boards' pin layers, and sigrok's own IEEE-488 decoder reads their
simulated bus traffic correctly. The bring-up's own steps have been run against the
firmware on a simulated board (`firmware/test/sim_board`, `pytest bringup/`), and
lab-instrument-control's driver for the HP 33120A runs through it. After the order
JLCPCB ran out of L1 (the Abracon AOTA inductor) and rev A is built with a TDK
VLS201612HBX-3R3M-1 instead, chosen on 2026-10-18 in their Replace Parts dialog; the design
keeps the AOTA (`DESIGN_NOTES.md` risk 8).

**Rev B is drawn, not ordered** ([`REVB_SIZE.md`](REVB_SIZE.md)): both boards at 42.7 x 18.45 mm,
half rev A's area, between the plug's lock screws, with the USB-C standing up so the cable
leaves straight out of the back; released for JLCPCB, a housing for each, reviewed. One
firmware image runs every board, rev A and rev B, and reads which it is on at each start
([`firmware/BOARD_ID.md`](firmware/BOARD_ID.md)).

![rev A and rev B on the plug's flange](docs/images/revb_size.png)

## Getting started

You need a GPiBridge with its firmware loaded (a board fresh from the fab: `HANDBOOK.md`
§1), a USB-C cable that carries data, and Python 3 with pyserial. There is no driver and
no VISA to install: on every system the adapter is a standard USB serial port.

1. On the instrument, choose GPIB (HP-IB) as its remote interface and note its address:
   a front-panel menu on newer instruments, rear switches on older ones.
2. Plug the GPiBridge into the instrument's GPIB socket, then into the computer. Its
   yellow USB LED stops blinking once the computer has taken it, and its green BUS LED
   lights when it is on the bus.
3. Do your system's steps, once (click one to open it):

<details>
<summary><b>Linux</b></summary>

```sh
git clone https://github.com/gallicchio/GPiBridge
cd GPiBridge
sudo apt install python3-serial          # Debian, Ubuntu. Fedora: sudo dnf install python3-pyserial
sudo cp tools/60-gpibridge.rules /etc/udev/rules.d/ && sudo udevadm control --reload
sudo usermod -aG dialout $USER           # the serial ports' group (Arch: uucp)
```

Log out and in again (for the group), and unplug the adapter and plug it in again (for
the rule). Then:

```sh
python3 tools/gpibridge.py list          # its serial number and port: gpib /dev/ttyACM0
python3 tools/gpibridge.py idn 10        # *IDN? of the instrument at GPIB address 10
```

- **The port** is `/dev/ttyACM0`, on the kernel's own `cdc_acm` driver.
  `/dev/serial/by-id/usb-GPiBridge_..._GPIB_<serial>-if00` is the same port under a name
  that stays the same whatever else is plugged in.
- **The rule** keeps USB autosuspend and ModemManager off the adapter (ModemManager may
  send "AT" commands down a new serial port, and they would go to the instrument), and
  lets `picotool` update the firmware without sudo.
- **"Permission denied"** on the port: the group has not taken effect yet (`groups`
  lists yours).
- **Without `apt` or `dnf`,** or to leave the system's Python alone:
  `python3 -m venv .venv && . .venv/bin/activate && pip install pyserial`.
- All the bench work so far was done on Linux (Ubuntu 26.04, x86-64).

</details>

<details>
<summary><b>macOS</b></summary>

```sh
xcode-select --install                   # once, if git and python3 are not there yet
git clone https://github.com/gallicchio/GPiBridge
cd GPiBridge
python3 -m venv .venv && source .venv/bin/activate
pip install pyserial
python3 tools/gpibridge.py list          # its serial number and port: gpib /dev/cu.usbmodem<serial>1
python3 tools/gpibridge.py idn 10        # *IDN? of the instrument at GPIB address 10
```

- **Nothing to install** for the adapter: macOS's own USB serial driver takes it. A Mac
  laptop may ask "Allow accessory to connect?" the first time: allow it.
- **The port** is `/dev/cu.usbmodem<serial>1`. Use the `cu.` name, not the `tty.` one
  beside it, which waits for a modem's carrier signal. The tool and the examples find
  the port by themselves.
- In a new terminal, `source .venv/bin/activate` again before running anything.
- **Not yet run on a Mac** (2026-11-20). These steps follow from how macOS treats any
  USB serial device: if you try them, tell us what happened.

</details>

<details>
<summary><b>Windows 10 and 11</b></summary>

1. Install Python 3 from [python.org](https://www.python.org/downloads/windows/) (its
   installer adds the `py` command) or from the Microsoft Store (then type `python`
   where these steps say `py`).
2. Get this repository: `git clone https://github.com/gallicchio/GPiBridge` with
   [Git for Windows](https://git-scm.com/download/win), or on its GitHub page
   **Code > Download ZIP**, unpacked.
3. In PowerShell or Command Prompt, in that folder:

```bat
py -m pip install pyserial
py tools\gpibridge.py list
py tools\gpibridge.py idn 10
```

- **Nothing to install** for the adapter. Device Manager shows it under *Ports (COM &
  LPT)* as "USB Serial Device (COMn)", on Windows's own `usbser` driver. It is not an
  FTDI chip, so it needs no FTDI driver (a Prologix does).
- **The port** is that `COMn`. The number goes with the adapter's serial number, so an
  adapter keeps its own. The tool and the examples find it by themselves; where a
  program wants it named, `--port COM5`.
- **A firmware update** needs no extra tool: `py tools\gpibridge.py bootsel`, then copy
  the `.uf2` file onto the `RP2350` drive that appears.
- **Programs written for a Prologix** (EZGPIB, KE5FX's GPIB Toolkit, PyVISA, PyMeasure)
  find it as they find a Prologix. From firmware 0.6.1 the port shows CTS, which EZGPIB
  waits for; no patch of EZGPIB is needed, and none should be applied.
- **Windows 7 and 8** have the driver but do not choose it by themselves: they would
  need an `.inf` file, which this project does not have.
- **Run on Windows 10** (22H2, 2026-11-21) with three adapters and three instruments,
  using python.org's embeddable Python and pyserial: `list` found all three, the examples
  ran, and a firmware update was the copy above ([`COMPATIBILITY.md`](COMPATIBILITY.md#on-windows-10)).
  Not yet with the installer and pip as in step 1, nor on Windows 11: if you try them,
  tell us what happened.

</details>

From then on, on any system (Windows: `py` for `python3`, and `\` for `/`):

```sh
python3 tools/gpibridge.py list            # every GPiBridge plugged in, and its port
python3 tools/gpibridge.py idn 10          # *IDN? of the instrument at GPIB address 10
python3 tools/gpibridge.py capture 10 "*IDN?" idn    # the same, with the bus recorded: idn.vcd
python3 examples/hp_33120a.py --address 10 # a function generator, in plain Python
```

**If nothing answers:**
- **No port appears,** and the yellow LED keeps blinking: the usual cause is a USB cable
  that only charges. Try another cable, and a socket on the computer itself.
- **The port is there but the instrument is silent,** and the red ERR LED lights at each
  try: check the address, and that the instrument's remote interface is set to GPIB,
  not RS-232. Many instruments from before 1990 have no `*IDN?`: start from the script
  for one like yours in [`examples/`](examples/).
- **The green LED is off:** the adapter is off the bus.
  `python3 tools/gpibridge.py status` says which way (`"bus"`: `off`, or `busy` when
  another controller holds the bus). The examples switch it on by themselves; by hand,
  in a serial terminal on its port, `++t power 1` does it now and `++t autostart 1`
  at every plug-in.

**The firmware** is built from [`firmware/`](firmware/) (`AGENTS.md` says how; it needs
CMake and `arm-none-eabi-gcc`). No built image is published yet. `HANDBOOK.md` §3 has
updates and recovery.

[`examples/`](examples/) has a small Python layer (pyserial only) and a complete script
for each instrument [below](#instruments-it-has-driven). Any Prologix program works too,
on the "GPiBridge GPIB" port:

```
++addr 10
*IDN?
++read eoi
HEWLETT-PACKARD,33120A,0,7.0-5.0-1.0
```

The commands are the Prologix manual's (controller mode), plus `++t …` extensions
(`++t help`). `docs/PINOUT.md` has the pinout; `HANDBOOK.md` covers use on each system,
firmware updates and recovery.

**Higher up:** [lab-instrument-control](https://github.com/QuantumQuasars/lab-instrument-control)
has drivers for whole instruments (generators, supplies, network analyzers, scopes),
over GPIB through a GPiBridge or other USB-GPIB adapters, and over the LAN and USB. It
is a separate repository and needs nothing from this one.

## Instruments it has driven

Every instrument a GPiBridge has controlled so far (2026-11-16 to 19), cheapest first.
The prices are rough used prices in US dollars: our estimates, not quotes.

| Instrument | What it is | Used, roughly | Driven by | Limitations under GPiBridge control |
|---|---|---|---|---|
| HP 5316B | universal counter, 100 MHz | $100-250 | GPiBridge: [`examples/hp_5316b.py`](examples/hp_5316b.py) | **No EOI**, and while addressed to talk it sends reading after reading: read to the line feed (`++read 10`). A `++read eoi` never ends: on a Prologix, nor on a GPiBridge before 0.4.6, which then took no other command; from 0.4.6 anything the host sends ends it. To leave TALK ONLY, set the rear switch, then press RESET. No identification query. |
| HP 33120A | function and arbitrary waveform generator, 15 MHz | $150-350 | GPiBridge: the bring-up's stage 4, with lab-instrument-control's driver | GPIB or RS-232, chosen on its front panel. One of three units (I/O firmware 2.0) stops answering now and then until its power is switched off and on, with clean bus lines; the two with I/O 5.0 never did. The printed housing is slightly too big to fit beside its power cord: use the bare board, or a GPIB cable. |
| Agilent E3646A | DC power supply, two outputs | $250-500 | GPiBridge: lab-instrument-control's driver. Lite: [`examples/agilent_e3646a.py`](examples/agilent_e3646a.py) | GPIB or RS-232, chosen on its front panel. It sets the pace: about 25 commands a second. An answer left unread is kept and comes out with the next (error -410): read every answer. |
| HP 3325B | synthesizer and function generator, 21 MHz | $300-600 | GPiBridge: [`examples/hp_3325b.py`](examples/hp_3325b.py) | HP's codes from before SCPI (`ID?` answers `HP3325B`). No output switch: its lowest amplitude, 1 mVpp, is as close to off as it gets. A Device Clear presets it. Its units are two letters (HZ, KH, MH): `FR 1 MHZ` raised an error. The address is set from its front panel. |
| HP 5370B | universal time interval counter, 20 ps | $300-800 | Lite: [`examples/hp_5370b.py`](examples/hp_5370b.py), [`examples/cable_delay.py`](examples/cable_delay.py) (two cables' difference, 2.85 ns, to a few ps) | **No EOI**: read to the line feed (`++read 10`); a read that waits for EOI ends only on the adapter's timeout. No identification query and no self-check. It counts frequency on its STOP input (`IN2`), and the last of a gate time (`GT`) and a sample size (`SS`) sent wins. The address is on rear switches. |
| Agilent 33220A | function and arbitrary waveform generator, 20 MHz | $400-800 | GPiBridge: [`examples/agilent_33220a.py`](examples/agilent_33220a.py), and its output checked on a scope | Fast: 758 queries a second, a 2000-byte waveform in 20 ms. `APPLy` switches the output on: set function, frequency and amplitude one by one. It has USB and LAN too, but **the rev A board covers both sockets**, so it is GPIB alone with a GPiBridge plugged in. |

The three HP instruments have also worked together, each on its own GPiBridge:
[`examples/three_instruments.py`](examples/three_instruments.py) steps the 3325B from
1 kHz to 20 MHz and has both counters measure it. Each run, and what the bus showed, is in
[`bringup/BRINGUP_LOG.md`](bringup/BRINGUP_LOG.md).

## The repository

| path | what |
|---|---|
| `PLAN.md` | the decisions and the state of the work |
| `HANDBOOK.md` | bring-up of one board, use on each OS, Prologix compatibility, USBTMC, recovery |
| `COMPATIBILITY.md` | which other software has been run with it and how, the CTS question, and the plan for Windows, macOS and a real instrument |
| `BRINGUP.md` | the first boards: what to buy, what plugs where, the test stages, logic analysers |
| `AGENTS.md` | how an LLM (or a person) builds, flashes, tests and debugs it |
| `DESIGN_NOTES.md` | why the design is as it is, and how rev A could fail |
| `gen/` | the generators: parts, symbols, schematic, placement, routing, silkscreen |
| `hardware/` | the KiCad 10 projects they write: `GPiBridge` and `GPiBridgeLite` (schematic, board), one library |
| `mfg/` | the JLCPCB releases (`release/`, `release-lite/`) and their checks |
| `enclosure/` | the two-part housing (FreeCAD Python) for JLC3DP: one base, a lid for each board |
| `firmware/` | Pico SDK + TinyUSB firmware, host tests with a simulated bus |
| `tools/` | checks, renders, the host tool `gpibridge.py`, the Linux udev rule |
| `examples/` | Python with pyserial alone: a "++" layer and a script for each instrument |
| `bringup/` | the rev A bring-up: its steps, records and status |
| `docs/` | pictures, pinout, schematic PDF |
| [`CLAUDE_CODE_CHAT.md`](CLAUDE_CODE_CHAT.md) | the conversation that designed it, every prompt and response |
| [`CLAUDE_PCB.md`](CLAUDE_PCB.md) | the lessons from earlier boards that it follows (a public snapshot; the working copy is in Jason's private OpticsPCBs repository) |

`python3 build.py` makes everything from the generators, for both boards
(`GPIBRIDGE_VARIANT=lite` selects the Lite in any single generator). Everything a
reviewer or a fab needs is committed, so nothing has to be built to look at the design or
order it.

## Licence

Hardware: CERN-OHL-P-2.0. Software and firmware: MIT. See `LICENSE`. Raspberry Pi's
RP2350 regulator layout and footprints (`gen/rpi_minimal/`) are theirs, MIT licensed.
