"""Rev B's copper (REVB_SIZE.md), on a board with parts on both sides.

By plan, as coordinates computed from the pads:
  * Raspberry Pi's regulator and the supply rings under the RP2354A, as on
    rev A (`core`: the chip is turned the same way);
  * the RP2354A's fan-out, and every line that leaves it, to the part it
    serves (`top_side`, `left_side`, `planned_lanes`);
  * the ribbon on the top layer from the chip's right side: under the
    transceivers to their terminal pins, or on the Lite up into its 100 R
    (`ribbon`), and the Lite's bus lines down the bottom layer (`lite_bus`);
  * the USB-C's fan-out, the USB pair and VBUS along the gap between the
    plug's rows (`usb_fan`, `usb_pair`, `vbus_trunk`);
  * the bottom layer's pours: ground, and one 3.3 V island that the regulator
    feeds the chip through (`island`), kept clear of the router.

By the grid router (gen/routing.py), after that: GPiBridge's bus lines from
the transceivers' vias to the plug, its 5 V, and the last short joins.
"""
import json, math, os, time
import pcbnew
import board_info as BI
import placement as PL
import routing as RT
import routes as RS

FINE, THIN, BUS = 0.127, 0.15, 0.2
F, IN2, BOT = 0, 1, 2

TOPL = {0: 1.0, 1: 2.5, 2: 4.0}
INNER = {0: 2.0, 1: 1.0, 2: 3.0}
BACK = {0: 4.0, 1: 2.0, 2: 1.0}
ANY = {0: 1.0, 1: 1.0, 2: 1.5}


def island():
    """The 3.3 V copper on the bottom layer: a square under the RP2354A; a strip
    west from its lower corner, below the last of the fan-out vias; and a column
    down the board's left edge, which the regulator's output (U4.2, C3.1) and the
    pull-up on DC (R21.1) stand in.  The regulator feeds the chip through it: no
    track, no via."""
    cx, cy, a = PL.U1_X, PL.U1_Y, 3.3
    xw, xc = 0.45, 1.3                          # the column
    yn, ys = cy + 2.275, cy + a                 # the strip
    return [(xw, 2.6), (xc, 2.6), (xc, yn), (cx - 3.65, yn), (cx - 3.65, cy - a), (cx + a, cy - a), (cx + a, ys),
            (xc, ys), (xc, 14.0), (1.65, 14.0), (1.65, 15.5), (2.1, 15.5), (2.1, 16.3), (xw, 16.3)]


def supply_planes(R):
    """The bottom layer is ground, except the 3.3 V island (above).  So every
    ground pad on the back is joined by the fill, with no via of its own; the
    transceivers' 5 V is routed (270 mA over 30 mm of 0.2 mm inner track drops
    about 40 mV: not sized yet).  The router and the ground fan-out are kept
    off the island: a line of another net across it cuts the chip's supply from
    the regulator, and KiCad's report of that is one line among many."""
    W, H = PL.BOARD["w"], PL.BOARD["h"]
    isl = island()
    RT.PLANES["+3V3"] = isl
    R.zone("GND", pcbnew.B_Cu, [(0, 0), (W, 0), (W, H), (0, H)], priority=0, clearance=0.2, min_width=0.2, item=False,
           name="GND bottom")
    R.zone("+3V3", pcbnew.B_Cu, isl, priority=2, clearance=0.2, min_width=0.2, item=False, name="3V3 island")
    cx, cy, a = PL.U1_X, PL.U1_Y, 3.3
    m = 0.15
    for x0, y0, x1, y1 in ((0.0, 2.6 - m, 1.3 + m, 16.3 + m), (0.0, 14.0 - m, 1.65 + m, 16.3 + m), (0.0, 15.5 - m, 2.1 + m, 16.3 + m),
                           (1.3, cy + 2.275 - m, cx + a + m, cy + a + m), (cx - 3.65 - m, cy - a - m, cx + a + m, cy + a + m)):
        R.g.keepout(x0, y0, x1, y1, (BOT,), via=True)


def pour_pads(R):
    """A pad on the bottom layer is joined to its net's pour by the fill (a
    ground pad anywhere; a 3.3 V pad inside the island): tell the router, which
    otherwise sees a pad on its own and looks for room for a via."""
    for net, poly in RT.PLANES.items():
        for i in R.by_net.get(net, []):
            it = R.items[i]
            if it.what in ("track", "via", "zone") or not it.what or it.plane:
                continue
            if set(it.cells) == {BOT} and (poly is None or R._inside(it, poly)):
                it.plane = True


def net_of(R, label):
    for name in R.nets:
        if name == label or name.endswith("/" + label):
            return name
    return None


def route(R, items, quiet=False):
    """items: (net label or name, width, keywords for Router.route_net)."""
    for label, w, kw in items:
        net = net_of(R, label)
        if net is None:
            continue
        t = time.time()
        ok = R.route_net(net, w, **kw)
        dt = time.time() - t
        if not quiet and (not ok or dt > 5):
            print("   %-22s %s  %.1f s  %s" % (net, "ok" if ok else "FAILED", dt, "" if ok else R.failed[-1][1]))


# ---------------------------------------------------------------------------
# The RP2354A's fan-out, by plan (CLAUDE_PCB.md section 5: never leave a
# fine-pitch chip's fan-out to the router).  0.35 mm vias on 0.2 mm drills, the
# smallest JLCPCB makes without its 0.15 mm surcharge: beside a 0.4 mm-pitch
# pin's straight stub one clears by 0.16 mm, which a 0.45 mm via does not.
VF = (0.35, 0.2)
EDGE_LANES = (0.40, 0.68, 0.96, 1.24)      # along the top edge, above the RP2354A: XOUT, XIN, REN, IFC
ROW_NEAR, ROW_FAR = 0.375, 0.875           # a fan-out via's centre, from the end of its pin's pad
COLS = (0.35, 0.80)                        # the left side's two columns of vias, from the pads' ends

# the ribbon's lanes under the transceivers, from the transceivers' centre line
LANES = [("REN", -3.38), ("IFC", -3.08), ("NDAC", -2.78), ("NRFD", -2.48), ("DAV", -2.18), ("EOI", -1.88),
         ("DIO4", -0.98), ("DIO3", -0.68), ("DIO2", -0.38), ("DIO1", -0.08),
         ("DIO8", 0.22), ("DIO7", 0.52), ("DIO6", 0.82), ("DIO5", 1.12)]
VIA_ROW_TOP = -1.43                        # ATN, SRQ, DC and PE come up under their pins here (In2 below)
VIA_ROW_BUS = 3.22                         # and every bus-side pin goes down here


def u1(pads, label):
    k = pads.find("U1", label)
    return pads.net[k], pads.xy[k]


def top_side(R, pads):
    """The RP2354A's top side.  XOUT, XIN, REN and IFC run east along the top
    edge; the others drop into vias in two staggered rows above their pins."""
    out = {}
    ytop = min(y for (ref, n), (x, y) in pads.xy.items() if ref == "U1") - 0.35     # the pads' outer ends
    xr = max(x for (ref, n), (x, y) in pads.xy.items() if ref == "U1") + 0.35       # the right side's pad ends
    for label, row in (("ATN", ROW_NEAR), ("SRQ", ROW_FAR), ("SWCLK", ROW_NEAR), ("SWDIO", ROW_FAR),
                       ("UART_TX", ROW_NEAR), ("UART_RX", ROW_FAR)):
        net, (x, y) = u1(pads, label)
        R.track(net, F, (x, y), (x, ytop - row), FINE)
        R.via(net, x, ytop - row, size=VF)
        out[label] = (x, ytop - row)
    # REN and IFC: along the edge, down past the corner, and into the ribbon's top two lanes
    for label, ye, xd in (("REN", EDGE_LANES[2], xr + 0.80), ("IFC", EDGE_LANES[3], xr + 0.50)):
        net, (x, y) = u1(pads, label)
        yl = PL.U_Y + dict(LANES)[label]
        if BI.LITE:
            xp, yp = pads.xy[(lite_res(pads, label), "1")]
        else:
            xp, yp = pads.xy[pads.find("U3", label, where=lambda p: p[1] < PL.U_Y)]
        R.polyline(net, F, RS.chamfer([(x, y), (x, ye), (xd, ye), (xd, yl), (xp, yl), (xp, yp)], 0.2), FINE)
    # XIN and XOUT: along the edge, east of the corner.  XIN drops into a via (the
    # crystal is on the back); XOUT ends on its 1 k, which stands on the edge lane
    net, (x, y) = u1(pads, "XIN")
    xv, yv = xr + 1.95, 1.05
    R.polyline(net, F, [(x, y), (x, EDGE_LANES[1]), (xv - (yv - EDGE_LANES[1]), EDGE_LANES[1]), (xv, yv)], FINE)
    R.via(net, xv, yv, size=VF)
    out["XIN"] = (xv, yv)
    net, (x, y) = u1(pads, "XOUT")
    px, py = pads.xy[("R6", "2")]
    assert pads.net[("R6", "2")] == net, "R6 is turned round"
    R.polyline(net, F, [(x, y), (x, EDGE_LANES[0]), (px - (py - EDGE_LANES[0]), EDGE_LANES[0]), (px, py)], FINE)
    return out


