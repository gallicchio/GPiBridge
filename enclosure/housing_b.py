"""Rev B's housing, in FreeCAD (run by enclosure/build.py through freecadcmd when
GPIBRIDGE_REV=B).  Rev A's is housing.py, left as it was.

Frame: KiCad's STEP frame with the drill origin at the board's bottom-left
corner: X right, Y up, Z up from the board's bottom face.  The plug is below
the board (Z < 0), its mating face toward the instrument.

Rev B's board lies between the plug's two lock screws, the plug's pins along
its bottom edge, parts on both sides (REVB_SIZE.md).  Two parts for each board:

    base   from the plane of the flange's back face (Z = -3.5, the plug's own
           standoff height) to 1.0 mm short of the board's back face, and a rim
           under the board up to it.  It holds the board on solid PA12 everywhere
           the back has no part (a pocket for each one, cut from the board's own 3D
           model), lets the plug's rear body through, and bears on the flange's two
           ends, round the lock screws: pushing the adapter in, or tightening the
           screws, loads the flange, not the solder joints.  Nothing of it reaches
           past that plane toward the instrument, where the instrument's receptacle
           and panel are.
    lid    its wall round the board's edge and 1.0 mm down over the base's rim (the
           lip); its ceiling 0.3 mm over the plug's pin tails; the USB-C standing
           through it; windows over the LEDs and BOOT (the board's own silkscreen
           names them); a rib between the plug's two rows of pins that clamps the
           board onto the plug; at its bottom edge, over the plug's body, its wall
           stops on the body.

The lip (Jason, 2026-11-21): the joint between the two parts no longer meets the
board at its top face, 0.3 mm from the transceivers' logic-side pads, but runs in
under the wall, 1.0 mm down the rim and up the board's edge: about 4.2 mm from
outside to those pads, where it was 1.65.  It lies inside the wall's own 1.2 mm,
so the outline did not grow.

The debug connectors (J3 SWD, J4 UART) are for use with the case off: the housing
has room for them, closed, and no opening to plug a cable into (Jason, 2026-11-21).

Two M2 thread-forming screws, from the front above the flange, hold the lid to
the base.  The two lock screws (M3.5 by default: GPIB's metric screw) pass beside
the board's ends, through both parts and the flange, into the instrument.

Walls 1.2 mm, the base's floor 0.8 mm (JLC3DP's MJF minimum); fits 0.15 mm where
the board slides in, 0.3 mm round parts.  Every face is printable without
supports: the base on its front face, the lid on its top.
"""
import json, math, os
import FreeCAD as App
import Part
from FreeCAD import Vector as V

OUT = os.environ["GPIBRIDGE_OUT"]
P = json.load(open(os.path.join(OUT, "params_b.json")))
W, H, T = P["board"]["w"], P["board"]["h"], P["board"]["t"]

WALL = 1.2            # side walls, the lid's top
FLOOR = 0.8           # the base's floor under the back's parts (JLC3DP MJF's minimum wall)
FIT = 0.15            # board to wall, all round
CLEAR = 0.3           # round parts, the plug's body and the openings
PLATE = 3.5           # board's bottom face to the flange's back face (NorComp: the standoff height)
PINS = P["plug"]["pin_top"]          # the plug's pin tails above the board's bottom face (5.5)
CEIL = PINS + 0.3                     # the lid's ceiling, 0.3 mm over them
Z_FRONT = -PLATE
Z_SPLIT = T           # the board's top face: the lid's openings and its rib start here
LIP = 1.0             # the lid's wall reaches this far below the board's back face, over the base's rim
                      # (no deeper: the M2 heads' counterbores leave 1.0 mm of base under the joint at the ends)
SLIP = 0.1            # the rim to the lid's wall, all round
Z_JOINT = -LIP        # the joint outside the board's outline
Z_TOP = CEIL + WALL
USB_TOP = T + P["usbc"]["h"]          # the USB-C's top, where a cable's overmold begins
HEAD_TOP = min(Z_TOP + 0.6, USB_TOP - 0.4)
HEAD_SEAT = HEAD_TOP - P["lock"]["head_h"]

