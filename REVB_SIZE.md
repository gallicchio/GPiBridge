# Rev B: how small can the board be?

*2026-11-20 and 21 (Prompts 54 and 55). Rev B's planned changes
(`bringup/REVB.md` section 1) except the right-angle plug, on the smallest board
the parts allow; then (Prompt 55) the silkscreen, the JLCPCB release, the housing,
the firmware that reads it, and a review. Nothing has been ordered.*

**State (2026-11-21):** both boards placed, routed, silkscreened and released
(`mfg/release-revB/`, `mfg/release-lite-revB/`), every gate passing; a housing
for each (`enclosure/housing_b.py`), checked against every part, NorComp's plug,
the lock screws and a USB-C cable's overmold; firmware 0.6.0 reads the board's ID
and rails (`firmware/BOARD_ID.md`); reviewed by three fresh readers ("The review",
below). Before ordering: U3 (SN75161B) has no stock at JLCPCB, and the lock
screws want NorComp's flange holes opened (both below).

**Result: 42.7 x 18.45 mm for both boards, against rev A's 60.0 x 25.5 mm: half
the area.** Both are placed and routed, every net joined, and pass the checks
listed under "What was checked". The Lite came out the same size as GPiBridge,
not smaller: "Why the Lite is not smaller" says why, and what a smaller one needs.

