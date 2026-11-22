# firmware/test/wine: Windows programs, under Wine, against a simulated GPiBridge

```sh
python3 firmware/test/wine/wine_check.py --fetch     # the first time: the downloads, into build/wine/downloads/
python3 firmware/test/wine/wine_check.py             # everything (about five minutes)
python3 firmware/test/wine/wine_check.py ezgpib      # one part: ke5fx, ezgpib or winpython
python3 firmware/test/wine/wine_check.py --keep ...  # leave Xvfb, Wine and the simulated board running
```

What it runs, each against `firmware/test/sim_board` with its simulated HP 33120A at GPIB
10, and what was found: `COMPATIBILITY.md` ("What has been run", "The CTS question", "The
version in `++ver`", "EZGPIB's two ways of reading").

**On real adapters and instruments:** `wine_bench.py`, after `wine_check.py` has installed
the programs into the prefix once:

```sh
python3 firmware/test/wine/wine_bench.py --gen E9D119818C2ADDD2 --counter 5F4293C74E3358D8 --label 0.6.0
```

An HP 3325B at GPIB 17 on one GPiBridge (`--gen`, its USB serial number) is COM5. An HP
5370B at GPIB 3 on another (`--counter`) is COM6. The 3325B's MAIN SIGNAL goes into the
5370B's STOP. It runs:
- KE5FX's QUERY, TALK and 5370.EXE;
- EZGPIB scripts on each instrument, with both ports present and then with each alone;
- Windows's Python setting fun numbers on the 3325B with PyVISA and counting them on the
  5370B with PyMeasure;
- this repository's own `tools/gpib_report.py`, `tools/gpibridge.py` and examples, by
  Windows's Python with pyserial alone (`repo`).

Results of 2026-11-21, 0.4.6 against 0.6.0: `COMPATIBILITY.md`, "On real adapters under
Wine".

**It puts 0.5 Vpp on the 3325B's output.** At the end it leaves both adapters parked. Wine
never sees a real device. `pty_tap.py` runs outside the sandbox and relays each COM port's
pseudo-terminal to its adapter. It opens an adapter only by its `/dev/serial/by-id/` name,
which carries the serial number, and only a GPiBridge's; any other adapter plugged in is
not opened. The modem lines a program sees are the ones Linux reports for that adapter
(`TIOCMGET`, read at each run).

**What Wine cannot show.** Wine gives a Windows program's COM port to Linux's tty driver.
So nothing here says what Windows's own `usbser.sys` reports for CTS, DSR or DCD on a
real GPiBridge. A Windows 10 PC answered that on 2026-11-21: CTS when the device signals
DSR, which firmware 0.6.1 does always (`COMPATIBILITY.md`, "On Windows 10").

## Safety

- **No real serial port is reachable.** Windows programs scan COM ports (EZGPIB tries
  every number up to COM256), and Wine maps COM numbers to `/dev/ttyS*`, `/dev/ttyUSB*`
  and `/dev/ttyACM*` by itself at every start (it only checks that they exist; traced:
  `access()`, no `open()`). Three layers keep a program off them:
  - the prefix's `HKLM\Software\Wine\Ports` sets COM1-COM300 empty and COM5 to the tap.
    Wine honours that only up to COM255, and gives COM256 to the first device it finds;
    a directory named `com256` in `dosdevices` stops that (Wine then makes no link);
  - everything Wine runs, its server included (the server opens the files), goes through
    `sandbox.sh`, which covers every real serial device with `/dev/null` (bubblewrap; no
    root). Traced: EZGPIB's open of a COM256 that pointed at `/dev/ttyS0` got `EACCES`;
  - `wine_check.py` refuses to start any Windows program (`guard()`) if a COM port in the
    prefix other than COM5 exists, if any resolves to `/dev/ttyACM*`, `ttyUSB*`, `ttyS*`,
    `ttyAMA*` or `rfcomm*`, if the Ports key names one, or if this prefix's Wine server
    runs outside the sandbox. Each case was planted once and refused.
- **No window opens on the screen.** Everything runs on a private Xvfb display. Xvfb and
  xdotool need no root: `apt download xvfb xdotool libxdo3`, then `dpkg -x` each into
  `~/.local/opt/xvfb`.
- Everything is in `build/wine/` (git-ignored): the Wine prefix, the downloads (each in a
  folder of its own), the logs (`runs/`), the screenshots (`shots/`).

## The files

| file | what it is |
|---|---|
| `wine_check.py` | the check: set-up, the three parts, the summary |
| `wine_bench.py` | the same programs on two real adapters, an HP 3325B and an HP 5370B (above) |
| `win_bench_check.py` | what Windows's Python runs for `wine_bench.py` |
| `win_run.py` | runs a script from its own folder, as an installed Python would (the embeddable one's `._pth` file leaves that folder off `sys.path`) |
| `sandbox.sh` | runs a command with every real serial device covered by `/dev/null` |
| `pty_tap.py` | a pseudo-terminal in front of sim_board's, or a real GPiBridge's (by its `/dev/serial/by-id/` name alone), that logs every byte both ways (`build/wine/runs/tap.log`) |
| `taplog.py` | prints that log as bursts, from a marked run on |
| `modem_shim.c` | in front of Wine (`LD_PRELOAD`): the modem lines a pseudo-terminal lacks, and the stand-in for a cancelled read (below) |
| `adapter_cmd.py` | sends "++" lines to the simulated board between runs (`++t compat 1`, `++auto 0`) |
| `gpibridge_test.488` | the EZGPIB script: `*IDN?`, `APPL:SIN`, `APPL?` at address 10 |
| `win_python_check.py` | `compat_check.py`'s PyVISA and PyMeasure checks, run by Windows's Python |
| `win_gettext.py` | reads a window's text through Windows's messages (EZGPIB's debug console does not answer them) |
| `fake_ver.py` | a pretend adapter that answers `++ver` with a given line and nothing else |

## Where Wine differs from Windows (Wine 10.0), and what is done about it

- **`PurgeComm(PURGE_RXABORT)` does not end a pending overlapped read.** Windows completes
  it at once; Wine only discards the input, and a program that then waits for the read
  waits for ever. KE5FX's library does exactly that after every receive that ran out of
  time, so under plain Wine its first query hangs before the adapter is involved. With
  `GPIBRIDGE_TAP_SOCK` set, `modem_shim.c` asks `pty_tap.py` for one byte (0x00) at each
  input flush, which completes the read; the program discards it. Used for KE5FX's tools
  only: a program that flushes with no read pending (pyserial, EZGPIB) would get the byte.
  Each one is in the tap's log as `< inject`.
- **A serial read that times out fails** (`GetOverlappedResult`: error 1460, timeout)
  where Windows returns the bytes it has, perhaps none. pyserial then raises
  `SerialException` instead of returning empty: one of `compat_check.py`'s checks (a query
  to an empty address) fails for that reason alone.
- **A pseudo-terminal has no modem lines**, so `GetCommModemStatus` fails. `modem_shim.c`
  answers `TIOCMGET` with the lines in `GPIBRIDGE_MODEM` (`CTS,DSR,DCD` unless set; `""`
  for none) and logs every modem-line call to `GPIBRIDGE_MODEM_LOG`.
- **SetupAPI's "Ports" class is empty**, so KE5FX's PROLOGIX.EXE lists no adapter.
- **numpy 2.x's Windows wheels call `ucrtbase.crealf`**, which Wine 10 lacks: Windows's
  Python here has numpy 1.26.4 and pandas 2.2.3.
- **A pipe to `wine` never closes**: the Windows services it starts inherit it. Every Wine
  command here writes to a file.
- **Wine makes its COM links when its mount manager starts**, at the first program after
  the server, from the Ports key as it then is. `start_wine()` therefore writes the key,
  then starts a fresh server with every COM link the key no longer names removed.
- **pyserial's `list_ports` finds nothing** (it asks SetupAPI, as PROLOGIX.EXE does): every
  tool is given its `COMn`.

## Downloads (`--fetch`), as fetched on 2026-11-21

| what | from | sha256 |
|---|---|---|
| EZGPIB 20121217 (`EZGPIB.zip`; `EZGPIB.exe` inside) | http://www.ulrich-bangert.de/EZGPIB.zip | zip `18ba99b151d4712cddbca18dc62d485c75210794b07c119dbc0b148ef62b4028`, `EZGPIB.exe` `cc3511e7924b427cab85e1cffe5e78770d4e2c15c79739bf4c8b44c1ddb73f61` |
| KE5FX GPIB Toolkit 1.995 (`setup.exe`, Inno Setup) | http://www.ke5fx.com/gpib/setup.exe | `b3de7e991a33031a6f13b614c300b1b9e3d824d16e3663d95f0348f0c41c0358` |
| Windows's Python 3.12.10, embeddable | https://www.python.org/ftp/python/3.12.10/python-3.12.10-embed-amd64.zip | `4acbed6dd1c744b0376e3b1cf57ce906f9dc9e95e68824584c8099a63025a3c3` |
| pyserial 3.5, PyVISA 1.16.2, pyvisa-py 0.8.1, PyMeasure 0.16.0, numpy 1.26.4, pandas 2.2.3 and their dependencies | PyPI, Windows wheels (`pip download --platform win_amd64`) | `build/wine/downloads/winpython/wheels.sha256` |

The AR488 notes' patch of EZGPIB (two bytes: `F6 04 24 10 74 06` → `… 75 06`, and
`24 04 10 0F 95` → `… 0F 94`) is made by `wine_check.py` into a copy in the Wine prefix,
`EZGPIB_ctspatch.exe`; nothing patched leaves `build/`.
