"""Rev B: where every part goes, on a board as small as the parts allow.

Millimetres from the board's top-left corner, x right, y down; rotation in
degrees counter-clockwise (KiCad's); side F or B.  gen/placement.py takes
every name from here when GPIBRIDGE_REV=B.

What sets the size (REVB.md 1.9; the reasoning is in REVB_SIZE.md):

  * The plug (J2) hangs under the board, its 24 pins in two rows along the
    BOTTOM edge.  Its pins stand 3.9 mm proud of the top, so nothing sits
    over them; its body covers the back wherever the board is within 7.15 mm
    of the plug's axis.
  * The board lies between the plug's two lock screws (46.70 mm apart): it
    is 42.7 mm wide, and the screws pass its ends in the housing.  Nothing
    reaches past the flange to the left, the right or below.
  * GPiBridge: the two SOIC-20W transceivers stand in a row above the pins,
    their top pads 0.3 mm from the top edge, their bus pads 0.2 mm from the
    plug's.  That row is the board's height: 18.45 mm, of which 7.3 mm stands
    above the flange.  (Rev A: 60 x 25.5 mm, 9.85 mm above the flange, 4.65 mm
    past its left end.)
  * The RP2354A, turned 180 degrees as on rev A, at the left: GPIO0-11 leave
    its right side into the ribbon under the transceivers; Raspberry Pi's
    regulator hangs below it, beside the plug's pins.
  * The USB-C stands up (out of the back) in the bottom right corner, beside
    the pins; its two lines run along the gap between the plug's rows.
  * The back, above the plug's body: the regulator, the 5 V switch, the
    supply capacitors, the ADC dividers, and both debug connectors, side
    entry, their cables leaving over the top edge.
"""
import board_info as _BI

LITE = _BI.LITE

# ---------------------------------------------------------------------------
# the plug, and what it fixes
PITCH, ROW = 2.16, 4.29
PAD_H = 2.0                       # the plug's pads: 1.5 x 2.0 mm ovals
SCREWS = 46.70                    # the flange's two holes, on the plug's axis
SCREW_KEEP = 2.0                  # from a screw's axis to the board's end (a 3.2 mm hole's screw, and 0.4 mm)
EDGE = 0.30                       # copper to the board's edge
SOIC_PADS = 5.68                  # SOIC-20W: from its centre to the outer end of a pad
SOIC_BODY = 6.40                  # and to the end of its body, along the pins

W = SCREWS - 2 * SCREW_KEEP       # 42.7
XC = W / 2

# (the Lite is laid out on the same outline, with the same core: one housing fits both)
U_Y = EDGE + SOIC_PADS                       # the transceivers' row
ROW_UP = U_Y + SOIC_PADS + 0.20 + PAD_H / 2  # the plug's upper row (contacts 1-12)
YC = ROW_UP + ROW / 2
ROW_LO = YC + ROW / 2
H = round(ROW_LO + PAD_H / 2 + EDGE, 3)

BOARD = dict(w=round(W, 3), h=H, r=0.8)
FLANGE = dict(x0=XC - 27.35, x1=XC + 27.35, y0=YC - 7.65, y1=YC + 7.65)
REAR = dict(x0=XC - 16.35, x1=XC + 16.35, y0=YC - 7.15, y1=YC + 7.15)     # the plug's body on the back
SCREW_AT = [(XC - SCREWS / 2, YC), (XC + SCREWS / 2, YC)]
BACK_Y = REAR["y0"] - 0.25        # parts on the back stay above this line (or outside REAR's ends)

SUPPLY_SPLIT = 16.0               # the bottom layer: 3.3 V left of this x, the transceivers' 5 V right of it


def contact_x(c):
    """x of IEEE-488 contact c on the board (the plug turned 180 degrees on the back)."""
    k = c if c <= 12 else c - 12
    return XC + (6.5 - k) * PITCH


def at(x, y, rot=0, side="F"):
    return (round(x, 4), round(y, 4), rot, side)