![rev A and rev B on the plug's flange](docs/images/revb_size.png)

| | rev A | rev B, GPiBridge and Lite |
|---|---|---|
| board | 60.0 x 25.5 mm, 1530 mm2 | 42.7 x 18.45 mm, 788 mm2 |
| above the flange | 9.85 mm | 7.36 mm |
| below the flange | 0.35 mm | nothing: the edge is 4.2 mm inside it |
| past the flange's ends | 4.65 mm left, 0.65 mm right | nothing: 6.0 mm inside, each end |
| lock screws | none, and no holes for them | pass the board's two ends |
| USB cable | out of the left end, along the panel | straight out of the back |
| parts | all on top | GPiBridge: 24 on top, 46 on the back. Lite: 44 and 25 |
| layers | 4 | 4: top, ground, signals, bottom (ground, and a 3.3 V island) |
| vias | 0.45 mm on 0.25 mm | the same, and 24 of 0.35 mm on 0.2 mm (the Lite: 23), most of them the RP2354A's fan-out |

Build both with `python3 build.py --revb` (library, schematic, board, release,
housing), or one step by hand with `GPIBRIDGE_REV=B` in the environment (and
`GPIBRIDGE_VARIANT=lite` for the Lite). Rev A's files are not written by a rev B
build.

## What sets the size

Measured on NorComp's plug (`gen/footprints.py`): 24 pins in two rows, 23.76 mm
long, 4.29 mm apart; a steel flange 54.7 x 15.3 mm, 3.5 mm above the board, its
two lock-screw holes 46.70 mm apart; the plug's body covers the back of the
board wherever the board is within 7.15 mm of the plug's axis; the pins stand
3.9 mm proud of the top of the board, so nothing sits over them.

1. **The lock screws** (REVB.md 1.7). A board no wider than 42.7 mm lies between
   the two screws, which then pass its ends in the housing: no holes in the
   board, nothing to route round them.
2. **Nothing past the flange to the left, the right or below.** The pins are
   along the bottom edge: the board ends 3.45 mm below the plug's axis.
3. **The two SOIC-20W transceivers** (11.4 mm across their pads, 12.8 mm long)
   cannot stand over the pins, nor on the back (the plug is there), nor at the
   ends (the screws are there). They stand in a row above the pins, their top
   pads 0.3 mm from the top edge and their bus pads 0.2 mm from the plug's.
   **That row is the board's height.**
4. **The USB-C stands up**, out of the back (Korean Hroparts TYPE-C-31-D-06,
   6.4 mm tall, JLCPCB C2689964), in the bottom right corner beside the pins:
   the cable leaves as a GPIB cable's would.
5. **Parts on both sides.** On the back, above the plug's body and in the two
   strips beside it: the capacitors, the 5 V switch, the 3.3 V regulator, the
   ADC's dividers, the crystal and (GPiBridge) both debug connectors, side
   entry, their cables leaving over the top edge.

**An alternative without lock screws,** not built: the transceivers at the two
ends of the pin field, on the plug's axis, and the RP2354A above the pins: about
51 x 15 mm, 4 mm above the flange instead of 7.4. The screws would pass through
the transceivers.

## Rev B's changes, and what the study did with each

| REVB.md | change | here |
|---|---|---|
| 1.1 | a jack on each rail | **none**: no room. The ADC reads the rails instead (1.2). To be weighed |
| 1.2 | the board measures itself | VBUS and +5V_GPIB through 100 k / 100 k and 10 n, +1V1 through 10 k, on GP26-28. No shunt |
| 1.3 | witness hole for the plug's "1" | not done |
| 1.4 | SN75162B | not done: none in stock at JLCPCB (2026-11-20), and it is a 24-pin package |
| 1.7 | holes for captive lock screws | the board lies between the screws: none needed |
| 1.8 | board and revision ID | GP29: 10 k and 4.7 k (1.06 V GPiBridge rev B, 2.24 V the Lite) |
| 1.9 | the form | this study |
| - | BOOT button | two pads to bridge with tweezers |
| - | debug connectors | GPiBridge: side entry (SM03B-SRSS-TB), on the back. Lite: rev A's top entry, on top |
| - | LEDs | 0402. USB and ERR in the top left corner; BUS between the RP2354A and the pins (the Lite: with the other two) |
| - | test points, M2 holes | none |

The GPIO map is rev A's, so one firmware image runs both; it reads GP29 to tell
them apart. The firmware does not read rev B's ADC pins yet.

## The layout (GPiBridge)

![GPiBridge rev B, top](docs/images/revb_board_top.png)

Seen from the top, the plug underneath. KiCad's picture shows the plug's flange
and shell behind the board; most of rev B's parts have no 3D model yet and show
as bare pads.

- **The RP2354A** at the top left, turned as on rev A, 4 mm in from the left
  edge. Raspberry Pi's regulator below it, beside the pins; the two transceivers
  to its right, above the pins; the USB-C at the bottom right.
- **Its fan-out is planned line by line** (`gen/routes_b.py`), with 0.35 mm vias:
  - right side: twelve lines straight into the ribbon under the transceivers;
  - top side: REN and IFC along the top edge into the ribbon; XIN and XOUT along
    the edge to the crystal's block; the other six into two rows of vias and
    east on the signal layer to a row of vias under the transceivers;
  - left side: eleven lines into two columns of vias. DC, PE and BUS_PWR_EN go
    east under the chip on the signal layer, one between each two rows of the
    exposed pad's vias. The two LED lines go west on top to the LEDs. TE_DATA,
    TE_CTRL and the 5 V's sense line go south round the chip's corner, east
    below it, and up to lanes under the transceivers. VBUS's sense line and the
    board's ID go west on the back to their resistors.
- **Under the RP2354A, on the back:** one capacitor for each supply pin, its
  ground pad on the copper of one of the exposed pad's nine vias.
- **The 3.3 V is one island on the back:** a square under the chip, a strip west
  below the fan's last via, and a column down the left edge to the regulator's
  output. The router and the ground fan-out are kept off it.
- **VBUS** runs from the USB-C to the regulator along the gap between the
  plug's rows, on the back, 0.3 mm wide. The USB pair runs along the same gap
  on top, with its two 27 R at the left end.
- **Bus side:** a via under each transceiver pin; nine lines run down the back
  to their contacts in order; REN, ATN, SRQ and DIO5-8 cross on the signal
  layer (these seven are the router's work, as are both boards' last short joins).

## The layout (GPiBridge Lite)

![GPiBridge Lite rev B, top](docs/images/revb_lite_board_top.png)

The same outline and the same corner round the RP2354A, so one housing fits
both. East of the chip:

- the ribbon runs as on GPiBridge, and each line rises at the top edge into its
  100 R; a via above the resistor takes it to the back, where all fourteen run
  down under the ribbon and fan out to their contacts in the contacts' order.
  REN reaches the lower row between contacts 10 and 9; DIO5-8 go round the east
  end of the upper row;
- ATN and SRQ come down the signal layer east of the debug connectors and back
  west below them to their resistors, beside their contacts;
- the debug connectors are rev A's top-entry ones, on top, below the ribbon;
- the BUS LED hangs on BUS_PWR_EN, a third column beside USB and ERR;
- VBUS's line along the gap is on the signal layer (the bus lines have the back).

## What was checked

On both boards, 2026-11-21, KiCad 10.0.7:

| check | GPiBridge rev B | Lite rev B |
|---|---|---|
| `tools/sch_check.py` (ERC) | 0 items | 0 items |
| `tools/check_pins.py` | all agree with the datasheets | all agree |
| `tools/check_place.py` (courtyards, pad gaps, edges) | 0 problems | 0 problems |
| nets with unjoined pieces | 0 | 0 |
| `tools/pcb_check.py` (DRC with schematic parity) | **0 items**; 3 excluded as reviewed | **0 items**; 3 excluded as reviewed |
| `tools/check_plug.py` | the pattern of UsbGpib V2's working board | the same |
| the silkscreen placer (`gen/silk.py` `labels_b`) | every label placed, 0 problems | the same |
| `mfg/make_release.py` gates (codes, descriptions, DRC, fills) | pass | pass |
| `mfg/footprint_check.py` (each ordered part on its copper) | no part wants a hole; 3 notes | no part wants a hole; 2 notes |
| the housing's check (`enclosure/out/revb_CHECK.txt`) | 0 overlaps | 0 overlaps |
| `tools/via_in_pad.py` (pads within 0.15 mm of a via hole) | 0 | 0 |
| a second build | byte for byte the same | byte for byte the same |
| copper | 532 tracks, 99 vias | 435 tracks, 83 vias |

**The USB-C's footprint was wrong, and is mended.** Drawn first from JLCPCB's land
pattern as `mfg/footprint_check.py` read it, its four shell legs were surface pads.
HRO's drawing (TYPE-C-31-D-06, 2020-11-02) shows them as through-hole legs, 0.95 mm
long, in plated slots 0.85 x 0.60 mm: the connector would have stood on its legs, its
contacts 0.95 mm above their pads. JLCPCB's data has the slots too; the reader knew
only round drills, and now reads slots. The legs end inside the 1.6 mm board (HRO
draws for 0.8 mm) and are soldered from the top. After the review the slots became
round 0.80 mm plated holes and the right peg's slot a 0.70 mm hole (JLCPCB's slot
rules); the left holes' rings on the back are under mask, the right ones open. The corner round the USB-C was re-placed and re-routed for the slots;
on the Lite, DIO5-8 now cross to the lower row on In2 (three lines fit past the
slot east of contact 1, not four).