def crystal(R, pads, top):
    """The crystal's block, on both sides of the gap between the RP2354A and U3:
    R6 and C5 on top, the crystal and C4 on the back under them."""
    xr = max(x for (ref, n), (x, y) in pads.xy.items() if ref == "U1") + 0.35
    net = pads.net[("R6", "1")]                       # R6 to the crystal's far pad and C5
    px, py = pads.xy[("R6", "1")]
    vx, vy = xr + 3.55, 1.30           # 0.18 mm or more from R6's pad and C5's (rev B's review)
    R.track(net, F, (px, py), (vx, vy), THIN)
    R.via(net, vx, vy)
    R.track(net, F, (vx, vy), pads.xy[("C5", "2")], THIN)
    assert pads.net[("C5", "2")] == net and pads.net[("Y1", "3")] == net
    R.track(net, BOT, (vx, vy), pads.xy[("Y1", "3")], THIN)
    # XIN, on the back: west of the crystal's ground pad, down to C4 and the crystal's near pad
    net = u1(pads, "XIN")[0]
    vx, vy = top["XIN"]
    cx4, cy4 = pads.xy[("C4", "2")]
    assert pads.net[("C4", "2")] == net and pads.net[("Y1", "1")] == net
    R.polyline(net, BOT, [(vx, vy), (cx4 + 0.35, vy), (cx4, vy + 0.35), (cx4, cy4), pads.xy[("Y1", "1")]], THIN)


def usb_pair(R, pads):
    """USB_DM and USB_DP from pins 51 and 52: down between Raspberry Pi's 1.1 V
    vias and the plug's contact 12 (0.82 mm: two 0.15 mm lines), and east into
    the gap between the plug's rows, each to its 27 R there; then the pair on
    to where the plug's pins end, 0.6 mm apart along the middle of the gap."""
    cx, cy = PL.U1_X, PL.U1_Y
    xw = cx - 0.5 + 0.3 + 0.15 + 0.075         # the west lane: 0.15 mm from the 1.1 V vias
    xe = xw + 0.30
    for pin, xl, y0, ref in (("51", xw, cy + 4.025, "R1"), ("52", xe, cy + 3.875, "R2")):
        net = pads.net[("U1", pin)]
        x, y = pads.xy[("U1", pin)]
        px, py = pads.xy[(ref, "2")]
        assert pads.net[(ref, "2")] == net, "%s is turned round" % ref
        R.polyline(net, F, [(x, y), (x, y0), (xl, y0 + (xl - x)), (xl, py - 0.3), (xl + 0.3, py), (px, py)], THIN)
    xend = PL.contact_x(1) + 0.4
    for ref in ("R1", "R2"):
        net = pads.net[(ref, "1")]
        px, py = pads.xy[(ref, "1")]
        R.track(net, F, (px, py), (xend, py), BUS)


# the USB-C's pads to their vias: x is the pad's own; y above the top row or below the bottom one
USB_TOP = {"A4": 12.85, "A5": 13.30, "A6": 12.70, "A9": 12.85}
USB_BOT = {"B9": 17.10, "B6": 17.25, "B5": 16.75, "B4": 17.20}


def usb_fan(R, pads):
    """The USB-C's fan-out, by plan: its two rows of 0.3 mm pads, 0.5 mm apart, leave
    the router no room to find one.  VBUS, CC1 and CC2 go straight out to a via each,
    the vias staggered.  The pair comes in along the gap between the rows, D+ up into
    A6 and D- down into B7 (the same x).  D-'s other pad, A7, is joined to B7 on the
    top layer, slanting across the gap past the pair's ends; D+'s other pad, B6, by a
    via outside each row and In2 under the connector.  That leaves the bottom layer
    there to CC1, whose resistor is in the right wing."""
    via = {}
    for num, yv in list(USB_TOP.items()) + list(USB_BOT.items()):
        net = pads.net[("J1", num)]
        x, y = pads.xy[("J1", num)]
        R.track(net, F, (x, y), (x, yv), BUS)
        R.via(net, x, yv)
        via[num] = (x, yv)
    dp, dm = pads.net[("J1", "A6")], pads.net[("J1", "A7")]
    assert pads.net[("J1", "B6")] == dp and pads.net[("J1", "B7")] == dm
    yc = PL.YC
    (x6, ya), (x7, yb) = via["A6"], via["B6"]
    R.polyline(dp, IN2, [(x6, ya), (x6, yc + 0.6), (x7, yc + 0.6 + (x7 - x6)), (x7, yb)], THIN)
    ax, ay = pads.xy[("J1", "A7")]
    bx, by = pads.xy[("J1", "B7")]
    R.polyline(dm, F, [(ax, ay), (ax, yc - 0.1), (bx, yc - 0.1 + (ax - bx)), (bx, by)], FINE)
    # the pair, from the plug's last pins: round the locating peg (0.55 mm, no copper
    # within 0.2 mm), then 0.31 mm apart between the rows of pads
    xp = pads.xy[("J1", "A1")][0] - 1.0            # the peg
    x0 = PL.contact_x(1) + 0.4
    for net, ref, side, num in ((dp, "R2", -1, "A6"), (dm, "R1", 1, "B7")):
        assert pads.net[(ref, "1")] == net, ref
        yl = pads.xy[(ref, "1")][1]
        x, y = pads.xy[("J1", num)]
        ypeg, yin = yc + side * 0.62, yc + side * 0.155
        R.polyline(net, F, [(x0, yl), (xp - 0.6, yl), (xp - 0.6 + abs(ypeg - yl), ypeg), (xp + 0.28, ypeg),
                            (xp + 0.28 + abs(ypeg - yin), yin), (x - 0.15, yin), (x, yin + side * 0.15), (x, y)], THIN)
    # CC1: from its via down the bottom layer, under the connector, to its 5.1 k
    net = pads.net[("J1", "A5")]
    assert pads.net[("R4", "1")] == net, "R4 is turned round"
    (vx, vy), (px, py) = via["A5"], pads.xy[("R4", "1")]
    R.polyline(net, BOT, [(vx, vy), (vx, py - 0.3), (vx + 0.3, py), (px, py)], THIN)


def left_side(R, pads):
    """The RP2354A's left side: each signal pin straight out to a via, in two
    staggered columns, so every line passes its neighbours' vias 0.4 mm away."""
    out = {}
    xl = min(x for (ref, n), (x, y) in pads.xy.items() if ref == "U1") - 0.35
    for k, label in enumerate(("DC", "PE", "BUS_PWR_EN", "LED_USB", "LED_ERR", "TE_DATA", "TE_CTRL",
                               "GP26", "GP27", "GP28", "GP29")):
        if label.startswith("GP"):
            key = ("U1", {"GP26": "40", "GP27": "41", "GP28": "42", "GP29": "43"}[label])
            net, (x, y) = pads.net[key], pads.xy[key]
            col = COLS[k % 2]                   # after the two supply pins: carry on the stagger
        else:
            hit = [kk for kk, n in pads.net.items() if kk[0] == "U1" and (n == label or n.endswith("/" + label))]
            if not hit:
                continue                        # the Lite has no PE, TE_DATA or TE_CTRL
            net, (x, y) = pads.net[hit[0]], pads.xy[hit[0]]
            col = COLS[k % 2]
        if not net or net.startswith("unconnected"):
            continue
        R.track(net, F, (x, y), (xl - col, y), FINE)
        R.via(net, xl - col, y, size=VF)
        out[label] = (xl - col, y)
    return out


