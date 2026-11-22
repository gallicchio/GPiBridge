# GPiBridge handbook: bring-up, use, recovery

For GPiBridge and GPiBridge Lite alike: one firmware image runs both, and tells which
board it is on (`"board"` in `++t status`). Where the Lite differs, it says so.

## 1. Bring-up of a new board

**On Linux, once:** install `tools/60-gpibridge.rules`. It lets `picotool` reach the
adapter without sudo, and stops USB autosuspend from switching the bus off between
programs. The file says how. The serial ports need the `dialout` group.

Do these in order. Each step says what to see and what it rules out. Nothing here needs
an instrument until step 6.

**Before power.** JLCPCB has fitted every part but the GPIB plug. Look at:
- U1's pin 1 dot: the chip is turned 180 degrees, so its dot is at the bottom right,
  by the silk dot;
- L1's white dot, which must sit by the silk dot;
- D1-D3's cathodes, on the left;
- U2 and U3's pin 1, bottom left (silk triangles).

The parts most likely to be fitted the wrong way round are listed in
`mfg/release/PLACEMENT_CHECKS.txt`.

1. **USB current, transceivers off.** Plug into a USB port through a meter or a
   current-limited supply (5 V, 300 mA limit).
   - Blank (no firmware): about 20-40 mA. The RP2354A sits in its ROM bootloader and
     shows up as `RP2350 Boot` (2e8a:000f); `lsusb` shows it.
   - Probe the test points: VBUS on TP1, 3V3 on TP2 (3.25-3.35 V), 1V1 on TP3
     (1.05-1.15 V), 5V on TP4 (0 V: the transceivers are off), GND on TP5.
   - Green BUS LED: off.
2. **Load the firmware.** `picotool load -x firmware/build/gpibridge.uf2`, or copy the
   UF2 onto the `RP2350` drive. Its serial port appears: `python3 tools/gpibridge.py
   list`.
   (For the first boards, `python3 bringup/run.py flash` and `bare` do steps 2 to 4 and
   record what they find: `BRINGUP.md`.)
