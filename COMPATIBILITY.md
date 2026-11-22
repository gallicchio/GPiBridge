# Compatibility: what a GPiBridge has been run with, and what is still to try

*State of 2026-11-21, evening: firmware 0.6.1 on A1, A2 and L1. **Windows 10 itself**: a lab
laptop with all three on an HP 5316B, an HP 3325B and an HP 5370B, on 0.6.0 and then 0.6.1
([below](#on-windows-10)); this answered [the CTS question](#the-cts-question-ezgpib-and-ke5fxs-gpib-toolkit).
Before that, the Windows programs under Wine against the simulated board and against A2 and
L1 on 0.4.6 and 0.6.0 ([below](#on-real-adapters-under-wine)). A row says "run" only when
somebody ran it; where, with which version and when is beside it. Everything else says "not
yet run".*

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
| `tools/gpibridge.py`, [`examples/`](examples/) (pyserial alone) | Linux (Ubuntu 26.04, x86-64) | "++" | **run**: six instruments ([README](README.md#instruments-it-has-driven)). On 0.6.1: CTS, DSR and DCD on (the port keeps `clocal`), `++ver` round trips 0.5 ms; `fun_numbers.py` on three instruments 15 of 15 on each counter; `cable_delay.py` -2.948 ns (75 ps one edge); `run.py flash` by `picotool` through the reset interface on all three | the bench, boards A1, A2, L1, 2026-11-16 to 19; 0.6.1 on 2026-11-21 |
| [lab-instrument-control](https://github.com/QuantumQuasars/lab-instrument-control), its code written against a Prologix | Linux | "++" | **run**: its HP 33120A and Agilent E3646A drivers, the adapter's name the only change | the bench, 2026-11-18 |
| PyVISA 1.16.2 with pyvisa-py 0.8.1, `PRLGX-ASRL0::<port>::INTFC` then `GPIB0::10::INSTR` | Linux | "++" | **run on the simulated boards only**: 12 checks on each | `firmware/test/compat_check.py`, 2026-11-20 |
| PyMeasure 0.16.0, `PrologixAdapter` | Linux | "++" | **run on the simulated boards only**: 6 checks on each | the same |
| prologix-gpib-async 1.5.0 (written for the Prologix GPIB-ETHERNET), through a TCP port in front of the serial port, as `ser2net` gives | Linux | "++" | **run on the simulated boards only**: 11 checks on each. Its `read(character=...)` waits for a line feed that no adapter sends after `++read N`: the library's, on a Prologix too | the same |
| InstrumentKit (it has a Prologix mode) | Linux | "++" | not run: it does not install on Python 3.14 | 2026-11-20 |
| Linux's `usbtmc` driver (kernel 7.0), `/dev/usbtmcN` | Linux | USBTMC | **run**: bus off, 15 of 15 on all three boards, about 1900 round trips a second; **with instruments** (0.6.3), 15 of 15 each: the 3325B (`ID?`, 44 a second), the 5370B and the 5316B (read to the line feed with TermChar); REN, LLO, GTL, GET and SDC as the bus capture shows them; SRQ on the interrupt endpoint, `poll()` woken in 108-165 ms | A1, A2, L1, `tools/usbtmc_check.py --query --termchar`, 2026-11-20 and 21 ([below](#usbtmc-with-instruments)) |
| python-usbtmc 0.8 (libusb) | Linux | USBTMC | **run**, both layouts: bus off (11-20); with the three instruments (0.6.3), queries, `read_stb`, trigger, clear. It reads until EOM, so a talker that never stops (a 5316B, a 5370B in free run) needed 0.6.3's EOM at the TermChar; it sends commands without a line feed (old instruments need one) and clears the instrument at every open. Its remote, local and lock are not written (the library's) | A1, A2, L1, 2026-11-20 and 21 |
| PyVISA with pyvisa-py's USB backend, `USB0::0x1209::0x0001::<serial>::0::INSTR` | Linux | USBTMC | **run, layout 2 only** (`++t usbtmc 2`): bus off (11-20); with instruments (0.6.2), the 3325B's queries and settings, the 5370B in MD2. **It never sends a TermChar**, so a 5316B, which talks without stopping, never ends a read. With layout 1 it fails, and unbinds the serial port's kernel driver while trying (replug, or `++rst`, brings it back). Its USB session has no `read_stb`, `clear`, `assert_trigger` or `control_ren` (the library's) | A1, A2, L1, 2026-11-20 and 21 |
| R&S VISA 5.12.9 (Ubuntu package, libusb) | Linux | USBTMC | **run with the three instruments, 12 of 12** in both layouts (0.6.2, 0.6.3): queries, TermChar reads, `read_stb`, trigger, GTL, clear, SRQ as a VISA event (114-116 ms), five fun numbers set on the 3325B and counted on the 5370B entirely over USBTMC (worst 0.037 ppm). Its resource list shows no GPiBridge in either layout; it opens one by name, in layout 1 only with the interface number (`...::3::INSTR`) | A1, A2, L1, 2026-11-21 |
| sigrok 0.6 (`sigrok-cli`, PulseView), reading the adapter's own bus capture | Linux | the capture's VCD | **run**: its IEEE-488 decoder reads back exactly the bytes sent | `make -C firmware/test`, and A1 |
| KE5FX's GPIB Toolkit 1.995 (2026-04-30): QUERY, TALK, BINQUERY; 5370.EXE | Linux, **Wine 10.0** | "++" | **run under Wine on A2 and L1** with an HP 3325B and an HP 5370B: QUERY, TALK and 5370.EXE (9 and 14 readings in 12 s in two runs, -0.034 ppm) with 0.6.0 and `++t compat 0`; with 0.4.6 only with `++t compat 1`, as the simulation said. **On the simulated board:** all three work, with `++t compat 1` and, from 0.6.0, without it (until 0.6.0 GPiBridge's own `++ver` read as a Prologix older than 3.12c, and QUERY and BINQUERY got no answer unless `++auto 1` was saved: [below](#the-version-in-ver)). It never looks at CTS, DSR or DCD | `firmware/test/wine/`, 2026-11-21 |
| KE5FX's GPIB Configurator (PROLOGIX.EXE 1.18) | Linux, Wine 10.0 | "++" | **not run**: under Wine its list of ports is empty (it asks SetupAPI for the "Ports" class, which Wine's COM ports are not in). Its source wants a version above 2 in `++ver`, which `++t compat 1` gives | 2026-11-21 |
| EZGPIB 20121217 | Linux, **Wine 10.0** | "++" | **run under Wine on A2 and L1**: its scripts asked the 3325B `ID?`, set it and read it back, and read the 5370B three times, on 0.4.6 and 0.6.0 (which read [two ways](#ezgpibs-two-ways-of-reading)). With two adapters there it took one, COM6, and sent COM5 nothing. **On the simulated board:** it looks at CTS and nothing else ([below](#the-cts-question-ezgpib-and-ke5fxs-gpib-toolkit)), wants "GPIB-USB" in `++ver` (GPiBridge's has it). Once it has found the adapter it reads in one of two ways; from 0.6.0 both work (until then, one got no answer: [below](#ezgpibs-two-ways-of-reading)) | the same |
| Windows's Python 3.12.10, pyserial 3.5 (its Windows half), PyVISA 1.16.2 + pyvisa-py 0.8.1, PyMeasure 0.16.0 | Linux, **Wine 10.0** | "++" | **run under Wine on A2 and L1**: 7 of 7 on 0.4.6 and on 0.6.0; PyVISA set five numbers on the 3325B, PyMeasure counted them on the 5370B, the worst 0.039 ppm out (three runs on 0.6.0: 15 of 15 in the last, `wine_bench.py`). **On the simulated board:** 19 of `compat_check.py`'s 20 checks with `++t compat` 0 and 1. The twentieth (a query to an empty address) fails on Wine's serial timeouts, not on the adapter: a read that times out fails there with error 1460, where Windows returns what it has. pyvisa-py on Windows takes the COM port's number: `ASRL5::INSTR`, `PRLGX-ASRL0::5::INTFC` | the same |
| this repository's `tools/gpib_report.py`, `tools/gpibridge.py` and `examples/` (`hp_3325b.py`, `hp_5370b.py`, `fun_numbers.py`), by Windows's Python with pyserial alone | Linux, **Wine 10.0** | "++" | **run under Wine on A2 and L1 (0.6.0)**: 7 of 7. Under Wine pyserial lists no serial ports (it asks SetupAPI), so each was given its `COMn`; finding the adapter by itself is not yet run on Windows | `firmware/test/wine/wine_bench.py`, 2026-11-21 |
| Windows's own drivers | **Windows 10** Enterprise 22H2 (10.0.19045) | both | **run**: the three adapters came up with nothing installed, as COM3, COM4 and COM5 on `usbser.sys` ("USB Serial Device", the name the board gives, "GPiBridge GPIB", as its bus description), the reset interface on WinUSB by itself; each kept its `COMn` through its firmware load and every restart. With `++t usbtmc 1` the USBTMC interface appears as "GPiBridge USBTMC" with problem code 28 (no driver: that laptop has no VISA), the COM port unchanged | a lab laptop, A1, A2, L1, through a hub, 2026-11-21 ([below](#on-windows-10)) |
| EZGPIB 20121217, unpatched | Windows 10 | "++" | **run on 0.6.0 with `++t compat 1`**: its debug window said "Asserted CTS has been detected" for COM3, sent `++auto 0` and `++ver`, and took the answer. **On 0.6.1, nothing set**, the first program to open the ports after the hub was plugged in: it checked COM5 first (L1), saw CTS, took it, and ran a script: three 5370B readings of the 3325B, within 0.03 ppm | A2 and L1, 2026-11-21 (watched by Jason) |
| KE5FX's GPIB Toolkit 1.995: QUERY, TALK, 5370.EXE | Windows 10 | "++" | **run**: QUERY `ID?` (`HP3325B`) on 0.6.0 with `++t compat` 0 and 1, and on 0.6.1; TALK `FR 2718281.828 HZ` then QUERY `IFR`; 5370.EXE, 14 readings in 14 s, -0.03 ppm from the 3325B. Installed silently (`setup.exe /VERYSILENT /DIR=...`) | A2, L1, 2026-11-21 |
| Windows's Python 3.12.10 (python.org's embeddable build), pyserial 3.5, PyVISA 1.16.2 + pyvisa-py 0.8.1, PyMeasure 0.16.0 | Windows 10 | "++" | **run**: `win_bench_check.py` 7 of 7 on 0.6.0 (compat 0 and 1) and on 0.6.1: PyVISA set five numbers on the 3325B, PyMeasure counted them on the 5370B, the worst 0.040 ppm out | A2, L1, 2026-11-21 |
| this repository's `tools/gpibridge.py` (`list`, `status`, `ask`), `tools/gpib_report.py`, `examples/hp_3325b.py`, `hp_5370b.py`, `hp_5316b.py`, `fun_numbers.py`, `cable_delay.py` | Windows 10 | "++" | **run**: `list` found all three by itself, with their serial numbers; the examples took the adapters by serial number. All passed; fun numbers 15 of 15 on both counters (twice), the cable delay -3.002 ns (52 ps for one edge) | A1, A2, L1, 2026-11-21 |
| a real Prologix GPIB-USB, the same script through both | | "++" | not yet run | |
| anything at all | macOS | | not yet run | |
| the README's steps with python.org's installer and pip, a serial terminal (PuTTY), KE5FX's GPIB Configurator, NI MAX, LabVIEW, MATLAB, NI-VISA, Keysight IO Libraries, R&S VISA | Windows | both | not yet run (the laptop has none of the VISAs; PuTTY needs the desktop) | |
| anything at all | Windows 11, Windows 7 or 8 | | not yet run | |

The simulated boards are `firmware/test/sim_board`: the firmware above the USB stack, on a
model of the transceivers, with a little of an HP 33120A at GPIB 10. What passes there
shows that the "++" layer and the bus engine suit a library. It says nothing of USB, of a
real instrument, of macOS or of Windows.

## USBTMC with instruments

2026-11-21, on `bell`: A2 on the HP 3325B (17), L1 on the HP 5370B (3), A1 on the HP 5316B
(20), USBTMC on all three, the serial port alongside for set-up and the bus capture. Firmware
0.6.1, then 0.6.2 and 0.6.3, which fix the two faults found.

| | Linux's driver | R&S VISA 5.12.9 | python-usbtmc 0.8 | pyvisa-py 0.8.1 |
|---|---|---|---|---|
| 3325B: `ID?`, a setting read back | yes, 44 a second | yes, 44 a second | yes | yes, 44 a second |
| 5370B, 5316B: answers ended by LF, no EOI | yes, TermChar | yes, TermChar | yes, TermChar (from 0.6.3) | the 5370B (ended by the read timeout); **not the 5316B** (no TermChar sent) |
| status byte, trigger, clear | yes | yes | yes | not in the library |
| REN, LLO, GTL | yes (the capture shows each) | GTL yes | not in the library | not in the library |
| SRQ | on the interrupt endpoint, `poll()` in 108-165 ms | as a VISA event, 114-116 ms | not tried | not in the library |

**Found and fixed:**
- **0.6.2: an SRQ whose status byte nobody asked for stopped every later one.** The firmware
  holds the byte its SRQ poll took, for `READ_STATUS_BYTE`, and polled for no new SRQ while it
  held one. A program that took the notification and then read the data, or ended, left the
  adapter deaf to service requests. Now a new SRQ is polled and reported whatever is held, and
  a held byte is dropped once the program talks to the instrument again (`test_usbtmc`, 5 new
  checks, which the old code fails).
- **0.6.3: a TermChar now ends the message (EOM)**, as GPIB's EOS byte ends a read with END in
  NI-488.2. Until then a TermChar match ended only the transfer, and python-usbtmc, which reads
  until EOM, read a talker that never stops for ever (32 KB of 5370B readings).

**Learned, not faults:**
- **A device clear presets an HP 3325B** (1 kHz, 1 mVpp). `usbtmc_check.py`'s clear on the
  3325B took the counters' signal away; python-usbtmc clears at every open.
- **The HP 5316B ignores a command ended by EOI alone**: it wants a line feed (`FN1\n`), as the
  serial port's `++eos` gives by default. Over USBTMC the program's write termination must.
- **USBTMC's instrument is the interface's own address** (`++addr` sent through it), and
  parked boards had saved address 1: a VISA user must send `++addr N` first. See the ideas in
  `bringup/REVB.md` 2.19.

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
| R&S VISA 5.12.9 (Linux) | works, named with the interface: `USB0::...::<serial>::3::INSTR` (without it: "not present") | works, by its plain name |
| any of them listing it (`list_resources`) | R&S: no | R&S: no |
| NI-VISA, Keysight's VISA | not yet run | not yet run |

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

**The answer (Windows 10 22H2, 2026-11-21, [below](#on-windows-10)): Windows's `usbser.sys`
shows CTS exactly when the device signals DSR.** Raw `GetCommModemStatus`, and pyserial:
- **0.6.0 without `++t compat 1`:** CTS, DSR and DCD off, RTS and DTR up or down. EZGPIB
  would pass the adapter by.
- **0.6.0 with `++t compat 1`, and 0.6.1 always:** CTS, DSR and DCD on. EZGPIB, unpatched,
  said "Asserted CTS has been detected" and took the adapter.
- So Microsoft's 2013 "assumes that the device has always signaled CTS" is not Windows 10's
  driver, and the forum post was right. The AR488 patch is for adapters that send no DSR;
  on a GPiBridge it would make EZGPIB pass it by.
- **0.6.1 sends DSR and DCD always**, with no setting: one firmware for every system and
  program, nothing for a user to switch. `++t compat` now changes `++ver` alone.
- **The first open after a plug-in:** Windows starts reading the device's modem-line
  messages only when a program opens the port, and shows CTS off until the first one
  lands. On 0.6.0 (compat 1) that was 10-14 ms, the notification endpoint polled every
  16 ms; 0.6.1 polls it every 1 ms: 0.8-1.2 ms. Every later open sees CTS at once (the
  driver keeps the last state). A program spends longer than that setting the port up.

**What was known before.**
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
  replug. Whether Windows then shows CTS, and whether EZGPIB then finds the adapter, was
  not known (it does, and it does: the answer above; 0.6.1 raises them always).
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
  on, as Microsoft wrote it does. (Windows 10 shows CTS with DSR: no patch, above.)
- **KE5FX's toolkit never looks at the modem lines**: it worked with none at all.
- **DSR and DCD (`++t compat 1`) matter to neither program** as lines: under Wine CTS was
  given separately. On Windows they matter because Windows makes CTS from DSR (above).
  `++t compat 1` mattered to KE5FX for another reason: the version number in `++ver`
  ([below](#the-version-in-ver)), which 0.6.0's own answer carries too.
- EZGPIB's own debug window says which way it went: "Asserted CTS has been detected" or
  "No CTS detected, port disregarded", for each `COMn`. On Windows that line alone answers
  the CTS question, with no other tool.

**What was done** (the list of 2026-11-21's morning, as it came out):
1. **Run on a Windows PC:** done that evening. `gpib_report.py` and a raw Win32 check gave
   the modem lines, and EZGPIB's debug window gave the same answer in one line.
2. **No patch of `EZGPIB.EXE`:** Windows shows CTS on once DSR is on, and the patched
   program would then pass the adapter by. Do not apply the AR488 notes' patch for a
   GPiBridge.
3. **No virtual serial ports** (com0com and a bridge): not needed.
4. **Not** an FTDI chip's protocol or USB IDs in the firmware, nor a USB-serial chip on
   the board: not needed either.
5. **Firmware 0.6.1:** DSR and DCD always on, sent as soon as USB is configured and again
   whenever a program opens the port, and the notification endpoint polled every 1 ms.

**Still open:** Windows 11 (expected to be the same driver as 10), and Windows 7 and 8,
whose older driver needs an `.inf` file to bind at all.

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

| | 0.4.6 | 0.6.0 (0.6.1: the same, 15 of 15) |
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
- **0.6.1 under Wine** (2026-11-21, 22:55, the modem lines Linux reports: CTS, DSR, DCD):
  15 of 15 over two runs. 5370.EXE gave 4 readings in its first 12 s once (the first Wine
  start after the boards moved), then 14 and 16; every reading within 0.035 ppm.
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

## On Windows 10

2026-11-21, evening: a lab laptop (Windows 10 Enterprise 22H2, 10.0.19045), reached from
`bell` by SSH. All three boards through one hub: A2 on the HP 3325B (GPIB 17, COM3), A1 on
the HP 5316B (GPIB 20, COM4), L1 on the HP 5370B (GPIB 3, COM5). The 3325B's MAIN SIGNAL is
teed to the 5316B's INPUT A and the 5370B's START and STOP. The programs ran from
`C:\Users\<account>\GPiBridge_test`, with the same downloads as under Wine (python.org's
embeddable Python 3.12.10 and its wheels, EZGPIB, KE5FX's `setup.exe`, checked against
bell's copies). Outside that folder: KE5FX's installer's own entries, its `connect.ini` under
`%LOCALAPPDATA%\KE5FX\GPIB`, and OpenSSH's server, which a script turned on.

**The modem lines** (`tools/gpib_report.py`, and a raw `GetCommModemStatus` loop timed from
`CreateFile`):

| firmware, `++t compat` | CTS | DSR | DCD | RTS or DTR dropped | the first open after a plug-in |
|---|---|---|---|---|---|
| 0.6.0, 0 | off | off | off | no change | off throughout |
| 0.6.0, 1 | on | on | on | no change | off for 9.6 and 14.1 ms, then on |
| 0.6.1, 0 or 1 | on | on | on | no change | off for 0.8 to 1.2 ms (three restarts), then on |

Later opens saw CTS on at their first read, 0.03 ms after `CreateFile`. On 0.6.0 a board
keeps DSR and DCD on after `++t compat 0` until its next plug-in.

**The programs:**

| | 0.6.0 | 0.6.1 (nothing set) |
|---|---|---|
| EZGPIB, unpatched, its search | compat 1: "Asserted CTS has been detected" (COM3), `++auto 0`, `++ver`, took the answer | the first open after a plug-in: COM5 checked first, "Asserted CTS has been detected", L1 taken |
| EZGPIB, a script reading the 5370B three times (`MR`, `EZGPIB_BusWaitForData`) | not run | 1,618,033.955, .957, .945 Hz for the 3325B's 1,618,033.989 (-0.02 to -0.03 ppm), in 2 s |
| KE5FX QUERY `ID?` on the 3325B | `HP3325B`, compat 0 and 1 | `HP3325B` |
| KE5FX TALK `FR 2718281.828 HZ`, then QUERY `IFR` | `FR02718281.828HZ` | not run |
| KE5FX 5370.EXE on the 5370B, 14 s | 14 readings, about -0.03 ppm | not run |
| Windows's Python: pyserial, PyVISA, PyMeasure, five fun numbers | 7 of 7, compat 0 and 1 (worst 0.039 ppm) | 7 of 7 (worst 0.040 ppm) |
| `examples/fun_numbers.py`, three instruments, by serial numbers | 15 of 15 on each counter; 5370B -0.036 ppm, 5316B +0.57 ppm | 15 of 15 on each; -0.034 and +0.74 ppm |
| `examples/cable_delay.py` on the 5370B | START to STOP -3.002 ns, 52 ps for one edge (mean of 1000) | not run |
| `tools/gpibridge.py list`, `status`, `ask 17 IFR`; `tools/gpib_report.py` on each; `examples/hp_3325b.py`, `hp_5370b.py`, `hp_5316b.py` | all passed | `gpib_report.py` on each |

What it showed, besides the CTS answer:
- **Nothing to install**, as the README says; the reset interface took WinUSB by itself.
- **pyserial lists the ports with their serial numbers on Windows**, so `gpibridge.py list`
  and the examples find each adapter by itself (under Wine they could not).
- **A firmware update from the laptop needed no tool:** `++t bootsel`, then a copy of the
  `.uf2` to the `RP2350` drive Windows mounted (F:). Each board was back as the same
  `COMn` about 2 s later, its settings kept.
- **The examples' ++ habits held:** the 5370B's answers end in a line feed and no EOI, so
  `++read 10` took 190 ms and `++read eoi` its whole 1 s timeout (each counted in
  `"timeouts"`).
- **A 5370B in MD2 with no signal answers nothing**, which looks like a dead bus: with the
  3325B left at 1 mVpp, `MR` got no reading (a set-up slip that evening; the serial poll still
  answered 0).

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

*Run on Windows 10, 2026-11-21 ([above](#on-windows-10)): steps 2, 3, 5, 6 (on 0.6.0 and
0.6.1) and 7, and 9 as far as Device Manager. Still to do there: step 1 with python.org's
installer and pip, step 4 (a terminal), step 8, step 9 with a VISA, and all of it on
Windows 11. On 0.6.1, steps 3 and 10 have nothing left to switch: DSR and DCD are on
always.*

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
