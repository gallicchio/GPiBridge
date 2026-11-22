#!/usr/bin/env python3
"""Draw a window of a routed board with every net named: pads (front red, back
blue, through-hole gold), tracks (F.Cu red, In2 orange, B.Cu blue) and vias,
to see why a net could not be joined.  Reads the board file and the JSON that
`gen/board.py --dump` wrote for it.

    python3 tools/plot_routes.py BOARD.kicad_pcb build/board.json out.png x0 y0 x1 y1 [--layers F,In2,B]
"""
import json, re, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle, Circle

ORIGIN = 100.0
COL = {"F.Cu": "#d03030", "In2.Cu": "#e09020", "B.Cu": "#3060d0", "In1.Cu": "#40a040"}


def main():
    pcb, dump, out = sys.argv[1:4]
    x0, y0, x1, y1 = (float(v) for v in sys.argv[4:8])
    want = ("F.Cu", "In2.Cu", "B.Cu")
    if "--layers" in sys.argv:
        names = {"F": "F.Cu", "In2": "In2.Cu", "B": "B.Cu"}
        want = tuple(names[n] for n in sys.argv[sys.argv.index("--layers") + 1].split(","))
    t = open(pcb).read()
    d = json.load(open(dump))
    nets = dict(re.findall(r'\(net (\d+) "([^"]*)"\)', t))
    w, h = x1 - x0, y1 - y0
    s = 16.0 / max(w, h * 1.4)
    fig, ax = plt.subplots(figsize=(w * s, h * s), dpi=120)
    for ref, p in d["parts"].items():
        col = "#3060d0" if p["side"] == "B" else "#d03030"
        for q in p["pads"]:
            if not (x0 - 2 < q["x"] < x1 + 2 and y0 - 2 < q["y"] < y1 + 2):
                continue
            c = "#c0a020" if q.get("th") else col
            if (c == "#3060d0" and "B.Cu" not in want) or (c == "#d03030" and "F.Cu" not in want):
                continue
            ax.add_patch(Rectangle((q["x"] - q["w"] / 2, q["y"] - q["h"] / 2), q["w"], q["h"], fc=c, ec="none", alpha=0.35))
            ax.text(q["x"], q["y"], "%s.%s\n%s" % (ref, q["num"], q["net"].split("/")[-1].replace("Net-(", "(")[:12]),
                    fontsize=3.2, ha="center", va="center", color="k")
    seg = re.compile(r'\(segment\s*\(start ([-\d.]+) ([-\d.]+)\)\s*\(end ([-\d.]+) ([-\d.]+)\)\s*\(width ([\d.]+)\)\s*'
                     r'\(layer "([^"]+)"\)\s*\(net ("[^"]*"|\d+)\)')
    labelled = set()
    for m in seg.finditer(t):
        ax0, ay0, ax1, ay1, wd, L, n = m.groups()
        if L not in want:
            continue
        a = (float(ax0) - ORIGIN, float(ay0) - ORIGIN); b = (float(ax1) - ORIGIN, float(ay1) - ORIGIN)
        if max(a[0], b[0]) < x0 or min(a[0], b[0]) > x1 or max(a[1], b[1]) < y0 or min(a[1], b[1]) > y1:
            continue
        n = n.strip('"'); n = nets.get(n, n)
        ax.plot([a[0], b[0]], [a[1], b[1]], color=COL[L], lw=max(0.5, float(wd) * s * 72 / 25.4 * 0.9), solid_capstyle="round", alpha=0.8)
        key = (n, L)
        length = abs(a[0] - b[0]) + abs(a[1] - b[1])
        if key not in labelled and length > 0.8 and x0 < (a[0] + b[0]) / 2 < x1 and y0 < (a[1] + b[1]) / 2 < y1:
            labelled.add(key)
            ax.text((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, n.split("/")[-1].replace("Net-(", "(")[:12], fontsize=3.0, color=COL[L],
                    ha="center", va="bottom")
    for m in re.finditer(r'\(via\s*\(at ([-\d.]+) ([-\d.]+)\)\s*\(size ([\d.]+)\)\s*\(drill ([\d.]+)\).*?\(net ("[^"]*"|\d+)\)', t, re.S):
        x, y, sz, dr, n = m.groups()
        x, y = float(x) - ORIGIN, float(y) - ORIGIN
        if not (x0 < x < x1 and y0 < y < y1):
            continue
        n = n.strip('"'); n = nets.get(n, n)
        ax.add_patch(Circle((x, y), float(sz) / 2, fc="none", ec="k", lw=0.6))
        ax.add_patch(Circle((x, y), float(dr) / 2, fc="k", ec="none"))
        ax.text(x, y - float(sz) / 2 - 0.03, n.split("/")[-1].replace("Net-(", "(")[:10], fontsize=2.6, ha="center", va="bottom")
    W, H = d["board"]["w"], d["board"]["h"]
    ax.add_patch(Rectangle((0, 0), W, H, fill=False, lw=1.2, ec="k"))
    ax.set_xlim(x0, x1); ax.set_ylim(y1, y0); ax.set_aspect("equal")
    ax.grid(True, lw=0.2, alpha=0.5)
    ax.tick_params(labelsize=5)
    fig.savefig(out, bbox_inches="tight")
    print(out)


if __name__ == "__main__":
    main()
