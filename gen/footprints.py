"""Footprints drawn for GPiBridge.

IEEE488_Plug_24P_P2.16mm_DIP_Solder
    The 24-contact IEEE-488 male plug, DIP-solder type (NorComp
    111-024-113L001; its drawing and 3D model, from Digi-Key, are in the
    untracked reference/): two rows of twelve pins, 2.16 mm pitch, rows 4.29 mm
    apart, 1.00 mm holes.  Pads are 1.5 x 2.0 mm ovals, as on UsbGpib V2, which
    many people have built.

    Pads are numbered by IEEE-488 CONTACT number, not by solder-cup order.

    The plug sits under the board, so the footprint goes on the back (B.Cu)
    and this library drawing is the view of the plug's mating face.  Seen
    that way, contact 1 is at the upper left, contacts 1-12 run along the wide
    side of the D, and 13-24 along the narrow side (the receptacle in IEEE 488.1
    is the mirror image: contact 1 at the upper right).  Placed on the back,
    KiCad mirrors it, so seen from the top of the board contact 1 is at the
    right end of the row nearer the D's wide side, which is how UsbGpib V2's
    proven board has it (tools/check_plug.py compares the two).

    The pins form a symmetric grid, so the plug can be soldered in turned
    round by 180 degrees, with every signal on the wrong contact.  The D is
    drawn on the back silkscreen and the fab layer, and the top silkscreen
    marks contacts 1, 12 and 13 (24 is under 12; there is no room for its
    label).  Nothing stops it mechanically: HANDBOOK.md step 5 is the check, a
    meter after two pins are tacked (contacts 1 and 23).

    Dimensions: the pin pattern from NorComp's drawing (rev 15, 2025: the
    recommended layout, 2.16 mm pitch, rows 4.29 mm apart, 1.00 mm holes); the
    body from NorComp's 3D model of the part (111-024-113L001.STEP, 2020,
    sliced in FreeCAD on 2026-10-06; it is not redistributed here).  Above the
    seating plane, where the standoff plate (30.40 x 11.00 mm, 0.5 mm thick)
    touches the board: the insulator's rear body (32.70 x 14.30 mm) to 3.50 mm,
    the steel flange 3.50-4.30 mm, the D shell to the mating face at 12.80 mm.
    The courtyard is the standoff plate; the rear body and the flange are on
    the fab layer.  Flush, tented vias may lie under the rear body; no
    through-hole lead may.

    The pins are flat, 0.6 x 0.3 mm, but 1.0 mm wide for the first 0.5 mm
    below the seating plane: that shoulder grips the 1.00 mm hole, so the plug
    is pressed in until its standoff plate touches the board (HANDBOOK.md).
    They reach 5.00 +/- 0.38 mm below the seating plane by the rev 15 drawing,
    5.50 in the 3D model; the model's 5.50 is drawn, the longer.
"""
import uuid

PITCH = 2.16          # contact pitch
ROW = 4.29            # row spacing (+/- 0.25)
DRILL = 1.00          # NorComp's recommended layout, and UsbGpib V2's
PAD = (1.5, 2.0)      # UsbGpib V2's pads
FLANGE = (54.70, 15.30)   # A (+/- 0.38) and the flange's height (+/- 0.38)
FLANGE_CH = 5.94          # its ends: 45 degree chamfers, flat only 3.4 mm across the middle (STEP)
HOLES, HOLE_D = 46.70, 3.20   # B (+/- 0.25): the flange's holes, unused (drawing rev 15)
# the D shell's outer surface (STEP, sliced 5 mm above the flange): half its
# width at heights y across it, from the wide side (contacts 1-12, y < 0) to
# the narrow side.  37.10 x 13.00 mm over all; the drawing's C, 36.20, is its
# inside.  The flanks run straight from y = -1 to y = 4, at about 15 degrees.
D_HALF = [(-6.5, 15.33), (-6.25, 16.32), (-6.0, 16.81), (-5.5, 17.46), (-5.0, 17.89), (-4.5, 18.18),
          (-4.0, 18.38), (-3.5, 18.50), (-3.0, 18.55), (-2.5, 18.53), (-2.0, 18.44), (-1.0, 18.17),
          (4.0, 16.83), (4.5, 16.63), (5.0, 16.33), (5.5, 15.91), (6.0, 15.26), (6.25, 14.76), (6.5, 13.77)]
