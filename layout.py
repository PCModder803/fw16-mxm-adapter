"""Layout decisions shared by generate_pcb.py (the adapter board) and generate_frame.py (the printed
bottom frame). Pure Python, no KiCad or CAD imports, so both tools can use it.

Coordinates: u across the bay, v toward the laptop edge, origin midway between the two interposer
screws, heights h above the adapter board's underside (RESEARCH_TODO.md, top).
"""
import csv, math, os

HERE = os.path.dirname(os.path.abspath(__file__))

# ------------------------------------------------------------------ placement decisions (all in u, v)
BOARD_THICKNESS = 1.2          # Framework's board and inserts (RESEARCH_TODO.md, Reference: board and fixings)
COPPER_LAYERS = 6
# JLCPCB 6-layer 1.2 mm stackup JLC06121H-3313 ("Standard"; finished 1.14 mm +-10 %), from JLCPCB's
# impedance page and calculator (RESEARCH_TODO.md item 4 has the trace widths):
#   L1 1 oz | 3313 prepreg 0.0994 | L2 0.5 oz | core 0.35 | L3 0.5 oz | 2116 prepreg ~0.11 | L4 0.5 oz |
#   core 0.35 | L5 0.5 oz | 3313 prepreg 0.0994 | L6 1 oz
STACKUP = "JLC06121H-3313"
# Stiffener over the interposers, module side: u -21.2..21.2, v -5.25..0.3, 4.45 mm above the board top.
STIFFENER = (-21.2, -5.25, 21.2, 0.3)
CARD_GAP = 2.7                 # S55B, PCB to card underside
# MXM card 105 x 82: front edge kept behind the stiffener with 0.5 mm clearance.
CARD_V_FRONT = STIFFENER[1] - 0.5
# J3's housing reaches 4.7 mm behind the card's finger edge (Foxconn side view: 8.90 deep, 4.20 on the
# card side of the pegs). Finger edge at u -54.3: housing back at -59.0, card to u 50.7. The printed frame
# moves the cover-screw bosses outboard of both (FRAME_PLAN.md).
CARD_U_LEFT = -54.3
CARD = (CARD_U_LEFT, CARD_V_FRONT - 82.0, CARD_U_LEFT + 105.0, CARD_V_FRONT)
# A Type A card (82 x 70) uses the same socket, finger edge and hold-downs (H3/H4, 66 mm from the finger
# edge: the side holes on Type B cards sit at the same place, 4 mm short of a Type A card's far edge).
CARD_A = (CARD_U_LEFT, CARD[1], CARD_U_LEFT + 70.0, CARD[3])
# J3: socket axis along v. Foxconn's drawing: the card is centred between the pegs (82 mm apart), the
# ear pads are centred 3 mm past each peg (copper 91.0 mm overall, body 88.9 mm), and the card
# hold-downs sit 66 mm toward the card.
# The card's finger edge is taken on the peg line (consistent with the 66 mm hold-downs; check against
# the MXM 3.1 mechanical drawing). Footprint +y points toward the card.
J3_U, J3_V = CARD_U_LEFT, (CARD[1] + CARD[3]) / 2
# Fan connectors (Hefeng AFC58-S04FIA-R1) where the 7700S board has them, from the model
# (SP010036Q00_AFC58): solder tails at u -44.98 / 34.88, pins at v 0.70..2.20, nail tabs and the FPC
# entry outboard (housings u -50.0..-44.7 and 34.6..39.9). Pin 1 is the rear pin on J4 (left) and the
# front pin on J5 (right), as on Framework's FW_EXPANSION_BAY_PCB drawing. generate_pcb.py turns J4 270
# and J5 90 degrees so the footprints' nail pads face outboard.
J4_UV, J5_UV = (-44.98, 1.45), (34.88, 1.45)
J4_ROT, J5_ROT = 270, 90
# Bulk capacitors (KEMET T521X476M035ATE070, 7.3 x 4.3 x 4.0 mm polymer tantalum) in the front-left strip.
# Main power runs right to left: J2 (VSYS) -> C1 -> D1 -> U1 -> C4 -> J3 E1/E2. The strip is in front of
# the card, so the tall parts fit there. Plus sides face the card.
C4_UV, C1_UV = (-41.4, 0.0), (-26.75, 0.0)