def ribbon(R, pads):
    """The twelve lines of the RP2354A's right side: east off the pad, a 45
    degree step to the lane, under the transceivers, up into the terminal pin."""
    xr = max(x for (ref, n), (x, y) in pads.xy.items() if ref == "U1") + 0.35
    xj = xr + 0.10
    above = lambda p: p[1] < PL.U_Y
    for label, dy in LANES[2:]:
        net, (x1, y1) = u1(pads, label)
        yl = PL.U_Y + dy
        if BI.LITE:
            xp, yp = pads.xy[(lite_res(pads, label), "1")]
        else:
            ref = "U3" if label in ("NDAC", "NRFD", "DAV", "EOI") else "U2"
            xp, yp = pads.xy[pads.find(ref, label, where=above)]
        R.polyline(net, F, [(x1, y1), (xj, y1), (xj + abs(y1 - yl), yl), (xp - 0.2, yl), (xp, yl - 0.2), (xp, yp)], FINE)


def lite_res(pads, label):
    """The Lite's 100 R in a bus line: the resistor whose pad 1 is on the RP2354A's line."""
    net = u1(pads, label)[0]
    for (ref, num), nn in pads.net.items():
        if ref[0] == "R" and num == "1" and nn == net and ref[1:].isdigit() and int(ref[1:]) >= 30:
            return ref
    raise KeyError(label)


LITE_VIA_Y, LITE_FAN_Y = 0.55, 4.0


def lite_bus(R, pads):
    """The Lite's bus lines from their resistors to the plug: a via above each
    resistor, down the bottom layer under the ribbon, all slanting at one height
    to their contacts' columns (the order is the contacts' own: nothing crosses).
    REN goes down between contacts 10 and 9 and along the gap to its contact in
    the lower row.  DIO8-5, whose resistors are east of DIO1's, end their slants
    in four vias above contact 1; on In2 they run back west above the upper row
    and down between its contacts (DIO8 between 4 and 3, DIO7 between 3 and 2,
    DIO6 between 2 and 1, DIO5 east of 1) into the gap, each to its own contact in
    the lower row (16, 15, 14, 13), whose pads In2 reaches.  (Round the east end
    of the upper row on the bottom layer they met the USB-C's shell slots: three
    lines fit there, not four.)"""
    yc = PL.YC
    upper = {"IFC": 9, "NDAC": 8, "NRFD": 7, "DAV": 6, "EOI": 5, "DIO4": 4, "DIO3": 3, "DIO2": 2, "DIO1": 1}
    # label: (via x, via y, In2 lane y west, the column it goes down, its contact)
    c = PL.contact_x
    east = {"DIO8": (33.40, 10.54, 10.54, (c(4) + c(3)) / 2, 16),
            "DIO7": (33.95, 10.80, 11.10, (c(3) + c(2)) / 2, 15),
            "DIO6": (34.50, 11.10, 11.40, (c(2) + c(1)) / 2, 14),
            "DIO5": (35.05, 11.40, None, c(1) + 1.27, 13)}
    for label in PL.LITE_ROW:
        ref = lite_res(pads, label)
        net = pads.net[(ref, "2")]
        x, y = pads.xy[(ref, "2")]
        R.track(net, F, (x, y), (x, LITE_VIA_Y), BUS)
        R.via(net, x, LITE_VIA_Y)
        pts = [(x, LITE_VIA_Y), (x, LITE_FAN_Y)]
        if label in upper:
            tx = PL.contact_x(upper[label])
            pts += [(tx, LITE_FAN_Y + abs(tx - x)), (tx, PL.ROW_UP)]
        elif label == "REN":
            tx = (PL.contact_x(10) + PL.contact_x(9)) / 2
            xe = PL.contact_x(17)
            pts += [(tx, LITE_FAN_Y + abs(tx - x)), (tx, yc - 0.3), (tx + 0.3, yc), (xe - 0.3, yc), (xe, yc + 0.3), (xe, PL.ROW_LO)]
        else:
            vx, vy, yw, xd, contact = east[label]
            xe = PL.contact_x(contact)
            pts += [(vx, LITE_FAN_Y + (vx - x))]
            if vy > pts[-1][1] + 1e-6:
                pts += [(vx, vy)]
            R.polyline(net, BOT, pts, THIN)
            R.via(net, vx, vy)
            # In2: west above the upper row (the furthest west on the northern lane), down the
            # column, and in the gap 45 degrees west to the contact's own column and down to it
            yt = yc - 0.85                          # where each turns towards its contact, in the gap
            if yw is None:                          # DIO5: straight down east of contact 1, then west
                q = [(vx, vy), (xd, vy + (vx - xd)), (xd, yt), (xe, yt + (xd - xe)), (xe, PL.ROW_LO)]
            else:
                q = [(vx, vy), (vx - (yw - vy), yw), (xd + 0.3, yw), (xd, yw + 0.3), (xd, yt),
                     (xe, yt + (xd - xe)), (xe, PL.ROW_LO)]
            R.polyline(net, IN2, q, THIN)
            continue
        R.polyline(net, BOT, pts, THIN)


def transceiver_vias(R, pads):
    """A via under each pin that the ribbon does not serve: the top row's ATN,
    SRQ, DC and PE (In2 lanes come up there), and the whole bus-side row."""
    for (ref, num), (x, y) in sorted(pads.xy.items()):
        if ref not in ("U2", "U3"):
            continue
        net = pads.net[(ref, num)]
        label = net.split("/")[-1]
        if y < PL.U_Y and label in ("ATN", "SRQ", "DC", "PE"):
            yv = PL.U_Y + VIA_ROW_TOP
        elif y > PL.U_Y and net not in ("GND", "+5V_GPIB"):
            yv = PL.U_Y + VIA_ROW_BUS
        else:
            continue
        R.track(net, F, (x, y), (x, yv), BUS)
        R.via(net, x, yv)


def vcc_vias(R, pads):
    """Each transceiver's VCC pin (top left) to a via beside it, on the 5 V pour:
    the ribbon's first lane runs where a via under the pin would stand."""
    for ref in ("U3", "U2"):
        x, y = pads.xy[(ref, "20")]
        R.track("+5V_GPIB", F, (x, 0.75), (x - 0.83, 0.75), 0.4)
        R.via("+5V_GPIB", x - 0.83, 0.75)


def c18(R, pads):
    """IOVDD pin 45's capacitor, on top beside the pin: a short track to the pad's
    centre (its own pad only touches the pin's outer end, away from pin 46)."""
    assert pads.net[("C18", "1")] == "+3V3" == pads.net[("U1", "45")]
    R.track("+3V3", F, pads.xy[("C18", "1")], pads.xy[("U1", "45")], 0.2)


def cap_grounds(R, pads):
    """The capacitors under the RP2354A: each ground pad to its exposed-pad via, by a
    short track on the back (they stand 0.6 mm from the via's centre, its hole tented)."""
    # (every one of them is pad 61: read them from the footprint, the pad table keeps one per number)
    u1 = R.board.FindFootprintByReference("U1")
    vias = sorted({tuple(round(v, 3) for v in R.B(p.GetPosition())) for p in u1.Pads()
                   if p.GetNumber() == "61" and p.HasHole()})
    assert len(vias) == 9, vias
    for ref in ("C10", "C11", "C12", "C13", "C14", "C15", "C16", "C17", "C21"):
        num = "2"
        assert pads.net[(ref, num)] == "GND", "%s is turned round" % ref
        px, py = pads.xy[(ref, num)]
        vx, vy = min(vias, key=lambda v: math.hypot(v[0] - px, v[1] - py))
        assert math.hypot(vx - px, vy - py) < 0.8, (ref, px, py, vx, vy)
        R.track("GND", BOT, (px, py), (vx, vy), 0.25)


def stitch(R, pads, refs, reach=3.0):
    """A ground via near each of these back-side pads, though the pour already joins
    them: the transceivers' decoupling capacitors, whose return to the chips' ground
    pins otherwise runs 2-7 mm through the pour to the nearest via (rev B's review)."""
    made = []
    for ref in refs:
        num = [n for (r, n), net in pads.net.items() if r == ref and net == "GND"][0]
        x, y = pads.xy[(ref, num)]
        it = [R.items[i] for i in R.by_net["GND"] if R.items[i].what == "%s.%s" % (ref, num)]
        if not it:
            continue
        spot = R._via_spot("GND", it[0], reach, 0.25)
        if spot is None:
            print("   stitch: no room for a ground via within %.1f mm of %s.%s" % (reach, ref, num))
            continue
        path, (vx, vy) = spot
        if len(path) > 1:
            R.lay("GND", path, 0.25)
        R.via("GND", vx, vy)
        made.append("%s (%.2f, %.2f)" % (ref, vx, vy))
    print("copper: ground vias beside " + ", ".join(made))


