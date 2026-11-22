#!/usr/bin/env python3
"""Solder drains into a via hole beside a pad: every surface pad's distance, edge to
edge, from the nearest via hole (and the RP2354A's exposed-pad vias), whatever the net.

    python3 tools/via_in_pad.py          (GPIBRIDGE_REV / GPIBRIDGE_VARIANT choose the board)

KiCad's DRC cannot see this: a pad and a via of the same net may touch.  Rev B's review
(2026-11-21) found a via 0.01 mm from the crystal capacitor's pad and nine back-side
capacitors 0.05 mm from the RP2354A's exposed-pad vias: a mask web under JLCPCB's 0.10 mm,
and 0402s that tombstone when one end's solder runs away.  Exit status 1 if any pad is
within 0.15 mm of a hole.
"""
import os, sys, math
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(os.path.dirname(HERE), "gen"))
if "--inside" not in sys.argv:
    import subprocess, kienv
    r = subprocess.run(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:], text=True, capture_output=True,
                       cwd=os.path.dirname(HERE))
    print(r.stdout); print(r.stderr[-2000:] if r.returncode else ""); sys.exit(r.returncode)
import pcbnew, board_info as BI
b = pcbnew.LoadBoard(BI.PCB)
mm = pcbnew.ToMM
holes = []
for t in b.GetTracks():
    if isinstance(t, pcbnew.PCB_VIA):
        p = t.GetPosition(); holes.append((mm(p.x), mm(p.y), mm(t.GetDrillValue()) / 2, t.GetNetname(), "via"))
for fp in b.GetFootprints():
    for pad in fp.Pads():
        if pad.HasHole() and pad.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and fp.GetReference() == "U1":
            p = pad.GetPosition(); holes.append((mm(p.x), mm(p.y), mm(pad.GetDrillSize().x) / 2, pad.GetNetname(), "U1 EP via"))
worst = []
for fp in b.GetFootprints():
    for pad in fp.Pads():
        if pad.GetAttribute() != pcbnew.PAD_ATTRIB_SMD:
            continue
        bb = pad.GetBoundingBox()
        x0, y0, x1, y1 = mm(bb.GetX()), mm(bb.GetY()), mm(bb.GetRight()), mm(bb.GetBottom())
        side = "B" if pad.IsOnLayer(pcbnew.B_Cu) and not pad.IsOnLayer(pcbnew.F_Cu) else "F"
        for hx, hy, hr, net, what in holes:
            dx = max(x0 - hx, 0, hx - x1); dy = max(y0 - hy, 0, hy - y1)
            d = math.hypot(dx, dy) - hr
            if d < 0.15 and not (fp.GetReference() == "U1" and pad.GetNumber() == "61"):
                worst.append((round(d, 3), "%s.%s" % (fp.GetReference(), pad.GetNumber()), side, what, round(hx - 100, 2), round(hy - 100, 2)))
for w in sorted(worst):
    print("  %.3f mm  %-7s on %s  from a %s hole at (%.2f, %.2f)" % w)
print("via in pad: %d pad(s) within 0.15 mm of a via hole" % len(worst))
sys.exit(1 if worst else 0)