# the lock screws: GPIB's metric M3.5 x 0.6 by default (older instruments: 6-32 UNC, 3.5 mm too)
LOCK_D = P["lock"]["d"]               # 3.5
LOCK_BORE = LOCK_D + 0.3              # 3.8: turns freely
LOCK_CATCH = LOCK_D - 0.3             # 3.2, 0.8 mm long, in the base: the thread cuts through it once and
CATCH_L = 0.8                         # it then holds the screw in the housing when it is out of an instrument
LOCK_L = P["lock"]["length"]          # under the head
# its head, turned by hand: a knurled head sunk in a notch at the housing's end, open to the
# side for the fingers, its top under a USB-C cable's overmold (which reaches over the right
# screw: USB-C cables' overmolds are up to 12.35 x 6.5 mm)
LOCK_HEAD_D, LOCK_HEAD_H = P["lock"]["head_d"], P["lock"]["head_h"]
# the two M2 x 6 thread-forming screws that hold the lid to the base, from the front
M2_L = 6
M2_CB, M2_CB_D, M2_CLEAR, M2_PILOT = 4.3, 1.5, 2.4, 1.7
M2_TIP = -3.5 + M2_CB_D + M2_L        # the head on the counterbore's floor

# the outline: the lock screws' bores with a wall round them, and the board with its walls
LX = P["lock"]["x"]                   # the two screws' x (board frame)
X0 = LX[0] - LOCK_BORE / 2 - WALL
X1 = LX[1] + LOCK_BORE / 2 + WALL
Y0 = -(FIT + WALL)
Y1 = H + FIT + WALL
R_OUT = 1.5


def Y(y):
    """Board y (down from the top edge) to the STEP frame's Y (up)."""
    return H - y


def rrect(x0, y0, x1, y1, r, z0, z1):
    """A box with rounded vertical edges."""
    b = Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))
    if r > 0:
        edges = [e for e in b.Edges if abs(e.Vertexes[0].Point.z - e.Vertexes[1].Point.z) > 1e-6]
        b = b.makeFillet(min(r, (x1 - x0) / 2 - 0.01, (y1 - y0) / 2 - 0.01), edges)
    return b


def box(x0, y0, x1, y1, z0, z1):
    return Part.makeBox(x1 - x0, y1 - y0, z1 - z0, V(x0, y0, z0))


def cyl(x, y, d, z0, z1):
    return Part.makeCylinder(d / 2, z1 - z0, V(x, y, z0))


def stadium(cx, cy, w, h, z0, z1):
    """A w x h slot with round ends (along X)."""
    return rrect(cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2, h / 2 - 0.01, z0, z1)


PLUG_X, PLUG_Y = P["plug"]["x"], Y(P["plug"]["y"])
RW, RH = P["plug"]["rear"]
FLANGE_W, FLANGE_H = P["plug"]["flange"]
# the plug's rear body passes through the base, CLEAR all round
OPEN = (PLUG_X - RW / 2 - CLEAR, PLUG_Y - RH / 2 - CLEAR, PLUG_X + RW / 2 + CLEAR, PLUG_Y + RH / 2 + CLEAR)
M2_AT = [(X0 + 2.5, Y1 - 3.4), (X1 - 2.5, Y1 - 3.4)]     # above the flange, in the ends' solid corners
LOCK_AT = [(x, PLUG_Y) for x in LX]