def short_first(R, reach=2.5):
    """Join every pair of a signal net's pieces that lie within `reach`, the
    nearest first, before any long line can pass between them (CLAUDE_PCB.md:
    'join a net's short connections before routing any net whole')."""
    todo = []
    for net in sorted(R.by_net):
        if net.startswith("<") or net in RT.PLANES or net in ("VBUS", "+1V1", "+5V_GPIB"):
            continue
        groups = R.groups(net)
        if len(groups) < 2:
            continue
        cen = []
        for g in groups:
            pts = [R.g.pos(next(iter(next(iter(R.items[i].cells.values()))))) for i in g]
            cen.append(pts)
        best = None
        for a in range(len(cen)):
            for b in range(a + 1, len(cen)):
                d = min(math.hypot(p[0] - q[0], p[1] - q[1]) for p in cen[a] for q in cen[b])
                if best is None or d < best:
                    best = d
        if best is not None and best <= reach:
            todo.append((best, net))
    done = 0
    for d, net in sorted(todo):
        n0 = R.unrouted(net)
        nf = len(R.failed)
        R.route_net(net, THIN, layer_cost=ANY, bbox_margin=reach, max_pop=200000)
        del R.failed[nf:]                       # a miss here is tried again, whole, later
        done += n0 - R.unrouted(net)
    return done


def join_net(R, net, width, **kw):
    """Router.route_net, but a piece that cannot be joined is set aside and the
    rest of the net is still joined (CLAUDE_PCB.md: 'a net router must not stop
    at the first piece it cannot join').  Returns how many pieces stayed apart."""
    aside = []
    while not R.route_net(net, width, **kw):
        groups = R.groups(net)
        if len(groups) < 2:
            break
        groups.sort(key=lambda g: len(R.cells_of(g)))
        for i in groups[0]:
            R.by_net[net].remove(i)
        aside.append(groups[0])
    for g in aside:
        R.by_net[net].extend(g)
    return len(aside)


def tidy(R):
    """Take away what the router made no use of: a planned line's tail past the
    point where the router left it, and a planned via that nothing reached on a
    second layer.  A track end is held by a pad or a via of its net, or by
    another track of its net on its layer (at its end or along it)."""
    board = R.board
    signal = lambda name: name.startswith("/") or name.startswith("Net-(")
    removed = 0
    for _round in range(400):
        tracks = [t for t in board.GetTracks() if not isinstance(t, pcbnew.PCB_VIA)]
        vias = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA)]
        pads = {}
        for fp in board.GetFootprints():
            for pad in fp.Pads():
                pads.setdefault(pad.GetNetname(), []).append(pad)
        by = {}
        for t in tracks:
            by.setdefault((t.GetNetname(), t.GetLayer()), []).append(t)
        vby = {}
        for v in vias:
            vby.setdefault(v.GetNetname(), []).append(v)

        def held(t, pt):
            net, layer = t.GetNetname(), t.GetLayer()
            x, y = R.B(pt)
            for v in vby.get(net, ()):
                vx, vy = R.B(v.GetPosition())
                if math.hypot(vx - x, vy - y) <= pcbnew.ToMM(v.GetWidth(pcbnew.F_Cu)) / 2 + 1e-4:
                    return True
            for pad in pads.get(net, ()):
                if pad.IsOnLayer(layer) and pad.HitTest(pt):
                    return True
            for o in by[(net, layer)]:
                if o is t:
                    continue
                ax, ay = R.B(o.GetStart())
                bx, by_ = R.B(o.GetEnd())
                dx, dy = bx - ax, by_ - ay
                L2 = dx * dx + dy * dy
                u = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / L2))
                if math.hypot(ax + u * dx - x, ay + u * dy - y) <= pcbnew.ToMM(o.GetWidth()) / 2 + 1e-4:
                    return True
            return False
        def last_joint(t, loose_is_end):
            """Along t from its held end: the last point where another track of its net
            ends on it, or a via or pad of its net stands; None if there is none past
            the held end itself.  A loose tail is cut back to that point, not removed."""
            net, layer = t.GetNetname(), t.GetLayer()
            a, b = R.B(t.GetStart()), R.B(t.GetEnd())
            if not loose_is_end:
                a, b = b, a                     # a: the held end, b: the loose one
            dx, dy = b[0] - a[0], b[1] - a[1]
            L2 = dx * dx + dy * dy
            if L2 < 1e-12:
                return None
            hw = pcbnew.ToMM(t.GetWidth()) / 2 + 1e-4
            pts = []
            for o in by[(net, layer)]:
                if o is not t:
                    pts += [R.B(o.GetStart()), R.B(o.GetEnd())]
            pts += [R.B(v.GetPosition()) for v in vby.get(net, ())]
            pts += [R.B(pad.GetPosition()) for pad in pads.get(net, ()) if pad.IsOnLayer(layer)]
            best = None
            for x, y in pts:
                u = ((x - a[0]) * dx + (y - a[1]) * dy) / L2
                if u < 0.0 or u > 1.0:
                    continue
                if math.hypot(a[0] + u * dx - x, a[1] + u * dy - y) <= hw and (best is None or u > best):
                    best = u
            if best is None or best * math.sqrt(L2) < 0.05:
                return None
            return (a[0] + best * dx, a[1] + best * dy)
        gone = []
        cut = 0
        for t in tracks:
            if not signal(t.GetNetname()):
                continue
            hs, he = held(t, t.GetStart()), held(t, t.GetEnd())
            if hs and he:
                continue
            p = last_joint(t, loose_is_end=True) if hs and not he else last_joint(t, loose_is_end=False) if he and not hs else None
            loose = R.B(t.GetEnd() if hs else t.GetStart())
            if p is None:
                gone.append(t)
            elif math.hypot(p[0] - loose[0], p[1] - loose[1]) < 0.005:
                continue                        # the loose end is a junction already: leave it
            elif hs:
                t.SetEnd(R.P(*p)); cut += 1
            else:
                t.SetStart(R.P(*p)); cut += 1
        gone_ids = set(id(t) for t in gone)
        # a via of a signal net with tracks on one layer only (and no pad of its own under it)
        for v in vias:
            net = v.GetNetname()
            if not signal(net):
                continue
            layers = set()
            for t in tracks:
                if t.GetNetname() == net and id(t) not in gone_ids and (v.HitTest(t.GetStart()) or v.HitTest(t.GetEnd())):
                    layers.add(t.GetLayer())
            if len(layers) < 2 and not any(p.HitTest(v.GetPosition()) for p in pads.get(net, ())):
                gone.append(v)
        if not gone and not cut:
            return removed
        if os.environ.get("REVB_TIDY_DEBUG"):
            for t in gone:
                if os.environ["REVB_TIDY_DEBUG"] in t.GetNetname():
                    if isinstance(t, pcbnew.PCB_VIA):
                        print("   tidy: via %s at (%.2f, %.2f)" % ((t.GetNetname(),) + tuple(R.B(t.GetPosition()))))
                    else:
                        a, b = R.B(t.GetStart()), R.B(t.GetEnd())
                        print("   tidy: %s %s (%.2f, %.2f)-(%.2f, %.2f) held %s %s" % (t.GetNetname(), t.GetLayerName(), a[0], a[1], b[0], b[1],
                              held(t, t.GetStart()), held(t, t.GetEnd())))
            print("   tidy: round done")
        for t in gone:
            board.Remove(t)
        removed += len(gone)
    return removed


def river(R, pads):
    """The bus-side lines that reach their contacts without crossing: down the
    bottom layer from their vias, in the contacts' own order."""
    for label in ("IFC", "NDAC", "NRFD", "DAV", "EOI", "DIO4", "DIO3", "DIO2", "DIO1"):
        net = "Net-(J2-%s)" % label
        if net in R.nets:
            R.route_net(net, BUS, layers=(BOT,), allow_via=False)


def fenced(R, rects, fn):
    """Run fn() with rectangles (x0, y0, x1, y1, layers) closed to every net, then
    open them again: the router is told which way round a line goes."""
    saved = []
    g = R.g
    for x0, y0, x1, y1, layers in rects:
        i0, j0 = g.cell(x0, y0)
        i1, j1 = g.cell(x1, y1)
        for j in range(max(0, j0), min(g.ny - 1, j1) + 1):
            for i in range(max(0, i0), min(g.nx - 1, i1) + 1):
                k = j * g.nx + i
                for L in layers:
                    if not g.keep[L][k]:
                        g.keep[L][k] = 1
                        saved.append((L, k))
    try:
        return fn()
    finally:
        for L, k in saved:
            g.keep[L][k] = 0


