# The housing

Two parts for JLC3DP's MJF PA12 (nylon), drawn in FreeCAD's Python from the board's
own placement (`gen/placement.py`) and the plug's dimensions (`gen/footprints.py`, from
NorComp's drawing and 3D model). One base fits both boards; each has its own lid:

| part | what it does |
|---|---|
| `out/gpibridge_base.step`, `.stl` | the side toward the instrument. Its 3.5 mm front plate is what the plug's flange bears on, so plugging in pushes on the housing, not on the 24 solder joints. The board lies on the plate, inside 1.2 mm walls. The plug's body passes through it with 0.3 mm all round. |
| `out/gpibridge_lid.step`, `.stl` | GPiBridge's cover: the USB-C through the end wall (its face flush with the wall), openings over the two debug connectors (the cables plug in from above), holes over the three LEDs and over BOOT (press it with a paperclip), and two counterbored M2 screw holes. Labels engraved 0.5 mm deep. |
| `out/gpibridge_lite_lid.step`, `.stl` | the same cover for GPiBridge Lite, engraved "GPiBridge Lite" |

Outside: 62.6 x 28.2 mm, 11.0 mm from the flange to the lid's top; the plug's D shell
stands 8.5 mm out of the front, as on a GPIB cable.

```
python3 enclosure/build.py      the two parts, the board's 3D model, and CHECK.txt
python3 enclosure/render.py     pictures, by KiCad's renderer (out/render_*.png)
```

`build.py` exports each board with every part's 3D model (KiCad's STEP export) and
intersects it with the base and its lid. `out/CHECK.txt` must say *no overlap*. It does,
for both boards, with 0.38 mm over the tallest part (the debug connectors, 4.32 mm).
When `../reference/` has NorComp's own 3D model of the plug (`111-024-113L001.STEP`,
from Digi-Key; not committed), it is put in place too, its flange on the base's face:
no overlap, and 0.30 mm between its body and the opening at the closest.

## Ordering, or printing it yourself

It is drawn for 3D printing, not machining: JLC3DP's MJF (powder-bed nylon), which needs
no supports.

**From JLC3DP.** Upload the `.stl` files: one base for every adapter, of either kind, and
the lid for each board (for the first order, two of each board: four bases, two of each
lid). Choose MJF, PA12 (grey, or dyed black). The walls are 1.2 mm against their 0.8 mm
minimum, and the engraving is 0.5 mm deep. The title's strokes are 0.8 mm wide, but the
small labels' horizontal strokes are 0.35-0.42 mm, under JLC3DP's 0.5 mm guideline for
engraved detail, so those may come out faint.

**On an FDM printer** (a Bambu Lab, say) it prints without supports too:
- **PETG or ASA, not PLA.** PLA softens at about 55 °C and creeps under the screws
  below that; the back of a working instrument can run warm.
- **The base on its front face, the lid on its top face.** The only overhangs are then
  the 0.4 mm step in the plug's opening and a 1 mm ring where each lid boss starts over
  its counterbore.
- **0.12-0.16 mm layers.** The engraving faces the bed: the title prints well, the
  2-2.6 mm labels cleanly only from a 0.2 mm nozzle.
- **Fits.** The board has 0.15 mm all round in the base, and FDM prints inside edges
  about 0.1 mm small. If the board does not drop in, print again with the slicer's
  X-Y hole compensation at +0.1 mm. Try a plug in the base's opening (0.3 mm clear)
  before printing four.

Two **M2 x 8 thread-forming screws** (pan head up to 4.0 mm across, or cheese head) hold
it together. They pass through the lid and the board and cut their own thread in the
base's 1.7 mm pilot holes: 1.7 mm of thread, with the tip 1.3 mm short of the holes'
bottoms (`out/CHECK.txt` says so on every build). An M2 x 10 would bottom out in the
pilot hole before its head seated.

## Putting it together

The plug is soldered last, in the base, so that its height is the housing's (as on
UsbGpib):

1. JLCPCB fits every part except the plug.
2. Push the plug's rear body through the base's opening from the front. The flange
   lies against the base's front face, with **contact 1 on the same side as the
   board's silkscreen "1"**: the D's wide side toward the board's top edge.