# ---------------------------------------------------------------------------
def back_parts(board):
    """The back's parts, as boxes (x0, y0, x1, y1, z): every solid of the board's
    model that hangs below the board and is not the plug (the rear body, its
    standoff, its pins) or in front of the flange."""
    out = []
    for s in board.Solids:
        b = s.BoundBox
        if b.ZMax > 0.02 or b.ZMin > -0.05 or b.ZMax < -3.0:
            continue
        if b.XLength > 15 or b.YLength > 15:                       # the plug's body
            continue
        if b.XMin > OPEN[0] - 0.01 and b.XMax < OPEN[2] + 0.01 and b.YMin > OPEN[1] - 0.01 and b.YMax < OPEN[3] + 0.01:
            continue                                               # inside the plug's opening anyway
        out.append((b.XMin, b.YMin, b.XMax, b.YMax, b.ZMin))
    return out


def merged(boxes, grow=0.3):
    """Boxes (x0, y0, x1, y1) that touch or come within `grow`, merged."""
    out = [list(b) for b in boxes]
    changed = True
    while changed:
        changed = False
        for i in range(len(out)):
            for j in range(i + 1, len(out)):
                a, b = out[i], out[j]
                if a[0] < b[2] + grow and b[0] < a[2] + grow and a[1] < b[3] + grow and b[1] < a[3] + grow:
                    out[i] = [min(a[0], b[0]), min(a[1], b[1]), max(a[2], b[2]), max(a[3], b[3])]
                    del out[j]
                    changed = True
                    break
            if changed:
                break
    return [tuple(b) for b in out]


def bays_of(board):
    """The back's parts too tall for the floor (GPiBridge's side-entry debug
    connectors): each gets a bay through the floor, open toward the instrument (where
    the panel hides it) and closed on every side: a cable goes in with the case off.
    Each must lie at the board's top edge, where its mouth is."""
    tall = [b[:4] for b in back_parts(board) if b[4] - CLEAR < Z_FRONT + FLOOR - 1e-6]
    bays = merged(tall)
    for b in bays:
        if b[3] < H - 1.0:
            print("ERROR: a part on the back at (%.1f, %.1f) is too tall for the base and is not at the top edge" % b[:2])
    return bays


def tall_of(board):
    """The top's parts that reach above the lid's ceiling: the USB-C, which stands
    through the lid, and the Lite's top-entry debug connectors, each in a closed
    pocket in the lid's top: (kind, (x0, y0, x1, y1), its top)."""
    boxes, solids = [], []
    for s in board.Solids:
        b = s.BoundBox
        if b.ZMin > 0.0 and b.ZMax > CEIL - 0.05 and b.XLength < 15:
            boxes.append((b.XMin, b.YMin, b.XMax, b.YMax))
            solids.append(b)
    out = []
    for m in merged(boxes, 0.5):
        top = max(b.ZMax for b in solids if b.XMin >= m[0] - 0.01 and b.XMax <= m[2] + 0.01
                  and b.YMin >= m[1] - 0.01 and b.YMax <= m[3] + 0.01)
        out.append(("usbc" if (m[2] - m[0]) > 8 else "part", m, top))
    return out


def widen(x0, y0, x1, y1):
    """A pocket in the base under the board that comes within 0.8 mm of the rim's side
    is cut through it, out to the lid's wall: no sliver of rim is left."""
    g = FIT - SLIP
    if x0 < -g + 0.8:
        x0 = -FIT
    if y0 < -g + 0.8:
        y0 = -FIT
    if x1 > W + g - 0.8:
        x1 = W + FIT
    if y1 > H + g - 0.8:
        y1 = H + FIT
    return x0, y0, x1, y1