INSERT = (28.0, 4.0)      # the contact insert inside the D
# below the flange (STEP):
REAR = (32.70, 14.30)     # the insulator's rear body, 0.5-3.5 mm above the seating plane; corners r 3
PLATE = (30.40, 11.00)    # the standoff plate on the seating plane, 0.5 mm thick; corners r 2.5
FACE_Z, FLANGE_Z = 12.80, 4.30    # mating face and flange (its face side) above the seating plane
FLANGE_T = 0.80           # flange thickness: its back face is 3.50 mm above the seating plane
PIN = (0.6, 0.3)          # the pins' section (along the row, across it)
SHOULDER = (1.0, 0.5)     # the pins' width and length just below the seating plane
PIN_LEN = 5.50            # pin tips below the seating plane (STEP; drawing rev 15: 5.00 +/- 0.38)


def d_outline():
    """The D shell's outline (footprint frame), clockwise from the wide side."""
    right = [(hw, y) for y, hw in D_HALF]
    return right + [(-x, y) for x, y in reversed(right)]


MODELS = ["IEEE488_Plug_NorComp_111-024-113L001.wrl"]


def contact_xy(c):
    """Pad centre of IEEE-488 contact c (1-24) in the footprint's own frame."""
    k = c if c <= 12 else c - 12
    x = (k - 6.5) * PITCH
    y = -ROW / 2 if c <= 12 else ROW / 2
    return round(x, 4), round(y, 4)


def _u(*a):
    return str(uuid.uuid5(uuid.NAMESPACE_URL, "gpibridge-fp:" + ":".join(map(str, a))))


def _line(x0, y0, x1, y1, layer, w):
    return ('\t(fp_line (start %.4f %.4f) (end %.4f %.4f) (stroke (width %.3f) (type solid)) (layer "%s") (uuid "%s"))'
            % (x0, y0, x1, y1, w, layer, _u("l", x0, y0, x1, y1, layer)))


def _poly(pts, layer, w):
    out = []
    for (a, b) in zip(pts, pts[1:] + pts[:1]):
        out.append(_line(a[0], a[1], b[0], b[1], layer, w))
    return out


def _circle(x, y, r, layer, w):
    return ('\t(fp_circle (center %.4f %.4f) (end %.4f %.4f) (stroke (width %.3f) (type solid)) (fill no) (layer "%s") (uuid "%s"))'
            % (x, y, x + r, y, w, layer, _u("c", x, y, r, layer)))


def _text(kind, s, x, y, layer, size=1.0, hide=False, w=0.15, justify=None):
    j = " (justify %s)" % justify if justify else ""
    h = " (hide yes)" if hide else ""
    if kind in ("Reference", "Value"):
        return ('\t(property "%s" "%s" (at %.3f %.3f 0) (layer "%s")%s (uuid "%s") (effects (font (size %.2f %.2f) (thickness %.2f))%s))'
                % (kind, s, x, y, layer, h, _u("p", kind), size, size, w, j))
    return ('\t(fp_text user "%s" (at %.3f %.3f 0) (layer "%s") (uuid "%s") (effects (font (size %.2f %.2f) (thickness %.2f))%s))'
            % (s, x, y, layer, _u("t", s, x, y), size, size, w, j))


