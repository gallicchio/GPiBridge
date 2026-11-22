# GPiBridge firmware

Version 0.6.3, for every GPiBridge and GPiBridge Lite, rev A, rev B and the boards to
come: one image runs them all, and decides at every start which it is on
(`BOARD_ID.md`, the contract every board keeps). C on the
Pico SDK 2.1.1 and TinyUSB. It builds and passes its host tests, and the bring-up's
steps and lab-instrument-control's HP 33120A driver run against it on a simulated board
(`test/sim_board`). Since 2026-11-16 it has run on rev A's three boards, and driven the
six instruments in `../README.md`. 0.5.0 (2026-11-20) adds the USBTMC interface, which
has run on board A1 with the bus off and not yet with an instrument
(`../COMPATIBILITY.md`). 0.6.0 (2026-11-21) reads rev B's ID and rails, and checks
rev B's transceiver supply before it drives them; on rev A it does what 0.5.0 did. 0.6.1
(2026-11-21) shows DSR and DCD on the serial port always, which Windows shows as CTS, so
EZGPIB finds the adapter with nothing set (`../COMPATIBILITY.md`, "On Windows 10").
0.6.2 and 0.6.3 (the same night) fix USBTMC's SRQ and its TermChar, found with instruments
(`../COMPATIBILITY.md`, "USBTMC with instruments").
`test/sim_board` does not run `main.c` or `usbtmc_usb.c` (USB, flash, watchdog): the two
bugs A1 found on its first morning were both there (`../bringup/REVB.md` 2.8, 2.9), and
so were the two things USBTMC's hosts taught (2.16).

**Which board.** `hal_init()` reads DC (GPIO19) once, before it drives anything. R21
holds it high on GPiBridge (10 k to 3.3 V) and low on the Lite (1 k to ground). From
rev B a divider on GP29 says the revision (`board_id.c`; rev A has nothing there, and
the pin follows the pad's own pull), and GP26-28 carry the board's rails, which
`++t status`, `++t info` and `++t selftest` report (`vbus_mv`, `bus5v_mv`, `v1v1_mv`).
A board whose GP29 value this image does not know runs as the board R21 names and says
`rev ?`; a board whose R21 is missing, or contradicted by a known GP29, stays off the
bus. On rev B GPiBridge the firmware also waits for the transceivers' 5 V before it
drives them, and lets go at once if it goes (`BOARD_ID.md`). On
GPiBridge the pin layer drives the transceivers' terminal pins and their TE, DC and PE;
on the Lite it drives the bus itself, open-drain: a line is asserted by enabling the
pin's output, whose value the pad holds low (OUTOVER), and released by making it an
input. `++ver`, `++t status` (`"board"`), the console's boot line and the USB product
string ("GPiBridge Lite USB-GPIB") say which. The serial port's name is the same on
both, so programs find either.

## Build, test, flash

```sh
./fetch_sdk.sh                             # once: the pinned Pico SDK into external/
cmake -S . -B build && cmake --build build -j
make -C test                               # the host tests, no hardware needed
python3 ../tools/gpibridge.py flash build/gpibridge.uf2
python3 ../bringup/run.py build            # all three, into build-<this computer's name>/
```

On a PC whose `PATH` puts another vendor's old CMake or `arm-none-eabi-gcc` first (a
Vitis install does), `bringup/run.py build` puts `/usr/bin` in front and passes
`-DPICO_TOOLCHAIN_PATH=/usr`.

- **Needs:** CMake and `arm-none-eabi-gcc` (tested with 10.3 and 14.2). The SDK builds
  `picotool` itself, in `build/_deps/picotool/`, unless one is installed.
