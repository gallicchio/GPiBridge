"""Every part GPiBridge uses, in one place.

The schematic takes symbols, footprints, values and LCSC codes from here; the
library is built from the symbols and footprints named here; the BOM and the
checks read it.  A part's LCSC code must name exactly the part described:
tools/check_parts.py compares each code's JLCPCB description with `match`
(every word of it must appear) before a release is made.

Fields:
  sym      symbol in the project library (GPiBridge:...)
  fp       footprint in the project library
  lcsc     LCSC/JLCPCB code, None for a part JLCPCB does not place
  mpn      manufacturer part number
  value    what the schematic and silkscreen print
  match    words JLCPCB's description of `lcsc` must contain
  note     why this part (shown in the BOM)
"""

LIB = "GPiBridge"
LIB_B = "GPiBridgeB"       # rev B's own footprints, in a folder of their own: a footprint added to rev A's
                           # folder changes every UUID in rev A's board (KiCad reads the whole folder)


def P(sym, fp, lcsc, mpn, value, match, note=""):
    return dict(sym=LIB + ":" + sym, fp=LIB + ":" + fp, lcsc=lcsc, mpn=mpn, value=value,
                match=match, note=note)


PARTS = {
    # --- the chips ---------------------------------------------------------
    "RP2354A": P("RP2354A", "RP2350A_QFN-60_7x7mm_P0.4mm_RPi", "C41378174", "RP2354A", "RP2354A",
                 ["RP2354A", "QFN-60"], "RP2350 with 2 MB flash stacked in the package"),
    "SN75160B": P("SN75160B", "SOIC-20W_7.5x12.8mm_P1.27mm", "C882412", "SN75160BDWR", "SN75160B",
                  ["SN75160BDWR", "SOIC-20"], "IEEE-488 data transceiver (DIO1-8)"),
    "SN75161B": P("SN75161B", "SOIC-20W_7.5x12.8mm_P1.27mm", "C2671348", "SN75161BDWR", "SN75161B",
                  ["SN75161BDWR", "SOIC-20"], "IEEE-488 control transceiver, single controller"),
    "XC6206": P("XC6206P332MR", "SOT-23-3", "C5446", "XC6206P332MR-G", "XC6206 3.3V",
                ["XC6206P332MR", "3.3V", "SOT-23"], "3.3 V LDO, 200 mA; the board draws about 50 mA from it"),
    "AO3401A": P("AO3401A", "SOT-23", "C15127", "AO3401A", "AO3401A",
                 ["AO3401A", "P-Channel"], "P-MOSFET that switches 5 V to the transceivers"),
    "2N7002": P("2N7002", "SOT-23", "C8545", "2N7002", "2N7002",
                ["2N7002", "N-Channel"], "pulls the AO3401A's gate down when the firmware asks"),
    # --- clock, regulator, connectors, controls ----------------------------
    "Y12M": P("Crystal_GND24", "Crystal_SMD_3225-4Pin_3.2x2.5mm", "C20625731", "ABM8-272-T3", "12MHz",
              ["ABM8-272-T3", "12MHz"], "the crystal Raspberry Pi specifies for the RP2350"),
    "L3U3": P("L", "L_Abracon_AOTA-B201610_RPi", "C42411119", "AOTA-B201610S3R3-101-T", "3.3uH",
              ["AOTA-B201610S3R3-101-T"], "polarity-marked inductor for the RP2350's core regulator.  The design "
              "keeps it, but JLCPCB's shelf is thin (347 on 2026-10-08, 3 on 2026-10-18, after the order was placed): "
              "rev A was built with TDK VLS201612HBX-3R3M-1, C2042572 (3.3 uH, 1.57 A, 174 mOhm, 2016, unpolarised), "
              "chosen in the order's Replace Parts dialog.  Expect to substitute again at the last minute; "
              "tools/jlc_api.py '3.3uH 2016' lists the shelf"),
    "USBC": P("USB_C_Receptacle_USB2.0_16P", "USB_C_Receptacle_HRO_TYPE-C-31-M-12", "C165948",
              "TYPE-C-31-M-12", "USB-C", ["TYPE-C-31-M-12"], "built right on the Lorenz board; datum known"),
    "JSTSH3": P("Conn_Debug_3", "JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical", "C160389",
                "BM03B-SRSS-TB(LF)(SN)", "SH 1x3", ["BM03B-SRSS-TB"],
                "Raspberry Pi debug connector, genuine JST, top entry through openings in the lid"),
    "BUTTON": P("SW_Push", "SW_SPST_TS-1088-xR020", "C720477", "TS-1088-AR02016", "BOOT",
                ["TS-1088-AR02016"], "BOOTSEL, for recovery only"),
    "GPIB": dict(sym=LIB + ":IEEE488_Plug", fp=LIB + ":IEEE488_Plug_24P_P2.16mm_DIP_Solder", lcsc=None,
                 mpn="NorComp 111-024-113L001, or any 24-pin IEEE-488 male, DIP solder, 2.16 mm pitch",
                 value="IEEE-488", match=[],
                 note="hand-soldered after assembly: JLCPCB does not stock it"),
    # --- LEDs -----------------------------------------------------------------
    "LED_Y": P("LED", "LED_0805_2012Metric", "C2296", "KT-0805Y", "yellow", ["KT-0805Y", "0805"],
               "low forward voltage, so a 3.3 V pin can drive it"),
    "LED_R": P("LED", "LED_0805_2012Metric", "C84256", "NCD0805R1", "red", ["NCD0805R1", "0805"],
               "low forward voltage, so a 3.3 V pin can drive it"),
    "LED_G": P("LED", "LED_0805_2012Metric", "C2297", "KT-0805G", "green", ["KT-0805G", "0805"],
               "on the 5 V transceiver rail, so its 2.6-3.1 V drop does not matter"),
}