def gpib_plug():
    name = "IEEE488_Plug_24P_P2.16mm_DIP_Solder"
    fw, fh = FLANGE
    sh = D_HALF[-1][0] - D_HALF[0][0]
    out = ['(footprint "%s"' % name,
           '\t(version 20241229)', '\t(generator "gpibridge_gen")', '\t(generator_version "10.0")',
           '\t(layer "F.Cu")',
           '\t(descr "IEEE-488 (GPIB) 24-contact male plug, DIP solder, 2.16 mm pitch, rows 4.29 mm apart '
           '(NorComp 111-024-113L001). Pads numbered by IEEE-488 contact number. Mount on the back: this is '
           'the view of the mating face.")',
           '\t(tags "IEEE-488 GPIB micro ribbon plug")',
           _text("Reference", "REF**", 0, -fh / 2 - 1.2, "F.SilkS"),
           _text("Value", name, 0, fh / 2 + 1.2, "F.Fab"),
           '\t(attr through_hole)']
    # flange outline (fab): ends chamfered at 45 degrees, as NorComp's model has them
    ch = FLANGE_CH
    flange = [(-fw / 2 + ch, -fh / 2), (fw / 2 - ch, -fh / 2), (fw / 2, -fh / 2 + ch), (fw / 2, fh / 2 - ch),
              (fw / 2 - ch, fh / 2), (-fw / 2 + ch, fh / 2), (-fw / 2, fh / 2 - ch), (-fw / 2, -fh / 2 + ch)]
    out += _poly(flange, "F.Fab", 0.10)
    for sx in (-1, 1):
        out.append(_circle(sx * HOLES / 2, 0, HOLE_D / 2, "F.Fab", 0.10))
    # the D: wide side toward contacts 1-12 (y < 0 here)
    d = d_outline()
    out += _poly(d, "F.Fab", 0.10)
    out += _poly(d, "F.SilkS", 0.15)
    rw, rh = REAR
    out += _poly([(-rw / 2, -rh / 2), (rw / 2, -rh / 2), (rw / 2, rh / 2), (-rw / 2, rh / 2)], "F.Fab", 0.10)
    out.append(_text("user", "1", contact_xy(1)[0], -sh / 2 + 1.25, "F.SilkS", 0.8, w=0.15))
    out.append(_text("user", "12", contact_xy(12)[0], -sh / 2 + 1.25, "F.SilkS", 0.8, w=0.15))
    out.append(_text("user", "13", contact_xy(13)[0], sh / 2 - 1.25, "F.SilkS", 0.8, w=0.15))
    out.append(_text("user", "24", contact_xy(24)[0], sh / 2 - 1.25, "F.SilkS", 0.8, w=0.15))
    out.append(_text("user", "${REFERENCE}", 0, 0, "F.Fab", 1.0))
    c = 0.25
    pw, ph = PLATE
    out += _poly([(-pw / 2 - c, -ph / 2 - c), (pw / 2 + c, -ph / 2 - c), (pw / 2 + c, ph / 2 + c), (-pw / 2 - c, ph / 2 + c)],
                 "F.CrtYd", 0.05)
    for cn in range(1, 25):
        x, y = contact_xy(cn)
        shape = "roundrect" if cn == 1 else "oval"
        rr = " (roundrect_rratio 0.15)" if cn == 1 else ""
        out.append('\t(pad "%d" thru_hole %s (at %.4f %.4f) (size %.2f %.2f) (drill %.2f) (layers "*.Cu" "*.Mask")%s'
                   ' (remove_unused_layers no) (uuid "%s"))' % (cn, shape, x, y, PAD[0], PAD[1], DRILL, rr, _u("pad", cn)))
    out.append('\t(model "${KIPRJMOD}/lib/GPiBridge.3dshapes/%s" (offset (xyz 0 0 0)) (scale (xyz 1 1 1)) (rotate (xyz 0 0 0)))'
               % MODELS[0])
    out.append(')')
    return name, "\n".join(out) + "\n"


def generated():
    out = {}
    for fn in (gpib_plug,):
        name, text = fn()
        out[name] = text
    return out


# ---------------------------------------------------------------------------
# Rev B (2026-11-20): the small board.  Its footprints are added to the
# library beside rev A's; nothing of rev A's is redrawn.
#
# USB_C_Receptacle_HRO_TYPE-C-31-D-06_Vertical
#     Korean Hroparts TYPE-C-31-D-06 (JLCPCB C2689964): a 16-contact USB-C
#     receptacle that stands on the board, 6.4 mm tall, so the cable leaves
#     straight out of the back of the adapter.  The land pattern is JLCPCB's
#     own (EasyEDA, read 2026-11-20 by mfg/footprint_check.py): two rows of
#     eight 0.30 x 0.90 mm pads 1.70 mm apart, four shell pads, and two
#     locating pegs (0.5 and 0.7 mm) 7.5 mm apart.  NOT YET CHECKED AGAINST
#     THE MAKER'S DRAWING: do that before an order.
# Boot_Pads_0.8mm
#     BOOT, as two bare pads to bridge with tweezers while plugging in: the
#     button is 5.5 x 2 mm of a board that has none to spare, and since
#     picotool reboots the chip from software it is for recovery only.
# *_Tight
#     KiCad's own footprints with the courtyard drawn 0.1 mm outside the pads
#     and the body, for a board packed to JLCPCB's assembly spacing, not to
#     IPC's courtyards.