# ---------------------------------------------------------------------------
# GPiBridge
U2_X = W - EDGE - SOIC_BODY
U3_X = U2_X - 2 * SOIC_BODY - 0.35
SOIC_W = U2_X - U3_X
# The RP2354A stands 4.1 mm in from the left edge: its left side's eleven lines
# fan out there into two columns of vias, and the strip west of them (on the
# back: the 3.3 V regulator and the ADC's dividers; on In2: nothing) is what
# keeps those vias from being fenced in.  0.6 mm from the top edge to its pads'
# ends is the room four lanes and two rows of vias need.
U1_X, U1_Y = 8.1, 5.825


def rpi(dx, dy, rot=0):
    """A part of Raspberry Pi's layout (their U1 at 0 degrees, centre at
    (0, 0)) for our U1 at 180 degrees: (x, y) -> (-x, -y), rotation + 180."""
    return (round(U1_X - dx, 4), round(U1_Y - dy, 4), (rot + 180) % 360, "F")


J1_X, J1_Y = W - EDGE - 0.1 - 4.1, YC            # the USB-C: its right peg 0.4 mm from the edge

PLACE = {
    "J2": at(XC, YC, 180, "B"),
    "U3": at(U3_X, U_Y, 90),
    "U2": at(U2_X, U_Y, 90),
    "U1": at(U1_X, U1_Y, 180),
    # Raspberry Pi's regulator, as they place it
    "L1": rpi(2.0, -7.2, 0),
    "C7": rpi(2.0, -5.55, 0),
    "C6": rpi(2.0, -4.61, 0),
    "C9": rpi(4.2, -5.05, -90),
    "R3": rpi(4.2, -6.9, -90),
    # the USB resistors, in the gap between the plug's rows, where the pair runs (Raspberry
    # Pi's places for them are on the plug's contact 12 here), each on its own line
    "R2": at(9.6, YC - 0.3, 180),                  # USB_D+
    "R1": at(11.3, YC + 0.3, 180),                 # USB_D-
    # the capacitors of the two supply pins on the chip's lower edge
    "C20": at(U1_X + 1.1, U1_Y + 4.775, 270),      # USB_OTP_VDD pin 53
    "C19": at(U1_X + 1.8, U1_Y + 4.775, 270),      # QSPI_IOVDD pin 54
    # BOOT, off the RP2354A's corner (QSPI_SS is its last pin), below the ribbon: 1 k, then
    # two pads to bridge
    "R10": at(13.15, 8.6, 180),
    "SW1": at(15.1, 8.6, 180),
    # BUS, the green LED, on the transceivers' 5 V
    "D2": at(13.4, 11.25, 0), "R18": at(15.25, 11.25, 180),
    # USB and ERR, in the top left corner, west of the RP2354A's fan-out: two columns,
    # each LED above its resistor, the lines coming up from the fan on this layer
    # (each resistor 0.17 mm below its LED's pad: rev B's review)
    "R13": at(2.8, 2.8, 270), "D1": at(2.8, 1.1, 270),     # USB, yellow
    "R14": at(1.72, 2.8, 270), "D3": at(1.72, 1.1, 270),   # ERR, red (1.08 mm apart: each its label below)
    # the USB-C, standing, beside the pins
    "J1": at(J1_X, J1_Y, 0),
    # the crystal's 1 k and one of its capacitors, at the top edge between the RP2354A and U3
    "R6": at(U1_X + 6.8, 0.62, 180),
    "C5": at(U1_X + 6.55, 2.0, 0),                 # (its via 0.2 mm off its pad: review)
    # ---- the back ------------------------------------------------------------
    # the crystal, under them, and its other capacitor
    "Y1": at(U1_X + 6.2, 3.6, 90, "B"),
    "C4": at(U1_X + 4.25, 5.3, 90, "B"),
    # under the RP2354A: one capacitor for each supply pin.  Each one's ground pad
    # overlaps the copper of one of the exposed pad's nine ground vias (0.45 mm from
    # its centre, clear of its hole), its supply pad lies in the 3.3 V island or beside
    # a 1.1 V via from the ring, so none needs a via of its own: a via beside each
    # would fence the chip in (routes_b.planned_lanes).
    # (each ground pad 0.2 mm from the via's hole, which is tented on the back, and joined to the
    # via by a short track: at first they sat on the via's ring, 0.05 mm from the hole, and solder
    # could have run into it: rev B's review)
    "C14": at(U1_X + 2.275, U1_Y - 1.2, 180, "B"),   # IOVDD pin 11
    "C13": at(U1_X + 2.275, U1_Y, 180, "B"),         # IOVDD pin 1
    "C10": at(U1_X + 2.275, U1_Y + 1.2, 180, "B"),   # DVDD pin 6
    "C17": at(U1_X - 2.275, U1_Y - 1.2, 0, "B"),     # IOVDD pin 38
    "C21": at(U1_X - 2.275, U1_Y, 0, "B"),           # ADC_AVDD pin 44
    "C12": at(U1_X - 2.275, U1_Y + 1.2, 0, "B"),     # DVDD pin 39
    "C16": at(U1_X - 1.35, U1_Y - 2.275, 270, "B"),  # IOVDD pin 30 (clear of the 3.3 V via beside it)
    "C11": at(U1_X, U1_Y - 2.275, 270, "B"),         # DVDD pin 23
    "C15": at(U1_X + 1.3, U1_Y - 2.275, 270, "B"),   # IOVDD pin 20 (clear of the 1.1 V via beside it)
    # west of the RP2354A's fan-out.  The board's ID: R27 stands with its 3.3 V pad in the
    # 3.3 V strip (routes_b.island) and its other pad above it, on one line with R28's
    "R27": at(2.8, 8.05, 90, "B"), "R28": at(1.9, 7.1, 90, "B"),
    # DC's pull-up: on DC's via's line, its 3.3 V pad in the column down the left edge
    "R21": at(1.5, U1_Y - 2.8, 0, "B"),
    # VBUS's 2:1 divider, between them: the three sense pads in a column beside the fan
    "R22": at(2.325, 4.45, 0, "B"), "C26": at(2.325, 5.23, 180, "B"), "R23": at(2.325, 6.01, 180, "B"),
    # the 5 V's 2:1 divider, between the RP2354A and the crystal's corner: the three
    # sense pads in a row along the bottom
    "R25": at(13.4, 6.75, 90, "B"), "C27": at(14.2, 6.75, 90, "B"), "R24": at(15.0, 6.75, 270, "B"),
    # the left wing, beside the plug's body: the 3.3 V regulator and the 1.1 V rail's 10 k
    "C2": at(2.2, 11.3, 0, "B"),
    "U4": at(2.2, 13.6, 90, "B"),
    "C3": at(2.2, 15.9, 0, "B"),
    "R26": at(4.3, 12.5, 180, "B"),
    # the debug connectors, side entry, their mouths at the top edge; each 100 R under its pin
    "J4": at(21.4, 3.2, 0, "B"),
    "R11": at(19.925, 6.75, 180, "B"), "R12": at(22.875, 6.75, 0, "B"),
    "J3": at(32.9, 3.2, 0, "B"),
    "R7": at(31.425, 6.75, 180, "B"), "R8": at(34.375, 6.75, 0, "B"),
    # the transceivers' supply capacitors, beside the vias from their VCC pins
    "C24": at(U3_X - 6.545, 1.9, 270, "B"), "C25": at(U3_X - 5.645, 1.9, 270, "B"),
    "C22": at(U2_X - 6.545, 1.9, 270, "B"), "C23": at(U2_X - 7.4, 1.9, 270, "B"),
    # the 5 V switch: Q2 pulls Q1's gate down through R17; R16 and C8 hold it at VBUS
    "Q1": at(40.2, 2.0, 0, "B"),
    "R16": at(37.75, 1.05, 180, "B"), "C8": at(37.75, 2.0, 180, "B"),
    "R17": at(40.3, 3.9, 0, "B"),
    "Q2": at(40.2, 5.9, 0, "B"),
    "R15": at(37.75, 6.85, 180, "B"),
    # the pulls that keep the transceivers off the bus while the RP2354A is in reset
    "R20": at(17.0, 6.9, 0, "B"),      # TE_CTRL down
    "R19": at(29.6, 6.9, 0, "B"),      # TE_DATA down
    # the right wing, beside the plug's body, under the USB-C: its CC resistors and VBUS capacitor
    # (the connector's four shell legs stand in plated slots at (+-2.40, +-2.15) from its centre:
    # the resistors lie between them, the capacitor in the strip east of them)
    "R4": at(38.5, 14.35, 0, "B"),         # CC1: its line comes under the connector on this layer
    "R5": at(39.0, 15.6, 0, "B"),          # CC2
    "C1": at(41.9, 13.1, 270, "B"),        # above the right peg's hole
    # IOVDD pin 45's capacitor, on top beside the pin (the back there belongs to the fan-out)
    "C18": at(U1_X - 4.5, U1_Y + 3.125, 180),      # (touching pin 45's outer end only, away from pin 46: review)
}