# ---------------------------------------------------------------------------
# From the RP2354A's fan-out vias to where each line is used, by plan.  Left to
# itself the router spends the room under and round the chip on its first few
# lines, and takes the others through the 3.3 V island or along the gap between
# the plug's rows, which the bus lines to the lower row must cross.
#
# The left side's eleven lines, top to bottom:
#   DC, PE, BUS_PWR_EN   east under the chip on In2, between the rows of the
#                        exposed pad's vias (one line fits between two rows);
#   LED_USB, LED_ERR     west on the top layer, to the LEDs in the corner;
#   TE_DATA, TE_CTRL,    south on In2, round the chip's lower left corner, east
#   BUS5V_SENSE          below it, and north-east to lanes under the transceivers;
#   VBUS_SENSE, BOARD_ID west on the bottom layer, to their resistors;
#   V1V1_SENSE           south on In2, to its 10 k beside the 1.1 V regulator.
PE_X, BPE_X = -2.15, -2.50                 # In2, from U1's centre: where PE and BUS_PWR_EN go down before they go east
SOUTH = (("TE_DATA", -2.85, 9.70), ("TE_CTRL", -3.15, 10.00), ("BUS5V_SENSE", -3.45, 10.45))    # lane x, and y when going east
SOUTH_TURN = 8.55
TE_LANES = {"TE_DATA": 8.70, "TE_CTRL": 9.20}       # under the transceivers: north of the bus pins' vias, and on their line
PE_LANE, BPE_LANE = 5.40, None                      # PE's lane east of the chip (BUS_PWR_EN keeps its own, between the vias)
# the top side's six, on In2, south to north: the lane along the top edge, the lane
# east of the chip, and where each comes down (a via in the row between the ribbon's
# two groups; ATN's and SRQ's are under their own pins)
TOP = (("UART_RX", 2.66, 3.45, 19.45), ("UART_TX", 2.36, 3.15, 23.35), ("SWCLK", 2.06, 2.85, 24.70),
       ("ATN", 1.65, 2.55, None), ("SRQ", 1.15, 2.25, None), ("SWDIO", 0.60, 1.95, 34.85))
HAND_X = 4.4                               # east of U1's centre: where the lines above and under the chip are handed over
DC_LANE = 5.05                             # DC's lane east of the chip: just south of that row of vias