def base(board, bays):
    """`bays`: the side-entry debug connectors on the back (x0, y0, x1, y1): open
    toward the instrument, closed at the sides."""
    b = rrect(X0, Y0, X1, Y1, R_OUT, Z_FRONT, Z_JOINT)
    # the rim under the board, up to its back face: the lid's wall sleeves over it
    g = FIT - SLIP
    b = b.fuse(rrect(-g, -g, W + g, H + g, P["board"]["r"] + g, Z_JOINT - 0.01, 0.0))
    # the plug's rear body and standoff, through; and nothing below the board's bottom edge
    # over them (the lid's wall stops on the body there)
    b = b.cut(rrect(OPEN[0], OPEN[1], OPEN[2], OPEN[3], 1.0, Z_FRONT - 1, 0.01))
    b = b.cut(box(OPEN[0], Y0 - 1, OPEN[2], 0.0, Z_FRONT - 1, Z_SPLIT + 1))
    # a pocket for each of the back's parts, CLEAR round it, down to the floor at most
    n = 0
    for x0, y0, x1, y1, z in back_parts(board):
        if any(x0 >= bx0 - 0.01 and x1 <= bx1 + 0.01 and y0 >= by0 - 0.01 and y1 <= by1 + 0.01 for bx0, by0, bx1, by1 in bays):
            continue
        zb = max(z - CLEAR, Z_FRONT + FLOOR)
        assert z - CLEAR >= Z_FRONT + FLOOR - 1e-6, "a part on the back (%.1f, %.1f) is too tall for the floor" % (x0, y0)
        b = b.cut(box(*widen(x0 - CLEAR, y0 - CLEAR, x1 + CLEAR, y1 + CLEAR), zb, 0.01))
        n += 1
    print("HOUSING base: %d pockets for the back's parts" % n)
    # the debug connectors' bays: through the floor (toward the instrument), not through the wall
    for x0, y0, x1, y1 in bays:
        b = b.cut(box(*widen(x0 - CLEAR, y0 - CLEAR, x1 + CLEAR, y1 + CLEAR), Z_FRONT - 1, 0.01))
    # the lock screws: a free bore, with the catch near the front
    for x, y in LOCK_AT:
        b = b.cut(cyl(x, y, LOCK_BORE, Z_FRONT - 1, Z_SPLIT + 1))
        b = b.fuse(cyl(x, y, LOCK_BORE + 0.02, Z_FRONT + 0.8, Z_FRONT + 0.8 + CATCH_L).cut(
            cyl(x, y, LOCK_CATCH, Z_FRONT, Z_SPLIT)))
    # the M2 screws, from the front: counterbore, clearance hole
    for x, y in M2_AT:
        b = b.cut(cyl(x, y, M2_CB, Z_FRONT - 1, Z_FRONT + M2_CB_D))
        b = b.cut(cyl(x, y, M2_CLEAR, Z_FRONT - 1, Z_SPLIT + 1))
    return b.removeSplitter()


def lid(windows, tall):
    """`windows`: rounded rectangles over the LEDs and BOOT; `tall`: the parts that
    stand through the lid (x0, y0, x1, y1), each with CLEAR round it."""
    l = rrect(X0, Y0, X1, Y1, R_OUT, Z_JOINT, Z_TOP)
    l = l.cut(rrect(-FIT, -FIT, W + FIT, H + FIT, P["board"]["r"] + FIT, Z_JOINT - 1, CEIL))
    # over the plug's body, below the board's bottom edge, the wall stops on the body's top
    # (the standoff plate's), where the base has none
    l = l.cut(box(OPEN[0], Y0 - 1, OPEN[2], -FIT, Z_JOINT - 1, 0.0))
    # the rib between the plug's rows of pins: it holds the board down on the plug
    x0, x1, yc, hw = P["rib"]["x0"], P["rib"]["x1"], Y(P["rib"]["y"]), P["rib"]["w"] / 2
    l = l.fuse(box(x0, yc - hw, x1, yc + hw, Z_SPLIT, CEIL + 0.01))
    for x0, y0, x1, y1, r in windows:
        l = l.cut(rrect(x0, y0, x1, y1, r, Z_SPLIT, Z_TOP + 1))
    for kind, (x0, y0, x1, y1), top in tall:
        if kind == "usbc":
            l = l.cut(stadium((x0 + x1) / 2, (y0 + y1) / 2, x1 - x0 + 2 * CLEAR, y1 - y0 + 2 * CLEAR, Z_SPLIT, Z_TOP + 1))
        else:
            # a closed pocket, 0.2 mm over the part; if it would leave the lid's top thinner
            # than the floor's minimum, the part sets the housing's thickness: say so
            if Z_TOP - (top + 0.2) < FLOOR - 1e-6:
                print("ERROR: a part on top at (%.1f, %.1f), %.2f mm tall, leaves %.2f mm of lid over it"
                      % (x0, y0, top - T, Z_TOP - top - 0.2))
            l = l.cut(rrect(x0 - CLEAR, y0 - CLEAR, x1 + CLEAR, y1 + CLEAR, 0.5, Z_SPLIT, top + 0.2))
    for x, y in LOCK_AT:
        l = l.cut(cyl(x, y, LOCK_BORE, Z_JOINT - 1, Z_TOP + 1))
        l = l.cut(cyl(x, y, LOCK_HEAD_D + 0.6, HEAD_SEAT, Z_TOP + 1))      # the head's notch
    for x, y in M2_AT:
        l = l.cut(cyl(x, y, M2_PILOT, Z_JOINT - 1, M2_TIP + 0.6))
    return l.removeSplitter()