**Three DRC findings on each board are excluded as reviewed** (`gen/board.py`
`REVIEWED`, with their reasons in the project file; `tools/pcb_check.py` lists them
apart): the USB-C's two left shell slots and its left peg hole lie under the plug's
standoff plate. The legs and the peg end inside the board, and the slots' back rings
are under mask, so nothing stands proud under the plate.

**Rev A still comes out as it was.** Both rev A boards were rebuilt from this
tree in a copy: both schematics byte for byte as committed, and every track,
via and footprint (with its UUID) the same. Two things had broken that on the
way, and are mended: ten new footprints in rev A's library
folder (now in `hardware/lib/GPiBridgeB.pretty/`), and two lines moved in
`gen/schematic.py`. The whole rev A board file cannot be compared on this
machine: its KiCad writes the fills and some properties differently.

## Silkscreen

Every label is placed by `gen/silk.py`'s placer, which refuses any spot over a pad,
a via, a part or another label. On top: the LEDs' meanings under their columns
(1.08 mm apart so that each 0.8 mm label fits), BOOT, pin 1 of each transceiver
(the RP2354A's footprint has its own), the plug's contacts 1, 12 and 24, the name,
revision and date in the corner beside contact 12, and the repository between the
plug's rows. On the back: UART and SWD on each connector's outer side, and "the
plug goes on this side" between the rows. The authors and the licences do not fit;
the repository says them. The plug's own silkscreen (its 54.7 mm flange) is
dropped: it is wider than the board.

## The release

`mfg/release-revB/` and `mfg/release-lite-revB/`, made by `mfg/make_release.py`.
What the notes say to order:
- **4 layers, ENIG, and JLCPCB's 0.2 mm via option** for the 24 vias of 0.35/0.20 mm.
- **Standard PCBA, both sides, on a panel.** Standard PCBA's smallest board is
  70 x 70 mm ([JLCPCB](https://jlcpcb.com/capabilities/pcb-assembly-capabilities)):
  "Panel by JLCPCB", 2 x 3 boards, 3 mm apart, 88.4 x 71.3 mm with its rails, mouse
  bites (V-cut wants copper 0.4 mm from the cut; this board has 0.3), tabs only where
  the notes say. JLCPCB's quantities count panels: the minimum order is 5 panels (30
  boards), 2 of them assembled (12 boards).
- **U3, the SN75161B, has no stock at JLCPCB** in any SOIC-20 listing (2026-11-21):
  their global sourcing, consigned parts, or U3 soldered by hand. U2 (SN75160B)
  had 38.
- **Rotations:** rev A's readings carry over to the "_Tight" copies of the same
  footprints. The new parts' corrections are predicted from JLCPCB's drawings and
  listed in PLACEMENT_CHECKS.txt to look at in the preview, with every polarized
  part on the back (rev A placed nothing there). JLCPCB numbers the yellow LED's
  cathode pad 2, as it did rev A's: by its cathode mark it needs no correction,
  and a fit by pad number would have reversed it.
- About $238 for 30 boards with 12 assembled (GPiBridge), $161 (the Lite): an
  estimate, Standard PCBA's fees to be read off the cart.

## The housing

`enclosure/housing_b.py` (`enclosure/README.md`, "Rev B"): a base and a lid for each
board, 52.9 x 21.1 mm, 10.5 mm from the flange's back face to the lid's top (rev A's:
62.6 x 28.2 x 11.0).
- The base bears on the flange's two ends, round the lock screws.
- Nothing reaches toward the instrument past the flange's back face.
- The USB-C stands 1.0 mm out of the lid.
- The lock screws are M3.5 x 0.6 x 12 mm with knurled heads, sunk in notches at the
  ends so that a USB-C cable's overmold clears them, and held in the housing by a
  narrow ring in each bore.
- NorComp's flange holes are 3.2 mm and must be opened to about 3.7 mm for M3.5 or
  6-32 screws (the check reports the flange steel in the way).
- Its check finds no overlap with any part on either board, with NorComp's own plug
  model, the screws, or the overmold.
- The joint between base and lid is a lip: the lid's wall wraps the board's edge and
  1.0 mm of a rim of the base. It lengthens the path from outside to the transceivers'
  logic-side pads from 1.65 to about 4.2 mm, inside the same outline.
- The debug connectors are for use with the case off: room for them inside, no opening
  for a cable, and no UART or SWD on the lid.

![rev B housing](docs/images/revb_housing.png)

## The review

Three fresh readers (2026-11-21), each given the files and the checks to redo from
the datasheets, none of the author's conclusions; read-only.

**The schematic and parts:** no wiring or part-value error. Checked from the
datasheets: every IC's supply pins by voltage, USB D+/D- and CC from the connector
to the chip, the IEEE-488 contacts against IEEE 488.1, the USB-C against HRO's
pinout, the new ADC pins' limits, and every LCSC code (all resistors 1%). Every net
other than GP26-29 is identical to rev A's working boards. Acted on: R18 (the green
BUS LED) is 4.7 k on GPiBridge rev B, as the 0402 green is ten times as bright as the
yellow and red; the schematics were regenerated with the day's date. Not acted on,
for Jason: no 10 nF on GP28 (the firmware averages); no TVS on VBUS and the
transceivers straight from VBUS (as rev A).

**The layout and release:** nothing that would stop the board working. Acted on:
- the release counted boards where JLCPCB counts panels: now 2 x 3 boards a panel
  (88.4 x 71.3 mm), and every quantity, stock and cost line counts boards from panels;
- the USB-C's right peg slot (0.72 x 0.52) is under JLCPCB's 1.0 mm unplated-slot
  minimum, and its plated shell slots break their length rule: now round holes (pegs
  0.52 and 0.70 mm, legs 0.80 mm in a 1.35 x 1.20 pad);
- a via 0.01 mm from the crystal capacitor C5's pad, and nine capacitors under the
  RP2354A 0.05 mm from its exposed pad's vias (under JLCPCB's 0.10 mm mask web): all
  moved, and `tools/via_in_pad.py` now measures every pad against every via hole (0
  within 0.15 mm on either board);