USBC_V = "USB_C_Receptacle_HRO_TYPE-C-31-D-06_Vertical"
USBC_V_ROWS = [("A", -0.85, ("1", "4", "5", "6", "7", "8", "9", "12"), 1),
               ("B", 0.85, ("1", "4", "5", "6", "7", "8", "9", "12"), -1)]
USBC_V_X = (-2.75, -1.25, -0.75, -0.25, 0.25, 0.75, 1.25, 2.75)
# From HRO's drawing (TYPE-C-31-D-06, 2020-11-02; reference/datasheets/, not committed), its
# "recommended PCB layout (top view)":
USBC_V_BODY = (8.94, 3.16)       # the shell
USBC_V_H = 6.40                  # its top above the board
# the four shell legs, at (+-2.40, +-2.15): HRO draws plated slots 0.85 x 0.60 in a 1.35 x 1.10 pad
# (JLCPCB's land pattern has the same).  Drawn here as round 0.80 mm plated holes in a 1.35 x 1.20
# pad: a slot shorter than twice its width is outside JLCPCB's slot rules (review of 2026-11-21),
# the legs (0.50 x about 0.3 mm) go into 0.80 mm with room, and the ring stays 0.20 mm.  The legs
# are 0.95 mm long (the drawing is for a 0.8 mm board): on 1.6 mm they end inside the hole, soldered
# from the top (paste in the pad).
USBC_V_SHELL = ((-2.40, -2.15), (2.40, -2.15), (-2.40, 2.15), (2.40, 2.15))
USBC_V_SHELL_PAD = (1.35, 1.20)
USBC_V_SHELL_DRILL = 0.80
# the two locating pegs (0.40 mm across, about 0.4 mm long): HRO draws a 0.52 mm hole at the left and
# a 0.72 x 0.52 slot at the right; JLCPCB makes no unplated slot under 1.0 mm, so the right one is a
# round 0.70 mm hole (the peg locates in the left one)
USBC_V_PEGS = ((-3.75, 0.52, 0.52), (3.75, 0.70, 0.70))     # x, hole along x, hole along y


def _smd(num, shape, x, y, w, h, extra=""):
    return ('\t(pad "%s" smd %s (at %.4f %.4f) (size %.2f %.2f) (layers "F.Cu" "F.Mask" "F.Paste")%s (uuid "%s"))'
            % (num, shape, x, y, w, h, extra, _u("smd", num, x, y)))


def _head(name, descr, tags, attr="smd", ref_y=-3.0, val_y=3.0):
    return ['(footprint "%s"' % name,
            '\t(version 20241229)', '\t(generator "gpibridge_gen")', '\t(generator_version "10.0")',
            '\t(layer "F.Cu")', '\t(descr "%s")' % descr, '\t(tags "%s")' % tags,
            _text("Reference", "REF**", 0, ref_y, "F.SilkS", 0.8, hide=True),
            _text("Value", name, 0, val_y, "F.Fab", 0.5),
            '\t(attr %s)' % attr]


def _rect(x0, y0, x1, y1, layer, w):
    return _poly([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], layer, w)