def planned_lanes(R, pads, top, left):
    """top, left: where top_side() and left_side() put each via."""
    cx, cy = PL.U1_X, PL.U1_Y
    n = lambda label: u1(pads, label)[0]
    above = lambda p: p[1] < PL.U_Y
    below = lambda p: p[1] > PL.U_Y
    yrow = PL.U_Y + VIA_ROW_TOP if not BI.LITE else None
    ybus = PL.U_Y + VIA_ROW_BUS if not BI.LITE else None
    xh = cx + HAND_X
    # the top side's six, on In2: east along the top edge, each on its own line; east of
    # the chip a 45 degree step south, all six parallel; then east to its via
    c0 = TOP[0][1] - (xh - 0.1)
    for k, (label, yl, ym, xt) in enumerate(TOP):
        vx, vy = top[label]
        c = c0 - 0.45 * k
        if abs(yl - vy) < 1e-6:
            pts = [(vx, vy)]
        elif label == "SWCLK":                  # along its own row, then under ATN's via
            pts = [(vx, vy), (cx + 1.0, vy), (cx + 1.0 + (yl - vy), yl)]
        elif yl < vy:                           # SWDIO: up to the edge lane
            pts = [(vx, vy), (vx, yl + 0.2), (vx + 0.2, yl)]
        elif label == "UART_RX":                # straight down past TX's via, then east
            pts = [(vx, vy), (vx, yl - 0.26), (vx + 0.26, yl)]
        else:
            pts = [(vx, vy), (vx + (yl - vy), yl)]
        if BI.LITE:
            # the Lite: the same six lanes east; each turns south, the southern lane first,
            # and comes down In2 to where it is wanted, below the ribbon: the four debug
            # lines to a via beside their 100 R; ATN and SRQ on west, below those vias, to
            # theirs, beside their contacts
            x4, x3, yj = PL.LITE_J4_X, PL.LITE_J3_X, PL.LITE_J_Y
            # (each via stands between two of the bus lines on the bottom layer: SWDIO's,
            # where they all slant, above the first of them)
            xs, ye, west, ref = {"UART_RX": (x4 - 4.0, yj + 0.4, None, "R11"), "UART_TX": (x4 + 3.3, yj + 0.4, None, "R12"),
                                 "SWCLK": (x3 - 4.025, yj + 0.4, None, "R7"), "SWDIO": (x3 + 4.1, yj - 2.7, None, "R8"),
                                 "ATN": (x3 - 3.3, None, yj + 1.0, lite_res(pads, "ATN")),
                                 "SRQ": (x3 - 2.85, None, yj + 1.7, lite_res(pads, "SRQ"))}[label]
            pts += [(yl - c, yl), (ym - c, ym), (xs - 0.3, ym), (xs, ym + 0.3)]
            num = "2" if west is None else "1"
            px, py = pads.xy[(ref, num)]
            assert pads.net[(ref, num)] == n(label), "%s is turned round" % ref
            if west is None:
                end = (xs, ye)
                pts += [end]
            else:
                end = (px + 0.575, west)
                pts += [(xs, west - 0.3), (xs - 0.3, west), end]
            R.polyline(n(label), IN2, pts, THIN)
            R.via(n(label), end[0], end[1], size=VF)
            R.track(n(label), F, end, (px, py), THIN)
            if label == "SWDIO":
                # the Lite's R8 stands above J3: from its other pad round the east side of J3's
                # mounting pad, and west under it to pin 3
                net3 = pads.net[(ref, "1")]
                qx, qy = pads.xy[(ref, "1")]
                jx, jy = pads.xy[("J3", "3")]
                assert pads.net[("J3", "3")] == net3, "J3 pin 3 is not R8's"
                xm, ym = qx + 0.725, jy - 0.925
                R.polyline(net3, F, [(qx, qy), (qx, qy + 0.55), (xm, qy + 0.55), (xm, ym - 0.45), (xm - 0.45, ym),
                                     (jx + 0.45, ym), (jx, ym + 0.45), (jx, jy)], THIN)
            continue
        if xt is None:
            xt = pads.xy[pads.find("U3", label, where=above)][0]
        pts += [(yl - c, yl), (ym - c, ym), (xt - (yrow - ym), ym), (xt, yrow)]
        R.polyline(n(label), IN2, pts, THIN)
        if label not in ("ATN", "SRQ"):
            R.via(n(label), xt, yrow)
    # DC on In2: east past the fan, down under the chip's top edge, round the 1.1 V
    # via in its way, and east below the row of vias to its own
    vx, vy = left["DC"]
    pts = [(vx, vy), (cx - 2.2, vy), (cx - 1.325, cy - 1.925), (cx - 0.25, cy - 1.925), (cx + 0.35, cy - 2.525),
           (cx + 1.4, cy - 2.525), (cx + 2.0, cy - 1.925), (xh, cy - 1.925)]
    if not BI.LITE:
        xt = pads.xy[pads.find("U3", "DC")][0]
        pts += [(xh + DC_LANE - (cy - 1.925), DC_LANE), (xt, DC_LANE), (xt, yrow)]
    if not BI.LITE:
        R.polyline(n("DC"), IN2, pts, THIN)
        # PE on In2: east past BUS_PWR_EN's lane, down just west of DC's slant, east between
        # the exposed pad's first two rows of vias, and on below DC's lane to U2's last pin
        vx, vy = left["PE"]
        yl = cy - 0.6
        xt = pads.xy[pads.find("U2", "PE")][0]
        x0 = cx + PE_X
        R.polyline(n("PE"), IN2, [(vx, vy), (x0 - 0.2, vy), (x0, vy + 0.2), (x0, yl - 0.3), (x0 + 0.3, yl),
                                  (cx + 3.7, yl), (cx + 3.7 + (PE_LANE - yl), PE_LANE), (xt - (PE_LANE - yrow), PE_LANE),
                                  (xt, yrow)], THIN)
        # BUS_PWR_EN: the same between the next two rows, and straight on under both
        # transceivers to a via between two of U2's pins, beside its pull-down and Q2's gate
        vx, vy = left["BUS_PWR_EN"]
        yl = cy + 0.6
        x0 = cx + BPE_X
        xv = (pads.xy[pads.find("U2", "DIO7", where=above)][0] + pads.xy[pads.find("U2", "DIO6", where=above)][0]) / 2
        R.polyline(n("BUS_PWR_EN"), IN2, [(vx, vy), (x0 - 0.2, vy), (x0, vy + 0.2), (x0, yl - 0.3), (x0 + 0.3, yl),
                                          (xv - 0.135, yl), (xv, yl - 0.135)], THIN)
        R.via(n("BUS_PWR_EN"), xv, yl - 0.135, size=VF)      # (0.16 mm from Q2's and R15's pads)
        px, py = pads.xy[("R15", "1")]
        assert pads.net[("R15", "1")] == n("BUS_PWR_EN"), "R15 is turned round"
        R.track(n("BUS_PWR_EN"), BOT, (xv, yl - 0.135), (px, py), THIN)
        R.track(n("BUS_PWR_EN"), BOT, (px, py), pads.xy[("Q2", "1")], THIN)
    # south on In2, round the chip's lower left corner: each line east to its lane, down
    # under the left pads, 45 degrees to its line below the chip (the outer line turning
    # later, so the slants keep their distance), and east
    for k, (label, dx, ye) in enumerate(SOUTH):
        key = "GP27" if label == "BUS5V_SENSE" else label
        if key not in left:
            continue
        vx, vy = left[key]
        net = pads.net[("U1", "41")] if key == "GP27" else n(label)
        lx = cx + dx
        yt = SOUTH_TURN + 0.15 * k
        pts = [(vx, vy), (lx - 0.2, vy), (lx, vy + 0.2), (lx, yt), (lx + (ye - yt), ye)]
        if label in TE_LANES:
            ref = "U2" if label == "TE_DATA" else "U3"
            xt, yt2 = pads.xy[pads.find(ref, label)]
            yl = TE_LANES[label]
            x1 = cx + 4.3 + 0.15 * k
            pts += [(x1, ye), (x1 + (ye - yl), yl)]
            if abs(yl - ybus) > 1e-6:
                pts += [(xt - (ybus - yl), yl)]
            pts += [(xt, ybus)]
            R.polyline(net, IN2, pts, THIN)
        else:
            # the 5 V's sense line ends in a via; from there north on the bottom layer to
            # its divider, on the back between the RP2354A and the crystal
            xv = cx + 4.1
            R.polyline(net, IN2, pts + [(xv, ye)], THIN)
            R.via(net, xv, ye, size=VF)
            sx, sy = pads.xy[("R25", "1")]
            for ref, num in (("R25", "1"), ("C27", "1"), ("R24", "2")):
                assert pads.net[(ref, num)] == net and abs(pads.xy[(ref, num)][1] - sy) < 0.01, "%s is turned round" % ref
            R.polyline(net, BOT, [(xv, ye), (xv, sy + 0.375), (xv + 0.375, sy), pads.xy[("R24", "2")]], THIN)
    # the two LEDs' lines: on the top layer, west between the fan's vias and north to
    # the LEDs' resistors in the corner
    # (the Lite has three: its BUS LED hangs on BUS_PWR_EN, the top pin of the three)
    leds = (("LED_USB", "R13", "2"), ("LED_ERR", "R14", "2"))
    if BI.LITE:
        leds = (("BUS_PWR_EN", "R18", "1"),) + leds
    for k, (label, ref, num) in enumerate(leds):
        vx, vy = left[label]
        px, py = pads.xy[(ref, num)]
        assert pads.net[(ref, num)] == n(label), "%s is turned round" % ref
        if k == 0:                               # the column next to the fan: up beside it
            R.polyline(n(label), F, [(vx, vy), (px + 0.5, vy), (px + 0.3, vy - 0.2), (px + 0.3, py + 0.3), (px, py)], FINE)
        else:
            R.polyline(n(label), F, [(vx, vy), (px + 0.3, vy), (px, vy - 0.3), (px, py)], FINE)
    # VBUS's sense line: west on the bottom layer to its divider's three pads, in a column
    vx, vy = left["GP26"]
    net = pads.net[("U1", "40")]
    sx, sy = pads.xy[("R23", "1")]
    for ref, num in (("R22", "2"), ("C26", "1"), ("R23", "1")):
        assert pads.net[(ref, num)] == net and abs(pads.xy[(ref, num)][0] - sx) < 0.01, "%s is turned round" % ref
    R.polyline(net, BOT, [(vx, vy), (sx + (vy - sy - 0.3), vy), (sx, sy + 0.3), (sx, pads.xy[("R22", "2")][1])], FINE)
    # and VBUS to that divider: from the regulator's input capacitor up In2, under the 3.3 V strip
    px, py = pads.xy[("R22", "1")]
    cx2, cy2 = pads.xy[("C2", "1")]
    assert pads.net[("R22", "1")] == "VBUS" and pads.net[("C2", "1")] == "VBUS"
    # (between the LEDs' resistors, 0.16 mm or more from each and from the LED lines on top)
    v1 = (px + 0.45, py - 0.7) if BI.LITE else (px + 0.41, py - 0.55)
    v2 = (cx2 + 0.175, cy2 - 0.85)
    R.via("VBUS", v1[0], v1[1], size=VF)
    R.via("VBUS", v2[0], v2[1], size=VF)
    R.track("VBUS", BOT, v1, (px, py), THIN)
    R.track("VBUS", BOT, v2, (cx2, cy2), THIN)
    xl = v2[0] - 0.35
    R.polyline("VBUS", IN2, [v1, (xl, v1[1] + (v1[0] - xl)), (xl, v2[1] - 0.35), v2], THIN)
    # ground for the two pockets of the bottom layer that the 3.3 V island and VBUS's line
    # cut off from the rest: the divider's and R28's above the strip, the regulator's below
    R.via("GND", pads.xy[("R28", "2")][0] + 0.55, pads.xy[("R28", "2")][1] + 0.125)
    R.via("GND", pads.xy[("U4", "1")][0] + 0.25, pads.xy[("C3", "2")][1] + 0.1)
    # the 1.1 V rail's sense line: down In2, west of the fan, to a via beside its 10 k
    vx, vy = left["GP28"]
    net = pads.net[("U1", "42")]
    px, py = pads.xy[("R26", "2")]
    assert pads.net[("R26", "2")] == net, "R26 is turned round"
    lx = cx - 5.0
    R.polyline(net, IN2, [(vx, vy), (lx, vy + (vx - lx)), (lx, py)], THIN)
    R.via(net, lx, py, size=VF)
    R.track(net, BOT, (lx, py), (px, py), THIN)
    # the board's ID: west along the bottom layer, north of the 3.3 V strip, to its two resistors
    vx, vy = left["GP29"]
    net = pads.net[("U1", "43")]
    (ax, ay), (bx, by) = pads.xy[("R27", "2")], pads.xy[("R28", "1")]
    assert pads.net[("R27", "2")] == net and pads.net[("R28", "1")] == net and abs(ay - by) < 0.01
    R.polyline(net, BOT, [(vx, vy), (ax + (vy - ay), vy), (ax, ay), (bx, by)], FINE)
    # DC's pull-up, in the 3.3 V column: straight west from DC's via (the Lite: a pull-down,
    # its pad 1 on the line, clear of the column)
    vx, vy = left["DC"]
    num = "1" if BI.LITE else "2"
    px, py = pads.xy[("R21", num)]
    assert pads.net[("R21", num)] == n("DC") and abs(py - vy) < 0.01, "R21 is turned round, or off DC's line"
    R.track(n("DC"), BOT, (vx, vy), (px, py), FINE)
    # the regulator's 33 R (R3, on top): west to a via into the 3.3 V column
    px, py = pads.xy[("R3", "1")]
    assert pads.net[("R3", "1")] == "+3V3"
    R.track("+3V3", F, (px, py), (0.85, py), 0.25)
    R.via("+3V3", 0.85, py)
    # 1.1 V from Raspberry Pi's via below the regulator to the ADC's 10 k in the left wing
    px, py = pads.xy[("R26", "1")]
    assert pads.net[("R26", "1")] == "+1V1"
    vx, vy = cx - 0.5, cy + 5.8
    R.polyline("+1V1", BOT, [(vx, vy), (vx - (py - vy), py), (px, py)], 0.2)
    if BI.LITE:
        return
    # from the new vias down the bottom layer to the debug connectors' 100 R
    for label, ref in (("UART_RX", "R11"), ("UART_TX", "R12"), ("SWDIO", "R8")):
        px, py = pads.xy[(ref, "2")]
        xt = dict((t[0], t[3]) for t in TOP)[label]
        assert pads.net[(ref, "2")] == n(label) and abs(px - xt) < 0.02, (ref, px, xt)
        R.track(n(label), BOT, (xt, yrow), (px, py), THIN)
    px, py = pads.xy[("R7", "2")]
    assert pads.net[("R7", "2")] == n("SWCLK")
    xt = dict((t[0], t[3]) for t in TOP)["SWCLK"]
    R.polyline(n("SWCLK"), BOT, [(xt, yrow), (xt + 0.75, yrow + 0.75), (px - 0.75, yrow + 0.75), (px, yrow + 1.5), (px, py)], THIN)
    # the transceivers' 5 V to its divider: from U3's supply via east along the top edge,
    # down past U3's capacitors, and west below the crystal
    x20 = pads.xy[("U3", "20")][0]
    px, py = pads.xy[("R24", "1")]
    assert pads.net[("R24", "1")] == "+5V_GPIB"
    xd = x20 + 0.72
    R.polyline("+5V_GPIB", BOT, [(x20 - 0.83, 0.75), (xd, 0.75), (xd, py - 0.775), (xd - 0.25, py - 0.525),
                                 (px + 0.3, py - 0.525), (px, py - 0.225), (px, py)], BUS)