- ground vias beside U2's capacitors C22 and C23 (their return ran 7 mm through the
  pour);
- C18 overlapped pin 45 beside pin 46 (another net): moved, joined by a track;
- the LEDs' resistors 0.02 mm from the LEDs: moved apart;
- where the panel's tabs may go, and to file the nubs flush (the lock screws pass
  0.25 mm from the board's ends);
- the USB-C's right shell holes are open on the back, so solder can be added by hand:
  the legs (for a 0.8 mm board) end inside this 1.6 mm one, and paste alone fills
  about a fifth of the hole.
Not acted on: silkscreen text 0.8 mm (JLCPCB's page says 1.0; 0.8 printed well on the
earlier boards); the USB pair is about 120 ohm differential (full speed does not care).

**The firmware** (0.5.0's USBTMC and 0.6.0's board detection): board detection and the
settings layout sound; nothing that would harm hardware outright. Sent back and
being fixed: the 5 V watch did not run during a bus transfer (rev B), and USBTMC and
the serial port shared one address and one service-request state.

## Before ordering

- **U3, the SN75161B:** no stock at JLCPCB. Global sourcing, consigned parts, or by hand.
- **The lock screws:** M3.5 (or 6-32) needs NorComp's 3.2 mm flange holes opened to
  3.7 mm; measure the lab's instruments' studs first (`bringup/REVB.md` 1.7).