def usbc_vertical():
    out = _head(USBC_V, "USB-C receptacle, 16 contacts, vertical (top entry), 6.4 mm tall: SMD contacts, four "
                "shell legs in plated slots, two locating pegs (Korean Hroparts TYPE-C-31-D-06, JLCPCB C2689964). "
                "Land pattern from HRO's drawing, which JLCPCB's agrees with.",
                "USB-C vertical receptacle")
    for row, y, nums, sx in USBC_V_ROWS:
        for n, x in zip(nums, USBC_V_X):
            out.append(_smd(row + n, "rect", sx * x, y, 0.30, 0.90))
    # the left legs' rings on the back stay under the mask: the legs end inside the board, and any
    # solder that runs down the hole cannot wet the back and stand proud of it (rev B: those two
    # lie under the GPIB plug's standoff plate, which rests on the back).  The right two are open on
    # the back, so that solder can be added there by hand: the receptacle stands 6.4 mm tall and a
    # cable pulls on it
    pw, ph = USBC_V_SHELL_PAD
    for x, y in USBC_V_SHELL:
        mask = '"*.Mask"' if x > 0 else '"F.Mask"'
        out.append('\t(pad "SH" thru_hole oval (at %.4f %.4f) (size %.2f %.2f) (drill %.2f) '
                   '(layers "*.Cu" %s "F.Paste") (remove_unused_layers no) (uuid "%s"))'
                   % (x, y, pw, ph, USBC_V_SHELL_DRILL, mask, _u("shell", x, y)))
    for x, hx, hy in USBC_V_PEGS:
        if abs(hx - hy) < 1e-6:
            out.append('\t(pad "" np_thru_hole circle (at %.4f 0) (size %.2f %.2f) (drill %.2f) (layers "*.Cu" "*.Mask") '
                       '(uuid "%s"))' % (x, hx, hx, hx, _u("peg", x)))
        else:
            out.append('\t(pad "" np_thru_hole oval (at %.4f 0) (size %.2f %.2f) (drill oval %.2f %.2f) '
                       '(layers "*.Cu" "*.Mask") (uuid "%s"))' % (x, hx, hy, hx, hy, _u("peg", x)))
    bw, bh = USBC_V_BODY
    out += _rect(-bw / 2, -bh / 2, bw / 2, bh / 2, "F.Fab", 0.10)
    out += _rect(-4.25, -2.85, 4.25, 2.85, "F.CrtYd", 0.05)
    out.append(_text("user", "${REFERENCE}", 0, 0, "F.Fab", 0.6))
    out.append(_model(MODEL_B + USBC_V + ".wrl"))           # gen/models3d.py draws it
    out.append(')')
    return USBC_V, "\n".join(out) + "\n"


BOOT_PADS = "Boot_Pads_0.8mm"


def boot_pads():
    out = _head(BOOT_PADS, "Two 0.8 mm pads 1.2 mm apart, bridged with tweezers: BOOT", "BOOT pads", ref_y=-1.2, val_y=1.2)
    for n, x in (("1", -0.6), ("2", 0.6)):
        out.append('\t(pad "%s" smd roundrect (at %.4f 0) (size 0.80 0.80) (layers "F.Cu" "F.Mask") '
                   '(roundrect_rratio 0.25) (uuid "%s"))' % (n, x, _u("boot", n)))
    out += _rect(-1.1, -0.5, 1.1, 0.5, "F.CrtYd", 0.05)
    out.append(_text("user", "${REFERENCE}", 0, 0, "F.Fab", 0.4))
    out.append(')')
    return BOOT_PADS, "\n".join(out) + "\n"


# name of the tight footprint -> (the footprint it is made from, KiCad library to read it from if it is
# not in the project library already)
TIGHT = {
    "SOIC-20W_7.5x12.8mm_P1.27mm_Tight": ("SOIC-20W_7.5x12.8mm_P1.27mm", "Package_SO"),
    "SOT-23_Tight": ("SOT-23", "Package_TO_SOT_SMD"),
    "SOT-23-3_Tight": ("SOT-23-3", "Package_TO_SOT_SMD"),
    "Crystal_SMD_3225-4Pin_3.2x2.5mm_Tight": ("Crystal_SMD_3225-4Pin_3.2x2.5mm", "Crystal"),
    "C_0603_1608Metric_Tight": ("C_0603_1608Metric", "Capacitor_SMD"),
    "LED_0402_1005Metric_Tight": ("LED_0402_1005Metric", "LED_SMD"),
    "JST_SH_SM03B-SRSS-TB_1x03-1MP_P1.00mm_Horizontal_Tight":
        ("JST_SH_SM03B-SRSS-TB_1x03-1MP_P1.00mm_Horizontal", "Connector_JST"),
    "JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical_Tight":
        ("JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical", "Connector_JST"),
}
TIGHT_MARGIN = 0.10

