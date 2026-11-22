#!/usr/bin/env python3
"""List the islands of a net's zone fills on the saved board, and what stands
in each: which pads and vias of the net, and which track ends.  For finding
which piece of a pour or a ring a 'missing connection between zone and zone'
is about, which KiCad's report does not say.

    python3 tools/islands.py NET [--layer F.Cu]
"""
import os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(ROOT, "gen"))
import board_info as BI

if "--inside" not in sys.argv:
    import subprocess, kienv
    r = subprocess.run(kienv.python() + [os.path.abspath(__file__), "--inside"] + sys.argv[1:],
                       cwd=ROOT, text=True, capture_output=True)
    sys.stdout.write(r.stdout)
    sys.stderr.write("\n".join(l for l in r.stderr.splitlines() if "Font '" not in l))
    sys.exit(r.returncode)

import pcbnew

ORIGIN = (100.0, 100.0)
B = lambda v: (pcbnew.ToMM(v.x) - ORIGIN[0], pcbnew.ToMM(v.y) - ORIGIN[1])


def main():
    args = [a for a in sys.argv[1:] if a != "--inside"]
    only = None
    if "--layer" in args:
        only = args[args.index("--layer") + 1]
        del args[args.index("--layer"):args.index("--layer") + 2]
    want = args[0]
    board = pcbnew.LoadBoard(BI.PCB)
    net = [n for n in board.GetNetsByName().keys() if str(n) == want or str(n).endswith("/" + want)]
    assert net, "no net %s" % want
    net = str(net[0])
    pads = [p for fp in board.GetFootprints() for p in fp.Pads() if p.GetNetname() == net]
    vias = [t for t in board.GetTracks() if isinstance(t, pcbnew.PCB_VIA) and t.GetNetname() == net]
    tracks = [t for t in board.GetTracks() if not isinstance(t, pcbnew.PCB_VIA) and t.GetNetname() == net]
    for z in board.Zones():
        if z.GetNetname() != net:
            continue
        for layer in z.GetLayerSet().Seq():
            name = board.GetLayerName(layer)
            if only and name != only:
                continue
            polys = z.GetFilledPolysList(layer)
            print("%s on %s (%s): %d islands" % (net, name, z.GetZoneName() or "unnamed", polys.OutlineCount()))
            for k in range(polys.OutlineCount()):
                o = polys.Outline(k)
                bb = o.BBox()
                x0, y0 = B(pcbnew.VECTOR2I(bb.GetLeft(), bb.GetTop()))
                x1, y1 = B(pcbnew.VECTOR2I(bb.GetRight(), bb.GetBottom()))
                inside = lambda pt: o.PointInside(pt)
                has = []
                for p in pads:
                    if p.IsOnLayer(layer) and inside(p.GetPosition()):
                        has.append("%s.%s" % (p.GetParentFootprint().GetReference(), p.GetNumber()))
                for v in vias:
                    if inside(v.GetPosition()):
                        has.append("via(%.2f, %.2f)" % B(v.GetPosition()))
                ends = 0
                for t in tracks:
                    if t.GetLayer() == layer and (inside(t.GetStart()) or inside(t.GetEnd())):
                        ends += 1
                print("   %2d  x %.2f..%.2f  y %.2f..%.2f  area %.2f mm2: %s%s" % (
                    k, x0, x1, y0, y1, o.Area() / 1e12, " ".join(has) or "nothing of the net",
                    "; %d tracks" % ends if ends else ""))


main()