FONT = os.path.join(os.path.dirname(OUT), "fonts", "DejaVuSans-Bold.ttf")     # enclosure/fonts/
DEPTH = 0.5           # JLC3DP's MJF: engraved details at least 0.5 mm wide and deep
ENGRAVED = []


def text_faces(text, size):
    faces = []
    for char in Part.makeWireString(text, FONT, size, 0):
        if char:
            faces.append(Part.makeFace(char, "Part::FaceMakerBullseye"))
    comp = Part.makeCompound(faces)
    return comp, comp.BoundBox


def engrave(shape, text, x, y, size, max_w=None):
    """Cut `text` 0.5 mm into the lid's top, centred on board point (x, y)."""
    comp, bb = text_faces(text, size)
    if max_w and bb.XLength > max_w:
        comp, bb = text_faces(text, size * max_w / bb.XLength)
    comp.translate(V(x - (bb.XMin + bb.XMax) / 2, Y(y) - (bb.YMin + bb.YMax) / 2, Z_TOP - DEPTH))
    b = comp.BoundBox
    ENGRAVED.append((b.XMin, b.YMin, b.XMax, b.YMax, text))
    print("HOUSING engraved %-16s %.1f x %.1f mm at (%.1f, %.1f)" % (text, b.XLength, b.YLength, x, y))
    return shape.cut(comp.extrude(V(0, 0, DEPTH + 1)))


def labels(l, bd, holes):
    del ENGRAVED[:]
    for text, x, y, size, max_w in bd["engrave"]:
        l = engrave(l, text, x, y, size, max_w)
    # no two labels touch, and none runs into an opening
    for i, a in enumerate(ENGRAVED):
        for b in ENGRAVED[i + 1:] + holes:
            if a[0] < b[2] + 0.8 and b[0] < a[2] + 0.8 and a[1] < b[3] + 0.5 and b[1] < a[3] + 0.5:
                print("ERROR: engraved %r runs into %r" % (a[4], b[4]))
    return l


# ---------------------------------------------------------------------------
def vol(a, b):
    """The volume a and b share; on an OpenCASCADE failure, the solid's share of
    a's tessellation-free bounding-box test is repeated on a refined copy."""
    try:
        return a.common(b).Volume
    except Exception:
        try:
            return a.common(b.copy().removeSplitter()).Volume
        except Exception as e:
            print("CHECK warning: a boolean failed (%s): counted as an overlap" % e)
            return 999.0


def check(parts, solid_list):
    out = []
    for name, part in parts:
        for i, solid in enumerate(solid_list):
            if not part.BoundBox.intersect(solid.BoundBox):
                continue
            try:
                common = part.common(solid)
            except Exception as e:
                out.append("%s vs solid %d: %s" % (name, i, e))
                continue
            if common.Volume > 0.01:
                bb = common.BoundBox
                out.append("%s overlaps a board solid by %.3f mm3 at x %.1f..%.1f y %.1f..%.1f z %.2f..%.2f"
                           % (name, common.Volume, bb.XMin, bb.XMax, bb.YMin, bb.YMax, bb.ZMin, bb.ZMax))
    return out