- **A blank board** starts in the RP2354A's ROM bootloader. `picotool load -x
  build/gpibridge.uf2` loads it, or copy the `.uf2` onto the `RP2350` drive.
- **Linux:** `../tools/60-gpibridge.rules` gives `picotool` access without sudo.

## What the computer sees

One USB device, 1209:0001 (pid.codes' test PID until it has its own), asking for
300 mA. By default it is one serial port, as a Prologix is:

| interface | name | what |
|---|---|---|
| CDC 0 | GPiBridge GPIB | the Prologix "++" controller: `../HANDBOOK.md` §2 |
| vendor | Reset | Raspberry Pi's reset interface: `picotool reboot -f -u --vid 0x1209 --pid 0x0001` (`-a`: back into the firmware, from 0.4.6) |

- **`++t console 1`** adds a second serial port, "GPiBridge console". It carries JSON
  lines out, and takes `status`, `power on`, `power off`, `reboot` and `bootsel` in. The
  setting is saved, and the adapter reconnects with the new set of interfaces.
- **`++t usbtmc 1`** adds a USB test-and-measurement interface (USBTMC, USB488),
  "GPiBridge USBTMC", after the others (interface 3, or 5 with the console), the same
  way; **`++t usbtmc 2`** puts it first, as interface 0, for host software that looks
  nowhere else, and the serial port is then interface 1. It is the instrument at
  `++addr`, as a VISA or Linux's `usbtmc` driver sees a USB instrument:
  `../HANDBOOK.md` §2, `../COMPATIBILITY.md`.
- **The UART** (J4, 115200 baud) always carries the same JSON lines, from the first one.
- **The USB serial number** is the RP2354A's unique ID.
- **Windows** binds its built-in drivers by itself: usbser to the serial ports, and
  WinUSB to the reset interface, through Microsoft OS 2.0 descriptors. So `picotool`
  works there with nothing installed.
- **Opening the console port at 1200 baud** reboots into BOOTSEL (the Arduino habit).

## The files

| file | what |
|---|---|
| `src/main.c` | USB callbacks, the console, settings in flash, LEDs, the failsafes, `++t info` |
| `src/bringup.c` | the board as sixteen wires: `++t raw`, `++t lines`, `++t selftest` (`bringup.h` says what each does) |
| `src/capture.c`, `src/capture_rp2350.c` | the bus capture: core 1 records every change of the 16 bus lines and the direction pins (83 ns timestamps); `capture.c` writes it as a VCD |
| `src/prologix.c` | the "++" command set, escaping, the read and write loops |
| `src/usbtmc.c` | USBTMC and USB488 over `gpib.c`: messages out and in, TermChar, clear, trigger, the status byte, SRQ, and "++" lines for the adapter itself. No USB stack in it (`usbtmc.h` says how it is fed), so the host tests run it |
| `src/usbtmc_usb.c` | that on TinyUSB: the interface's endpoints and control requests, as a class driver of our own |
| `src/gpib.c` | IEEE-488.1: source and acceptor handshakes, addressing, IFC, REN, serial poll; every wait has a timeout |
| `src/gpib_hal.h` | the bus as the engine sees it: lines asserted or released, whatever the wire's polarity |
| `src/hal_rp2350.c` | that interface on the board: GPIOs, transceiver directions, the 5 V switch |
| `src/board_pins.h` | which GPIO is which. **Generated** from `../gen/pins.py` by `../gen/firmware_pins.py`: edit those |
| `src/usb_descriptors.c`, `src/tusb_config.h` | the USB device: one or two serial ports, the reset interface, the USBTMC interface, the Microsoft OS 2.0 descriptors |
| `boards/gpibridge.h` | the board for the SDK: RP2354A (RP2350A with 2 MB flash in the package), UART0 on GPIO16/17 |
| `test/` | the host tests, the simulated instrument, the wire model, and `sim_board` |

## The rules the code keeps

- **Nothing on the bus until it is safe.** The transceivers stay unpowered until
  every pin is released and USB is configured. On unmount or suspend the firmware
  unwinds in reverse and powers them off.
- **No wire has two drivers.** When a transceiver changes direction, the pins that
  become its outputs are released first, and the pins that become its inputs are
  driven after (`hal_rp2350.c`).
- **It looks before it takes a bus.** Powered up as a listening device, it reads ATN,
  REN and IFC for a millisecond. If another controller holds one, it powers down again
  having asserted nothing, and says `"bus":"busy"`; `++t power 2` overrides.
- **The pull-ups come before the 5 V and stay until it has gone**, so the SN75161B,
  which as a listening device transmits NRFD, NDAC and SRQ, never sees a low terminal
  pin while it has power.
- **Every wait ends.** A handshake wait gives up after `++read_tmo_ms` when reading
  (500 ms by default) and after 10 s when writing (NI-488.2's default; 1 s until 0.4.3).
  It counts the timeout and leaves the bus idle. A 2 s watchdog catches anything else.
  (A USBTMC read that waits for an answer's first byte is not in a wait: it looks once
  each turn of the main loop, for as long as the host keeps the request open.)
- **Never stuck in a bad image.** Three watchdog timeouts in a row restart in the ROM
  bootloader. A run of 10 s clears the count. Only a timeout counts
  (`watchdog_enable_caused_reboot()`): on the RP2350 `watchdog_caused_reboot()` is also true
  after a deliberate reboot, and three of those sent A1 to BOOTSEL on its first day.
  `++t crash` tests it; `bringup/run.py failsafe` runs the test. From 0.5.0 the watchdog
  starts before USB does, so a start that hangs in there is caught too.
- **Never out of reach over USB.** With the USBTMC interface on, a start that the host
  has not configured after 8 s is followed by one without it (a watchdog scratch register
  carries the word; `++t status` then says `"usbtmc":"fallback"`). `++t usbtmc fault`
  tests it: one start with an interface the firmware refuses, as a descriptor mistake
  would. On A1 the board was back 9.1 s later, in either layout.
- **One front end on the bus at a time.** The serial port's "++" layer and USBTMC both
  run from the main loop, one after the other. While either is in the middle of a message
  (the instrument addressed, more to come) the other's input waits in its USB buffer; a
  message that stops half-way for 10 s is given up. A USBTMC read that only waits lets go
  for the serial port and takes the talker up again.
- **Core 1 starts at boot**, asleep, so that `flash_safe_execute()` can lock it out:
  without that the SDK refuses every settings write (`PICO_ERROR_NOT_PERMITTED`), and until
  0.4.1 a setting was saved only after a capture had started core 1. `++t status` counts
  refusals as `settings_errors`.
- **RP2350-E9.** While the transceivers are off, the bus pins rest on the pads'
  pull-downs with their input buffers off, the datasheet's workaround.
- **The Lite never drives a line high.** Its bus pins' output value is forced low in the
  pad, so the only thing software can do to a line is pull it low or let it go. Off the
  bus (USB unconfigured or suspended) every bus pin is an input with no pull and no
  input buffer, and the BUS LED is off; it lets go of the bus before it turns the LED off.
- **Core 1 only records.** It sleeps until `++t capture start`, then spins from RAM. It
  has called `flash_safe_execute_core_init()`, so settings writes pause it rather than
  crash it.

## The tests (`make -C test`)

- **`test_prologix`** (96 checks): what a host program types on the GPIB port, through
  `prologix.c` and `gpib.c`, against `sim_bus.c`. That is a simulated HP 33120A at
  address 10, doing both handshakes, `*IDN?`, `VOLT?`, `ECHO?`, SDC, GET, GTL and serial
  poll. It covers:
  - `++addr` with secondary addresses;
  - `++read eoi|n`, `++auto`, escaping, `++eot_*`, `++eos`, `++savecfg`;
  - `++spoll`, `++clr`, `++trg`, `++loc`;
  - a read timeout and an absent instrument;
  - `++t compat` and `++t console`;
  - `++ver` on each board;
  - a 30,000-byte line, streamed, EOI on its end; a binary block holding LF, CR, ESC
    and '+';
  - the 33120A's own commands as lab-instrument-control sends them (the simulated one
    answers APPLy, its limits and its error queue);
  - SRQ and the poll that releases it;
  - another controller on the bus: it stands back, and `++t power 2`;
  - `++t info`, `identify`, `autostart`, `lines`, `raw`, `selftest`.
- **`test_usbtmc`** (280 checks): `usbtmc.c` and `gpib.c` against the same simulated
  instrument, the test playing the USB host: it cuts messages into Bulk-OUT packets with
  their headers, asks for answers, takes the Bulk-IN transfers apart and sends the class
  requests. It covers:
  - a message of several packets, one in two transfers (EOI only at its end), a binary
    block of every byte value, an answer in pieces (the bus held between them);
  - TermChar; an instrument without EOI; one that answers 3 s late (no timeout counted);
  - nobody at the address, an abort of Bulk-IN and of Bulk-OUT, a new message that ends
    a waiting read, an abort that arrives in the middle of a read;
  - the status byte by serial poll, and the last one read when a poll would cut a message;
  - SRQ: polled, passed on, kept for the next READ_STATUS_BYTE; somebody else's SRQ;
  - trigger, clear, REN, go to local, local lockout, the capabilities;
  - the bus off: an empty answer at once, nothing hangs;
  - "++" lines for the adapter, a '+' that is the instrument's, headers that make no sense,
    a USB reset in the middle of a message.

  Then it runs all of it four more times, each with a mistake built into `usbtmc.c` on
  purpose (no EOI on a message's end; the wrong tag on an answer; an answer's end never
  said; a service request not passed on), and each must be caught.
- **`test_wire`**: the board's real pin layer too (`hal_rp2350.c`, with the SDK's GPIO
  calls stubbed in `test/stubs/`). The other end is a model of the SN75160B and SN75161B
  from their datasheets' function tables, with the board's pull resistors. After every
  pin change it checks two things:
  - the RP2354A and a transceiver never drive the same wire;
  - nothing is driven high into the unpowered transceivers.

  It also sends every byte value through the nibble-swapped data pins and back. Four
  planted bugs were each caught; `../DESIGN_NOTES.md` §2.3 lists them. Since 0.4.0 it
  also checks, under the same two rules:
  - with the bus off, no transfer moves a pin (a serial poll used to);
  - with another controller holding REN, ATN or IFC, the board asserts nothing and
    stays off;
  - each `++t raw` role: every line it drives reaches the bus alone, and every line it
    reads comes back alone, on either pad pull;
  - `++t selftest` passes a good board and fails each planted fault: no 5 V, a 5 V
    switch stuck on, an open joint on DAV, DIO8, SRQ or NRFD, and on the Lite two
    lines bridged.

  The model of the wires is `wire_model.c`, shared with `sim_board`.

  `test_wire lite` runs the same against GPiBridge Lite: the pins on a wired-OR bus,
  R21 pulling DC down. After every pin change it checks that no bus pin drives its line
  high, that no bus pin's output is on without the pad's low override, and that nothing
  is asserted while the firmware is off the bus. Its first run caught the BUS LED going
  off a moment before NRFD and NDAC were released.
- **`sigrok_check.py`**: `test_wire` records the bus during `*IDN?` and the byte-value
  exchanges, both as the plug sees it and as the board's own capture sees it, through
  `capture.c`'s VCD writer. sigrok's IEEE-488 decoder, an independent implementation,
  must read back exactly the bytes that were sent: 12 of 12 recordings do, six for each
  board. It needs
  `sigrok-cli` (`apt install sigrok-cli`, or `$SIGROK_CLI`), and says "skipped" without
  it.

- **`compat_check.py`**: other people's Prologix libraries (PyVISA with pyvisa-py,
  PyMeasure, prologix-gpib-async) drive `sim_board` with nothing of ours in between: 29
  checks on each board. `make compat-venv` once puts the libraries in `test/.venv`;
  without them it says SKIPPED.

- **`sim_board`**: not a test but a board that is not there. The same sources behind a
  pseudo-terminal, with the wire model below them, so that anything that talks to an
  adapter can be run against the firmware: `tools/gpibridge.py --port`, the bring-up's
  steps (`pytest ../bringup`), lab-instrument-control's `Link(gpib=10, prologix=PORT)`.
  Several of them share one simulated cable (`--bus FILE --slot N`), one may carry the
  simulated 33120A (`--instrument`), and each can have a fault planted (`--fault
  open=DAV`, `short=DIO1,DIO2`, `no5v`, `stuck5v`, `turned`). It counts every moment
  two drivers oppose each other on a line.

The C tests run under AddressSanitizer and UBSan. Add a test before changing the
protocol or the pin layer.

## Not yet

- **A PIO engine.** The pins were chosen for it: DIO1-8 and EOI on GPIO0-8, NRFD and
  NDAC adjacent.
- **Device mode** (`++mode 0`, `++lon`, `++status`): being an instrument, not the
  controller.
- **USBTMC with an instrument, and with a vendor's VISA.** 0.5.0's interface has run with
  the bus off only, and on Linux only (`../COMPATIBILITY.md` has the plan). Not written:
  more than one address at a time; vendor-specific messages.
- **A/B images** with "try before you buy".
- **The plan's longer console command list** (`../PLAN.md` §3).