def passive(kind, value, size, lcsc, mpn, match, note=""):
    sym = {"R": "R", "C": "C"}[kind]
    fp = {("R", "0402"): "R_0402_1005Metric", ("C", "0402"): "C_0402_1005Metric",
          ("R", "0603"): "R_0603_1608Metric", ("C", "0603"): "C_0603_1608Metric",
          ("C", "0402RPi"): "C_0402_RPi", ("C", "0402RPiWide"): "C_0402_RPi_wide",
          ("R", "0402RPi"): "R_0402_RPi"}[(kind, size)]
    return P(sym, fp, lcsc, mpn, value, match, note)


PARTS.update({
    # capacitors
    "C100N": passive("C", "100n", "0402", "C1525", "CL05B104KO5NNNC", ["100nF", "0402"]),
    "C10N": passive("C", "10n", "0402", "C15195", "CL05B103KB5NNNC", ["10nF", "0402"]),
    "C15P": passive("C", "15p", "0402", "C1548", "0402CG150J500NT", ["15pF", "C0G", "0402"]),
    "C1U": passive("C", "1u", "0402", "C52923", "CL05A105KA5NQNC", ["1uF", "25V", "0402"]),
    "C10U": passive("C", "10u", "0603", "C19702", "CL10A106KP8NNNC", ["10uF", "0603"]),
    # Raspberry Pi's own footprints for the core regulator's parts, so their
    # layout can be copied exactly (gen/rpi_minimal/)
    "C4U7_RPI_WIDE": passive("C", "4.7u", "0402RPiWide", "C23733", "CL05A475MP5NRNC", ["4.7uF", "0402"]),
    "C4U7_RPI": passive("C", "4.7u", "0402RPi", "C23733", "CL05A475MP5NRNC", ["4.7uF", "0402"]),
    "R33_RPI": passive("R", "33", "0402RPi", "C25105", "0402WGF330JTCE", ["33Ω", "0402"]),
    # resistors
    "R27": passive("R", "27", "0402", "C25100", "0402WGF270JTCE", ["27Ω", "0402"],
                   "USB series resistors: RP2350 datasheet, 27 ohms; 0402 as in Raspberry Pi's layout"),
    "R100": passive("R", "100", "0402", "C25076", "0402WGF1000TCE", ["100Ω", "0402"]),
    "R330": passive("R", "330", "0402", "C25104", "0402WGF3300TCE", ["330Ω", "0402"]),
    "R1K": passive("R", "1k", "0402", "C11702", "0402WGF1001TCE", ["1kΩ", "0402"]),
    "R1K5": passive("R", "1.5k", "0402", "C25867", "0402WGF1501TCE", ["1.5kΩ", "0402"]),
    "R4K7": passive("R", "4.7k", "0402", "C25900", "0402WGF4701TCE", ["4.7kΩ", "0402"]),
    "R5K1": passive("R", "5.1k", "0402", "C25905", "0402WGF5101TCE", ["5.1kΩ", "0402"]),
    "R10K": passive("R", "10k", "0402", "C25744", "0402WGF1002TCE", ["10kΩ", "0402"]),
    "R100K": passive("R", "100k", "0402", "C25741", "0402WGF1003TCE", ["100kΩ", "0402"]),
    # not placed by JLCPCB
    "TP": dict(sym=LIB + ":TestPoint", fp=LIB + ":TestPoint_Pad_D1.0mm", lcsc=None, mpn="", value="",
               match=[], note="bare pad"),
    "PWR_FLAG": dict(sym=LIB + ":PWR_FLAG", fp=LIB + ":", lcsc=None, mpn="", value="PWR_FLAG", match=[],
                     note="tells ERC where a rail is driven from"),
    "HOLE": dict(sym=LIB + ":MountingHole", fp=LIB + ":MountingHole_2.2mm_M2", lcsc=None, mpn="",
                 value="", match=[], note="M2 screw into the housing"),
})