def norcomp(parts):
    """NorComp's own plug model where the assembly puts it, against the housing; and
    the lock screws against it (its flange holes are 3.2 mm)."""
    path = P.get("norcomp_step")
    if not path or not os.path.exists(path):
        return ["NorComp's model (reference/111-024-113L001.STEP) not found: not checked"], None, None
    plug = Part.Shape()
    plug.read(path)
    m = App.Matrix(-1, 0, 0, PLUG_X, 0, 0, -1, PLUG_Y, 0, -1, 0, -3.75, 0, 0, 0, 1)
    plug.transformShape(m)               # a rotation and a move: rigid (transformGeometry fails on it in FreeCAD 1.1)
    out = []
    for name, part in parts:
        try:
            common = part.common(plug)
        except Exception as e:
            out.append("%s against NorComp's plug: the boolean failed (%s)" % (name, e))
            continue
        if common.Volume > 0.01:
            bb = common.BoundBox
            out.append("%s overlaps NorComp's plug by %.3f mm3 at x %.1f..%.1f y %.1f..%.1f z %.2f..%.2f"
                       % (name, common.Volume, bb.XMin, bb.XMax, bb.YMin, bb.YMax, bb.ZMin, bb.ZMax))
    body = plug.common(Part.makeBox(80, 40, 3.4, V(-10, -10, -3.45)))       # below the flange's back face
    gap = parts[0][1].distToShape(body)[0] if body.Volume > 0 else -1
    screws = [cyl(x, y, LOCK_D, Z_FRONT - 6, HEAD_SEAT) for x, y in LOCK_AT]
    hit = sum(vol(plug, s) for s in screws)
    return out, gap, hit


def screw_lines():
    """Where the screws end: the M2s' tips in the lid, the lock screws' reach."""
    out = []
    tip = M2_TIP
    pilot_end = M2_TIP + 0.6
    grip = tip - Z_JOINT
    spare = pilot_end - tip
    line = ("M2 x %d thread-forming screws (from the front): %.2f mm of thread in the lid, the tip %.2f mm "
            "short of the pilot hole's end, %.2f mm under the lid's top" % (M2_L, grip, spare, Z_TOP - pilot_end))
    if grip < 2.0 or spare < 0.3 or Z_TOP - pilot_end < 0.8:
        print("ERROR: " + line)
    out.append(line)
    take = HEAD_SEAT - (Z_FRONT - P["plug"]["flange_t"])
    reach = LOCK_L - take
    out.append("Lock screws M%.1f x %d under the head, knurled head %.1f x %.1f mm: %.1f mm past the flange's face "
               "into the instrument's stud (the housing and the flange take %.1f mm); the head's top %.1f mm under "
               "the USB-C's" % (LOCK_D, LOCK_L, LOCK_HEAD_D, LOCK_HEAD_H, reach, take, USB_TOP - HEAD_TOP))
    if reach < 3.5:
        print("ERROR: " + out[-1])
    return out


def write(name, shape):
    shape.exportStep(os.path.join(OUT, "%s.step" % name))
    mesh = shape.tessellate(0.05)
    import Mesh
    Mesh.Mesh([[mesh[0][i] for i in tri] for tri in mesh[1]]).write(os.path.join(OUT, "%s.stl" % name))
    bb = shape.BoundBox
    print("HOUSING %s: %.1f x %.1f x %.1f mm, %.2f cm3" % (name, bb.XLength, bb.YLength, bb.ZLength, shape.Volume / 1000))


import sys, traceback


def _hook(t, v, tb):
    traceback.print_exception(t, v, tb, file=sys.stdout)


