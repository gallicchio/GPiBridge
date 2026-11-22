# Compatibility: what a GPiBridge has been run with, and what is still to try

*State of 2026-11-21: firmware 0.6.0 on A1, A2 and L1; the Windows programs under Wine
against the simulated board (0.6.0's, and 0.5.0's before it), and against A2 and L1 with an
HP 3325B and an HP 5370B on 0.4.6 and 0.6.0 ([below](#on-real-adapters-under-wine)). A row says "run" only when somebody ran
it; where, with which version and when is beside it. Everything else says "not yet run".*

A program can reach an instrument through a GPiBridge in two ways:

1. **The serial port** ("GPiBridge GPIB"), which takes the Prologix GPIB-USB controller's
   "++" commands. Always there. Any program written for a Prologix uses this.
2. **USB test and measurement** (USBTMC with USB488), from firmware 0.5.0, after
   `++t usbtmc 1` once on the serial port. The adapter then also shows the instrument at
   its `++addr` as a USB instrument: `USB0::0x1209::0x0001::<serial>::3::INSTR` to a VISA,
   `/dev/usbtmcN` on Linux. Any program written for a USB instrument uses this.

It does not speak NI's own USB protocol (the GPIB-USB-HS), nor Keysight's (the 82357B).
Their drivers find their adapters by the makers' USB vendor IDs, so an imitation would
have to carry an ID that is not ours. A program that asks NI-488.2 or linux-gpib for
`GPIB0::10::INSTR` therefore does not see a GPiBridge; the same program asking for the USB
resource does.

## What has been run

| Software | System | Way in | Result | Where and when |
|---|---|---|---|---|
| `tools/gpibridge.py`, [`examples/`](examples/) (pyserial alone) | Linux (Ubuntu 26.04, x86-64) | "++" | **run**: six instruments ([README](README.md#instruments-it-has-driven)) | the bench, boards A1, A2, L1, 2026-11-16 to 19 |
| [lab-instrument-control](https://github.com/QuantumQuasars/lab-instrument-control), its code written against a Prologix | Linux | "++" | **run**: its HP 33120A and Agilent E3646A drivers, the adapter's name the only change | the bench, 2026-11-18 |
| PyVISA 1.16.2 with pyvisa-py 0.8.1, `PRLGX-ASRL0::<port>::INTFC` then `GPIB0::10::INSTR` | Linux | "++" | **run on the simulated boards only**: 12 checks on each | `firmware/test/compat_check.py`, 2026-11-20 |
| PyMeasure 0.16.0, `PrologixAdapter` | Linux | "++" | **run on the simulated boards only**: 6 checks on each | the same |
| prologix-gpib-async 1.5.0 (written for the Prologix GPIB-ETHERNET), through a TCP port in front of the serial port, as `ser2net` gives | Linux | "++" | **run on the simulated boards only**: 11 checks on each. Its `read(character=...)` waits for a line feed that no adapter sends after `++read N`: the library's, on a Prologix too | the same |
| InstrumentKit (it has a Prologix mode) | Linux | "++" | not run: it does not install on Python 3.14 | 2026-11-20 |
| Linux's `usbtmc` driver (kernel 7.0), `/dev/usbtmcN` | Linux | USBTMC | **run with the bus off**: 15 checks of 15 in both layouts, 2000 round trips a second. **Not yet with an instrument** | board A1, `tools/usbtmc_check.py`, 2026-11-20 |
| python-usbtmc 0.8 (libusb) | Linux | USBTMC | **run with the bus off**, both layouts: the adapter's own lines, 129 answers of every length, pulse, trigger, clear. Its remote, local and lock are not written (the library's) | A1, 2026-11-20 |
| PyVISA with pyvisa-py's USB backend, `USB0::0x1209::0x0001::<serial>::0::INSTR` | Linux | USBTMC | **run with the bus off, layout 2 only** (`++t usbtmc 2`): the adapter's own lines, 129 answers, TermChar. With layout 1 it fails, and unbinds the serial port's kernel driver while trying (replug, or `++rst`, brings it back). Its USB session has no `read_stb`, `clear` or `assert_trigger` (the library's) | A1, 2026-11-20 |
| sigrok 0.6 (`sigrok-cli`, PulseView), reading the adapter's own bus capture | Linux | the capture's VCD | **run**: its IEEE-488 decoder reads back exactly the bytes sent | `make -C firmware/test`, and A1 |
| KE5FX's GPIB Toolkit 1.995 (2026-04-30): QUERY, TALK, BINQUERY; 5370.EXE | Linux, **Wine 10.0** | "++" | **run under Wine on A2 and L1** with an HP 3325B and an HP 5370B: QUERY, TALK and 5370.EXE (9 and 14 readings in 12 s in two runs, -0.034 ppm) with 0.6.0 and `++t compat 0`; with 0.4.6 only with `++t compat 1`, as the simulation said. **On the simulated board:** all three work, with `++t compat 1` and, from 0.6.0, without it (until 0.6.0 GPiBridge's own `++ver` read as a Prologix older than 3.12c, and QUERY and BINQUERY got no answer unless `++auto 1` was saved: [below](#the-version-in-ver)). It never looks at CTS, DSR or DCD | `firmware/test/wine/`, 2026-11-21 |
| KE5FX's GPIB Configurator (PROLOGIX.EXE 1.18) | Linux, Wine 10.0 | "++" | **not run**: under Wine its list of ports is empty (it asks SetupAPI for the "Ports" class, which Wine's COM ports are not in). Its source wants a version above 2 in `++ver`, which `++t compat 1` gives | 2026-11-21 |
| EZGPIB 20121217 | Linux, **Wine 10.0** | "++" | **run under Wine on A2 and L1**: its scripts asked the 3325B `ID?`, set it and read it back, and read the 5370B three times, on 0.4.6 and 0.6.0 (which read [two ways](#ezgpibs-two-ways-of-reading)). With two adapters there it took one, COM6, and sent COM5 nothing. **On the simulated board:** it looks at CTS and nothing else ([below](#the-cts-question-ezgpib-and-ke5fxs-gpib-toolkit)), wants "GPIB-USB" in `++ver` (GPiBridge's has it). Once it has found the adapter it reads in one of two ways; from 0.6.0 both work (until then, one got no answer: [below](#ezgpibs-two-ways-of-reading)) | the same |
| Windows's Python 3.12.10, pyserial 3.5 (its Windows half), PyVISA 1.16.2 + pyvisa-py 0.8.1, PyMeasure 0.16.0 | Linux, **Wine 10.0** | "++" | **run under Wine on A2 and L1**: 7 of 7 on 0.4.6 and on 0.6.0; PyVISA set five numbers on the 3325B, PyMeasure counted them on the 5370B, the worst 0.039 ppm out (three runs on 0.6.0: 15 of 15 in the last, `wine_bench.py`). **On the simulated board:** 19 of `compat_check.py`'s 20 checks with `++t compat` 0 and 1. The twentieth (a query to an empty address) fails on Wine's serial timeouts, not on the adapter: a read that times out fails there with error 1460, where Windows returns what it has. pyvisa-py on Windows takes the COM port's number: `ASRL5::INSTR`, `PRLGX-ASRL0::5::INTFC` | the same |
| this repository's `tools/gpib_report.py`, `tools/gpibridge.py` and `examples/` (`hp_3325b.py`, `hp_5370b.py`, `fun_numbers.py`), by Windows's Python with pyserial alone | Linux, **Wine 10.0** | "++" | **run under Wine on A2 and L1 (0.6.0)**: 7 of 7. Under Wine pyserial lists no serial ports (it asks SetupAPI), so each was given its `COMn`; finding the adapter by itself is not yet run on Windows | `firmware/test/wine/wine_bench.py`, 2026-11-21 |
| a real Prologix GPIB-USB, the same script through both | | "++" | not yet run | |
| anything at all | macOS | | not yet run | |
| anything at all: the README's steps, a serial terminal, KE5FX's GPIB Toolkit, EZGPIB, NI MAX, LabVIEW, MATLAB, PyVISA, NI-VISA, Keysight IO Libraries, R&S VISA | Windows itself | both | not yet run. (Wine, above, runs the programs but hands their COM port to Linux's driver: it says nothing of Windows's `usbser.sys`, so nothing of what Windows shows for CTS) | |

The simulated boards are `firmware/test/sim_board`: the firmware above the USB stack, on a
model of the transceivers, with a little of an HP 33120A at GPIB 10. What passes there
shows that the "++" layer and the bus engine suit a library. It says nothing of USB, of a
real instrument, of macOS or of Windows.

## The two USBTMC layouts

USBTMC software mostly expects an instrument that is nothing else: one interface, number 0.
A GPiBridge keeps its serial port (for the "++" commands, the settings and the bus
capture) and its reset interface (for firmware updates), so the USBTMC interface is one of
several, and where it sits matters to the host:

| | `++t usbtmc 1` | `++t usbtmc 2` |
|---|---|---|
| the serial port | interface 0, where every program and name expects it (`...-if00`, `COMn`) | interface 1: `...-if01` on Linux, and on Windows probably a new `COMn` (not yet run) |
| USBTMC | interface 3 (5 with the console port) | interface 0 |
| Linux's `usbtmc` driver | works. It sends four class requests to interface 0 whatever the number, and the firmware takes them there | works |
| python-usbtmc | works (it looks for the interface by its class) | works |
| pyvisa-py's USB backend 0.8.1 | **does not work** (it takes interface 0, whatever that is) | works |
| NI-VISA, Keysight's, R&S's VISA | not yet run | not yet run |

`++t usbtmc 0` takes it away again. Each change is saved and the adapter reconnects.

**A failsafe.** A start with the USBTMC interface that the host has not configured after
8 s is followed by one without it (`++t status` then says `"usbtmc":"fallback"`), so that
whatever goes wrong with that interface, the serial port and the reset interface come
back by themselves. Tested on A1 with a fault built in for the purpose
(`++t usbtmc fault`): Linux refused the configuration, and the board was back 9.1 s later.

**Lines for the adapter itself.** A USBTMC message that begins `++` is carried out by the
adapter as if typed on the serial port, and its answer is the next message read. So a VISA
program sets the address (`++addr 12`), and asks `++ver` or `++t status`, with no second
port open. No instrument's message begins with two plus signs.

**What a read does when no answer comes.** It stays open for as long as the host waits:
the host's own timeout decides, as with a USB instrument. With the bus off, or nobody at
all on it, the adapter answers at once with an empty message (Linux's driver then reads 0
bytes; PyVISA asks again until its timeout).

## The CTS question (EZGPIB, and KE5FX's GPIB Toolkit)

Both programs were written around the Prologix, whose FTDI chip gives the PC a serial port
with a CTS line. The [AR488](https://github.com/Twilight-Logic/AR488) project's notes say
both "assert RTS and expect a CTS response", and that with adapters on Windows's own
serial driver KE5FX's toolkit works and EZGPIB "never finds" the adapter unless
`EZGPIB.EXE` is patched.

**What is known.**
- A GPiBridge's serial port is USB's standard class (CDC ACM). That class has no CTS: its
  status message carries DCD, DSR, ring and break, and nothing else. **No firmware can
  send a CTS.** What a program sees as CTS is made up by the PC's driver.
- Linux's driver shows CTS on, always, RTS raised or dropped (measured on A1, 2026-11-20).
- Windows's driver: Microsoft wrote in 2013 that `usbser.sys` "assumes that the device has
  always signaled CTS". The EZGPIB patch in the AR488 notes inverts two tests of one bit
  (0x10, which in Windows's modem status is CTS), which reads as if EZGPIB found CTS off
  there. The two do not agree, and Windows 10 has a rewritten driver. One forum post
  (2018, no detail) says CTS comes on once the device has signalled DSR.
- From 0.5.0 `++t compat 1` also raises DSR and DCD on the port, which the class can do.
  On Linux they then read on (A1, 2026-11-20), and off again after `++t compat 0` and a
  replug. Whether Windows then shows CTS, and whether EZGPIB then finds the adapter, is
  not known.
- EZGPIB also wants "GPIB-USB" in the `++ver` answer. A GPiBridge's has it, and
  `++t compat 1` makes it a Prologix's word for word.

**What Wine showed (2026-11-21, `firmware/test/wine/`).** Wine cannot say what Windows
reports for CTS, but it can show what each program does with what it is told: a small
library in front of Wine (`modem_shim.c`) reported CTS, DSR and DCD on or off to the
programs, which talked to the simulated board.
- **EZGPIB needs CTS, and only CTS.** It reads the modem status before every byte it
  writes and writes only while CTS is on. In its search, a port without CTS gets not one
  byte: with DSR and DCD on and CTS off it passed the adapter by; with CTS alone it found
  it.
- **The AR488 patch turns that test round**, no more: the patched EZGPIB talked to the
  adapter only when CTS was off, and passed it by when CTS was on. So it is the answer if
  Windows shows CTS off for a GPiBridge, and it would break EZGPIB if Windows shows CTS
  on, as Microsoft wrote it does. Which Windows shows is still the one thing to find out.
- **KE5FX's toolkit never looks at the modem lines**: it worked with none at all.
- **DSR and DCD (`++t compat 1`) matter to neither program.** `++t compat 1` matters to
  KE5FX for another reason: the version number in `++ver` ([below](#the-version-in-ver)).
- EZGPIB's own debug window says which way it went: "Asserted CTS has been detected" or
  "No CTS detected, port disregarded", for each `COMn`. On Windows that line alone answers
  the CTS question, with no other tool.

**What to do, best first.**
1. **Run both on a Windows PC before anything else** (the plan below, 20 minutes).
   `tools/gpib_report.py` writes down what Windows shows for CTS, DSR and DCD, with
   `++t compat` 0 and 1, and EZGPIB's debug window says the same in one line. KE5FX's
   toolkit is expected to work with `++t compat 1` whatever CTS does. EZGPIB finds the
   adapter if Windows shows CTS on.
2. If Windows shows CTS off: the two-byte patch of `EZGPIB.EXE` that users of Arduino
   adapters already apply (the AR488 notes give the bytes; under Wine it does exactly
   what it should). Not if Windows shows CTS on: the patched program then passes the
   adapter by.
3. If the program must stay as it is: a pair of virtual serial ports (com0com, open
   source, with signed drivers) and a bridge of some twenty lines of Python between one of
   them and the GPiBridge's port. The old program opens the other, where CTS can be made
   to follow RTS. Worth writing only once step 1 shows it is needed.
4. **Not** an FTDI chip's protocol or USB IDs in the firmware: FTDI's driver is for
   FTDI's chips, and the IDs are FTDI's. A real USB-serial chip on the board would give a
   real CTS, and would cost the one-cable firmware update and the second port: not worth
   it for two programs unless steps 1 to 3 all fail.

## The version in `++ver`

Three Windows programs read the `++ver` answer, each its own way (their sources, and
runs under Wine, 2026-11-21):

| program | what it looks for | GPiBridge's own: until 0.6.0 `... controller version 0.5.0`; from 0.6.0 `GPiBridge GPIB-USB controller, compatible with version 6.107, firmware 0.6.0` | `++t compat 1` (`Prologix GPIB-USB Controller version 6.107`) |
|---|---|---|---|
| EZGPIB | "GPIB-USB" anywhere | found | found |
| KE5FX's library (gpiblib.cpp) | `ersion %d.%d`: 3.12c or later uses `++auto` and `++read` | until 0.6.0, read as 0.5: an old Prologix, and a query went unread unless `++auto 1` was saved. From 0.6.0, read as 6.107: QUERY works (Wine, 2026-11-21) | read as 6.107 |
| KE5FX's PROLOGIX.EXE | the same, and a major version above 2 | from 0.6.0 taken for a Prologix (not run: its port list is empty under Wine) | taken for one |

With 6.107 the toolkit's QUERY sends `++ver`, `++auto`, `++auto 1`, `++eos 0`, `++mode 1`,
`++addr 10`, `*IDN?`, `++eoi 1`, reads the answer, then `++auto 0` and `++loc`. AR488 meets
the same programs by putting "version 6" in its answer. The firmware's own version is
still at the end of the line, and in `++t info` and `++t status`; programs that look for
"GPiBridge" at the start, or the version at the end, are unchanged.

## EZGPIB's two ways of reading

Having found the adapter, EZGPIB reads the answers to its queries in one of two ways:
- **as a newer Prologix**: `++mode 1` and `++auto 0` at once, then for each query
  `++addr 10`, `*IDN?`, `++read_tmo_ms 3000`, `++read 10`;
- **as an older one**: no `++mode`, and for each query `++addr 10`, `*IDN?`, `++auto 1`,
  `++auto 0`.

Until 0.6.0 GPiBridge answered only the first: on `++auto 1` it read only after the next
message to the instrument. The Prologix manual (6.0, section 8.2) says "++auto 0 addresses
the instrument to LISTEN and ++auto 1 addresses the instrument to TALK", and from 0.6.0
GPiBridge does that: `++auto 1` reads the instrument's answer at once (an instrument with
nothing to say is no error), `++auto 0` addresses it to listen. Under Wine both ways now
work (2026-11-21, 0.6.0's simulation: `*IDN?` and `APPL?` answered). Which way EZGPIB
takes is decided at its search, from something not yet found (its version digits and
the timing of the `++ver` answer were tried; `fake_ver.py` and its logs are kept).

Still to confirm, beside a real Prologix (part D): that a Prologix reads on `++auto 1`
as GPiBridge now does.

## On real adapters under Wine

`firmware/test/wine/wine_bench.py`, 2026-11-21: A2 on an HP 3325B (GPIB 17, COM5), L1
(the Lite) on an HP 5370B (GPIB 3, COM6), the 3325B's output into the 5370B's STOP. Wine
never sees a real port: `pty_tap.py` relays each `COMn` to its adapter, opened by its
serial number. So this tests the programs, the firmware and the instruments together, and
still says nothing of Windows's own `usbser.sys`. The modem lines the programs saw are
the ones Linux reports for the real adapters: CTS always, and DSR and DCD once `++t compat
1` has been sent, until the next plug-in.

| | 0.4.6 | 0.6.0 |
|---|---|---|
| KE5FX QUERY `ID?`, `++t compat 0` | no answer: never sends `++read` | `HP3325B` |
| KE5FX QUERY `ID?`, `++t compat 1` | `HP3325B` | `HP3325B` |
| KE5FX TALK `FR`, then QUERY `IFR`, compat 0 | no answer | `FR02718281.828HZ` |
| KE5FX 5370.EXE on the 5370B, compat 0 | no readings: it sent `MD2`, `MR` and waited | 9 and 14 readings in 12 s (two runs), -0.034 ppm |
| EZGPIB, the 3325B script, COM5 alone | works, as a newer Prologix (`++read 10`) | works, as an older one (`++auto 1`) |
| EZGPIB, three 5370B readings, COM6 alone | works, as a newer Prologix | works, as an older one |
| EZGPIB with both ports there | took COM6 alone | took COM6 alone |
| Windows's Python: pyserial, PyVISA, PyMeasure, five fun numbers | 7 of 7 | 7 of 7 |
| this repository's tools and examples | not run | 7 of 7 |

What it showed:
- **0.6.0's `++ver` is what KE5FX's toolkit needs.** With it, QUERY, TALK and 5370.EXE work
  on real instruments without `++t compat 1`.
- **EZGPIB read the new way on 0.6.0.** Its search was the same both times (`++auto 0`,
  `++ver`). On 0.4.6's answer it read as from a newer Prologix, on 0.6.0's as from an
  older one, two runs each. Only 0.6.0 answers the older way (`++auto 1` reads at once),
  so on 0.4.6 that choice would have left every query unanswered.
- **EZGPIB uses one adapter.** With two there, it took COM6 and never wrote to COM5. A
  user with two adapters should expect the higher `COMn` (one observation).
- **The 5370B sends no EOI.** A read ending in EOI (`++read eoi`, `++auto 1`) ends at the
  read timeout, and the adapter counts each such read in `"timeouts"`, though every
  reading came through. `++read 10` (EZGPIB's newer way, KE5FX's 5370.EXE)
  ends at the line feed instead.

## The plan for hardware

Each part takes a board on firmware 0.6.0, a USB cable that carries data, and one
instrument whose address is known (below: an Agilent 33220A at GPIB 10; any instrument
that answers `*IDN?` will do, and `--query` names another question for an older one).
**Send back** the files `tools/gpib_report.py` writes and a line or two for each step
that needed eyes: what appeared, what was typed, what came back. For Jason's own benches
the notes go in `bringup/handoff/`, as the Advanced Lab's did, and are ingested from there.

A board fresh from the bring-up is parked (off the bus until told): `--power-on` below puts
it on the bus for that run. Say what is cabled to the instrument's outputs before a run
that switches one on; nothing below does.

### A. Windows 10 or 11 (20 to 40 minutes)

1. The README's Windows steps, as written. Note anything that was not as it says: what
   Device Manager showed, the `COMn`, any driver prompt.
2. `py tools\gpib_report.py --address 10 --power-on`. This is the first run of anything
   on Windows, and it records the modem lines: **the CTS answer starts here**.
3. `py tools\gpib_report.py --compat 1`, then unplug, plug in and
   `py tools\gpib_report.py` once more: the modem lines with DSR and DCD raised.
4. **A serial terminal** (PuTTY, Tera Term) on the `COMn`: `++ver`, `++addr 10`, `*IDN?`,
   `++read eoi`. Any baud rate.
5. **KE5FX's GPIB Toolkit**: set it up for a Prologix on the `COMn` as its own
   instructions say (PROLOGIX.EXE, or `interface_settings comN:baud=115200 parity=N data=8
   stop=1` in `CONNECT.INI`); then QUERY, and whichever of its tools suits the instrument.
   With `++t compat 0`, then with `++t compat 1` (both expected to work from 0.6.0: they did
   under Wine on A2 and L1, [above](#on-real-adapters-under-wine)). Note the toolkit's
   version.
6. **EZGPIB**: open its debug window. For the GPiBridge's `COMn`, does it say "Asserted CTS
   has been detected" or "No CTS detected, port disregarded"? **That line is the CTS
   answer.** If it found the adapter, run `firmware/test/wine/gpibridge_test.488` (change
   `Gen` to the instrument's address and the queries to the instrument's), and note which
   way it reads ([two ways](#ezgpibs-two-ways-of-reading)): `++t trace 1` beforehand, or
   EZGPIB's "Receive Buffer" window. If it passed the adapter by: the patch from the AR488
   notes, and the same again.
7. **PyVISA**: `py -m pip install pyvisa pyvisa-py`, then the lines in `HANDBOOK.md` §2
   ("PyVISA-py's settings") with the `COMn`.
8. Where they are installed: **NI MAX** (the port as an `ASRL` resource, its test panel:
   write `++ver\n`, read); **LabVIEW** with NI's Prologix example VI
   ([forums.ni.com](https://forums.ni.com/t5/Example-Code/Prologix-GPIB-USB-Controller/ta-p/3539152));
   **MATLAB**: `s = serialport("COM5", 9600); configureTerminator(s, "LF");
   writeline(s, "++addr 10"); writeline(s, "*IDN?"); writeline(s, "++read eoi"); readline(s)`.
9. **USBTMC**: on the terminal, `++t usbtmc 1`. What does Device Manager show now? With
   NI-VISA, Keysight IO Libraries or R&S VISA installed: does the adapter appear
   (`USB0::0x1209::0x0001::<serial>::3::INSTR`)? In its test panel or interactive
   control: query `++ver`, then `++addr 10`, then query `*IDN?`; read the status byte;
   device clear; go to local. If a VISA does not show it, `++t usbtmc 2` on the terminal
   (the `COMn` may change) and look again. With MATLAB: `visadev("USB0::...")`. With LabVIEW:
   an instrument driver for the instrument, given the USB resource.
10. `++t usbtmc 0`, `++t compat 0` to leave the board as it came.

### B. macOS (15 minutes)

1. The README's macOS steps, as written.
2. `python3 tools/gpib_report.py --address 10 --power-on`.
3. `python3 examples/agilent_33220a.py` (its output stays off), or the example for the
   instrument at hand.
4. PyVISA, as on Windows step 7, with the `/dev/cu.usbmodem...` name.
5. USBTMC: `++t usbtmc 2` (macOS has no usbtmc driver of its own; pyvisa-py's USB backend
   wants interface 0), then PyVISA with `USB0::0x1209::0x0001::<serial>::0::INSTR`:
   query `++ver`, then `++addr 10` and `*IDN?`. Then `++t usbtmc 0`.

### C. Linux, with an instrument (10 minutes)

The bus-off half is done (A1, 2026-11-20). With the board on the bus:
1. `++t usbtmc 1` on the serial port; `python3 tools/usbtmc_check.py --address 10`.
2. lab-instrument-control's `Link(usb='/dev/usbtmcN')` and its 33220A driver through it,
   beside the same through `Link(gpib=10, prologix='gpibridge')`: the same answers, and
   how fast each is.
3. An instrument that asks for service (SRQ): `select()` on `/dev/usbtmcN` for its
   exceptional condition, then the status byte. An instrument without EOI (the HP 5370B)
   with and without a termination character. A slow query (a long measurement) with the
   host's timeout raised.
4. `++t usbtmc 2`, and PyVISA with pyvisa-py's USB backend against the instrument.

### D. Beside a real Prologix

The bring-up's stage 5: the same script and instrument through both adapters, every
answer and its timing compared, and each difference then either fixed or written into
`HANDBOOK.md` §2.

## Running the checks that need no hardware

```sh
make -C firmware/test compat-venv      # once: the three libraries, in firmware/test/.venv
make -C firmware/test                  # everything, the libraries against both simulated boards last
```

Without the libraries the check says SKIPPED: it has then not run.

Windows programs, under Wine, against the simulated board (about five minutes; nothing
reaches a real serial port, and no window opens on the screen: `firmware/test/wine/README.md`):

```sh
python3 firmware/test/wine/wine_check.py --fetch   # the first time: downloads EZGPIB, KE5FX's toolkit,
                                                   # Windows's Python and its wheels into build/wine/
python3 firmware/test/wine/wine_check.py           # after that; or one part: ... wine_check.py ezgpib
```

It needs Wine, bubblewrap (`bwrap`) and Xvfb; without one of them it says SKIPPED. Xvfb
and xdotool need no root: `apt download xvfb xdotool libxdo3`, then `dpkg -x` each into
`~/.local/opt/xvfb`.