# ------------------------------------------------------------------ part placement: ref -> (u, v, rotation)
PLACE = {
    "C1": (*C1_UV, 270), "C4": (*C4_UV, 270), "D1": (-31.55, 0.0, 270), "U1": (-36.4, 0.0, 180),
    # eFuse support parts. U1's signal pins face the card.
    "R17": (-34.8, -4.1, 90), "R18": (-36.37, -4.1, 90), "C43": (-37.94, -4.1, 90),
    "R16": (-31.6, -4.6, 0), "R15": (-34.6, -7.3, 90), "C42": (-36.2, -7.3, 90), "R40": (-37.8, -7.3, 90),
    # overheat shutdown
    "Q3": (-31.6, -7.6, 0), "R47": (-31.6, -10.2, 0), "U7": (-32.2, -12.4, 180), "C51": (-32.2, -14.3, 0),
    "R45": (-28.7, -7.3, 90), "R46": (-27.1, -7.3, 90), "C50": (-28.7, -9.9, 0),
    "R44": (-32.6, -15.7, 0), "C49": (-32.2, -17.1, 0),
    "D2": (-46.0, -22.2, 0), "R43": (-46.0, -24.1, 0),
    # J3 control signals (v -17..-23) and 5 V
    "C2": (-39.9, -12.7, 180), "U6": (-39.9, -15.8, 0), "C48": (-36.9, -15.8, 90),
    "U2": (-39.9, -19.45, 0), "C44": (-36.9, -19.45, 90),
    "R37": (-46.0, -14.6, 0), "R6": (-46.0, -16.4, 0), "R36": (-46.0, -18.2, 0), "R38": (-46.0, -25.9, 0),
    "R19": (-34.4, -19.0, 0), "R39": (-34.4, -20.7, 0),
    "R41": (-46.8, -57.0, 180), "R42": (-46.2, -58.6, 180),
    # 3.3 V and card-present at J3's rear end
    "C3": (-39.7, -84.2, 0), "R7": (-41.6, -86.4, 180),
    # J2 side
    "R1": (-4.0, -7.7, 90), "R13": (-6.0, -7.7, 90),
    # J1 side
    "R2": (17.9, -8.0, 90), "R8": (19.6, -8.0, 90), "R5": (21.3, -8.0, 90), "R14": (23.0, -8.0, 90),
    # module EEPROM and fan sensor, front-right strip (no card above); remote diodes under the card
    "U3": (26.0, 0.3, 90), "U4": (29.7, 0.3, 270), "R3": (24.55, -6.5, 90), "R4": (26.15, -6.5, 90),
    "C52": (25.0, -4.3, 180),
    "C45": (30.9, -4.0, 90), "C46": (29.2, -4.0, 180), "C47": (28.8, -5.2, 180),
    # bare test pads, still reachable with the card fitted: 3V3, SDA, SCL, GND for the EEPROM; power pin 53
    "TP1": (32.6, -4.2, 0), "TP2": (34.7, -4.2, 0), "TP3": (36.8, -4.2, 0), "TP4": (38.9, -4.2, 0), "TP5": (41.0, -4.2, 0),
    "Q1": (21.0, -40.0, 0),        # card VRM: between the phase drivers, next to the power-stage capacitors
    "Q2": (7.0, -50.0, 0),         # card memory: between the two rear GDDR6 chips
}
# PCIe lanes at J3 (lane centres in v). Each pair is two 0402 parts 1.02 mm apart; lanes sit 1.5 mm apart, so
# neighbours go in different columns. RX capacitors next to J3's inner row; TX links further out, which
# leaves room between them for the vias (TX has to pass under the socket to J3's outer row).
def _pairs(first, lanes, col, start):
    out = {}
    for i, v in enumerate(lanes):
        u = col[(i + start) % 2]
        out[first + 2 * i] = (u, round(v - 0.51, 2), 180); out[first + 2 * i + 1] = (u, round(v + 0.51, 2), 180)
    return out
PLACE.update({f"C{n}": p for n, p in _pairs(10, [-53.5, -52.0, -50.5, -47.0, -45.5, -44.0, -42.5, -41.0], (-46.8, -44.4), 0).items()})
PLACE.update({f"R{n}": p for n, p in _pairs(20, [-53.75, -52.25, -50.75, -46.75, -45.25, -43.75, -42.25, -40.75], (-38.6, -36.2), 0).items()})
PLACE.update({f"C{n}": p for n, p in _pairs(26, [-80.0, -81.5, -83.0, -84.5, -86.0], (-46.8, -44.4), 0).items()})