def vbus_trunk(R, pads):
    """VBUS from the USB-C to the 3.3 V regulator, the board's length away: along the
    gap between the plug's rows on the bottom layer, below the middle (the USB-C's
    peg is there), 0.3 mm wide.  The bus lines to the lower row cross it on In2."""
    y = PL.YC + 0.7
    xa, ya = pads.xy[("J1", "A4")][0], USB_TOP["A4"]
    yb = USB_BOT["B9"]
    xw = xa - 0.17                              # between the shell's left slots (their pads end 0.15 mm west of
                                                # it) and CC1's via beside A4's
    R.polyline("VBUS", BOT, [(xa, ya), (xw, ya + 0.25), (xw, yb - 0.25), (xa, yb)], 0.3)
    ux, uy = pads.xy[("U4", "3")]
    assert pads.net[("U4", "3")] == "VBUS" and pads.net[("C2", "1")] == "VBUS"
    xn = ux + 2.0
    if BI.LITE:
        # the Lite: REN comes down the gap on the bottom layer to contact 17, so VBUS changes
        # to In2 east of it (In2 carries DIO8-5 to the lower row further east)
        xr, yr = PL.contact_x(17) + 1.0, y + 0.06       # the via: between the USB pair on top and the lower row
        R.polyline("VBUS", BOT, [(xw, y), (xr, y), (xr, yr)], 0.3)
        R.via("VBUS", xr, yr, size=VF)
        vx, vy = ux + 0.4, uy + 1.29
        R.polyline("VBUS", IN2, [(xr, yr), (xr - 0.06, y), (xn + 0.3, y), (xn, y - 0.3), (xn, vy + 0.6), (xn - 0.6, vy),
                                 (vx, vy)], 0.3)
        R.via("VBUS", vx, vy)
        R.polyline("VBUS", BOT, [(vx, vy), (ux, vy - 0.4), (ux, uy)], 0.3)
    else:
        R.polyline("VBUS", BOT, [(xw, y), (xn + 0.3, y), (xn, y - 0.3), (xn, uy + 1.25), (xn - 0.3, uy + 0.95),
                                 (ux, uy + 0.95), (ux, uy)], 0.3)
    R.track("VBUS", BOT, pads.xy[("C2", "1")], (ux, uy - 0.4), 0.3)
    # the USB-C's other two VBUS pads: joined across the gap on top, to the capacitor
    # beside them, and round below the connector's vias to the first two
    x9 = pads.xy[("J1", "A9")][0]
    R.track("VBUS", F, pads.xy[("J1", "A9")], pads.xy[("J1", "B4")], BUS)
    # to the capacitor in the strip east of the shell's slots: up from A9's via, east above
    # the upper right slot, and down
    c1x, c1y = pads.xy[("C1", "1")]
    assert pads.net[("C1", "1")] == "VBUS" and c1y < PL.YC, "C1 is turned round"
    yv = c1y - 0.525                            # above the upper right slot
    R.polyline("VBUS", BOT, [(x9, USB_TOP["A9"]), (x9, yv), (c1x - 0.3, yv), (c1x, yv + 0.3), (c1x, c1y)], 0.3)
    yl = USB_BOT["B6"] + 0.55
    y4 = USB_BOT["B4"]
    R.polyline("VBUS", BOT, [(xa, yb), (xa + (yl - yb), yl), (x9 - (yl - y4), yl), (x9, y4)], 0.25)


def long_lines(R, pads):
    """What the plan above leaves to the router, before any ground or supply via
    is dropped: the ADC's lines to their parts (the board's ID kept west of the
    fan), then every planned line on from where its lane ends."""
    cx, cy = PL.U1_X, PL.U1_Y
    inner = dict(layer_cost=INNER)
    both = (IN2, BOT)

    def go(labels):
        return lambda: route(R, [(label, THIN, inner) for label in labels])
    go(("TE_CTRL", "TE_DATA", "BUS_PWR_EN", "PE", "VBUS_SENSE", "BUS5V_SENSE"))()


def dvdd_stubs(R, pads):
    """Each 1.1 V via from the ring to its capacitor's pad on the back: 0.6 mm,
    between pads the router's grid calls too close to pass."""
    cx, cy = PL.U1_X, PL.U1_Y
    # (an L, away from the capacitor's ground pad: a straight stub passed it at 0.13 mm)
    for (vx, vy), ref in zip(RING_1V1, ("C11", "C12", "C10")):
        px, py = pads.xy[(ref, "1")]
        assert pads.net[(ref, "1")] == "+1V1", ref
        x0, y0 = cx + vx, cy + vy
        corner = (x0, py) if ref == "C11" else (px, y0)
        R.polyline("+1V1", BOT, [(x0, y0), corner, (px, py)], 0.2)


def autoroute(R, pads):
    n = short_first(R)
    print("copper: %d short connections joined first" % n)
    top = dict(layers=(0,))
    order = [("Net-(J1-CC1)", THIN, dict(layer_cost=BACK)), ("Net-(J1-CC2)", THIN, dict(layer_cost=BACK))]
    for c in ("REN", "ATN", "SRQ", "DIO5", "DIO6", "DIO7", "DIO8"):
        order.append(("Net-(J2-%s)" % c, BUS, dict(layer_cost=INNER)))
    for label in ("QSPI_SS",):
        order.append((label, THIN, dict(layer_cost=INNER)))
    route(R, order)
    for net, w, kw in (("+1V1", 0.25, dict(layer_cost=ANY)), ("+5V_GPIB", 0.2, dict(layer_cost=ANY)),
                       ("VBUS", 0.2, dict(layer_cost=INNER)), ("+3V3", 0.25, dict(layer_cost=ANY))):
        if net not in R.nets:
            continue
        n = join_net(R, net, w, **kw)
        if n:
            print("   %-22s %d pieces not joined: %s" % (net, n, R.failed[-1][1]))
    for net in sorted(R.by_net):
        if not net.startswith("<") and R.unrouted(net):
            t = time.time()
            ok = R.route_net(net, THIN, layer_cost=ANY)
            if not ok:
                print("   %-22s FAILED  %.1f s  %s" % (net, time.time() - t, R.failed[-1][1]))


RING_1V1 = ((0.6, -2.05), (-2.05, 1.8), (2.05, 1.8))     # from U1's centre: beside C11, C12 and C10 on the back
RING_3V3 = ((2.5, -2.5), (-0.75, -2.575), (-1.5, 2.575))   # one on each arc of the 3.3 V ring, clear of the lanes below


