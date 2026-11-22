#!/usr/bin/env python3
"""The KiCad project file: design rules at least as strict as JLCPCB's for
the JLC04161H-7628 4-layer stackup, the net classes, and ERC settings.

    python3 gen/project.py      writes hardware/GPiBridge.kicad_pro and .kicad_dru

JLCPCB's limits for 4-layer boards (capabilities page): track and space
0.09 mm, via 0.15 mm hole in a 0.25 mm pad, hole to hole 0.2 mm, copper to a
routed edge 0.2 mm.  Ours are stricter everywhere.
"""
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import board_info as BI

LIMITS = {
    "min_clearance": 0.127,
    "min_track_width": 0.127,
    "min_via_diameter": 0.45,
    "min_through_hole_diameter": 0.25,       # Raspberry Pi's exposed-pad and regulator vias: 0.25 mm in 0.6 mm
    "min_via_annular_width": 0.1,
    "min_microvia_diameter": 0.3,
    "min_microvia_drill": 0.1,
    "min_hole_clearance": 0.2,
    "min_hole_to_hole": 0.25,
    "min_silk_clearance": 0.0,
    "min_text_height": 0.8,
    "min_text_thickness": 0.15,
    "min_copper_edge_clearance": 0.3,
    "min_connection": 0.127,
    "solder_mask_clearance": 0.0,
    "solder_mask_min_width": 0.0,
}

# name, track, clearance, via dia, via drill, diff-pair width, diff-pair gap
CLASSES = [
    ("Default", 0.15, 0.15, 0.45, 0.25, 0.15, 0.15),
    ("Power", 0.4, 0.15, 0.6, 0.3, 0.4, 0.2),        # VBUS, +5V_GPIB, +3V3, +1V1, GND
    ("USB", 0.2, 0.15, 0.45, 0.25, 0.2, 0.15),       # 90 ohm-ish over In1 GND; full speed forgives it
    ("Bus", 0.2, 0.15, 0.45, 0.25, 0.2, 0.2),        # the IEEE-488 lines: 48 mA sinks
]
PATTERNS = [
    ("Power", "GND"), ("Power", "VBUS"), ("Power", "+5V_GPIB"), ("Power", "+3V3"), ("Power", "+1V1"),
    ("USB", "/USB_D[PM+-]$/"),
    ("Bus", "/Net-\\(J2-/"),
]

DRU = '''(version 1)
# Written by gen/project.py.  Edit that, not this.
# (no silk_clearance rule: KiCad 10 then reports every designator against Fab
#  text and courtyards as a silkscreen overlap; its built-in silk checks stay on)
(rule "USB pair skew"
    (constraint skew (max 1.0mm))
    (condition "A.NetClass == 'USB' && B.NetClass == 'USB'"))
'''


if BI.REVB:
    # rev B's fan-out at the RP2354A uses JLCPCB's 0.2 mm drill in a 0.35 mm pad
    # (their "0.2mm/(0.3/0.35mm)" via option); everything else is rev A's
    LIMITS = dict(LIMITS, min_via_diameter=0.35, min_through_hole_diameter=0.2, min_via_annular_width=0.075,
                  # the plug's ground pins have four spokes in In1, the ground plane; the fills on the
                  # other layers reach some of them with one, which KiCad would otherwise call starved
                  min_resolved_spokes=1)


def write(hw):
    path = os.path.join(hw, BI.NAME + ".kicad_pro")
    pro = {}
    if os.path.exists(path):
        try:
            pro = json.load(open(path))
        except Exception:
            pro = {}
    pro["meta"] = {"filename": BI.NAME + ".kicad_pro", "version": 3}
    board = pro.setdefault("board", {})
    ds = board.setdefault("design_settings", {})
    ds.setdefault("defaults", {})
    ds["rules"] = LIMITS
    sev = ds.setdefault("rule_severities", {})
    for k in ("silk_over_copper", "silk_overlap", "silk_edge_clearance", "text_height", "text_thickness",
              "copper_edge_clearance", "holes_co_located", "solder_mask_bridge", "courtyards_overlap",
              "duplicate_footprints", "missing_footprint", "extra_footprint", "unresolved_variable",
              "net_conflict", "invalid_outline", "malformed_outline", "through_hole_pad_without_hole",
              "lib_footprint_mismatch"):
        sev[k] = "error"
    for k in ("lib_footprint_issues", "footprint_symbol_mismatch", "footprint_type_mismatch", "padstack"):
        sev[k] = "ignore"
    sev["isolated_copper"] = "warning"
    # findings reviewed and right as they are (rev B: gen/board.py REVIEWED writes them)
    ex = os.path.join(BI.CHECKS, "drc_exclusions.json")
    ds["drc_exclusions"] = json.load(open(ex)) if BI.REVB and os.path.exists(ex) else []
    net = pro.setdefault("net_settings", {})
    net["classes"] = [{"name": n, "track_width": tw, "clearance": cl, "via_diameter": vd, "via_drill": vdr,
                       "diff_pair_width": dw, "diff_pair_gap": dg, "diff_pair_via_gap": dg, "bus_width": 12,
                       "wire_width": 6, "line_style": 0, "microvia_diameter": 0.3, "microvia_drill": 0.1,
                       "pcb_color": "rgba(0, 0, 0, 0.000)", "schematic_color": "rgba(0, 0, 0, 0.000)",
                       "priority": 2147483647 if n == "Default" else 0, "tuning_profile": ""}
                      for n, tw, cl, vd, vdr, dw, dg in CLASSES]
    net["netclass_patterns"] = [{"netclass": c, "pattern": p} for c, p in PATTERNS]
    net.setdefault("meta", {"version": 4})
    sch = pro.setdefault("schematic", {})
    sch.setdefault("meta", {"version": 1})
    erc = sch.setdefault("erc", {})
    erc.setdefault("rule_severities", {})
    pro.setdefault("libraries", {"pinned_footprint_libs": [], "pinned_symbol_libs": []})
    pro.setdefault("pcbnew", {"last_paths": {}, "page_layout_descr_file": ""})
    pro.setdefault("sheets", [])
    pro["text_variables"] = {"REV": BI.REV, "DATE": BI.DATE}
    with open(path, "w") as f:
        json.dump(pro, f, indent=2)
    with open(os.path.join(hw, BI.NAME + ".kicad_dru"), "w") as f:
        f.write(DRU)
    return path


if __name__ == "__main__":
    print(write(os.path.join(ROOT, "hardware")))