3. Lay the board into the base, with the plug's 24 pins up through it, and press it
   down until it rests on the plug's standoff plate. The pins are 1.0 mm wide for their
   first 0.5 mm (NorComp's 3D model), so they grip the 1.00 mm holes. Solder two
   first: the one in the hole marked "1", and in the row nearer the LEDs the second
   from the USB-C end (contact 23, ground). Then, on a meter's beep range against GND
   (TP5), at the plug's face at the USB-C end, the second contact in along the D's
   narrow side beeps and the second along its wide side does not. The pins fit either
   way round; turned round, the readings swap (`HANDBOOK.md`, step 5). Then solder the
   rest from the top.

The base cannot be added afterwards: its plate lies between the flange and the board,
and the flange (54.7 x 15.3 mm) is bigger than the opening (33.3 x 14.9 mm). The plug's
own standoff sets its height (its flange is 3.50 mm above the board, the plate's
thickness), so a board meant to stay bare is soldered without one.
4. Put the lid on, and drive the two screws in.

To take it out of an instrument, pull on the housing. The plug's flange cannot be
clamped from the front (the instrument's own flange sits there), so the pull goes
through the solder joints, as on every GPIB-to-USB adapter of this shape. Jack screws
cannot be fitted: the flange's holes fall over the board's USB and UART circuits.

## Rev B (GPIBRIDGE_REV=B)

![GPiBridge rev B in its housing](../docs/images/revb_housing.png)

Rev B's board (`REVB_SIZE.md`) lies between the plug's two lock screws, with parts on
both sides and the USB-C standing up, so its housing is new: `housing_b.py`, run by
`build.py` with `GPIBRIDGE_REV=B` in the environment. Rev A's files are not rewritten.
Each board has its own base and lid:

| part | |
|---|---|
| `out/revb_gpibridge_base.step`, `.stl` | GPiBridge's base: from the plane of the flange's back face to the board's top face |
| `out/revb_gpibridge_lid.step`, `.stl` | GPiBridge's lid |
| `out/revb_gpibridge_lite_base.step`, `.stl`, `out/revb_gpibridge_lite_lid.step`, `.stl` | the same for GPiBridge Lite |
| `out/revb_CHECK.txt` | what the parts collide with (must be nothing) |

**Outside: 52.9 x 21.1 mm, 10.5 mm from the flange's back face to the lid's top** (rev A:
62.6 x 28.2, 11.0 from the flange). Against the plug's flange (54.7 x 15.3 mm) it is
0.9 mm inside each end and 2.9 mm inside the bottom edge. It reaches 8.7 mm past the
flange's top edge, the board's height above the flange plus a wall, and nothing toward
the instrument: its front face is the flange's back face. The USB-C stands 1.0 mm out of
the lid. The lock screws' heads sit in notches at the ends, their tops 0.4 mm under the
USB-C's. Nothing else rises within 1.0 mm of the USB-C's mouth, neither the housing nor
a part on either board. So a plug of any size seats, and so does a right-angle adapter
turned any of its four ways: the check puts a 40 x 40 mm block on the mouth.

**The base** bears on the flange's two ends, round the lock screws: pushing the adapter
in, or tightening the screws, loads the flange, not the solder joints. Under the board it
is solid wherever the back has no part. Each part on the back gets a pocket 0.3 mm round
it, cut from the board's own 3D model, so a moved part moves its pocket. Its floor is
0.8 mm. GPiBridge's two side-entry debug connectors (3.05 mm tall) stand in bays open
toward the instrument, where the panel hides them, and closed at the sides. **The lid**
clears the plug's pin tails by 0.3 mm. It has windows over the LEDs and over BOOT's two
pads (the board's silkscreen names them through the windows). The Lite's two top-entry
debug connectors sit in closed pockets under its top, which is 0.88 mm thick over them.
A rib between the plug's two rows of pins presses the board onto the plug. The wall along
the board's bottom edge, over the plug's body, is the lid's: it rests on the plug's
standoff plate, where the base has no room. Engraved: the board's name.

**The debug connectors (J3 SWD, J4 UART) are used with the case off** (Jason,
2026-11-21). The housing has room for them but no opening for a cable: take the lid off
(the Lite), or the base (GPiBridge, whose connectors are underneath).

**The lip.** The joint between base and lid does not meet the board at its top face, where
the transceivers' logic-side pads are 0.3 mm from the edge. The lid's wall wraps the
board's edge and comes 1.0 mm down over a rim of the base under the board (0.1 mm apart).
Along the joint, from outside to those pads, is about 4.2 mm, where it was 1.65 mm. The lip
lies inside the wall's own 1.2 mm, so the outline is as it was. Over the plug's body,
along the bottom edge, the lid's wall still stops on the body.

**Screws.**
- **Two lock screws, M3.5 x 0.6 x 12 mm under the head, with a knurled head about 7 mm
  across and 4 mm tall**: GPIB's metric screw. They reach 4.1 mm into the instrument's
  stud (the housing and the flange take 7.9 mm). Older US instruments use 6-32 UNC, also
  about 3.5 mm; measure the studs before ordering screws (`bringup/REVB.md` 1.7).
  `build.py`'s `params_b()` holds the size, length and head.
  - **NorComp's flange holes are 3.2 mm. Open them to about 3.7 mm (a 3.7 mm or #27 drill)
    before the plug goes in**, or an M3.5 or 6-32 screw will not pass. `revb_CHECK.txt`
    reports the steel in the way: 4.3 mm3 for the two.
  - Each bore has a 0.8 mm ring of 3.2 mm in the base, near the front. The thread cuts
    through it once, and it then holds the screw in the housing when the adapter is out
    of an instrument. A captive thumbscrew with an unthreaded neck turns freely in it.
- **Two M2 x 6 thread-forming screws** hold the lid to the base, from the front, in the
  housing's top corners above the flange. They have 5.0 mm of thread in the lid, and the
  tip stops 0.6 mm short of the pilot hole's end.

**Putting it together** (the plug is soldered last, as on rev A):
1. JLCPCB fits every part except the plug.
2. Open the plug's flange holes to 3.7 mm. Push its rear body through the base's opening
   from the front, so the flange lies against the base's front face: the D's wide side
   toward the board's top edge, contact 1 at the USB-C end.
3. Lay the board into the base, the plug's 24 pins up through it, and press it down onto
   the plug's standoff plate and the base. Solder the pins from the top.
4. Put the lid on, and drive the two M2 screws in from the front.
5. The lock screws go in through the lid's end notches, last.

**Printing.** Both parts print without supports: the base on its front face, the lid on
its top. On an FDM printer, the lid's head notches leave a 7.6 mm bridge over each one.
The base's floor is 0.8 mm, JLC3DP MJF's minimum: on FDM print it with four 0.2 mm
layers. Otherwise, as for rev A above.

**Not checked:** the lock screws against a real instrument's studs (nobody has measured
one).
**Checked by geometry alone:** a real cable's plug. The check covers any plug whose
overmold starts at the receptacle's mouth, as every one does.

## Fonts

`fonts/DejaVuSans-Bold.ttf` is DejaVu Sans Bold (Bitstream Vera licence, in
`fonts/DejaVu-LICENSE.txt`), kept here so that the labels come out the same on any
machine.