- **The placement preview:** the parts in `PLACEMENT_CHECKS.txt` (the new LEDs, the
  USB-C, everything polarized on the back).
- **The panel's tabs**, as the release notes say, and JLCPCB's 0.2 mm via option.
- **Print the housing once** before ordering a batch: the debug cables' plugs are not
  modelled, and the fits are drawn from the models.

## Why the Lite is not smaller

Without the transceivers the Lite's height is set by the RP2354A, its
regulator below it and the pins: the same corner as GPiBridge's. On that
corner the Lite's bus lines need the room the transceivers leave, because the
lines leave the RP2354A in the opposite order to the plug's contacts and every
one has to change layer once on the way.

A Lite no taller than the flange looks possible, on a floorplan of its own:

- the RP2354A beside the pin field, not above it, on a board about 15 mm tall
  and as long as the flange allows (the flange hides it);
- the ribbon on the far side of the pin rows from where it is now, where the
  lines meet the contacts in the contacts' own order;
- test pads in place of the two debug connectors, which fit nowhere on it;
- a lock screw passing 2 mm from the RP2354A, or no lock screws.

That is a new placement and a new route plan, with the regulator's and the
crystal's blocks moved. It was worked through on paper only (2026-11-21); the
numbers above are estimates, and nothing of it is built.

## What it took (for the next board)

- The first plans left the long lines to the router. It joined them, but
  through extra vias and across the 3.3 V island, and KiCad's check showed 49
  items. What closed it was planning every line that leaves the RP2354A to its
  end, and moving parts to the pins they belong to (the LEDs, the two dividers,
  DC's pull-up), so that no long line had to share the gap between the plug's
  rows with the bus lines that cross it.
- `tools/islands.py NET` lists a net's pour islands and what stands in each:
  KiCad's "missing connection between zone and zone" does not say which.
- `tools/plot_routes.py` draws a window of the board with every net named.
