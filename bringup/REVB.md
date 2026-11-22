# Rev B: what to change, and what is still open

Started 2026-11-15, the evening the bring-up was prepared, before any rev A board had
power. This is the one list to add to: anything found on the bench, in the firmware or
in the documents that rev B of either board should change, and every question a
measurement has not yet answered. `DESIGN_NOTES.md` section 6 has the older rev B
thoughts; they are folded in at the end so nothing has to be chased.

Each entry says how it was **found**, **what** is wrong, the **change**, and its
**state**. Hardware changes wait for rev B and are applied together. Firmware changes
need no board: they are made as they are found and listed in section 2.

## 1. Changes for rev B, hardware

### 1.1 The test points are bare pads
- **Found:** writing stage 1b of `BRINGUP.md`, 2026-11-15.
- **What:** TP1 (VBUS), TP2 (+3V3), TP3 (+1V1), TP4 (+5V_GPIB) and TP5 (GND) are 1 mm
  pads. Nothing clips to them, and TP5 is 2.4 mm from TP4, so a scope's ground lead has
  no place of its own: it goes on the USB-C socket's shell. Jason's rule since
  2026-11-07 (OWLternating Current's bench) is that every test point is a jack.
- **Change:** an MMCX jack on each rail (U.FL where MMCX will not fit), each with its
  own ground, named in silk, left unpopulated in a production run. The board has room
  along its bottom edge, left of the LEDs, once BOOT moves up.
- **State:** rev B. Rev A works round it: one probe held on each pad until the scope
  beeps (`run.py rails`). On A1 (2026-11-18) the ground clip would not stay on J1's
  shell either; a hand meter read the four rails (`run.py meter`), and a probe held on
  TP3 alone gave the ripple.

### 1.2 The board cannot measure itself
- **Found:** the same evening: `bare` can check everything on a board except its rails
  and its current, which need a hand.
- **What:** GP26 to GP29, the RP2354A's four ADC inputs, are unconnected ("walled in by
  the decoupling capacitors' copper", `gen/pins.py`). Rev A's only reading of a supply
  is the temperature sensor against the 3.3 V rail, good to about 5 %.
- **Change:** VBUS and +5V_GPIB each through a 2:1 divider (100 k / 100 k, 10 nF) to an
  ADC pin, and +1V1 direct to a third; `++t info` then gives the three in millivolts on
  every board, for ever, with no probe. A 50 mΩ shunt in the +5V_GPIB feed with its two
  ends on the dividers would give the transceivers' current as well. This is the lesson
  of CostasLink's 192 mΩ input path (`CLAUDE_PCB.md` section 9: "DC levels too").
- **State:** rev B. Needs the RP2354A's left side replanned: the capacitors' copper is
  what walls the pins in.

### 1.3 Nothing stops the plug going in turned round
- **Found:** Response 1; simulated 2026-11-15 (`sim_board --fault turned`).
- **What:** the 2 x 12 grid is symmetric. Turned, the board's ground pads sit on DIO1-4,
  EOI, DAV, NRFD and DIO5, and hold them low; DIO5's pad sits on the shield.
- **Change:** none found for the footprint (the connector is what is symmetric). Rev B
  could add a 1 mm witness hole in the board beside contact 1 that the plug's moulded
  "1" shows through, if NorComp's moulding allows; to be looked at with a real plug.
- **State:** open. Rev A: the meter check after two pins (`BRINGUP.md` stage 2), and
  the two-board walk names it (`run.py pair`). The check first read "contact 24 at the
  plug's face, where the numbers are moulded", but nobody had seen numbers on NorComp's
  plug. Since 2026-11-18 it needs none: tack contacts 1 and 23, then at the D's USB-C
  end the second contact in on the narrow side beeps to ground and the second on the
  wide side does not; turned round, the two swap. (Contact 24 would not do: its hole's
  partner when turned is contact 12's, also ground.)

### 1.6 The housing's base cannot be fitted after the plug is soldered
- **Found:** 2026-11-18, Jason asking why stage 2 needed a printed base.
- **What:** the base's plate lies between the plug's flange and the board, and the
  flange (54.7 x 15.3 mm) is bigger than the plate's opening (33.3 x 14.9 mm). The plug
  sets its own height (flange 3.50 mm above its standoff, the plate's thickness), so the
  base is not needed as a jig; but a board soldered bare can never be housed, and
  soldering waits for a print.
- **Change:** a base in two halves, split across the opening and joined by the lid's
  screws, would go on afterwards. To be weighed against the plate's strength (it
  carries the pull when the adapter is unplugged).
- **State:** rev B idea. Rev A: a board meant for a housing waits for a printed base;
  one kept bare as the bench board (A1, if Jason chooses) can be soldered now.

### 1.4 A second controller cannot be seen by the SN75161B while it is one itself
- **Found:** simulation, 2026-11-15: two boards on one cable, both started by USB, drove
  IFC against each other.
- **What:** as a controller (DC low) the SN75161B transmits ATN, REN and IFC and cannot
  read them back. The firmware now looks while it is still a device, before it takes
  the bus (section 2.4), which covers every case but two controllers starting in the
  same millisecond.
- **Change:** the SN75162B (a separate SC pin: REN and IFC on their own) if it returns
  to stock; it is 22 pins against 20, so a new footprint. Already in `DESIGN_NOTES.md`
  section 6.
- **State:** rev B, if the part exists then.

### 1.5 Carried over, already settled in the generators
- **The USB-C's place in JLCPCB's file** (Response 7): the JLCPCB CPL now carries their
  drawing's 1.572 mm offset. Rev A's boards were moved by hand in the preview: look at
  J1 on each (`BRINGUP.md` stage 0).
- **L1** (Response 11): rev A carries TDK's unpolarised VLS201612HBX-3R3M-1, not the
  Abracon AOTA of the design. On A1 it does not matter: +1V1's ripple is 2.5 mV rms,
  the same with the transceivers on or off (section 3).
- **The housing's screws** are M2 x 8, not M2 x 10 (Response 9).

### 1.7 Holes for captive lock screws, through the board and the housing
- **Asked:** Jason, 2026-11-19: holes all the way through, on the plug's flange holes,
  so that a captive screw with a hand-tightened head can hold the adapter to the
  instrument. Rev A decided against it (`DESIGN_NOTES.md` §2.6, `PLAN.md`): this
  reverses that.
- **Where they fall:** the flange's holes are 46.70 mm apart, on the plug's axis: board
  (8.65, 17.5) and (55.35, 17.5).
  - **Left**, in the USB and supply corner: R4's centre 0.6 mm away, C1 1.7, R3 2.2;
    USB D+ and D- run 1.75-3.25 mm below it on F.Cu, the 5 V fan-out 3 mm left, and
    LED_ERR, LED_USB, TE_DATA and TE_CTRL cross it on In2.
  - **Right**, in the debug corner: R12 1.7 mm, J4 (the UART connector) 2.2, R11 2.7,
    and the UART's vias and tracks.
  - Clearing a circle of about 3 mm radius round each moves those parts and re-routes
    those tracks; J4 (and its opening in the lid) moves the most. The board may need to
    grow along x; the housing (62.6 mm) with it.
- **The screw may not fit the plug's flange as it is.** NorComp's flange holes are
  3.2 mm (its panel cutout calls 0.120"), which passes #4-40. GPIB lock screws are
  usually M3.5 x 0.6 (black, metric) or 6-32 on older instruments, both about 3.5 mm,
  but L-com's right-angle receptacle CIB24SRA has 4-40 screwlocks: the thread varies by
  maker. Measure the studs on the lab's instruments first. A plug sold with GPIB screws
  (some vertical PCB plugs come with black captive screws) would settle it; the standoff
  height (3.50 mm) and the 24-pin pattern must stay as they are, or the generators
  change with it.
- **The stack a screw passes through:** the lid (its top), the board, the base's 3.5 mm
  plate, the flange, into the instrument's lock stud. Captive in the lid (a shoulder
  under the head, or an e-clip), with a knurled head the hand turns. The board's holes
  unplated, with a copper keep-out, so the screw does not tie the instrument's chassis to
  the circuit's ground; clearance 3.8-4.0 mm.
- **For the housing:** `enclosure/build.py` gets the two holes through both parts, and
  its 3D check gets the screw.
- **State:** rev B, asked for.
- **Rev B as drawn (2026-11-21, `REVB_SIZE.md`):** the board lies between the screws (no
  holes in it), and the housing (`enclosure/housing_b.py`) carries M3.5 x 0.6 x 12 mm
  lock screws with knurled heads, sunk in notches at its ends, held in by a narrow ring
  in each bore; it bears on the flange's ends. NorComp's 3.2 mm flange holes must be
  opened to about 3.7 mm for them (the housing's check reports the steel in the way).
  Still to do: measure the lab's instruments' studs; choose the screw.

### 1.9 The housing does not fit beside the 33120A's power plug
- **Found:** Jason, 2026-11-19: housed, the adapter was just too big to go in with the
  generator's power cord plugged in. "On the scale of the backs of these instruments,
  it's pretty big": rev A lies along the panel, 62.6 x 28.2 mm in the housing, against
  the plug flange's 54.7 x 15.3 mm, so it covers about 6.5 mm above and below the
  flange and 4 mm past each end, where instruments put other connectors.
- **What others do** (Jason's photos):
  - Prologix, NI GPIB-USB-HS/HS+, Keysight 82357B, ines, XyphroLabs GPIBee: a body that
    sticks straight out from the panel, about a cable hood's size across, with captive
    thumbscrews; several carry a stacking receptacle on the back.
  - XyphroLabs UsbGpib V2: along the panel, like rev A, but barely taller than the
    flange (no transceivers, like the Lite).
  - Galvant's GPIBUSB (OSHW, 2013): a bare board on a right-angle PCB-mount plug,
    sticking straight out.
- **Options:**
  1. **Straight out, on a right-angle PCB-mount plug** (they exist: Amphenol 57-series
     style; female ones are common, male ones rarer). The board sticks out from the
     panel; across, it need be no bigger than a GPIB cable's hood, so it fits wherever
     a cable fits. Thumbscrews sit in the hood's ears, where cables have them, clear of
     the board (1.7 then needs no rerouting). More board area. It sticks out 50-60 mm.
  2. **Straight out, a solder-cup plug straddling the board's edge** (the two rows of
     cups either side of it): probably how hood-style adapters are built; to be seen by
     opening the bench Prologix.
  3. **Along the panel, slimmer:** the Lite could come close to the flange's height (as
     UsbGpib V2 does); GPiBridge's two SOIC-20W transceivers make that hard. It would
     still not fit everywhere.
  4. **Rev A as it is, with a spacer:** a short GPIB cable (its plug stacks), or
     Keysight's 10834A, a GPIB-to-GPIB adapter that brings the connector out about
     2.3 cm from the panel.
- **The parts compared (DigiKey, 2026-11-19):**
  - NorComp 111-024-113L001, rev A's: a **plug** (male), vertical, through-hole; $7.31
    each, $5.83 at 25; unthreaded flange.
  - L-com CIB24SRA: right-angle, through-hole, but a **receptacle** (female), the
    instrument's own side: it cannot plug into an instrument, only take a cable.
    $26.68, $21.25 at 25; 4-40 screwlocks.
  - Right-angle **plugs** (male) for a PCB: offered by Chinese makers, not found on
    DigiKey, LCSC or AliExpress (2026-11-19). Dongguan Fuyconn Electronics (fuyconn.com;
    MOQ 10, 7-10 days, price on request): FUY57142 (male, right-angle PCB, "big hole",
    rivet board lock), FUY57109A (right-angle PCB, bail locks), FUY57018C-24P (male,
    black screws; its page says both vertical and right-angle). None gives a drawing,
    the row spacing or the screw thread: ask, and get samples before designing.
  - Spacers: L-com's GPIB extenders are $50-120, Keysight's 10834A similar: they defeat
    the point of a cheap adapter.
- **Not a drop-in on rev A's boards:** a right-angle plug's pins leave its body at the
  board's edge, in another pattern, and the board then stands out from the panel. It
  would be a third build variant from the same generators (as the Lite is: `if BI...`
  branches in placement and routing), with the same schematic, parts and firmware, so
  "some flat, some at 90 degrees" is a rev B option, not a rev A rework.
- **To find out before choosing:** whether a GPIB cable plugs into that 33120A with its
  power cord in (if it does, option 1 or 2 within a hood's size fits it); how the
  bench Prologix's plug meets its board.
- **State:** open, Jason's decision. Claude's view: option 1, keeping the electronics,
  the firmware and the pin map as they are (with 1.8's revision ID).
- **Option 3 tried (2026-11-21, `REVB_SIZE.md`):** along the panel, as small as the parts
  allow. Both boards placed and routed at **42.7 x 18.45 mm** (rev A: 60.0 x 25.5): between
  the two lock screws, nothing past the flange's ends or below it, 7.4 mm above it (rev A:
  9.85), the USB-C standing up so its cable leaves out of the back, parts on both sides.
  One KiCad item open on each (the USB-C's locating peg, under the plug). Not ordered, not
  reviewed, no housing yet. What it shows:
  - the two SOIC-20W transceivers set GPiBridge's height. Along the panel, 7.4 mm above
    the flange is about the least it can be with lock screws; about 4 mm without them;
  - the Lite came out the same size, on the same corner round the RP2354A. A Lite no
    taller than the flange needs a floorplan of its own (RP2354A beside the pins, test
    pads for the debug connectors): worked through on paper only;
  - rev B's other changes fit on it, except the jacks on the rails (1.1): no room, and
    the ADC reads the rails instead (1.2).

- **The Agilent 33220A (2026-11-19):** A1, plugged into its GPIB socket, covers its USB
  and Ethernet sockets, so it is GPIB alone while a GPiBridge is in. Another case for a
  board that leaves the instrument's back by the shortest way.
- **Asked about rev B's housing (Jason, 2026-11-21):** can it stick out less? The board
  as the "cheese" between two printed halves? Room for thick USB-C plugs? A right-angle
  adapter so the instrument can stand against a wall?
  - **Where it sticks out:** only past the flange's top edge, by 8.70 mm. Of that, 7.36 mm
    is the board, set by the transceivers' row. The case's wall and fit add 1.35 mm. The
    ends are inside the flange (the lock screws), as is the bottom edge (2.86 mm inside).
  - **The board as the outside wall** would save those 1.35 mm, and 2.7 mm of total height
    (21.1 to 18.45 mm), nothing else. But that edge carries the transceivers' logic-side
    pads 0.3 mm in (DIO1-8, ATN, EOI, DAV, NRFD, NDAC, IFC, REN, SRQ, DC, PE, all to the
    RP2354A), and XOUT 0.4 mm in. A spark from a finger on the bare edge would reach
    them. Pulling copper back about 1 mm, with a ground guard along the edge, grows the
    board by about what the case saves. **Not worth it on this board.** The lever is the
    board: the Lite on a floorplan of its own, no taller than the flange (nothing past it
    anywhere); GPiBridge without lock screws, about 4 mm above the flange; or option 1.
  - **USB-C plugs:** nothing rises within 1.0 mm of the receptacle's mouth (the lock screws'
    heads 0.4 mm), so any plug seats. `housing_b.py`'s check now puts a 40 x 40 mm block
    there.
  - **Right-angle USB-C adapters** exist for a few dollars or euros, in two kinds: up/down,
    bending across the plug's thin side, and left/right, bending along its wide side. USB-C
    is reversible, so each kind points either of two opposite ways. On rev B the
    receptacle's long side runs along the GPIB plug's long side. A left/right adapter then
    sends the cable along the connector, an up/down one across it. The adapter's back is
    about 25-30 mm from the plug's flange, against 60-100 mm for a straight plug and its
    cable's bend. Try a cable both ways round in the adapter: a badly wired one passes
    only one data pair. The adapter is a lever on the receptacle. Pressed toward the board,
    it lands on the lid 1.0 mm down; pulled away, it loads the four plated legs. A
    right-angle cable is the gentler choice.
  - **The joint between base and lid** lay at the board's top face, so the path along it
    to those pads was the wall, the fit and 0.3 mm: about 1.65 mm of hairline. **Made a
    lip (Jason, 2026-11-21):** the lid's wall wraps the board's edge and comes 1.0 mm down
    over a rim of the base. That is about 4.2 mm, inside the wall's own 1.2 mm, so the
    outline did not grow. It is no deeper because the M2 heads' counterbores leave 1.0 mm
    of base under the joint at the ends. The M2s now have 5.0 mm of thread in the lid
    (2.4 before).

### 1.10 The debug connectors (J3 SWD, J4 UART): used with the case off; fitted or not
- **Asked:** Jason, 2026-11-21: never used; are they only for a bricked board; do we need
  them; would dropping them save space; mark them do-not-fit; no openings in the housing
  for them in any case.
- **What they are for:** J3 is the RP2354A's SWD port, for a Raspberry Pi Debug Probe. It
  loads firmware and debugs it (halt, step, read memory) with nothing working on USB.
  It runs without the crystal, which the ROM's USB bootloader needs. J4 is the UART,
  which carries the firmware's JSON log from its first line.
- **Not needed for recovery:** the RP2354A's USB bootloader is in ROM and nothing can
  overwrite it. It is reached by `++t bootsel`, by `picotool reboot -u`, by three crashes
  in a row, and on rev B by bridging the BOOT pads while plugging in. The JSON log also
  comes over USB (`++t console 1`). The bring-up of A1, A2 and L1 never used either
  connector.
- **Where they would matter:** a new layout's first boards, if one does not come up on
  USB at all (the crystal, the USB-C's joints, the 1.1 V). Rev B is a new layout. The
  bare pads would do for that, with wires soldered on or held to them.
- **No board space saved:** GPiBridge's size is set by the transceivers' row and the lock
  screws; its connectors sit in the strip on the back above the plug's body. The Lite's
  are on top, in its corner round the RP2354A. A smaller Lite (`REVB_SIZE.md`) would have
  test pads instead anyway. Nor do they set the housing's thickness.
- **Do-not-fit saves** one extended part per board type: $3 per order and about $0.20
  for each of the two per board (`mfg/release-*/cost_estimate.csv`), about $8 for 12
  boards. The footprints stay as pads.
- **The housing (done, 2026-11-21):** no opening for a cable and no UART or SWD on the
  lid. There is still room inside for fitted connectors: GPiBridge's in bays open only
  toward the instrument, the Lite's in closed pockets under 0.88 mm of lid.
- **State:** fitting them is Jason's decision. Claude's view: fit them on rev B's first
  order, as insurance on a new layout, and leave them off later orders. JLCPCB fits a
  panel's six boards alike.

### 1.8 One firmware for every board and revision: make the board ID fail-safe, and carry the revision
- **Asked:** Jason, 2026-11-19 (one firmware for GPiBridge and the Lite).
- **Already so on rev A:** one image runs both. `hal_lite()` reads R21 on DC once, before
  any pin is driven: 10 k to 3.3 V is GPiBridge, 1 k to ground is the Lite.
- **What is weak:** a Lite whose R21 is missing or open leaves DC floating. If it reads
  high, the firmware takes it for a GPiBridge and drives its pins as it would the
  transceivers' inputs, high as well as low, into the bus through the 100 R resistors.
  The handbook asks for a look at
  `"board"` in `++t status`, but nothing stops it.
- **Change, firmware (rev A too):** read DC twice, with the RP2350's pull-up and then its
  pull-down (about 50 k). R21 outvotes both (10 k up: 2.8 V against the pull-down; 1 k
  down: 0.07 V against the pull-up), so a pin that follows the pull has no R21: board
  unknown, stay off the bus, light ERR, say so in `++t status`. Simulate with a fault in
  `sim_board` first.
- **Change, rev B hardware:** if rev B moves any signal to another GPIO, the same image
  must also tell rev A from rev B. One spare ADC pin (GP26-29; on rev A they are boxed in
  by the decoupling capacitors' copper) with a two-resistor divider can carry the board
  and the revision together. Keep R21's meaning as it is, so rev A boards still read
  right.
- **State:** firmware done in 0.4.5 (2026-11-19, Jason: "Do the firmware fix for rev A"):
  `hal_rp2350.c` `read_board()`; `test_wire no_r21` (103 pin changes, 0 failures; the old
  single read fails it 8 times, three of them bus pins driven high); `--fault no_r21` in
  `sim_board` and `test_bare_names_a_board_without_r21`; a board read as unknown gets the
  label U1 in the bring-up. First on hardware: L1, read as the Lite (flash, bare and plug
  PASS, 09:30-09:32). Rev B ID pin: asked for.
- **State, 2026-11-21: done in rev B's design and firmware 0.6.0** (section 2.17). Rev B
  carries a divider on GP29 (R27, R28: 10 k / 4.7 k on GPiBridge, 4.7 k / 10 k on the
  Lite); R21 keeps its meaning. `firmware/BOARD_ID.md` is the contract: the GPIO map and
  R21 frozen, the GP29 values given out and the ones reserved for revisions C to F, what
  a board that cannot keep the map must do (leave out R21), the settings' layout, the USB
  IDs. One image runs rev A and rev B; on a GP29 value it does not know it runs the board
  R21 names and says `rev ?`.

## 2. Firmware, changed before the first board (0.3.0 to 0.4.0, 2026-11-15)

All found on a PC: by running the lab's real host software against the firmware on a
simulated bus, by new host tests, and by reading. Each has a test that fails without
the fix.

### 2.1 A data line longer than 8192 bytes was dropped
- **Found:** reading `prologix.c` against lab-instrument-control's notes: a 16,000-point
  waveform for the 33120A is one 32 kB line.
- **What:** the line was gathered whole and then sent; a longer one was thrown away with
  one log line. A Prologix passes bytes on as they come.
- **Change:** past the buffer, the instrument is addressed once and the line streams;
  the last byte is held back so the EOI rides whatever ends the line.
- **State:** done. `test_prologix.c` (30,000 bytes; two buffers exactly; nobody
  listening), and `bringup/test_bringup.py` uploads 16,000 points through
  lab-instrument-control's own driver.

### 2.2 A serial poll with the bus off drove the unpowered transceivers
- **Found:** reading `gpib_serial_poll()`; confirmed by planting the bug back: 376 pin
  changes high into the unpowered chips, and on the Lite ATN asserted while off the bus.
- **What:** after `++t power 0`, `++spoll` skipped the transfer but still ran the lines
  that end one.
- **Change:** it returns at once, like every other transfer.
- **State:** done. `test_wire.c`, "bus off".

### 2.3 sigrok 0.6 could not read the board's captures
- **Found:** installing `sigrok-cli` on `bell` for the first time: 0 of 12 recordings
  decoded. The check had "passed" there until then by skipping itself.
- **What:** the VCD named a scope, and libsigrok 0.6 calls a scoped channel `gpib.DIO1`
  where 0.5 said `DIO1`.
- **Change:** no scope in the VCD; the host tools also ask sigrok for the names it
  gives.
- **State:** done. 12 of 12 with sigrok-cli 0.8.0-git; `tools/gpibridge.py capture`
  tried against the simulator.

### 2.4 Two controllers on one bus
- **Found:** the simulated two-board walk counted a bus fight before it had begun.
- **What:** every GPiBridge took the bus as soon as USB configured it. Beside a Prologix
  in controller mode, or a second GPiBridge, both drive ATN, REN and IFC.
- **Change:** on power-up the board is a listening device for a millisecond and reads
  ATN, REN and IFC; if any is held it powers down again, asserts nothing, lights the red
  LED and says `"bus":"busy"`. `++t power 2` takes the bus regardless (for a bus with a
  line stuck low). `++t autostart 0` (saved) keeps a board off the bus until
  `++t power 1`: the bring-up parks every board that way between steps.
- **State:** done in simulation (`test_wire.c`, `test_prologix.c`,
  `test_a_second_controller_stands_back`). **Open for the bench:** that a real idle
  bus, and no bus at all, read as free (stage 1's `++t power 1` says so at once).

### 2.5 NRFD, NDAC and SRQ could blip as the transceivers' 5 V came and went
- **Found:** the new test "asserted a line while looking for another controller".
- **What:** unpowered, the bus pins rest on pull-downs. A listening SN75161B transmits
  NRFD, NDAC and SRQ from its terminal pins, so for the moment between the 5 V arriving
  and the pull-ups being set (and again as it left) those three read "asserted".
- **Change:** the pull-ups go on before the 5 V and stay 3 ms after it is switched off.
- **State:** done in the model. **Open for the bench:** the real fall time of
  +5V_GPIB (the 3 ms is an estimate: 2.6 µF into the chips and the LED). Stage 1b's
  probe on TP4 can time it.

### 2.6 Smaller
- "No listener" was counted twice for one failed write (the write, and the unaddressing
  after it). Once now.
- `++t power 1` on a board already on the bus reinitialised pins that were being
  driven. It lets go first now.
- The self-test's pull-down readings keep each pin's input buffer off until the moment
  it is read, so the RP2350's erratum E9 (A2 stepping) cannot turn an open joint into
  a pass.

### 2.8 Deliberate reboots were counted as crashes (found on A1, 2026-11-16)
- **Found:** A1's first `bare` ended in BOOTSEL four times out of four.
- **What:** the failsafe sends the board to the ROM bootloader after three watchdog
  resets in a row. It asked `watchdog_caused_reboot()`, which on the RP2350 is true after
  a deliberate `watchdog_reboot()` too (`++rst`, `++t console`). Three of those within
  ten seconds looked like three crashes. On the RP2040 it would have been the same.
- **Change (0.4.1):** count only `watchdog_enable_caused_reboot()`: a timeout of the
  watchdog the firmware enabled (the SDK marks it in SCRATCH4).
- **State:** done. On A1: three `++rst` in 4 s stay in the firmware; three `++t crash`
  in a row land in BOOTSEL (`run.py failsafe`).

### 2.9 Settings were saved only after a capture (found on A1, 2026-11-16)
- **Found:** the same morning: `++t console 1` came back with one serial port.
- **What:** `flash_safe_execute()` returns `PICO_ERROR_NOT_PERMITTED`, and writes
  nothing, unless the other core is a "lockout victim". Core 1 became one only when
  `++t capture start` launched it. The firmware logged the refusal to the console port
  and the UART, which nobody was reading.
- **Change (0.4.1):** core 1 is launched at boot, asleep; `++t status` counts
  `settings_errors`; `bare` saves a setting before any capture and requires 0.
- **State:** done, and seen on A1.

### 2.10 Smaller, for the bring-up's own tools (2026-11-16)
- **The reconnect after a reboot** waited for the serial port's udev link and blamed
  "a reboot" without saying which; it now says which, and what it saw (gone, BOOTSEL).
- **picotool reboot** right as BOOTSEL appears is not answered: the steps retry.
- **Closing the port blocks** for as long as the board is hung (the kernel's control
  transfer waits): time from the event, not from after `close()`.
  - **And do not close it until the board has gone** (2026-11-19). L1's first failsafe
    "failed": each hang measured 5.2-5.4 s. Closed at once, the port leaves the kernel a
    request the hung board never answers, and the disconnect waits for its timeout, so
    even watching from another thread saw 5.2 s. With the port left open, L1 left USB
    2.02 s after `++t crash` (the kernel's disconnect: 2.00 s). The step now closes it
    once the board is gone: 2.03 s, three times; PASS. A1 had won the race on 11-16.
  - **And watch this board, not every GPiBridge** (2026-11-19). The step took "no
    GPiBridge on USB" for "gone": true with one board plugged in, never with three. A2,
    beside A1 and L1, restarted in 2 s, but the step waited out its 12 s and crashed
    parking the port it had closed. It now follows the board's serial number (its ROM
    bootloader reports the same one) and USB device number, so a board that leaves and
    comes back between two looks is still seen to have gone; a round it does not see
    end is recorded, and the board reopened to park it. A2: 2.24, 2.09, 2.08 s; PASS.
- **`++t info`** adds the watchdog's load and rate and the reason for the last start
  (`wd_load`, `wd_per_ms`, `boot_reason`, `boot_scratch4`); `++t crash` hangs on purpose.

### 2.11 Stage 1b by hand (2026-11-18)
- **The plan's meter fallback said "read the four points with the green LED lit"**, but
  every step leaves a board parked, LED off. TP4 read 0 V, which looked like a fault
  and was the design. `BRINGUP.md` stage 1b now says what parked reads, and Claude
  lights the LED before the bus-on readings.
- **`run.py meter A1 TP1=... TP4off=...`** records a meter's readings as stage 1b,
  against the same windows as `run.py rails` (tested: a stuck Q1, a low rail, a
  missing bus-on reading).
- **`bench.Probe` never set the scope's input impedance.** The SDS2104X Plus had
  channel 1 at 50 Ω; a x10 probe into 50 Ω reads almost nothing. It now sets 1 MΩ
  every time. The one-off script that took A1's ripple put the 50 Ω back when it
  restored the scope, though Jason had asked for it off; set to 1 MΩ by hand after.

### 2.12 Driving the E3646A as fast as it goes (2026-11-18)
Before stage 4, A1 drove the first E3646A at GPIB 2 through lab-instrument-control
(`results/2026-11-18/134503_e3646a_A1.json`, `140851_e3646a_speed_A1.json`).
- **A1 held up.** 1000 settings read back with no mismatch; 200 `VOLT` commands sent
  back to back (the supply's handshake the only brake, 25 a second); 80 commands
  chained in one 968-byte message; 5000 bytes of junk (the supply said "mnemonic too
  long"); an address with nobody there (counted as "no listener"); the supply switched
  off and on in the middle of a session (4 timeouts, no hang). Not one wrong byte.
- **The fault was in the host library, and it is fixed there.** When a query was
  given up after its `++read` had gone out (a timeout, or a signal stopping a script),
  its answer reached the port late and every later query got the answer before its
  own. A device clear did not help: it cleared the library's buffer, not the port. It
  broke the clean-up of a ramp on the bench. lab-instrument-control's `scpi_link` now
  marks such a read, and before the next command asks the adapter for `++ver` and
  drops everything before that answer (the adapter answers in order: a read still in
  progress finishes first). Tested with a fake adapter there, through `sim_board` here
  (`test_lab_instrument_control_recovers_from_an_answer_left_unread`), and on the bench.
- **A timeout from an empty address now says so.** On a GPiBridge, `scpi_link` reads
  the board's own "no listener" count after a timeout: "the GPiBridge found no listener
  at GPIB 9: is the instrument on, cabled, and at that address?". A Prologix keeps no
  such count.
- **A1 finishes a read before it looks at what the PC sends next** (whether a Prologix
  does the same, its manual does not say). That is why an abandoned read can still
  answer after the next command has gone out. A firmware that abandoned a read when new input came
  would make this simpler for every host program; for rev B's firmware, to weigh against
  Prologix compatibility.
- **`run.py park A1`**: the parked state after a session by hand (`park()` was there,
  with no command of its own).

### 2.13 Stage 4 on the 33120A, and firmware 0.4.3 (2026-11-18)
A1 on the bench's 33120A at GPIB 10, its OUTPUT by coax on the SDS2104X Plus's channel 2
(50 Ω).
- **Everything the step checks passed** on the first run and again with the scope:
  settings read back, 20 MHz refused, 1000 and 16,000 points uploaded (the generator's own
  count and average), the serial poll, 44.7 `*IDN?` a second against the Prologix's 31.
  `run.py gen A1 --scope sds2104 --channel 2` (new) also has the scope see the sine
  (frequency, amplitude, offset) and the 16,000 points played: the record matched the
  samples sent.
- **What failed was "no timeout in the whole step".** First 3, from lab-instrument-control:
  during the upload `os.write` returned 5 s before A1 had passed the 32 kB on, and the
  read of `*OPC?` asked again every 0.8 s; each extra `++read` waited behind the data and
  timed out. `scpi_link` now waits for the adapter's `++ver` after more than 1 kB written
  before it reads (a fake-adapter test there fails on the old code).
- **Then a firmware fault: a write gave up on a busy listener after 1 s**
  (`WRITE_TIMEOUT_US`, "a listener that holds NRFD this long is not coming back"). The
  capture of the step's last `*IDN?`: the generator took the `*` and held NRFD for over
  1 s; A1 dropped the rest of the message. The Prologix manual gives `read_tmo_ms` to
  `++read` and `++spoll` only and says nothing of writes; 0.4.3 waits 10 s (NI-488.2's
  T10s) and still counts and logs a write that hits it. `test_prologix` has a listener
  busy 3 s after a message's first byte (`sim_busy_us`, new in `sim_bus.c`), which 0.4.2
  fails, and one busy 30 s, which must time out and be counted. A1 flashed to 0.4.3.
- **The 33120A then stopped taking data altogether** (settled in 2.14: that unit does it,
  not A1). Three times it answered
  nothing: after the end of a stage 4 run (the 16,000 points, `APPLy:DC`, `++loc`, a serial
  poll), and once straight after Jason switched it off and on. A device clear and an IFC
  did not free it. The capture on 0.4.3: it takes the addressing bytes (UNL, MTA, LAD 10),
  then holds NRFD for the whole 10 s, so not one data byte goes in. Its display says
  "Rmt" and its keys do nothing. Whether a part of A1's behaviour leads it there (the
  dropped half-messages of 0.4.2, the rapid `++loc` and readdressing at the end of the
  step), or this 33120A does it on its own, is the next thing to find, one step at a time
  from a fresh power-up. The same generator ran the whole step cleanly through 0.4.2
  twice.
  - **On 0.4.3, after a power-up with A1 off the bus for 3 minutes, stage 4 passed
    twice in a row with no timeout at all** (`145307_gen_A1.json`, `145415_gen_A1.json`),
    the generator answering to the end. So the stops at the end of the step followed
    0.4.2's half-messages.
  - **The fourth stop followed a query it could not answer**: `run.py speed` sent
    `APPLy:SINusoid f,0.1,0;APPLy?`, which SCPI reads as `APPLy:APPLy?` (after `;` a
    header without `:` stays in the last one's subsystem; now `;:`). No answer; the library
    asked to read again every 0.8 s for 5 s, each time addressing it to talk with nothing
    to say; then a device clear. It has held NRFD since. So the pattern to test next,
    from a fresh power-up: `++read` with nothing asked, once, then a few times, then
    `*IDN?`. If that is it, the library's read-again is what to change (and with the
    Prologix the same would happen; its read-again has run for months on this generator
    after long uploads, though, so something about A1's way of giving up a read may
    differ: compare captures).
  - Its power-up takes time: one attempt within seconds of switching it on got nothing.
    Leave it 3 minutes, A1 parked.
  - **Nothing on the bus frees it** (15:06, stuck): IFC (at every `++t power 1`), REN
    dropped (at every park) and a selected device clear had not; a serial poll answered
    status 0 (no answer waiting); a universal device clear sent by hand in `++t raw
    ctrl_talk` was taken with NRFD but NDAC never let go in 2 s: its GPIB chip holds the
    handshake until the processor deals with a clear, and the processor (keys dead too)
    does not. So it is the generator's firmware that stops; only its power switch helps.
  - **One piece at a time, from a fresh power-up (15:16-15:19), nothing stopped it**, a
    `*IDN?` after each: one read with nothing asked, five 0.8 s apart (no error logged
    for either), `APPLy:APPLy?` (-113 and -420 logged, as SCPI has it), the exact
    `APPLy:SINusoid 1234.5,0.1,0;APPLy?`, five reads, a device clear with the errors
    unread, `APPLy:DC` and `APPLy?`, go to local, park and take the bus again.
  - **Then it stopped with nothing sent to it but A1 restarting the bus**: the check left
    A1 on the bus, and `run.py speed` opens with `++t power 1`, which on a live bus is
    `gpib_stop()` then `gpib_start()`: the transceivers' 5 V off and on within
    milliseconds, IFC, REN. Its first `*IDN?` got nothing (48 bytes out, 0 in). Of the
    four stops not explained by its power-up, three came just after A1's transceivers
    were powered down and up (a park and a new session, or this restart); the fourth was
    0.4.2's half-message. Not every such cycle stops it (one in the careful run did not).
    **Working guess: the lines glitch while A1's 5 V comes and goes, and the 33120A takes
    a glitch for a byte under ATN** (2.5 above: NRFD, NDAC and SRQ blips at the 5 V's
    edges, seen in simulation). To settle on the bench: a scope on DAV and ATN at the
    plug's pins on the board's top side through a park and a `++t power 1`; or twenty
    park/power-up cycles, each followed by `*IDN?`. If it is that, it is a firmware
    order-of-operations fix first (lines held released until the 5 V is up, Q1 switched
    with the transceivers in a known state), and a rev B question if the transceivers
    themselves glitch on their supply's edges.
- **SCPI's `;` in `sim_bus.c`**: a message of several commands answers each, the answers
  joined by `;` (text only: a `DATA:DAC` block or `test_wire`'s every byte value stays
  whole). `run.py speed` sends such messages.

### 2.14 Restarting a live bus stopped the 33120A; firmware 0.4.4 (2026-11-18)
- **Found:** 20 cycles each, a `*IDN?` after every one, from a fresh power-up of the
  generator (`cycles.py` in the session's scratch, 15:53-15:55):
  - bus off (`++t power 0`), 0.5 s, on again: **20 of 20 answered**;
  - `++t power 1` on a live bus: answered 9, then **stopped at the 10th**, the same stop
    as in 2.13 (holding NRFD, only its power switch helps).
- **What:** `++t power 1` on a live bus was `gpib_stop()` then `gpib_start()`: the
  transceivers' 5 V switched off, 3 ms (`RAIL_FALL_US`), on again. I took it for a
  brownout (the rail not yet fallen). **Wrong, as measured later the same day:** the 5 V
  falls below 1 V in 0.36 ms and below 0.2 V in 2.9 ms, so 3 ms was a full power-down;
  and the lines through A1's power-up and power-down are clean (below). The stops were
  that 33120A's own.
- **Change, 0.4.4:**
  - `++t power 1` (or 2) on a live bus takes it again without touching the 5 V: IFC,
    REN, unaddress all.
  - The 5 V is never switched on again within 0.5 s of being switched off, by any path
    (`hal_power`, `MIN_OFF_US`; USB and the watchdog served while it waits).
  - Before letting go of the bus, everyone is unaddressed (UNT, UNL), with a 50 ms limit
    so a stuck instrument cannot hold the stop up.
  - `test_prologix`: `++t power 1` on a live bus switches nothing off, and the
    instrument answers after it; off and on again works.
- **On 0.4.4 (16:01-16:03), after a power-up of the generator:** 30 restarts (now no
  power switching), **30 of 30 answered**. Then `++t power 0` and `++t power 1` back to
  back (the firmware held the 5 V off 0.51 s): **stopped at the first**. So the 3 ms
  was not the whole story. Two theories ruled out on paper: a control pin glitching
  while `hal_init()` re-initialises it right after the power is cut (DC has R21, 10 k to
  3.3 V; TE_DATA and TE_CTRL 10 k to ground); and the 3 ms itself. Taken together
  (0.4.3: 20 of 20 with 0.5 s off timed by the host, 1 in 10 restarts; 0.4.4: 1 of 1),
  the data fit **"each switching of the transceivers off and on has a few per cent
  chance of stopping this 33120A"**, which would be a hardware matter, as well as they
  fit chance. Only the lines on a scope can tell.
- **Settled, 16:35-16:52: it was that 33120A, not A1.** Jason soldered wires to DAV
  (contact 6), IFC (9) and ATN (11), with grounds across from them (18, 21, 23), and a
  fourth to TP4; x10 probes on the SDS2104X Plus, 20 cm leads.
  - The lines, everything off: 0 V. The generator switched on: its own lines blip for
    2-10 us at 7.7 ms (and its power switch's transient shows on every probe for
    0.25 ms), then rest released near 3 V. A1 plugged into USB, bus off: DAV never fell.
  - **A1's transceivers switched on (three times): clean at 10 ns resolution.** The 5 V
    rises to 4.9 V and DAV, IFC and ATN do not move; at 6.0 ms IFC for 151 us, ATN, and
    two DAV pulses (UNT, UNL), as the firmware writes them.
  - Yet the first 33120A (firmware 7.0-2.0-1.0) did not answer the first `*IDN?` after
    a fresh power-up, twice running: it took the addressing and the first byte, then
    held NRFD. No bridge at the soldered pins: in `++t raw ctrl_talk` each of DAV, IFC,
    EOI, REN, DIO1 and DIO5 asserted alone showed alone; ATN brought NDAC, as it must.
  - **A second 33120A (the "top" one, firmware 8.0-5.0-1.0, switched to HP-IB address 10),
    the same A1, wires and probes:** answered at once; then 30 back-to-back offs and
    ons, 30 offs and ons 0.5 s apart, 30 restarts, 30 go-to-locals each followed by a
    query: **120 of 120 answered**; stage 4 PASS (`165136_gen_A1.json`); `run.py speed`
    PASS, every fault section included (`165158_speed_A1.json`): `*OPC?` 4.4 ms (230 a
    second), `*IDN?` 45, `VOLT?` 91 a second; A1 takes a byte in under 1 us.
  - So the first unit stops, now and then and lately more often, on its own: it was
    the last two of its lock-ups after power-ups whose lines were clean. To try it with
    the Prologix (tomorrow) for the record; meanwhile it is not a test instrument.
  - **A third 33120A (the "bottom" one, firmware 7.0-5.0-1.0), 2026-11-19, the same A1,
    wires and probes:** the power-up the same (IFC 151 us at 6.0 ms, then UNT, UNL); 150
    of 150 cycles answered (30 each of back-to-back off/on, off/on, restart, go to local,
    IFC); `tools/gpibridge.py test` 44.9 queries a second; stage 4 PASS
    (`084646_gen_A1.json`); `run.py speed` PASS (`084704_speed_A1.json`); the power-down
    through `run.py park` the same (0.2 V at 2.91 ms, the lines no lower than 2.33 V), and
    it answered after it. Its firmware differs from the first unit's only in the I/O
    processor's number (5.0 against 2.0: the three are the main, I/O and front-panel
    processors'), which fits that unit's I/O firmware, or that unit alone, stopping.
  - 0.4.4's changes stay: a restart that does not switch the 5 V is simply better, and
    the 0.5 s off is harmless.
  - **A1's transceivers switched off (16:53, `++t power 0`):** DAV pulses twice (0.4.4's
    UNT, UNL), ATN is let go, then the 5 V falls: below 1 V in 0.36 ms, 0.5 V in 0.93 ms,
    0.2 V in 2.9 ms. DAV, IFC and ATN do not cross 1.5 V while it does; they sag from
    3.1 to about 2.45 V (the unpowered transceivers' load) and stay there.
- **Still open, for the hardware:** the lines not watched through a power-up or down:
  NRFD, NDAC, REN, EOI, the data. Nothing points at them now. 20 clean cycles passed; the earlier
  stops after a park and a new session (2.13) were on 0.4.2 or followed a restart.
  The fall time of +5V_GPIB (TP4, section 3) and the bus lines through a power-up,
  on a scope, are the measurements that settle it. If a clean power-up glitches, it is
  a rev B matter (an enable on the transceivers' bus side, or their supply held up and
  the outputs gated).

### 2.15 Two firmware bugs found by an HP 5316B (A1, 2026-11-19): fixed in 0.4.6
- **A read that never ends.** `++read eoi` ends only on EOI, and `++read` on a gap longer
  than `++read_tmo_ms` between bytes (`read_until()`, `prologix.c`). A 5316B addressed to
  talk sends reading after reading, ten a second in CHECK, with no EOI. So a read never
  ended, and everything the host sent queued behind it: `++t status` unanswered for
  minutes. Only a reboot ended it. A Prologix may well do the same (its manual gives no
  way to end a read), but the host must always be able to get the adapter back. Fix: a
  read ends when the host sends anything (that line is then carried out as usual), and
  `sim_bus.c` gets a talker that never stops, to test it. `++read 10` was never at risk.
- **`picotool reboot -f -a` never reboots a running board.** The SDK's reset interface
  takes "reboot from flash" (`RESET_REQUEST_FLASH`) as `watchdog_reboot(0, 0, 100)`, and
  the firmware's `usb_poll()` calls `watchdog_update()` every millisecond, which keeps
  reloading those 100 ms. The request was not answered either (the SDK leaves the status
  stage to the reboot), so the host saw a timeout. Unseen until now because the steps
  only ever use `-f -u` (to BOOTSEL), which jumps to the ROM at once; that is how A1 was
  freed (BOOTSEL, then `picotool reboot`). Fix: stop feeding the watchdog once a reboot
  has been asked for, or take that request in our own handler and reboot as `++rst` does.
- **0.4.6 (2026-11-19).**
  - **The read:** if nothing more from the host waits when a read begins, anything it then
    sends ends the read, and is carried out. Bare CR or LF don't count. If more was
    already waiting (several commands in one write), the read is a Prologix's, whole.
    `test_prologix` has a talker that never stops: 85 checks.
    On A1 with the 5316B in CHECK, `++ver` sent during a `++read eoi` was answered in 60 ms.
  - **The reboot:** `usb_poll()` sees a watchdog load under its own 2 s, and the main loop
    reboots as `++rst` does. A read under way ends for it.
    On A1: rebooted 0.17 s after the request when idle, 0.08 s in a never-ending read;
    `watchdog_reset` 0 both times.
    `picotool reboot -a -f --vid 0x1209 --pid 0x0001 --ser SERIAL` did the same.
    Without `--vid`/`--pid`, picotool finds no GPiBridge at all.
  - All three boards flashed (`flash` PASS).

### 2.16 Firmware 0.5.0: USBTMC, and what its hosts taught (A1, 2026-11-20)

- **What it is.** After `++t usbtmc 1` the adapter is also a USB test-and-measurement
  instrument (USBTMC, USB488): the instrument at `++addr`, to a VISA or to Linux's
  `usbtmc` driver. `usbtmc.c` is the front end, with no USB stack in it; `usbtmc_usb.c`
  is its TinyUSB side. `HANDBOOK.md` §2 says how it behaves, `COMPATIBILITY.md` what has
  been run with it.
- **Not TinyUSB's own USBTMC class** (0.18, in the pinned SDK): it never makes Bulk-OUT
  ready again after a TRIGGER message, has no REN_CONTROL, GO_TO_LOCAL or LOCAL_LOCKOUT,
  and its notification call refuses unless a notification is already on its way. Ours is
  a class driver beside the reset interface's.
- **Tested first where no board is needed.** `test_usbtmc` plays the USB host against the
  simulated instrument: 280 checks, and four mistakes built into `usbtmc.c` on purpose,
  each caught (by 15, 61, 11 and 2 checks).
- **On A1, bus off** (nobody had said what was cabled, so the bus stayed off throughout;
  `bytes_out` 0 before and after):
  - Linux's `usbtmc` driver: `tools/usbtmc_check.py`, 15 checks of 15, about 2000 round
    trips a second; a query with the bus off answered empty in 12 ms; the status byte an
    error (EIO), as it should be.
  - The serial port and USBTMC at once: 300 and 600 round trips in 0.28 s, none wrong.
  - `picotool reboot` reached the board after every flash and in every layout.
- **Two things only hosts could teach**, both about where the interface sits. The serial
  port keeps interface 0, where every program and name expects it, so USBTMC came after
  it, at interface 3.
  - **Linux's `usbtmc` driver sends four class requests to interface 0**, whatever the
    interface's number: GET_CAPABILITIES, INDICATOR_PULSE, INITIATE_CLEAR,
    CHECK_CLEAR_STATUS. The serial port's driver stalled them: "can't read capabilities"
    in the kernel log, and the driver's clear failed (9 checks of 15). **Fix:** while
    USBTMC is on, the serial ports' class driver is TinyUSB's behind a door of ours that
    hands those four to `usbtmc.c`. 15 of 15.
  - **pyvisa-py's USB backend (0.8.1) takes interface 0 whatever it is**, and unbinds its
    kernel driver first: with USBTMC at interface 3 that was the serial port's, and
    `/dev/ttyACM0` was gone until a restart (sent as `++rst` through `/dev/usbtmc1`).
    **Fix:** a second layout, `++t usbtmc 2`, with USBTMC at interface 0 and the serial
    port at 1. PyVISA then worked: 129 answers of every length, 2173 a second. The price
    is the serial port's name (`...-if01`; lab-instrument-control looks for `-if00`), so
    layout 1 stays the one that changes nothing for "++" programs.
- **A failsafe for a board that USBTMC keeps off USB.** A start with the interface that
  the host has not configured after 8 s is followed by one without it
  (`"usbtmc":"fallback"`). `++t usbtmc fault` plants the fault: one start whose USBTMC
  interface the firmware refuses, as a descriptor mistake would. On A1 Linux said "can't
  set config #1, error -32" and the board was back 9.16 s after the command (9.14 s in
  layout 2), parked as before; `++rst` brought the interface back.
- **Two older faults found on the way.**
  - **`++t console 1` did nothing after `++savecfg 0`**: it saved only if saving was on,
    and then restarted without it. `tools/gpibridge.py` and `examples/` have sent
    `++savecfg 0` first since 2026-11-19, so `console-port on` was broken from then.
    The settings that change the USB device (`console`, `usbtmc`) are now saved whatever
    `++savecfg` says, and nothing else with them. `test_prologix` has it.
  - **The watchdog started after USB did**, so a start that hung inside TinyUSB's start
    would have hung for good. It now starts first.
- **The settings survive the update because their size did not change.** `usbtmc` took a
  byte that was padding. A setting that changed the size would send every board back to
  the defaults at the update, which take the bus when plugged in: `prologix.h` now
  refuses to compile that. A1 came back from the flash with `++t autostart 0`.
- **`++t compat 1` also raises DSR and DCD** on the serial port (CDC's SERIAL_STATE; the
  notification endpoint is 16 bytes for it, was 8). On Linux: CTS on always, as before;
  DSR and DCD off, then on with compat 1, off again after compat 0 and a restart. What
  Windows makes of it is the open question below.
- **Not done:** an instrument (the bus was never on), Windows, macOS, a vendor's VISA.

### 2.17 Firmware 0.6.0: one image for every board, past and future (2026-11-21)

- **Asked:** Jason, 2026-11-21: the firmware for rev B's ADC pins, and "compatible with
  all versions by having the firmware itself perform run-time checks on boot ... it
  would be convenient if the firmware was always forward and backward compatible".
- **Which board, at every start** (`board_id.c`, `hal_rp2350.c`): R21 as since 0.4.5,
  then GP29 through the ADC, its input buffer off (RP2350-E9), with the pad's pull-up,
  its pull-down and neither. A divider barely moves with the pull; rev A's bare pin goes
  from end to end. The ratio names the board: 0.320 GPiBridge rev B, 0.680 the Lite rev
  B; 0.248, 0.405, 0.180, 0.107 and their mirrors are kept for revisions C to F, 0.500
  for a third kind of board. **`firmware/BOARD_ID.md` is the contract** every future
  board keeps: the GPIO map frozen, R21's meaning, the GP29 values, GP26-28's meaning on
  every board with an ID, and what a board that cannot keep the map must do (leave out
  R21, so every firmware since 0.4.5 stays off it).
- **Forward:** a GP29 value this image does not know is a newer board of the family R21
  names: it runs, says `GPiBridge rev ? (ID 0.405)`, reads and shows the rails, and does
  not act on them. A known value that R21 contradicts: off the bus, as a missing R21 is.
  Firmware 0.4.5-0.5.0 on rev B: runs (the map and R21 are the same); calls it rev A.
- **Backward:** on rev A, what 0.5.0 did. GP29 is probed for 1.5 ms at start, then left
  an ADC input, no pull, buffer off.
- **Rev B's rails** in `++t status` and `++t info` (`vbus_mv`, `bus5v_mv`, `v1v1_mv`, the
  reference taken as 3.3 V), and in `++t selftest` (the 5 V off and on); `++t info` also
  `rev`, `id` and the three raw readings. The bring-up's `bare` step checks them (VBUS,
  +1V1, +5V_GPIB on and off) where rev A needs the scope's `rails` step.
- **The transceivers' 5 V, checked before they are driven** (rev B GPiBridge): after the
  switch closes the firmware waits up to 50 ms for 4.0 V on GP27; if it does not come, it
  switches off again, stays off the bus, keeps ERR lit and says why (`"refused"` in
  `++t status`). On the bus, the main loop looks every 10 ms; under 3.5 V twice running,
  it lets go of every line at once and switches off. Rev A cannot see its 5 V.
- **A gap closed on the way:** `hal_totem()` set PE high whether or not the transceivers
  had power. No path reached it unpowered before; a refused raw start would have.
- **Settings:** the layout is unchanged (14 bytes); 0.6.0 adds none. `BOARD_ID.md` says
  where new ones go so that older firmware keeps its own (byte 7, then a second record).
- **USB IDs:** still 1209:0001. `tools/gpibridge.py`, `tools/usbtmc_check.py`,
  `tools/gpib_report.py` and `bringup/adapter.py` find boards by a list (`USB_IDS`), so an
  own PID is a line added there and in the udev rule, and older boards are still found.
- **Simulated first** (`make -C firmware/test`, `pytest bringup/`):
  - `test_board`: 10,996 checks over 10,935 tolerance corners (resistors 1 %, pad pulls
    30-80 k, ADC offset and gain, the rail): every assigned and reserved value read as
    itself, at most 14 thousandths off its 25 window; a bare pin as rev A; a resistor
    open, the pin shorted, a read with the buffer on: odd, never rev A, never a value;
    the names; the settings' layout.
  - `test_wire` on seven boards (rev A, its Lite, R21 missing, rev B, its Lite, a future
    ID, an ID that contradicts R21): 0 contention, 0 back-power, 0 ADC reads with the
    buffer on, 0 failures. On rev B with no 5 V, with the pin rules on: refused, and
    nothing driven into the unpowered transceivers; the 5 V gone while on the bus: let go
    at once, and back on when it returns. Three mistakes planted in scratch copies, each
    caught: no supply check (7546 back-power breaches), the ID read with the buffer on
    (51 ADC-buffer breaches), no watch (18 failures).
  - Unchanged: `test_prologix` 96, `test_usbtmc` 280 and its four planted faults,
    sigrok 12 of 12, the compatibility check 58 of 58.
  - `pytest bringup/`: 48 passed (39 before): rev B and its Lite pass `bare`; four rail
    faults (a weak port, the core rail low, the 5 V switch stuck either way) each fail it
    by name; a rev B with no 5 V stays off the bus, and one whose 5 V goes while it talks
    to an instrument is off the bus 0.5 s later, saying why; a board with a future ID works with an instrument and fails `bare` on its name
    alone.
- **On A1** (rev A, USB only, the bus off throughout; nobody had said what it was cabled
  to), 11:21-11:23:
  - 0.5.0 -> 0.6.0: `"board":"GPiBridge rev A"`, `"id":"none"`, GP29 read 3882 with the
    pull-up, 58 with the pull-down (a swing of 93 % of full scale; a divider moves under
    25 %). The pull-up reading is 0.17 V short of the rail: the ADC's own sampling load
    on the 50 k pull, well inside the margin.
  - The settings across updates, both ways: 0.5.0 -> 0.6.0 -> 0.4.6 (what A2 and L1 run,
    built from the last commit) -> 0.6.0, each start reading `++t autostart 0`, compat
    off, USBTMC off, address 1, `++eos 0`, `++eoi 1`, `++read_tmo_ms 500`, as saved.
    (0.4.6 has no `++t compat` query; it answered with its help.)
  - Left parked on 0.6.0: bus off, `++t autostart 0`, USBTMC and compat off.
- **Not done:** a rev B board (none exists); the 5 V check on hardware; `++t selftest` on
  A1 (it switches the transceivers on: not with something unknown on the plug).
- **After an independent review of 0.6.0 and 0.5.0 (2026-11-21, still 0.6.0)**, each fix
  with a test, or a mistake planted in a scratch copy, that fails without it:
  - **The 5 V inside a transfer** (S1): only the main loop looked, so a read with
    `++read_tmo_ms 3000` went on driving the lines into unpowered transceivers for 3 s.
    Every wait on the bus now looks about every 10 ms, and at once when a handshake goes
    wrong; the transfer ends with `GPIB_OFF`. Off, the pin layer drives nothing, whatever
    it is asked. `test_wire revb`: the 5 V cut 5 ms into a 3 s read and into a write, the
    pin rules on: off 8.2 and 3.2 ms later, no breach after the 11 ms the firmware needs
    to see it; planted: 3 s, 5,968,162 breaches. A stop from a USB callback inside a
    transfer (a suspend) lets go without a handshake. `pytest`: the 3 s read on a
    simulated rev B ends at once.
  - **USBTMC's own address** (U1): it shared the serial port's live `++addr`. Now its own:
    the saved `++addr` at the start, `++addr` in-band after; never saved as the serial
    port's. RAM only, so the settings' last free byte stays free.
  - **The GPIB port found in every layout** (S6): by the interface's name, then the
    lower interface number, then `++ver`; with `++t usbtmc 2` it is interface 1.
  - **USBTMC and the serial port** (S2-S5): SRQ polled for USBTMC only once a program uses
    it (Linux's driver asks the capabilities of every board it sees), and not while the
    serial port has used `++srq` or `++spoll` in the last 10 s; a waiting read given up
    when the serial port uses the bus, and answered empty when the bus goes off;
    READ_STATUS_BYTE answers at once, 0 in the control answer and the byte on the
    interrupt endpoint (USB488 4.3.1), its poll the main loop's, never inside the USB
    stack; aborts checked against the transfer's tag.
  - **Smaller:** ADC samples flagged CS.ERR dropped (the model flags every 11th: kept,
    rev B read as `rev ?`); the self-test waits up to 50 ms for the 5 V to fall; the bus
    started from the main loop, not inside the USB mount callback; core 0's stack 4 KB;
    bcdDevice 0x0210 plus the layout (Windows keys its cache on it); CDC notification
    completions kept from TinyUSB's assert.
  - **From the Wine runs:** `++ver` is now "GPiBridge GPIB-USB controller, compatible with
    version 6.107, firmware 0.6.0": KE5FX's toolkit reads "ersion %d.%d" and took 0.5.0 for
    a Prologix too old for `++auto` and `++read`. `++auto 1` addresses the instrument to
    talk and reads its answer, and `++auto 0` to listen, as the Prologix manual's 8.2
    says (EZGPIB's other way to read). Lines still end at CR or LF, as in every firmware
    (pinned in `test_prologix`): EZGPIB's choice between its two ways is timing, not that.
- **On a live bus at last (A2 on an HP 3325B, L1 on an HP 5370B, 2026-11-21):** 0.6.0
  called them "GPiBridge rev A" and "GPiBridge Lite rev A" (`id_raw` [3889,62,673] on L1: a
  bare GP29). `fun_numbers.py` gave the same as on 0.4.6 (-0.034 ppm, no timeouts). Under
  Wine, against both instruments (`firmware/test/wine/wine_bench.py`), it went from 4 of 8 on
  0.4.6 to 8 of 8 on 0.6.0, and 7 of 7 for this repository's tools.
  - KE5FX's toolkit needed 0.6.0's `++ver` on real instruments as in simulation: with 0.4.6 and
    `++t compat 0`, QUERY and 5370.EXE never sent `++read`.
  - EZGPIB read as from a newer Prologix on 0.4.6's `++ver` answer and as from an older one
    on 0.6.0's, two runs each, with the same search bytes. Only 0.6.0 answers the older way.
  - **Open, for a later firmware:** `"timeouts"` counts every read that ended at
    `++read_tmo_ms`, also one that brought a whole answer. The 5370B ends its answers in CR
    LF without EOI, so each `++read eoi` of it counts one: L1 counted 41, every reading
    intact. Counting "ended by the timeout with nothing" apart would keep the counter a sign
    of trouble.

### 2.18 Firmware 0.6.1: CTS on Windows with nothing set (the lab laptop, 2026-11-21)
A Windows 10 laptop (22H2) with A1, A2 and L1 on a hub, on the 5316B, the 3325B and the
5370B, driven from `bell` over SSH (`COMPATIBILITY.md`, "On Windows 10").
- **The CTS question, answered:** Windows 10's `usbser.sys` shows CTS exactly when the
  device signals DSR. 0.6.0 with `++t compat 0`: CTS, DSR, DCD off on all three; with
  `++t compat 1`: all on. EZGPIB, unpatched, then found A2 ("Asserted CTS has been
  detected", Jason at the screen). The AR488 patch would make it pass a GPiBridge by.
- **The first open after a plug-in** saw CTS off for 9.6 and 14.1 ms before the DSR
  message arrived: Windows reads the notification endpoint only once a program opens the
  port, and TinyUSB's CDC descriptor asks for it every 16 ms. Later opens saw CTS at once.
- **0.6.1** (Jason: as little to set as possible, for colleagues' boards):
  - DSR and DCD on always, on the GPIB port: queued at `tud_mount_cb` and again at every
    DTR/RTS change. Not on the console port, so a program that looks for a Prologix by CTS
    passes it by. `++t compat` now changes `++ver` alone (`prologix_io.compat` is gone).
  - The GPIB port's notification endpoint polled every 1 ms (`CDC_DESCRIPTOR_FAST_NOTIF`,
    TinyUSB's descriptor otherwise); bcdDevice 0x0220, so Windows reads the descriptors
    afresh.
  - Measured on A2: CTS on at the first open after three restarts within 0.8 to 1.2 ms,
    and at once after that, with `++t compat 0`. All three flashed from the laptop
    (`++t bootsel`, then the `.uf2` copied to the `RP2350` drive: about 2 s, the same COMn
    back, the settings kept). Then KE5FX QUERY, `win_bench_check.py` 7 of 7 and the fun
    numbers 15 of 15 on both counters, nothing set.
  - `make -C firmware/test` and `pytest bringup/` (73) passed before any board saw it.
- **Linux on 0.6.1** (the hub back on `bell`, 22:49): CTS, DSR, DCD on all three, the
  ports with `clocal` as cdc-acm sets it (so DCD cannot hang anything up); bcdDevice 2.20
  read; `run.py flash` passed on all three (`picotool` through the reset interface); the
  fun numbers 15 of 15 on both counters; `cable_delay.py` -2.948 ns; `wine_bench.py` 15 of
  15 over two runs (5370.EXE once slow to start under Wine). **Not yet on 0.6.1:** macOS,
  Windows 11.
- **EZGPIB on 0.6.1, nothing set** (22:45, Jason watching): the first program to open the
  ports after the hub was replugged. It checked COM5 (L1) first, saw CTS, took it; a script
  then read the 5370B three times (-0.02 to -0.03 ppm from the 3325B). Driven from `bell`
  through one-off scheduled tasks on the logged-in desktop (keys, screenshots).
- **Smaller, seen the same evening:**
  - Windows names each port "USB Serial Device (COMn)" and keeps the board's own name,
    "GPiBridge GPIB", as its bus description; pyserial lists the serial numbers, so the
    examples found each board by its serial number.
  - With `++t usbtmc 1`, "GPiBridge USBTMC" shows problem code 28 when no VISA is
    installed, and the COM port stays as it was.
  - A 5370B left in MD2 with no signal at its inputs takes no reading and so answers no
    `MR`, which looks like a broken bus; its serial poll still answers.

### 2.19 USBTMC with instruments; firmware 0.6.2 and 0.6.3 (bell, 2026-11-21, late)
A2 on the 3325B, L1 on the 5370B, A1 on the 5316B, USBTMC on (both layouts), the serial
ports alongside for set-up and the bus capture (`COMPATIBILITY.md`, "USBTMC with
instruments").
- **Through Linux's driver, 15 of 15 on each instrument** (`usbtmc_check.py`, which now takes
  `--query` and `--termchar` for instruments without `*IDN?` or EOI); REN, LLO, GTL, GET, SDC
  each seen in the capture; SRQ on the interrupt endpoint. **R&S VISA 5.12.9: 12 of 12**,
  SRQ as a VISA event and five fun numbers entirely over USBTMC. python-usbtmc and pyvisa-py:
  what their libraries have.
- **0.6.2: SRQ.** `srq_work()` polled for no new SRQ while it held the last poll's byte for
  `READ_STATUS_BYTE`; a program that never asked for that byte (it read the data, or ended)
  left every later request unheard (seen on the 5316B, `WA1 SR1`). A new SRQ is now polled and
  reported regardless, ours at most every 20 ms (another's still every 500 ms), and a held
  byte is dropped at the program's next message or read request. `test_usbtmc` +5 checks.
- **0.6.3: TermChar ends the message.** A TermChar match ended the transfer without EOM;
  python-usbtmc reads until EOM and so read a 5370B in free run for ever (32 KB). Now EOM is
  set there too, as NI-488.2 sets END at the EOS byte; hosts that stop on the TermChar bit see
  no change.
- **Not faults, written down:** a device clear presets a 3325B (1 kHz, 1 mVpp: the counters
  then had nothing to count, which first looked like two failures); the 5316B ignores a
  command ended by EOI alone (it wants a line feed; the serial port's `++eos` adds one,
  USBTMC passes the program's bytes as they are); R&S VISA lists no GPiBridge and opens one
  in layout 1 only with `::3::` in the name; pyvisa-py sends no TermChar.
- **Ideas for "it just works" (Jason, 2026-11-21: hand 20 to colleagues, nothing to set),
  not yet done:**
  - *The instrument found by itself.* USBTMC speaks for the saved `++addr`, 1 on a parked
    board, so every VISA user must first send `++addr N`. At the bus's start, address each
    of 0-30 as a listener and see who handshakes; with exactly one instrument there (a
    GPiBridge plugged into one instrument), take its address. Later perhaps its `*IDN?` in
    the USB product string, as UsbGpib does, so a VISA's list names the instrument.
  - *USBTMC on by default*, so a VISA finds the instrument with nothing set. First on the
    Windows laptop: without a VISA, Windows shows a device with no driver; WinUSB for that
    interface through the Microsoft descriptors would avoid it (and let pyvisa-py work on
    Windows), but may keep NI's and Keysight's drivers off it. Layout 2 is what R&S and
    pyvisa-py want; it renames the serial port `-if01` (lab-instrument-control looks for
    `-if00`) and may give it a new COMn.
  - *No-EOI instruments without a TermChar* (pyvisa-py): end a message at a line feed for an
    instrument the adapter has never seen send EOI, learned per address, so EOI instruments'
    binary blocks are untouched.

### 2.7 New commands, for the bring-up and after
`++t info`, `++t lines`, `++t selftest`, `++t raw ...`, `++t identify`,
`++t autostart`, `++t power 2`; from 0.5.0 `++t usbtmc`, `++t echo`. `HANDBOOK.md`
section 2 lists them.

## 3. Open questions, for the first boards to answer

| question | where it is answered | answer |
|---|---|---|
| Which stepping are the RP2354As (A2 has erratum E9)? | stage 1, `chip_rev` | A1: **A4** by picotool (the SDK's `rp2350_chip_version()` reads 3). No E9 |
| What does the temperature sensor's raw count say the 3.3 V rail is? | stage 1 | A1: 860-866, about 3.24 V at an assumed 40 C die. A meter reads 3.308 V, so the die was nearer 32 C |
| How far is the crystal from 12 MHz? | stage 1 | A1: +1.4 to +1.8 ppm against `bell`'s clock |
| How long from reset to USB configured? | stage 1, `usb_ready_ms` | A1: 940 ms through a hub three levels deep (expected 150-300); to measure on a port of the PC itself |
| Does `picotool reboot -f -u` reach the reset interface (the udev rule)? | stage 1 | yes, given our USB IDs: `picotool reboot -u -f --vid 0x1209 --pid 0x0001 --ser SERIAL` put A1 in BOOTSEL, and `-a` (from 0.4.6) rebooted it into the firmware (2026-11-19). Without `--vid`/`--pid` picotool finds no board; with several plugged in it needs `--ser` |
| Does the failsafe work: three hangs land in BOOTSEL? | `run.py failsafe` | A1: yes, each hang caught at 2.03 s |
| Is +5V_GPIB above 4.75 V on this cable and port, bus on? | stage 1b | A1: **yes, 5.144 V**, with VBUS 5.159 V through a hub three levels deep (5.202 V with the bus off). Q1 drops 15 mV |
| The ripple on +1V1 with the substituted L1, bus off and on | stage 1b | A1: 2.5 mV rms on and off; at most 48 mV pp (hand-held probe, full bandwidth), against 60. DC 1.10-1.11 V |
| Does R21 back-power +5V_GPIB through the SN75161B's DC input with the bus off (`PIN_AUDIT.md`)? | stage 1b, TP4 bus off | A1: **no**, 0 V on a meter |
| How fast does +5V_GPIB fall when Q1 opens (firmware waits 3 ms)? | stage 1b, the scope on TP4 | A1: below 1 V in 0.36 ms, 0.5 V in 0.93 ms, 0.2 V in 2.9 ms (on the 33120A's bus, 2026-11-18): 3 ms is enough. Rises to 4.9 V within a millisecond; IFC follows at 6 ms (2.14) |
| The board's current, idle and with the bus on (the descriptor asks for 300 mA) | an inline USB meter, if one is at hand | |
| Does a free bus read as free (section 2.4)? | stages 1, 4 | A1: **yes** on the E3646A's bus (one device, no controller): `++t power 1` took it. Stage 4 again |
| A real instrument through the soldered plug | the E3646A, by hand (2026-11-18), before stage 4 | A1: **yes**. Output 2 stepped into 1.5 Ω and read back within 1 % of the same supply over RS-232; 5999 bytes out, 1540 in, no timeout, no "no listener" (`results/2026-11-18/134503_e3646a_A1.json`). So the plug is the right way round and DIO1-8, DAV, NRFD, NDAC, ATN and the supply's EOI pass. Later that day SRQ (raised by `*OPC` with `*SRE 32`, serial poll 96, released by the poll) and EOI sent by A1 (a `*IDN?` ended by EOI alone was answered) passed too (`140851_e3646a_speed_A1.json`). Not shown: IFC, REN |
| Do the plug's pins, press-fitted, hold the board square in the base? | stage 2 | |
| Queries per second against the Prologix's 31 | stage 4 | **A1 on the 33120A: 44.7 and 44.9 `*IDN?` a second** (2026-11-18, `results/2026-11-18/142450_gen_A1.json`, `143954_gen_A1.json`). On the E3646A: `*OPC?` 29/s, `VOLT?` 24/s, `*IDN?` 16/s, all set by the supply: a capture shows A1 taking each byte in about 1 µs, the supply 90 ms to start answering `*IDN?` and 75 µs to take each byte sent to it. A1's own round trip (`++ver`) is 0.24 ms |
| 16,000 points: how long, against the Prologix's 7 to 9 s? | stage 4 | A1: 9.6 s, then **8.1 s** once lab-instrument-control stopped re-asking during the upload (2.13). The scope saw the 16,000 points played as sent (correlation, `143954_gen_A1.json`) |
| The Lite's low level on a real bus (0.22 V expected with one instrument) | stage 6 | |
| Does it work on macOS and on Windows 10/11 as `README.md`'s steps say: no driver, the port found by itself? | a Mac and a Windows PC, a board and any instrument | **Windows 10: yes** (2026-11-21, 2.18): no driver, COM3-5, found by serial number, the examples and the tools run, a firmware update by copying the `.uf2`. macOS and Windows 11: not yet run |
| Do KE5FX's GPIB Toolkit and EZGPIB find it on Windows? Both raise RTS and wait for CTS, which a CDC serial port does not have | a Windows PC, `tools/gpib_report.py` first (`COMPATIBILITY.md`, plan A) | **yes** (Windows 10, 2026-11-21, 2.18): Windows shows CTS when the device signals DSR. KE5FX's tools never look; EZGPIB, unpatched, found A2 once DSR was on. From 0.6.1 DSR and DCD are on always, so neither needs a setting. Do not apply the AR488 patch |
| Do other people's Prologix libraries drive it? | `sim_board`, then a board | on the simulated boards **yes**: PyVISA 1.16.2 with pyvisa-py 0.8.1, PyMeasure 0.16.0 and prologix-gpib-async 1.5.0, 29 checks on each board (`firmware/test/compat_check.py`, 2026-11-20). **On boards, yes**: PyVISA and PyMeasure on the 3325B and the 5370B, under Wine and on Windows 10 (2026-11-21). prologix-gpib-async not yet on a board |
| Does USBTMC work with an instrument, and with NI's, Keysight's and R&S's VISA? | a board on the bus (`COMPATIBILITY.md`, plan C), and a Windows PC (plan A) | **with instruments on Linux, yes** (2.19, 0.6.3): the kernel's driver and R&S VISA with the 3325B, 5370B and 5316B, SRQ included; python-usbtmc and pyvisa-py within their libraries. Two faults fixed on the way (0.6.2, 0.6.3). NI's and Keysight's VISA, Windows, macOS: not yet run |

## 4. From `DESIGN_NOTES.md` section 6, for the record

A USB PID of our own; an ESD array on USB (USBLC6) if a board dies of it; a smaller,
cheaper Lite on two layers; the SN75162B (1.4 above); and in firmware a PIO bus engine,
USBTMC/USB488 beside the serial port, device mode, and A/B images.