sys.excepthook = _hook
report = ["Rev B housing against each board's 3D model (every part, KiCad's STEP export)", "",
          "Outside: %.1f x %.1f mm, %.1f mm from the flange's back face to the lid's top"
          % (X1 - X0, Y1 - Y0, Z_TOP - Z_FRONT),
          "Past the flange: %.2f mm above its top edge, none below (%.2f mm inside), none at the ends "
          "(%.2f mm inside), none toward the instrument"
          % (Y1 - (PLUG_Y + FLANGE_H / 2), Y0 - (PLUG_Y - FLANGE_H / 2), X0 - (PLUG_X - FLANGE_W / 2)),
          "The joint: the lid's wall round the board's edge and %.1f mm down over the base's rim (%.2f mm apart); "
          "along it from outside to the board's top face, %.2f mm (to pads 0.3 mm in from the edge: %.2f mm)"
          % (LIP, SLIP, (Y1 - H - FIT + SLIP) + LIP + T, (Y1 - H - FIT + SLIP) + LIP + T + 0.3),
          "The debug connectors: room for them, closed; no opening for a cable (use them with the case off)", ""]
total = 0
for bd in P["boards"]:
    board = Part.Shape()
    board.read(bd["step"])
    bb = board.BoundBox
    print("HOUSING %s model: x %.2f..%.2f y %.2f..%.2f z %.2f..%.2f" % (bd["title"], bb.XMin, bb.XMax, bb.YMin, bb.YMax,
                                                                     bb.ZMin, bb.ZMax))
    bays = bays_of(board)
    tall = tall_of(board)
    print("HOUSING %s: %d bays on the back %s; %d parts through the lid %s"
          % (bd["title"], len(bays), ["%.1f..%.1f" % (b[0], b[2]) for b in bays], len(tall),
             ["%s %.1f..%.1f" % (k, b[0], b[2]) for k, b, _ in tall]))
    b = base(board, bays)
    windows = [(w[0], w[1], w[2], w[3], w[4]) for w in bd["windows"]]
    holes = [(w[0], w[1], w[2], w[3], "window") for w in windows] + \
            [(t[1][0] - CLEAR, t[1][1] - CLEAR, t[1][2] + CLEAR, t[1][3] + CLEAR, t[0]) for t in tall]
    l = labels(lid(windows, tall), bd, holes)
    write(bd["base"], b)
    write(bd["lid"], l)
    # the board and every part on it, against both
    solids = list(board.Solids)
    problems = check(((bd["base"], b), (bd["lid"], l)), solids)
    # the base and the lid against each other
    v = vol(b, l)
    if v > 0.01:
        problems.append("the base and the lid overlap by %.3f mm3" % v)
    # a USB-C cable plugged in: its overmold (12.4 x 6.6 mm, from the receptacle's top up),
    # against the housing and the lock screws' heads; then anything plugged in, a thick
    # cable's overmold or a right-angle adapter turned any of its four ways: 40 x 40 mm
    ux, uy = P["usbc"]["x"], Y(P["usbc"]["y"])

    def receptacle(s):
        """The USB-C's own model (8.94 x 3.26 mm across): a plug seats on its mouth."""
        bb = s.BoundBox
        return bb.XMin > ux - 4.6 and bb.XMax < ux + 4.6 and bb.YMin > uy - 1.7 and bb.YMax < uy + 1.7
    heads = tuple(("a lock screw's head", cyl(x, y, LOCK_HEAD_D, HEAD_SEAT, HEAD_TOP)) for x, y in LOCK_AT)
    for what, mold in (("a USB-C cable's overmold", box(ux - 6.2, uy - 3.3, ux + 6.2, uy + 3.3, USB_TOP, USB_TOP + 10)),
                       ("a 40 x 40 mm plug or adapter on the USB-C",
                        box(ux - 20, uy - 20, ux + 20, uy + 20, USB_TOP, USB_TOP + 30))):
        for name, part in ((bd["base"], b), (bd["lid"], l)) + heads + tuple(
                ("a part on the board (x %.2f-%.2f, y %.2f-%.2f, z to %.3f)" % (s.BoundBox.XMin, s.BoundBox.XMax,
                 s.BoundBox.YMin, s.BoundBox.YMax, s.BoundBox.ZMax), s)
                for s in solids if s.BoundBox.ZMax > USB_TOP - 1.5 and not receptacle(s)):
            v = vol(part, mold)
            if v > 0.01:
                problems.append("%s overlaps %s by %.3f mm3" % (what, name, v))
    tallest = max([s.BoundBox.ZMax for s in solids if not receptacle(s)] or [0])
    usb_room = (USB_TOP - max(b.BoundBox.ZMax, l.BoundBox.ZMax, tallest), USB_TOP - HEAD_TOP)
    for x, y in LOCK_AT:
        v = vol(l, cyl(x, y, LOCK_HEAD_D, HEAD_SEAT + 0.01, HEAD_TOP))
        if v > 0.01:
            problems.append("a lock screw's head overlaps the lid by %.3f mm3" % v)
    # the lock screws against the board and the housing's bores
    for x, y in LOCK_AT:
        s = cyl(x, y, LOCK_D, Z_FRONT - 0.1, HEAD_SEAT)
        for name, part in ((bd["base"], b), (bd["lid"], l)):
            v = vol(part, s)
            # the catch is meant to grip the thread: that ring alone is allowed
            allowed = math.pi / 4 * (LOCK_D ** 2 - LOCK_CATCH ** 2) * CATCH_L if name == bd["base"] else 0.0
            if v > allowed + 0.05:
                problems.append("a lock screw overlaps %s by %.3f mm3" % (name, v))
        for i, solid in enumerate(solids):
            if solid.BoundBox.XLength > 40 or not solid.BoundBox.intersect(s.BoundBox):
                continue                    # (the plug's own model: its flange has no holes drawn)
            v = vol(solid, s)
            if v > 0.01:
                problems.append("a lock screw at x %.1f overlaps a board solid by %.3f mm3" % (x, v))
    total += len(problems)
    report.append("%s, in %s and %s:" % (bd["title"], bd["base"], bd["lid"]))
    report += ["  " + p for p in problems] or ["  no overlap: nothing on the board touches either part, and neither "
                                                "touches the other or the lock screws"]
    report.append("  the USB-C's mouth: the housing's highest point (or a part's) %.2f mm under it, the lock screws' heads %.2f mm; "
                  "a plug of any size, or a right-angle adapter, seats" % usb_room
                  if min(usb_room) > 0 else "  the USB-C's mouth: the housing reaches %.2f mm above it: a plug wider "
                  "than the receptacle may not seat" % -min(usb_room))
    for p in problems:
        print("CHECK %s: %s" % (bd["title"], p))
    nc, gap, hit = norcomp(((bd["base"], b), (bd["lid"], l)))
    total += sum(1 for p in nc if "overlaps" in p)
    report += ["  NorComp's own model of the plug (reference/111-024-113L001.STEP), in place:"]
    report += ["    " + p for p in nc] or ["    no overlap"]
    if gap is not None:
        report.append("    its body to the base's opening: %.2f mm at the closest" % gap)
        report.append("    the M%.1f lock screws through its flange's 3.2 mm holes: %.2f mm3 of steel in the way%s"
                      % (LOCK_D, hit, ": open the holes to %.1f mm" % (LOCK_D + 0.2) if hit > 0.01 else ""))
        print("CHECK NorComp's plug, %s: %s; body to opening %.2f mm; screws in its flange %.2f mm3"
              % (bd["title"], "; ".join(nc) or "no overlap", gap, hit))
    report.append("")
report += screw_lines()
for line in report[-2:]:
    print("CHECK " + line)
open(os.path.join(OUT, "revb_CHECK.txt"), "w").write("\n".join(report) + "\n")
print("CHECK %d overlap(s)" % total)