# ------------------------------------------------------------------ heights under the card
# Parts on the back of the X-Vision card, read off reference/card_photos/xvision_rx6600xt_back.jpg (scaled to the
# 82 x 105 mm card, about +-1 mm). The tallest, the polymer capacitors, are 1.8 mm by caliper; the other
# heights are package maxima, not measured. First match wins; elsewhere CARD_BACK_DEFAULT.
CARD_BACK_DEFAULT = 1.25
CARD_BACK = [
    ((26.5, -81.0, 45.5, -5.75), 1.8, "polymer capacitors"),
    ((18.4, -71.5, 28.5, -63.5), 1.8, "polymer capacitor"),
    ((-19.0, -20.0, 0.6, -6.5), 1.8, "polymer capacitors"),
    ((-29.0, -16.5, -21.5, -9.5), 1.8, "stacked ceramics"),
    ((-30.3, -87.75, -4.0, -77.5), 1.8, "U5 (SO-8), large ceramics"),
    ((-43.0, -21.3, -36.8, -11.3), 0.6, "bare"),
    ((-42.2, -87.75, -36.8, -82.0), 0.6, "bare"),
]
# GPU cooler screws through the card (standard 46 mm square), dia 8 kept clear of anything over 0.6 mm.
GPU_SCREWS = [(3.5, -32.7), (3.5, -78.8), (-42.5, -32.8), (-42.5, -78.8)]
# Maximum part heights by footprint (mm).
PART_HEIGHT = {"R_0402": 0.4, "R_0603": 0.55, "C_0402": 0.55, "C_0603": 0.9, "C_1206": 1.8, "D_SOD-323": 1.1,
               "SOT-23-5": 1.45, "SOT-23": 1.12, "VSSOP-8": 0.9, "VQFN-24": 1.0, "TSSOP-8": 1.2, "MSOP-10": 1.1,
               "D_SMB": 2.65, "CP_EIA-7343-43": 4.3}

# Mounting features from the 7700S board: screw into a shell boss; rear insert (same ES00000NY00).
MOUNT_SCREW = (44.675, -6.15)
REAR_INSERT = (-17.325, -83.65)
# Printed bottom frame (FRAME_PLAN.md; generate_frame.py builds it). Framework's frame lengthened by
# REAR_STRETCH just in front of its rear wall, over the full width: the whole rear wall moves back
# (inner face v -89.15 -> -92.85, the laptop's rear face -90.75 -> -94.45). Inner side walls at board
# level stay at u -73.29 / +58.64.
REAR_STRETCH = 3.7
REAR_STRETCH_AT = -88.0        # plane the frame is split and lengthened at (only floor, side walls, ribs)
REAR_INNER = -89.15 - REAR_STRETCH
WALLS = [(-73.29, 5.2), (-73.29, REAR_INNER), (58.64, REAR_INNER), (58.64, 5.2)]
# Cover-screw bosses moved outboard (stock: (-61.8, -65.6) and (50.0, -65.6), which met the socket
# housing and the card); M2 heat-set insert in a dia 6.0 boss up to 5.0 mm above the board's underside.
COVER_BOSSES = [(-66.0, -65.6), (55.0, -65.6)]
KEEPOUTS = [
    ((-73.29, 0.0, -50.0, 5.2), "FAN FPC / CABLE"),
    ((39.9, 0.0, 58.64, 5.2), "FAN FPC / CABLE"),
]