# Rev B's own 3D models (KiCad's, copied, and gen/models3d.py's): a folder of their own,
# like the footprints (gen/library.py add_revb), so rev A's library stays as committed
MODEL_B = "${KIPRJMOD}/lib/GPiBridgeB.3dshapes/"
MODEL_A = "${KIPRJMOD}/lib/GPiBridge.3dshapes/"
MODELS_B_COPY = {}       # model file -> where in KiCad's 3dmodels it comes from (filled by tight())


def _model(path):
    return ('\t(model "%s"\n\t\t(offset (xyz 0 0 0))\n\t\t(scale (xyz 1 1 1))\n\t\t(rotate (xyz 0 0 0))\n\t)'
            % path)


def tight(text, name):
    """`text` (a KiCad footprint) as `name`, its courtyard redrawn TIGHT_MARGIN
    outside its pads and its fab-layer body; its silkscreen dropped (rev B's
    silkscreen is drawn by gen/silk.py, where there is room).  Its 3D model is
    kept, for the housing's interference check: a model already in the project's
    library stays where it is, one from KiCad's own library is copied into
    GPiBridgeB.3dshapes (MODELS_B_COPY) and pointed at there."""
    import os, sys
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
    from sexp import parse, head, kid, kids, val, ser
    node = parse(text)[0]
    node[1] = ("str", name)
    xs, ys = [], []
    keep = []
    for c in node:
        if not isinstance(c, list):
            keep.append(c)
            continue
        h = head(c)
        layer = kid(c, "layer")
        lname = val(layer) if layer else ""
        if h == "model":
            path = val(c, 1)
            if not path.startswith(MODEL_A):
                rel = path.split("3DMODEL_DIR}/", 1)[-1]              # e.g. LED_SMD.3dshapes/LED_0402_1005Metric.step
                fname = os.path.basename(rel)
                fname = fname[:-4] + ".step" if fname.endswith(".wrl") else fname
                MODELS_B_COPY[fname] = os.path.join(os.path.dirname(rel), fname)
                c = [c[0], ("str", MODEL_B + fname)] + list(c[2:])
            keep.append(c)
            continue
        if h.startswith("fp_") and lname in ("F.CrtYd", "F.SilkS", "F.Silkscreen"):
            continue
        if h == "pad":
            at, size = kid(c, "at"), kid(c, "size")
            x, y = float(val(at, 1)), float(val(at, 2))
            rot = float(val(at, 3)) if len(at) > 3 else 0.0
            w, hh = float(val(size, 1)), float(val(size, 2))
            if abs(rot) % 180 == 90:
                w, hh = hh, w
            xs += [x - w / 2, x + w / 2]
            ys += [y - hh / 2, y + hh / 2]
        elif h.startswith("fp_") and lname == "F.Fab" and h in ("fp_line", "fp_rect", "fp_poly"):
            pts = [kid(c, "start"), kid(c, "end")] if h != "fp_poly" else kids(kid(c, "pts"), "xy")
            for q in pts:
                if q:
                    xs.append(float(val(q, 1)))
                    ys.append(float(val(q, 2)))
        keep.append(c)
    m = TIGHT_MARGIN
    x0, x1, y0, y1 = min(xs) - m, max(xs) + m, min(ys) - m, max(ys) + m
    body = ser(keep).rstrip()
    assert body.endswith(")")
    lines = _rect(round(x0, 3), round(y0, 3), round(x1, 3), round(y1, 3), "F.CrtYd", 0.05)
    return body[:-1].rstrip() + "\n" + "\n".join(lines) + "\n)\n"


def generated_b(pretty, share):
    """Rev B's footprints: {name: text}.  `pretty` is the project library
    (rev A's footprints are read from it as they were committed), `share`
    KiCad's own, for the ones the project did not have."""
    import os
    out = {}
    for fn in (usbc_vertical, boot_pads):
        name, text = fn()
        out[name] = text
    for name, (src, lib) in sorted(TIGHT.items()):
        path = os.path.join(pretty, src + ".kicad_mod")
        if not os.path.exists(path):
            path = os.path.join(share, "footprints", lib + ".pretty", src + ".kicad_mod")
        out[name] = tight(open(path, encoding="utf-8").read(), name)
    return out