# ---------------------------------------------------------------------------
# GPiBridge Lite: the same board without the transceivers and their 5 V.  The
# RP2354A's corner, the regulator, the USB-C and everything west of the chip
# stay where they are.  East of it:
#   * the ribbon runs as on GPiBridge, and each line rises at the top edge into
#     its 100 R; a via above the resistor takes it to the bottom layer, where
#     it runs down to its contact, under the ribbon (the lines leave the
#     RP2354A in the opposite order to the plug's contacts: every one of them
#     has to change layer once);
#   * ATN and SRQ, which leave the chip's top side on In2, come down on In2
#     east of the debug connectors and back west below them to their resistors,
#     beside their contacts;
#   * the debug connectors are rev A's top-entry ones, on top, below the ribbon;
#   * the BUS LED hangs on BUS_PWR_EN: a third column beside the other two.
LITE_GONE = ("U2", "U3", "Q1", "Q2", "R15", "R16", "R17", "R19", "R20", "C8", "C22", "C23", "C24", "C25",
             "R24", "R25", "C27")
LITE_ROW = ("REN", "IFC", "NDAC", "NRFD", "DAV", "EOI", "DIO4", "DIO3", "DIO2", "DIO1", "DIO8", "DIO7", "DIO6", "DIO5")
LITE_ROW_X0, LITE_ROW_PITCH, LITE_ROW_Y = 18.2, 0.866, 1.70     # (each pad 0.275 mm from the via above it)
LITE_J4_X, LITE_J3_X, LITE_J_Y = 20.6, 29.5, 9.5