3. **Its status.** `python3 tools/gpibridge.py status` prints a JSON line with the
   version, `"bus_power":1` and `usb_ready_ms`. The firmware switches the transceivers on
   as soon as the host configures USB.
   - Green BUS LED: on. TP4: 4.7-5.1 V.
   - Current: up to about 270 mA with the drivers active (the datasheets' worst case);
     the typical figure is for this step to measure.
   - Yellow USB LED: steady (it blinks while waiting for the host).
4. **The debug connectors.** A Raspberry Pi Debug Probe, D port on J3 (SWD) and U port on
   J4 (UART, 115200 baud), is the way in when USB is broken (`BRINGUP.md` §5):
   - `openocd -f interface/cmsis-dap.cfg -f target/rp2350.cfg` attaches;
   - the UART prints the firmware's JSON log from its first line, with the start-up
     time (`at_ms`).
5. **The plug.** Push it through the housing's base first (`enclosure/README.md`): the
   base's plate ends up between the plug's flange and the board, and the flange is
   bigger than the opening, so a board whose plug is soldered can never be housed. (A
   board that is to stay bare needs no base: the plug's own standoff sets its height.)
   The D's wide side goes toward the board's top edge, away from the LEDs, under the
   row of holes marked "1". Press the board down until the plug's standoff plate is
   tight against it: the pins' first 0.5 mm is 1.0 mm wide and grips the holes. Its 24
   pins fit the board either way round, and turned round every signal is on the wrong
   contact. So solder two pins first: the one in the hole marked "1", and in the row
   nearer the LEDs the second from the USB-C end (contact 23, ground). Then, with the
   USB unplugged and a meter on beep against GND (TP5, or J1's shell), at the plug's
   face, at the D's USB-C end:
   - the second contact in along the D's narrow side beeps;
   - the second contact in along its wide side does not.

   Turned round, the pin you soldered in the ground hole is contact 2, on the wide side,
   and the readings swap. Then solder the rest, and check that contacts 1-11 and 13-17
   are not shorted to each other or to GND, and that contacts 12 (the cable shield) and
   18-24 read 0 ohms to GND: on the narrow side the seven from the USB-C end, and on the
   wide side the one at the USB-C end.
6. **An instrument.** Plug into an instrument with a known GPIB address (for example
   the bench's HP 33120A at 10). Then `python3 tools/gpibridge.py test 10` prints its
   `*IDN?`, a serial-poll byte and the queries per second, and exits 0.

If step 6 fails:
- `++t status` counts `timeouts` and `no_listener`;
- `++t trace 1` logs every transfer (UART, and the console port if it is on);
- `python3 tools/gpibridge.py capture 10 "*IDN?" idn` records the bus during one query,
  for PulseView (`BRINGUP.md` §3);
- `no_listener` means nothing answered the address: the wrong address, the instrument
  off, the plug turned round (the D only fits one way into the instrument), or the
  transceivers unpowered.

## 2. Use

The adapter is one USB serial port, "GPiBridge GPIB", which speaks the Prologix
GPIB-USB controller's commands (controller mode, manual 6.0 in `datasheets/`). Port
settings (baud rate, flow control) do not matter: it is USB.

| command | does |
|---|---|
| `++addr N [SAD]` | the instrument's address (0-30; SAD 96-126) |
| any other line | sent to the instrument with the `++eos` terminator; EOI on its last byte if `++eoi 1` |
| `++read eoi` | read until the instrument sets EOI (or `++read_tmo_ms` passes with no byte) |
| `++read N`, `++read` | read until byte N, or until the timeout |
| (any read) | GPiBridge only, from 0.4.6: if nothing more from the host is waiting when a read begins, anything the host then sends ends the read, and is carried out. A Prologix has no way out of a read that an instrument keeps feeding without EOI (an HP 5316B addressed to talk). Bare CR or LF don't count; several commands sent in one write get a Prologix's read, whole |
| `++auto 1` | read after every write. As the Prologix manual has it (8.2), `++auto 1` also addresses the instrument to talk, and its answer, if it has one, comes back at once; `++auto 0` addresses it to listen (from 0.6.0) |
| `++spoll [N]`, `++srq` | serial poll; the SRQ line |
| `++clr`, `++trg`, `++loc`, `++llo`, `++ifc` | SDC, GET, GTL, LLO, interface clear |
| `++eos 0-3`, `++eoi 0/1`, `++eot_enable`, `++eot_char` | terminators |
| `++savecfg 0/1` | settings kept in flash (written 2 s after the last change, only if changed) |
| `++ver`, `++help`, `++rst` | |

GPiBridge's own commands:

| command | does |
|---|---|
| `++t status` | JSON: version, board (`GPiBridge rev A`, `GPiBridge Lite rev B`, ...: the firmware reads it from the board, `firmware/BOARD_ID.md`), bus power, who has the bus (`"bus"`: `controller`, `off`, `busy`, `raw`), SRQ, byte and error counters, `usb_ready_ms` (reset to USB configured). From 0.6.0: on rev B, the rails in millivolts (`vbus_mv`, `bus5v_mv`, `v1v1_mv`); with the bus off for a reason, `"refused"` says it |
| `++t info` | JSON: from 0.6.0 the board's revision and ID (`"rev":"B","id":"0.320"`; rev A: `"id":"none"`) and, on rev B, its rails; the serial number, the RP2350's stepping, the temperature sensor's raw count (a reading of the 3.3 V rail), the clock, the watchdog (`wd_load`, `wd_per_ms`: 2,000,000 and 1000 for its 2 s), and why this start happened (`watchdog_reset` 1 after a hang; `boot_reason` 1 timeout, 2 forced) |
| `++t crash` | hang on purpose: the watchdog restarts the board 2 s later, and the third in a row lands in BOOTSEL. The failsafe's test (`bringup/run.py failsafe`) |
| `++t trace 1` | log every transfer (UART, and the console port if it is on) |
| `++t capture start`, `stop`, `status`, `dump` | record the bus; `dump` sends a VCD for PulseView (`BRINGUP.md` §3) |
| `++t console 1` | add a second serial port, "GPiBridge console" (JSON log and commands); saved; the adapter reconnects. `0` removes it. Saved whatever `++savecfg` says, and nothing else with it (from 0.5.0) |
| `++t usbtmc 1`, `2`, `0` | from 0.5.0: add a USB test-and-measurement interface (USBTMC), "As a USB instrument" below; `1` after the serial port, `2` before it; saved the same way; the adapter reconnects. `0` removes it. Alone, it answers the setting |
| `++t compat 1` | for software that insists on a Prologix's exact `++ver`: it answers with the Prologix string. `0`: ours again. From 0.6.1 that is all it does: the serial port shows DSR and DCD (carrier) to the PC always, which Windows shows as CTS, so EZGPIB finds the adapter with nothing set (0.5.0 and 0.6.0 raised them only with `++t compat 1`; `COMPATIBILITY.md`). No program run so far needs it |
| `++t echo text` | answers `text`: an answer of a chosen length, for testing a transport |
| `++t power 0/1/2`, `++t ren 0/1` | off the bus; on it (GPiBridge: the transceivers' 5 V) unless another controller holds ATN, REN or IFC, when it stays off and `++t status` says `"bus":"busy"`; `2`: on it regardless. REN |
| `++t autostart 0` | saved: stay off the bus when plugged in, until `++t power 1` (`1`, the default: take it as soon as USB is configured) |
| `++t identify [s]` | the yellow and red LEDs flash turn about for `s` seconds (30): which of several adapters is this one? `0` stops |
| `++t lines` | the sixteen bus lines as the pins read them now, by name |
| `++t selftest` | with nothing on the GPIB side: the 5 V switch, every receive path, every joint between the RP2354A and the transceivers (the Lite: each line against the others); from rev B the rails too, the 5 V off and on. JSON lines, the last with `"ok"` |
| `++t raw ...` | the lines by hand, for bring-up and fault-finding: `firmware/src/bringup.h` |
| `++t bootsel` | reboot into the ROM bootloader, for a firmware update |

A data line may be any length: past 8192 bytes it is passed to the instrument as it
arrives, EOI on its last byte.

**Two adapters on one bus.** A GPiBridge plugged into a bus that another controller is
already running (a Prologix, an NI board, another GPiBridge) sees its REN or ATN, stays
off the bus and lights its red LED; nothing is driven against the other. Only one
controller can run a bus: unplug the other, or send `++t power 2` to the one that
should have it.

In data lines, CR, LF, ESC and '+' must be escaped with ESC (27). An unescaped '+' is
dropped, as on a Prologix: `tools/gpibridge.py` escapes for you, and so does PyVISA-py's
Prologix driver.

### On each operating system

Nothing to install anywhere: every OS has the drivers built in.

| | Linux | macOS | Windows 10 and 11 |
|---|---|---|---|
| the port | `/dev/ttyACM0`, and `/dev/serial/by-id/usb-GPiBridge_..._GPIB_<serial>-if00` | `/dev/cu.usbmodem<serial>1` | `COMn`, "USB Serial Device" |
| driver | `cdc_acm` (kernel) | built in | `usbser` (built in) |
| to do once | the `dialout` group; `tools/60-gpibridge.rules` for `picotool` and against autosuspend | nothing | nothing |
| firmware update | `tools/gpibridge.py flash`, or `picotool`, or copy the `.uf2` to the `RP2350` drive | the same | the `RP2350` drive, or `picotool` (Windows binds WinUSB to the reset interface by itself) |

### Compared with a Prologix

- **The same.** The "++" command set and its escaping; no baud rate; no DTR needed.
  Programs that open a serial port and speak "++" need only the port's name. What has
  been run (2026-11-21):
  - [lab-instrument-control](https://github.com/QuantumQuasars/lab-instrument-control)
    (`Link(gpib=10, prologix='gpibridge')`), whose GPIB code was written against a
    Prologix: at the bench, on the HP 33120A and the Agilent E3646A;
  - this repository's [`examples/`](examples/), pyserial alone: at the bench;
  - PyVISA 1.16.2 with pyvisa-py 0.8.1 (`PRLGX-ASRL0::/dev/ttyACM0::INTFC`, then
    `GPIB0::10::INSTR`), PyMeasure 0.16.0's `PrologixAdapter`, and prologix-gpib-async
    1.5.0 (through a TCP port, as `ser2net` gives): against firmware 0.5.0 on the
    simulated boards, **not yet at the bench** (`firmware/test/compat_check.py`, which
    `make -C firmware/test` runs). 29 checks on each board, all passing: queries, a
    binary block holding each of the four bytes that must be escaped, serial poll,
    clear, trigger, `++auto 1`, and an address with nothing at it;
  - **EZGPIB and KE5FX's GPIB Toolkit on Windows 10** (2026-11-21): KE5FX's QUERY, TALK
    and 5370.EXE on an HP 3325B and an HP 5370B; EZGPIB, unpatched, found the adapter.
    EZGPIB writes only to a port that shows CTS, a line a standard USB serial port (ours)
    does not have; Windows shows CTS when the device signals DSR, which firmware 0.6.1
    does always. Do not apply the AR488 notes' EZGPIB patch to use a GPiBridge: it makes
    EZGPIB pass a port with CTS by ([`COMPATIBILITY.md`](COMPATIBILITY.md#on-windows-10));
  - **Windows's Python** with pyserial, PyVISA + pyvisa-py and PyMeasure, and this
    repository's tools and examples, on the same instruments: all passed.
- **Different:**
  - **The port's name.** A Prologix is an FTDI chip: `/dev/ttyUSB*` on Linux,
    `/dev/cu.usbserial-*` on macOS. This adapter is a standard USB serial port:
    `/dev/ttyACM*` and `/dev/cu.usbmodem*`. Scripts that hard-code the port name need
    the new one.
  - **The USB IDs**: 1209:0001, not FTDI's 0403:6001. Programs that look for the FTDI
    chip, or talk to it through FTDI's own D2XX library instead of a serial port, will
    not find it.
  - **`++ver`** says "GPiBridge GPIB-USB controller, compatible with version 6.107,
    firmware 0.6.1" (from 0.6.0: programs that read a Prologix's version from it, as
    KE5FX's toolkit does, then know it takes `++auto` and `++read`); with `++t compat 1`,
    "Prologix GPIB-USB Controller version 6.107".
  - **Device mode** (`++mode 0`, `++lon`, `++status`) is not there yet: this firmware
    is a controller.
- **PyVISA-py's settings**: it sets `++read_tmo_ms 50`, too short for an instrument in
  local mode. Send `++read_tmo_ms 500` and raise the interface resource's timeout, as
  for a Prologix:

  ```python
  intf = rm.open_resource('PRLGX-ASRL0::/dev/ttyACM0::INTFC')   # Windows: PRLGX-ASRL0::COM5::INTFC
  intf.write('++read_tmo_ms 500')     # pyvisa-py sets 50 ms and never asks again
  intf.timeout = 30000                # this resource's timeout bounds every transfer (a long upload)
  gen = rm.open_resource('GPIB0::10::INSTR')
  ```

### As a USB instrument (USBTMC), from 0.5.0

`++t usbtmc 1` on the serial port, once (saved; the adapter reconnects), and the adapter
is also a USB test-and-measurement instrument: one instrument, at the interface's own
address (below). Programs written
for a USB instrument then drive the GPIB one, with no "++" in them. **Run on Linux with an
HP 3325B, 5370B and 5316B** (2026-11-21, firmware 0.6.3): the kernel's driver, R&S VISA,
python-usbtmc and pyvisa-py; not yet on Windows or macOS with a VISA (`COMPATIBILITY.md`).

| | Linux | macOS | Windows |
|---|---|---|---|
| what appears | `/dev/usbtmcN` (the kernel's `usbtmc` driver), and to a VISA `USB0::0x1209::0x0001::<serial>::3::INSTR` | to PyVISA (pyvisa-py, libusb) the same resource | to NI-VISA, Keysight's or R&S's VISA the same resource. **Without a VISA installed: a device without a driver**, which is why the interface is off unless asked for |
| to do once | `tools/60-gpibridge.rules` (from 0.5.0 it covers `/dev/usbtmcN`) | `++t usbtmc 2` (below) | install a VISA |

```python
# Linux, nothing to install: the instrument as a file
f = open('/dev/usbtmc0', 'r+b', buffering=0)
f.write(b'++addr 10\n')          # a line for the adapter itself: which instrument
f.write(b'*IDN?\n')              # this goes to the instrument, EOI on its last byte
print(f.read(4096))              # its answer, to EOI

# PyVISA (any system), after ++t usbtmc 2 for pyvisa-py's own USB backend
inst = pyvisa.ResourceManager('@py').open_resource('USB0::0x1209::0x0001::<serial>::0::INSTR')
inst.write('++addr 10')
print(inst.query('*IDN?'))
```

- **The address** is the interface's own, one instrument at a time: at the start the
  saved `++addr`, then whatever `++addr` sets when it comes in through this interface
  (`++t status` shows it as `usbtmc_addr`). A program on the serial port changing its
  `++addr` does not move a VISA program's instrument (until 0.6.0 the two shared one).
  To change the address the interface starts with, save it as `++addr` on the serial port.
  A message that begins `++` is not for the instrument: the adapter carries it out as if
  typed on the serial port, and its answer is the next message read. So `++addr 12`,
  `++ver` and `++t status` work from a VISA with no other port open. (Other settings
  sent that way are the serial port's too: `++eos`, `++read_tmo_ms`, ...)
- **Old instruments** (before IEEE 488.2) want a line feed at the end of each command:
  over USBTMC the adapter sends the program's message as it is, EOI on its last byte, and
  an HP 5316B ignored `FN1` without one. Set the VISA's write termination (`\n`); the
  serial port's `++eos` adds it there. Many of them also end their answers with a line
  feed and no EOI (the 5370B, the 5316B): set the read termination (`\n`), which a VISA
  sends as USBTMC's TermChar. From 0.6.3 the TermChar ends the message, as GPIB's EOS
  byte does, so hosts that read until the message's end (python-usbtmc) stop there too.
  pyvisa-py never sends a TermChar: with it, an instrument that talks without stopping
  (a 5316B) never ends a read.
- **A device clear** (`viClear`, and python-usbtmc at every open) is a Selected Device
  Clear on the bus: an HP 3325B then presets itself, to 1 kHz at 1 mVpp.
- **Both ports at once.** A USBTMC read still waiting for its first byte is given up when
  the serial port uses the bus (its host may have timed out and gone: it would otherwise
  take the serial port's answer), and answered with an empty message when the bus goes
  off. The instrument's SRQ is polled for USBTMC only once a program uses the instrument
  through it, and not while the serial port has asked `++srq` or `++spoll` in the last
  10 s. A status byte (`viReadSTB`) comes on the interrupt endpoint, as USB488 has it.
- **Two layouts.** `++t usbtmc 1` puts the interface after the serial port, which stays
  interface 0 where every program expects it. `++t usbtmc 2` puts it first, as interface
  0, because some host software looks nowhere else: pyvisa-py's USB backend (0.8.1)
  does, and with layout 1 it fails and unbinds the serial port's driver while trying
  (replug). With layout 2 the serial port is `...-if01` on Linux and probably a new
  `COMn` on Windows. Linux's driver and python-usbtmc take either.
- **Messages.** What the host sends goes to the instrument as it is, EOI on the last byte
  of a message; nothing is appended and nothing needs escaping. An answer is read to EOI,
  or to the host's termination character if it set one.
- **Waiting.** A read with no answer yet stays open for as long as the host waits: the
  host's timeout decides, as with any USB instrument, so a slow measurement needs only
  that raised. Once an answer has begun, `++read_tmo_ms` without another byte ends it:
  an instrument that sends no EOI (the HP 5370B) answers too, half a second late, or at
  once if the host sets its termination character to line feed. With the bus off, or
  nobody at all on it, a read is answered at once with an empty message.
- **Clear, trigger, status, local.** The host's device clear is a Selected Device Clear;
  its trigger is a Group Execute Trigger; reading the status byte is a serial poll; REN,
  go to local and local lockout are what they say.
- **Service requests.** Once the host has used the interface, an SRQ is answered by the
  adapter itself: it polls the instrument (which takes the request away) and passes the
  status byte to the host as a USB488 service request, and again to its next read of the
  status byte. A `++spoll` on the serial port at that moment would find the request gone.
- **Both at once.** The serial port goes on working beside it. While either is in the
  middle of a message to the instrument, the other waits (10 s at most).
- **If the interface stops the adapter from connecting at all**, it comes back without
  it by itself after 8 s (`++t status`: `"usbtmc":"fallback"`), and with it again at the
  next plug-in. `++t usbtmc 0` takes it away for good.

`python3 tools/usbtmc_check.py` checks all of this on Linux through `/dev/usbtmcN`;
without `--address` nothing it sends reaches the bus.

### Firmware updates and Prologix programs

Updates use their own USB interface (Raspberry Pi's reset interface) or `++t bootsel`;
no Prologix program sends either. During an update the serial port disappears, and the
`RP2350` drive appears in its place. Then the adapter comes back with the same USB serial
number, so the same `COMn` on Windows and the same `/dev/serial/by-id/` name on Linux.
Settings saved with `++savecfg` survive updates.

## 3. Firmware updates and recovery

- **Normal update**: `python3 tools/gpibridge.py flash firmware/build/gpibridge.uf2`. It
  asks the firmware for BOOTSEL (`++t bootsel`), then runs `picotool load -x`. Or use
  `picotool reboot -f -u --vid 0x1209 --pid 0x0001` then `picotool load -x FILE`: the reset
  interface does it. picotool looks only for Raspberry Pi's USB IDs unless given ours, and
  with several boards plugged in it needs one named (`--ser SERIAL`). `-a` in place of `-u`
  reboots into the firmware (honoured from 0.4.6).
- **Firmware that crashes or hangs**: after three watchdog timeouts in a row, it reboots
  into BOOTSEL by itself. Load a good image. (Deliberate reboots, `++rst` or
  `++t console`, do not count.)
- **Firmware that runs but whose USB is broken**: load a new image over SWD (the Debug
  Probe on J3 works whatever the firmware does), or send `bootsel` on the console.
- **Nothing else works**: hold BOOT (a paperclip through the lid's small hole) while
  plugging in USB. The ROM bootloader always starts.

## 4. LEDs

| LED | colour | means |
|---|---|---|
| USB | yellow | blinking: waiting for the host; steady: configured; brief off: traffic |
| BUS | green | on the bus: on GPiBridge the transceivers have 5 V (lit by the switched supply itself); on the Lite the firmware lights it at the same moments |
| ERR | red | a bus error (timeout, no listener) in the last second; steady: the firmware cannot tell which board it is on (R21), or (rev B) the transceivers' 5 V did not come up or went, so it stays off the bus |

## 5. GPiBridge Lite

- **Bring-up** is section 1, less what the Lite does not have: no TP4 (5 V), no U2 or U3
  to inspect, and its current in step 3 stays near the 20-40 mA of step 1. In step 3,
  `++t status` must say `"board":"GPiBridge Lite rev A"` (rev B: `rev B`): the firmware
  read R21 (1 k from DC to ground). If it says `unknown (R21 not read)`, R21 is missing
  or open, and the firmware stays off the bus (before 0.4.5 it took such a board for
  GPiBridge and drove the transceiver controls instead of the bus): stop and look.
- **One instrument**, or up to three on a short cable: the RP2354A's pins sink 12 mA
  through 100 R each, against the 48 mA of IEEE 488.1's drivers (`DESIGN_NOTES.md` §7).
  For a full bus, use GPiBridge.
- **The plug** goes in as on GPiBridge, and the housing is the same, with the lid
  engraved "GPiBridge Lite".

## 6. Left plugged in with the USB unplugged

It is fine for either board on a working instrument; `DESIGN_NOTES.md` §8 has the
numbers. GPiBridge's transceivers do not load the bus while unpowered. The Lite's
RP2350 pins tolerate a standard bus's 3.4 V while unpowered (up to 3.63 V), and draw
almost nothing. A Prologix or UsbGpib left the same way is powered through its bus
pins and may sit half-awake; unplug those, or give them their USB, when other devices on
the bus are working.