# ---------------------------------------------------------------------------
# Rev B (GPIBRIDGE_REV=B): the same circuit on a board packed as tightly as
# JLCPCB assembles.  Footprints with tight courtyards (gen/footprints.py), the
# USB-C standing up so its cable leaves out of the back, 0402 LEDs, the debug
# connectors side-entry on the back, BOOT as two pads.  Everything else, the
# values and the makers' parts, is rev A's.
def _revb():
    def fp(key, name, **kw):
        lib = LIB if name in ("C_0402_RPi", "R_0402_RPi") else LIB_B
        PARTS[key] = dict(PARTS[key], fp=lib + ":" + name, **kw)
    fp("SN75160B", "SOIC-20W_7.5x12.8mm_P1.27mm_Tight")
    fp("SN75161B", "SOIC-20W_7.5x12.8mm_P1.27mm_Tight")
    fp("XC6206", "SOT-23-3_Tight")
    fp("AO3401A", "SOT-23_Tight")
    fp("2N7002", "SOT-23_Tight")
    fp("Y12M", "Crystal_SMD_3225-4Pin_3.2x2.5mm_Tight")
    fp("USBC", "USB_C_Receptacle_HRO_TYPE-C-31-D-06_Vertical", lcsc="C2689964", mpn="TYPE-C-31-D-06",
       match=["TYPE-C-31-D-06"], note="stands on the board, 6.4 mm tall: the cable leaves out of the back")
    if _BI.LITE:          # (the Lite keeps rev A's top-entry one, on top where the transceivers are not)
        fp("JSTSH3", "JST_SH_BM03B-SRSS-TB_1x03-1MP_P1.00mm_Vertical_Tight")
    else:
        fp("JSTSH3", "JST_SH_SM03B-SRSS-TB_1x03-1MP_P1.00mm_Horizontal_Tight", lcsc="C160403",
           mpn="SM03B-SRSS-TB(LF)(SN)", match=["SM03B-SRSS-TB"],
           note="Raspberry Pi debug connector, genuine JST, side entry: on the back, its cable leaves over the top edge")
    fp("BUTTON", "Boot_Pads_0.8mm", lcsc=None, mpn="", match=[],
       note="two pads to bridge with tweezers while plugging in: recovery only")
    fp("LED_Y", "LED_0402_1005Metric_Tight", lcsc="C130721", mpn="NCD0402Y1", match=["NCD0402Y1", "0402"])
    fp("LED_R", "LED_0402_1005Metric_Tight", lcsc="C130719", mpn="NCD0402R1", match=["NCD0402R1", "0402"])
    fp("LED_G", "LED_0402_1005Metric_Tight", lcsc="C130723", mpn="NCD0402G1", match=["NCD0402G1", "0402"],
       note="GPiBridge: on the 5 V transceiver rail through 4.7 k (0.45 mA: as bright as the yellow and red at "
            "4.5 mA); the Lite: on a 3.3 V pin through 100 R, where its 2.5-3.6 V drop leaves 0-8 mA")
    fp("C10U", "C_0603_1608Metric_Tight")
    for key, part in list(PARTS.items()):
        if part["fp"].endswith(":C_0402_1005Metric"):
            fp(key, "C_0402_RPi")
        elif part["fp"].endswith(":R_0402_1005Metric"):
            fp(key, "R_0402_RPi")


import board_info as _BI
if _BI.REVB:
    _revb()