# ------------------------------------------------------------------ outline
def outline_edges():
    rows = []
    with open(os.path.join(HERE, "reference", "fw_7700s_board_outline.csv")) as fh:
        for r in csv.reader(l for l in fh if not l.startswith("#")):
            rows.append(r)
    # Replace the stock left side (from the rear edge at u -13.125 round to the front notch at u -51.025)
    # with an extension that takes the MXM socket and its ear pads (v -92.25..-1.25): out to u -59.3,
    # back to v -92.55 (the lengthened frame's rear wall is at -92.85), and forward to v -0.5 (the stock frame's front-left
    # ledge, which the printed frame leaves out). 0.3 mm copper to edge at both ends.
    i0 = next(i for i, r in enumerate(rows) if r[0] == "line" and float(r[1]) == -13.125 and float(r[2]) == -87.25)
    i1 = next(i for i, r in enumerate(rows) if r[0] == "line" and float(r[1]) == -51.025 and float(r[4]) == 4.75)
    ext = [["line", -13.125, -87.25, -48.0, -87.25], ["line", -48.0, -87.25, -48.0, -92.55],
           ["line", -48.0, -92.55, -58.3, -92.55], ["arc", -58.3, -92.55, -59.3, -91.55, -58.3, -91.55, 1.0],
           ["line", -59.3, -91.55, -59.3, -1.5], ["arc", -59.3, -1.5, -58.3, -0.5, -58.3, -1.5, 1.0],
           ["line", -58.3, -0.5, -51.025, -0.5], ["line", -51.025, -0.5, -51.025, 4.75]]
    return rows[:i0] + ext + rows[i1 + 1:]

def arc_mid(a, b, c, prev_end, prev_dir):
    """Midpoint of the outline arc a -> b about c. The CSV gives no direction, so take the short arc;
    for a half circle (the U-notches round the shell posts and rear pins) continue the direction of the
    edge that leads into it, so the notch cuts into the board."""
    rad = math.hypot(a[0] - c[0], a[1] - c[1])
    a0 = math.atan2(a[1] - c[1], a[0] - c[0]); a1 = math.atan2(b[1] - c[1], b[0] - c[0])
    d = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
    if abs(abs(d) - math.pi) < 1e-3:
        assert prev_end and math.dist(prev_end, a) < 1e-3, "half-circle arc must follow its lead-in edge"
        n = math.hypot(*prev_dir)
        return (c[0] + rad * prev_dir[0] / n, c[1] + rad * prev_dir[1] / n)
    return (c[0] + rad * math.cos(a0 + d / 2), c[1] + rad * math.sin(a0 + d / 2))

def outline_shapes():
    """Outline as ("line", a, b) / ("arc", a, mid, b) in u, v."""
    out, prev_end, prev_dir = [], None, None
    for r in outline_edges():
        a = (float(r[1]), float(r[2])); b = (float(r[3]), float(r[4]))
        if r[0] == "line":
            out.append(("line", a, b)); prev_dir = (b[0] - a[0], b[1] - a[1])
        else:
            m = arc_mid(a, b, (float(r[5]), float(r[6])), prev_end, prev_dir)
            out.append(("arc", a, m, b)); prev_dir = (b[0] - m[0], b[1] - m[1])
        prev_end = b
    return out

def outline_polygon(seg_deg=10.0):
    """The outline as one closed list of (u, v) points, arcs split into short chords."""
    pts = []
    for sh in outline_shapes():
        if sh[0] == "line":
            seg = [sh[1], sh[2]]
        else:
            a, m, b = sh[1:]
            # circle through a, m, b
            ax, ay = a; bx, by = m; cx, cy = b
            d = 2 * (ax * (by - cy) + bx * (cy - ay) + cx * (ay - by))
            ux = ((ax**2 + ay**2) * (by - cy) + (bx**2 + by**2) * (cy - ay) + (cx**2 + cy**2) * (ay - by)) / d
            uy = ((ax**2 + ay**2) * (cx - bx) + (bx**2 + by**2) * (ax - cx) + (cx**2 + cy**2) * (bx - ax)) / d
            r = math.hypot(ax - ux, ay - uy)
            t0, tm, t1 = (math.atan2(p[1] - uy, p[0] - ux) for p in (a, m, b))
            sweep = (t1 - t0) % (2 * math.pi)
            if (tm - t0) % (2 * math.pi) > sweep: sweep -= 2 * math.pi      # go the way through m
            n = max(2, int(abs(math.degrees(sweep)) / seg_deg) + 1)
            seg = [(ux + r * math.cos(t0 + sweep * k / n), uy + r * math.sin(t0 + sweep * k / n)) for k in range(n + 1)]
        if pts:
            assert math.dist(pts[-1], seg[0]) < 1e-3, (pts[-1], seg[0])
            seg = seg[1:]
        pts += seg
    assert math.dist(pts[0], pts[-1]) < 1e-3
    return pts[:-1]