def core(R, pads):
    """Rev A's routes.rpi_core, with rev B's vias from the rings to the back
    (the capacitors are there): Raspberry Pi's regulator copper turned with
    U1, the 1.1 V and 3.3 V rings under the chip, and the stubs from the
    supply pins to the rings."""
    d = json.load(open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "rpi_minimal", "regulator.json")))
    # their net names to ours, through U1's pin numbers (both are the RP2350A's QFN-60)
    names = {}
    for f in d["footprints"]:
        if f["ref"] == "U1":
            for num, theirs in f["pads"].items():
                ours = pads.net.get(("U1", num))
                if ours:
                    names[theirs] = ours

    def T(p):                                   # their frame -> our board (U1 turned 180 degrees)
        return (round(PL.U1_X - p[0], 4), round(PL.U1_Y - p[1], 4))

    # their zones join pads solidly; so does our ground pour, at the regulator's
    # parts (a thermal relief there finds room for one spoke only)
    for fp in R.board.GetFootprints():
        if fp.GetReference() in ("C6", "C7", "C9", "L1", "R3"):
            for pad in fp.Pads():
                pad.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    for z in d["zones"]:
        for lname in z["layers"]:
            R.zone(names[z["net"]], pcbnew.F_Cu if lname == "F.Cu" else pcbnew.B_Cu, [T(p) for p in z["outline"]],
                   priority=z["priority"], clearance=z["clearance"], min_width=z["min_width"],
                   connect="solid" if z["pad_connection"] == 2 else "thermal")
    # (not their run from pins 53 and 54 to a capacitor 4 mm below the chip, nor that
    # capacitor's ground via: both land on the plug's contact 12 here)
    theirs = lambda p: p[0] <= 0.05 and p[1] < -3.5
    for t in d["tracks"]:
        if theirs(t["start"]) or theirs(t["end"]):
            continue
        L = 0 if t["layer"] == "F.Cu" else 2
        R.track(names[t["net"]], L, T(t["start"]), T(t["end"]), t["width"])
    vias = [(names[v["net"]], T(v["at"]), (v["diameter"], v["drill"])) for v in d["vias"] if not theirs(v["at"])]
    for net, at, size in vias:
        R.via(net, *at, size=size)
    # their two ground vias 0.6 mm apart touch on the bottom layer, which is our
    # 3.3 V pour there: one pad, not two that meet at a point
    for i, (n1, a1, s1) in enumerate(vias):
        for n2, a2, s2 in vias[i + 1:]:
            if n1 == n2 and math.hypot(a1[0] - a2[0], a1[1] - a2[1]) <= (s1[0] + s2[0]) / 2 + 1e-6:
                R.track(n1, 2, a1, a2, min(s1[0], s2[0]))
    # (their USB lines are usb_pair()'s: their 27 R would stand on the plug's contact 12)
    # the rings: 1.1 V inside (to 2.2 mm from the centre, around the ground pad), 3.3 V
    # outside it (to 2.8).  The stubs from DVDD pins 6, 23 and 39 cross the 3.3 V ring
    # and cut it into three arcs, each joined to its own IOVDD pins; the arc between
    # pins 20 and 11 has no pin that can reach outward, so it gets a via.
    cx, cy = PL.U1_X, PL.U1_Y

    def sq(r):
        return [(cx - r, cy - r), (cx + r, cy - r), (cx + r, cy + r), (cx - r, cy + r)]
    R.zone("+1V1", pcbnew.F_Cu, sq(2.2), priority=3, clearance=0.15, min_width=0.2, connect="solid", item=False)
    R.zone("+3V3", pcbnew.F_Cu, sq(2.8), priority=1, clearance=0.15, min_width=0.15, connect="solid", item=False)

    def rect(net, x0, y0, x1, y1):
        R._poly_item(net, 0, [(cx + x0, cy + y0), (cx + x1, cy + y0), (cx + x1, cy + y1), (cx + x0, cy + y1)])
    a, b = 1.85, 2.2                             # (the side bars run the full height, so the
    for x0, y0, x1, y1 in ((-b, -b, b, -a), (-b, a, b, b), (-b, -b, -a, b), (a, -b, b, b)):   # router's grid joins them)
        rect("+1V1", x0, y0, x1, y1)
    a, b, h = 2.35, 2.8, 0.25                   # h: half the cut a 0.2 mm stub makes, with clearance
    u1 = {num: (x, y) for (ref, num), (x, y) in pads.xy.items() if ref == "U1"}
    c6 = u1["6"][1] - cy                         # where the stubs cross: pin 6 on the right side,
    c23 = u1["23"][0] - cx                       # pin 23 along the top, pin 39 on the left
    c39 = u1["39"][1] - cy
    # arc A: top from pin 23 to the corner, right side down to pin 6
    rect("+3V3", c23 + h, -b, b, -a); rect("+3V3", a, -b, b, c6 - h)
    # arc B: right side below pin 6, the bottom, left side below pin 39
    rect("+3V3", a, c6 + h, b, b); rect("+3V3", -b, a, b, b); rect("+3V3", -b, c39 + h, -a, b)
    # arc C: left side above pin 39, top to pin 23
    rect("+3V3", -b, -b, -a, c39 - h); rect("+3V3", -b, -b, c23 - h, -a)
    # 3.3 V: a via on each of the ring's three arcs, at a corner, into the pour on the back
    for dx, dy in RING_3V3:
        R.via("+3V3", cx + dx, cy + dy)
    # 1.1 V: Raspberry Pi's via towards the regulator (their bottom-layer track from
    # the inductor ends there), and one beside each DVDD capacitor on the back
    R.via("+1V1", *T((0.488, -2.15)), size=(0.6, 0.25))
    for dx, dy in RING_1V1:
        R.via("+1V1", cx + dx, cy + dy, size=VF)
    # stubs: every supply pin straight inward, along its pad, to its ring (3.3 V
    # at 2.575 mm from the centre, the middle of its band; 1.1 V at 2.025)
    for num in ("1", "11", "20", "30", "38", "44", "45"):
        x, y = u1[num]
        R.track("+3V3", 0, (x, y), RS._toward(x, y, cx, cy, 2.575), 0.2)
    for num in ("6", "23", "39"):
        x, y = u1[num]
        R.track("+1V1", 0, (x, y), RS._toward(x, y, cx, cy, 2.025), 0.2)




def join_ends(R):
    """A track that ends inside a via of its own net, off the via's centre, is
    joined to the centre: the router ends its tracks on its 0.1 mm grid, the
    planned vias stand where their pins are, and KiCad counts a track as
    reaching a via only at the via's own point (CLAUDE_PCB.md section 5)."""
    vias = {}
    for t in R.board.GetTracks():
        if isinstance(t, pcbnew.PCB_VIA):
            x, y = R.B(t.GetPosition())
            vias.setdefault(t.GetNetname(), []).append((x, y, pcbnew.ToMM(t.GetWidth(pcbnew.F_Cu)) / 2))
    n = 0
    for t in list(R.board.GetTracks()):
        if isinstance(t, pcbnew.PCB_VIA):
            continue
        L = RT.LIDX.get(t.GetLayer())
        if L is None:
            continue
        w = pcbnew.ToMM(t.GetWidth())
        for end in (t.GetStart(), t.GetEnd()):
            x, y = R.B(end)
            for vx, vy, r in vias.get(t.GetNetname(), ()):
                d = math.hypot(vx - x, vy - y)
                if 1e-4 < d <= r + 1e-6:
                    R.track(t.GetNetname(), L, (x, y), (vx, vy), min(w, 0.15), stamp=False)
                    n += 1
                    break
    return n


def copper(R, pads, args):
    core(R, pads)
    top = top_side(R, pads)
    left = left_side(R, pads)
    planned_lanes(R, pads, top, left)
    crystal(R, pads, top)
    usb_pair(R, pads)
    usb_fan(R, pads)
    vbus_trunk(R, pads)
    ribbon(R, pads)
    if BI.LITE:
        lite_bus(R, pads)
    else:
        transceiver_vias(R, pads)
        vcc_vias(R, pads)
    supply_planes(R)
    pour_pads(R)
    dvdd_stubs(R, pads)
    cap_grounds(R, pads)
    c18(R, pads)
    if "--planned" not in args:
        long_lines(R, pads)
        if not BI.LITE:
            river(R, pads)
            stitch(R, pads, ("C22", "C23"))     # (C24 and C25 have one within 3 mm)
    n = R.fanout("GND")
    print("copper: planned and fan-out: %d tracks, %d vias (%d ground fan-outs)" % (R.n_tracks, R.n_vias, n))
    if "--planned" not in args:
        autoroute(R, pads)
    print("copper: %d track ends joined to their vias' centres" % join_ends(R))
    print("copper: %d unused tails and vias taken away" % tidy(R))
    return R