def lite_res_x(label):
    return round(LITE_ROW_X0 + LITE_ROW_PITCH * LITE_ROW.index(label), 3)


def lite_place():
    import pins as PINS
    p = {ref: v for ref, v in PLACE.items() if ref not in LITE_GONE}
    res = lambda label: "R%d" % (30 + PINS.GPIO_OF[label])
    for label in LITE_ROW:
        p[res(label)] = at(lite_res_x(label), LITE_ROW_Y, 90)
    p[res("ATN")] = at(12.15, 10.4, 180)           # beside contact 11
    p[res("SRQ")] = at(14.3, 11.2, 180)            # above contact 10
    # (columns 1.08 mm apart: a 0.8 mm label stands under each, turned, with room between)
    p["R18"], p["D2"] = at(2.88, 2.75, 90), at(2.88, 1.1, 270)     # BUS, green
    p["R13"], p["D1"] = at(1.8, 2.75, 270), at(1.8, 1.1, 270)      # USB, yellow
    p["R14"], p["D3"] = at(0.72, 3.0, 270), at(0.72, 1.3, 270)     # ERR, red (lower: the board's corner is round)
    p["R21"] = at(2.2, U1_Y - 2.8, 180, "B")       # DC's pull-down: clear of the 3.3 V column
    for x, j, ra, rb in ((LITE_J4_X, "J4", "R11", "R12"), (LITE_J3_X, "J3", "R7", "R8")):
        p[j] = at(x, LITE_J_Y, 0)                  # the pins toward the plug, each 100 R beside its pin
        p[ra] = at(x - 3.55, LITE_J_Y + 1.325, 180)
        p[rb] = at(x + 3.55, LITE_J_Y + 1.325, 0)
    # SWDIO's 100 R above J3, beside SWDIO's via: DIO8-5 change layer where it stood
    p["R8"] = at(LITE_J3_X + 2.95, LITE_J_Y - 2.95, 0)
    return p


if LITE:
    PLACE = lite_place()
