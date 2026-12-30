"""High-speed routes for the adapter board: PCIe x8, REFCLK and DisplayPort, as plain geometry (no KiCad).

Coordinates as in layout.py (u across, v toward the laptop edge). The lanes leave J1 in the order 0..7 from
left to right but reach J3 in the opposite order, so they have to cross. Each pair therefore runs "down" the
board on one layer and "across" on another:
  TX    J1 - via - L6 down - via - L1 across, through R20-R35 - via - L6 under the socket - via - J3 outer row
  RX    J1 - L1 down - via - L3 across - via - L1 through C10-C25 to J3's inner row
  REF   J1 - via - L6 down - via - L1 across to J3
  ML0-3 J1 - via - L6 down - via - L3 across - via - L1 through C26-C33 to J3
  AUX   J1 - via - L6 all the way - via - L1 through C34/C35 to J3
"""
import math

F, L3, B = "F.Cu", "In2.Cu", "B.Cu"
# style: trace width, half the centre-to-centre distance (JLC06121H-3313, 85 ohm; RESEARCH_TODO.md item 4)
WIDE, TIGHT, STRIP = (0.172, 0.1875), (0.143, 0.135), (0.156, 0.1795)
VIA = 0.6                 # distance between the two vias of a pair
BY = 0.39                 # a trace passing its partner's via
S2 = math.sqrt(2)

TX_V = [-53.75, -52.25, -50.75, -46.75, -45.25, -43.75, -42.25, -40.75]
RX_V = [-53.5, -52.0, -50.5, -47.0, -45.5, -44.0, -42.5, -41.0]
DP_V = [-80.0, -81.5, -83.0, -84.5]
def side(i): return 1 if i < 3 else -1         # lanes 0-2 sit the other way round at J3 than lanes 3-7
def tx_under(i): return TX_V[i] + 0.12 * side(i)
def rx_across(i): return TX_V[i] + 0.78 * side(i)

def right(a, b):
    n = math.dist(a, b); return (-(b[1] - a[1]) / n, (b[0] - a[0]) / n)
def offset(pts, styles, sgn):
    """The trace beside a centre line; styles: one per segment; sgn +1 = right of the heading.
    Returns [(point, width of the piece that starts there)]."""
    out = []
    for i, p in enumerate(pts):
        segs = [k for k in (i - 1, i) if 0 <= k < len(pts) - 1]
        l = []
        for k in segs:
            r = right(pts[k], pts[k + 1]); s = styles[k][1] * sgn
            l.append(((p[0] + r[0] * s, p[1] + r[1] * s), (pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1])))
        w = styles[segs[-1]][0]
        if len(l) == 1: out.append((l[0][0], w)); continue
        (a, d), (b, e) = l; det = d[0] * e[1] - d[1] * e[0]
        if abs(det) < 1e-9:
            if math.dist(a, b) < 1e-9: out.append((a, w))
            else:
                n = math.hypot(*d); out += [(a, min(w, styles[segs[0]][0])), ((b[0] + d[0] / n * 0.25, b[1] + d[1] / n * 0.25), w)]
            continue
        t = ((b[0] - a[0]) * e[1] - (b[1] - a[1]) * e[0]) / det
        out.append(((a[0] + d[0] * t, a[1] + d[1] * t), w))
    return out

class Pair:
    def __init__(self, name, p_nets, n_nets):
        self.name, self.nets = name, {"P": p_nets, "N": n_nets}
        self.tracks = {"P": [], "N": []}                 # (layer, width, points, section, tunable)
        self.vias = {"P": [], "N": []}                   # (u, v, section)
    def leg(self, layer, pts, styles, r, section, start=None, end=None, tune=False):
        """One coupled run. r: the net on the right; start/end: extra points per net before and after."""
        if not isinstance(styles, list): styles = [styles] * (len(pts) - 1)
        for net in "PN":
            line = offset(pts, styles, 1 if net == r else -1)
            pre, post = list((start or {}).get(net, [])), list((end or {}).get(net, []))
            w = [styles[0][0]] * len(pre) + [x[1] for x in line[:-1]] + [styles[-1][0]] * len(post)
            self.tracks[net].append([layer, w, pre + [x[0] for x in line] + post, section, tune])
    def via(self, net, uv, section): self.vias[net].append((*uv, section))

def corner(u, v, r1, s_out):
    """Down -> across (left) at a layer change. The vias sit side by side along the row. r1: the net on the
    right coming down. Returns the via positions and the points that lead each net into the row, P behind."""
    a, b = ("N" if r1 == "P" else "P"), r1
    va, vb = (u - VIA / 2, v), (u + VIA / 2, v)
    sg = {"P": -1, "N": 1}
    lead = {a: [va], b: [vb, (u + 0.05, v + sg[b] * BY), (u - 0.5, v + sg[b] * BY)]}
    return {a: va, b: vb}, lead
def inline(u, v):
    """Layer change while heading left: P ends at the first via, N passes it and ends at the second."""
    pos = {"P": (u, v), "N": (u - VIA, v)}
    end = {"P": [(u, v)], "N": [(u + 0.2, v + BY), (u - VIA + 0.3, v + BY), (u - VIA, v)]}
    start = {"P": [(u, v), (u - 0.3, v - BY), (u - VIA - 0.2, v - BY)], "N": [(u - VIA, v)]}
    return pos, end, start

def down(a, c, b, v_end, first):
    """Centre line: from J1 at u = a, along the 45 degree line u - v = c to u = b (or to v_end), then straight."""
    pts = list(first)
    if math.dist(pts[-1], (a, a - c)) > 1e-6: pts.append((a, a - c))
    if b - c < v_end: return pts + [(c + v_end, v_end)]
    return pts + [(b, b - c), (b, v_end)]

def build():
    pairs = []
    # ---------------------------------------------------------------- J1 escapes
    # name: via positions, points before the coupled run, first centre-line points, net on the right,
    #       and the diagonal (a, c) and the final column b
    def esc(vu, vp, vn): return {"P": (vu, vp), "N": (vu, vn)}
    E = {
        "TX3": (esc(5.58, 2.88, 2.28), {"N": [(5.2, 2.66)]}, [(5.335, 3.3), (5.335, 3.75), (-0.65, 3.75), (-0.65, 2.6), (-1.95, 1.3)], "N", -1.95, 4.0, -27.0),
        "TX1": (esc(2.2, 2.88, 2.28), {}, [(1.75, 2.58), (0.05, 2.58), (0.05, 1.3), (-1.2, 0.05)], "N", -1.2, 5.2, -26.05),
        "TX0": (esc(2.2, 1.08, 0.48), {}, [(1.75, 0.78), (0.55, 0.78), (-0.5, -0.27)], "N", -0.5, 6.4, -25.1),
        "AUX": (esc(4.4, 2.28, 1.68), {}, [(3.95, 1.98), (2.95, 1.98), (2.95, -0.5), (0.15, -3.3)], "N", 0.15, 7.6, -24.15),
        "ML0": (esc(4.4, 0.48, -0.12), {}, [(3.95, 0.18), (3.7, 0.18), (3.7, -0.65), (0.72, -3.63)], "N", 0.72, 8.8, -23.2),
        "ML1": (esc(4.4, -1.32, -1.92), {}, [(3.95, -1.62), (3.55, -1.62)], "N", 3.55, 10.0, -22.25),
        "TX2": (esc(5.58, 0.48, 1.08), {"N": [(5.2, 0.7)]}, [(5.335, 0.05)], "P", 5.335, 11.2, -21.3),
        "TX5": (esc(11.05, 1.08, 0.48), {"P": [(11.43, 0.7)]}, [(11.29, 0.05)], "P", 11.29, 14.1, -20.35),
        "REF": (esc(12.2, -1.92, -1.32), {"N": [(11.825, -1.72)]}, [(11.965, -2.3)], "P", 11.965, 15.05, -19.4),
        "ML3": (esc(12.2, 0.48, -0.12), {}, [(12.6, 0.18), (12.78, 0.18)], "P", 12.78, 16.0, -18.45),
        "ML2": (esc(12.2, 2.28, 1.68), {}, [(12.65, 1.98), (13.33, 1.98)], "P", 13.33, 16.95, -17.5),
        "TX7": (esc(14.35, 1.08, 0.48), {}, [(14.75, 0.78), (14.97, 0.78), (14.97, -1.5), (15.95, -2.48)], "P", 15.95, 24.9, -16.55),
        "TX6": (esc(14.35, 2.28, 2.88), {}, [(14.8, 2.58), (15.57, 2.58), (15.57, -1.25), (16.6, -2.28)], "N", 16.6, 26.0, -15.6),
        "TX4": (esc(11.05, 2.28, 2.88), {"P": [(11.43, 2.66)]}, [(11.29, 3.3), (11.29, 3.75), (16.17, 3.75), (16.17, -1.0), (17.25, -2.08)], "N", 17.25, 27.2, -14.65),
    }
    JP = {"TX0": 2.94, "TX1": 2.94, "TX2": 6.24, "TX3": 6.24, "TX4": 10.4, "TX5": 10.4, "TX6": 13.7, "TX7": 13.7,
          "ML0": 3.8, "ML1": 3.8, "AUX": 3.8, "ML2": 12.84, "ML3": 12.84, "REF": 12.84}
    def escape(p, key, v_end, tail=None):
        """Pad - via on L1, then the L6 run down to v_end. Returns the column it arrives in."""
        vias, pre, first, r, a, c, b = E[key]
        s0 = "a"
        for n in "PN":
            p.tracks[n].append([F, [0.143] * 9, [(JP[key], vias[n][1]), vias[n]], s0, False]); p.via(n, vias[n], s0)
        pts = down(a, c, b, v_end, first); k = len(first)
        if tail: pts = pts[:-1] + tail
        styles = [TIGHT] * (len(pts) - 1)
        for i in range(k + 1, len(styles)): styles[i] = WIDE
        start = {n: [vias[n]] + pre.get(n, []) for n in "PN"}
        return pts, styles, r, start
    # ---------------------------------------------------------------- TX
    for i, v in enumerate(TX_V):
        h, m = [f"/HOST_TX{i}_{x}" for x in "PN"], [f"/MXM_PEX_TX{i}{x}" for x in ("", "#")]
        p = Pair(f"TX{i}", {"a": h[0], "b": m[0]}, {"a": h[1], "b": m[1]})
        pts, st, r, start = escape(p, f"TX{i}", v)
        u = pts[-1][0]; pos, lead = corner(u, v, r, WIDE)
        pts[-1] = tuple(pts[-1][k] - (pts[-1][k] - pts[-2][k]) / math.dist(pts[-1], pts[-2]) * 0.45 for k in (0, 1))
        p.leg(B, pts, st, r, "a", start, {n: [pos[n]] for n in "PN"})
        for n in "PN": p.via(n, pos[n], "a")
        ru = (-38.6, -36.2)[i % 2]                              # R20-R35 (layout.py)
        pad = {"P": v - 0.51, "N": v + 0.51}
        p.leg(F, [(u - 0.85, v), (ru + 1.35, v)], WIDE, "P", "a", lead, {n: [(ru + 0.95, pad[n]), (ru + 0.51, pad[n])] for n in "PN"}, tune=True)
        w = tx_under(i); pos, end, st2 = inline(-40.35, w)
        p.leg(F, [(ru - 1.3, w), (-39.95, w)] if ru > -38 else [(-39.75, w), (-39.95, w)], TIGHT, "P", "b",
              {n: [(ru - 0.51, pad[n]), (ru - 0.75, pad[n])] for n in "PN"}, end)
        for n in "PN": p.via(n, pos[n], "b")
        ev = {"P": (-56.25, v - 0.25), "N": (-55.6, v + 0.25)}
        p.leg(B, [(-41.4, w), (-54.9, w)], TIGHT, "P", "b", st2, {"P": [(-55.1, v - 0.25), ev["P"]], "N": [(-55.1, v + 0.25), ev["N"]]}, tune=True)
        for n in "PN":
            p.via(n, ev[n], "b"); p.tracks[n].append([F, [0.143] * 9, [ev[n], (-57.8, ev[n][1])], "b", False])
        pairs.append(p)
    # ---------------------------------------------------------------- RX
    R = {0: (2.94, [(2.5, -1.02), (-0.05, -1.02)], "N", -0.05, 8.0), 1: (2.94, [(2.5, -2.82), (0.7, -2.82)], "N", 0.7, 9.2),
         2: (6.24, [(5.7, -1.02), (4.98, -1.02)], "N", 4.98, 12.0), 3: (6.24, [(5.75, -2.82), (5.57, -2.82)], "N", 5.57, 13.2),
         4: (10.4, [(10.9, -2.82), (11.07, -2.82)], "N", 11.07, 14.6), 5: (10.4, [(10.9, -1.02), (11.66, -1.02)], "N", 11.66, 15.6),
         6: (13.7, [(14.2, -2.82), (15.95, -2.82)], "N", 15.95, 26.6), 7: (13.7, [(14.2, -1.02), (16.75, -1.02)], "P", 16.75, 27.6)}
    PV = {0: (-.72, -1.32), 1: (-2.52, -3.12), 2: (-.72, -1.32), 3: (-2.52, -3.12), 4: (-3.12, -2.52), 5: (-1.32, -.72), 6: (-3.12, -2.52), 7: (-.72, -1.32)}
    for i, v in enumerate(RX_V):
        h, m = [f"/HOST_RX{i}_{x}" for x in "PN"], [f"/MXM_PEX_RX{i}{x}" for x in ("", "#")]
        p = Pair(f"RX{i}", {"a": h[0], "b": m[0]}, {"a": h[1], "b": m[1]})
        pu, first, r, a, c = R[i]; w = rx_across(i); b = -13.2 + 0.95 * i
        pts = down(a, c, b, w, first); st = [TIGHT] * (len(pts) - 1)
        for k in range(len(first) + 1, len(st)): st[k] = WIDE
        u = pts[-1][0]; pos, lead = corner(u, w, r, STRIP)
        pts[-1] = tuple(pts[-1][k] - (pts[-1][k] - pts[-2][k]) / math.dist(pts[-1], pts[-2]) * 0.45 for k in (0, 1))
        p.leg(F, pts, st, r, "a", {"P": [(pu, PV[i][0])], "N": [(pu, PV[i][1])]}, {n: [pos[n]] for n in "PN"})
        for n in "PN": p.via(n, pos[n], "a")
        pos, end, st2 = inline(-41.75, w)
        p.leg(L3, [(u - 0.85, w), (-41.3, w)], STRIP, "P", "a", lead, end, tune=-34.0)
        for n in "PN": p.via(n, pos[n], "a")
        caps(p, i, v, w, st2, -41.75)
        pairs.append(p)
    # ---------------------------------------------------------------- REFCLK
    p = Pair("REF", {"a": "/REFCLK_P"}, {"a": "/REFCLK_N"}); v = -55.0
    pts, st, r, start = escape(p, "REF", v); u = pts[-1][0]; pos, lead = corner(u, v, r, WIDE); pts[-1] = (u, v + 0.45)
    p.leg(B, pts, st, r, "a", start, {n: [pos[n]] for n in "PN"})
    for n in "PN": p.via(n, pos[n], "a")
    p.leg(F, [(u - 0.85, v), (-49.2, v)], WIDE, "P", "a", lead, {"P": [(-49.6, v - 0.25), (-50.55, v - 0.25)], "N": [(-49.6, v + 0.25), (-50.55, v + 0.25)]}, tune=True)
    pairs.append(p)
    # ---------------------------------------------------------------- DisplayPort
    COL2 = {"AUX": -34.5, "ML0": -33.3, "ML1": -32.1, "ML3": -30.9, "ML2": -29.7}
    for i in range(4):
        k = f"ML{i}"; v = DP_V[i]; b = E[k][6]; b2 = COL2[k]
        p = Pair(k, {"a": f"/DP_ML{i}_P", "b": f"/MXM_DP_A_L{i}"}, {"a": f"/DP_ML{i}_N", "b": f"/MXM_DP_A_L{i}#"})
        t = -57.5 - (E[k][6] - E["AUX"][6]) * 0.55
        pts, st, r, start = escape(p, k, -70, [(b, t), (b2, t - (b - b2)), (b2, v + 0.45)])
        pos, lead = corner(b2, v, r, STRIP)
        p.leg(B, pts, st, r, "a", start, {n: [pos[n]] for n in "PN"})
        for n in "PN": p.via(n, pos[n], "a")
        pos, end, st2 = inline(-42.6, v)
        p.leg(L3, [(b2 - 0.85, v), (-42.15, v)], STRIP, "P", "a", lead, end, tune=True)
        for n in "PN": p.via(n, pos[n], "a")
        caps(p, i, v, v, st2, -42.6)
        pairs.append(p)
    p = Pair("AUX", {"a": "/DP_AUX_P", "b": "/MXM_DP_A_AUX"}, {"a": "/DP_AUX_N", "b": "/MXM_DP_A_AUX#"}); v = -86.0
    b, b2 = E["AUX"][6], COL2["AUX"]
    pts, st, r, start = escape(p, "AUX", -70, [(b, -57.5), (b2, -57.5 - (b - b2)), (b2, v)])
    # AUX stays on L6 round the corner. N comes round behind P, so N goes up first and P crosses under it.
    pts += [(-44.0, v)]; st = st + [WIDE]
    pos = {"N": (-44.6, v - 0.19), "P": (-45.45, v - 0.51)}
    p.leg(B, pts, st, r, "a", start, {"N": [pos["N"]], "P": [(-44.8, v + 0.21), pos["P"]]})
    for n in "PN": p.via(n, pos[n], "a")
    cu = -46.8; pad = {"P": v - 0.51, "N": v + 0.51}; j = {"P": v - 0.25, "N": v + 0.25}
    p.tracks["P"].append([F, [0.143] * 9, [pos["P"], (cu + 0.48, pad["P"])], "a", False])
    p.tracks["N"].append([F, [0.143] * 9, [pos["N"], (-45.3, pad["N"]), (cu + 0.48, pad["N"])], "a", False])
    p.leg(F, [(cu - 1.15, v), (-49.35, v)], TIGHT, "P", "b", {n: [(cu - 0.48, pad[n]), (cu - 0.8, pad[n])] for n in "PN"},
          {n: [(-49.6, j[n]), (-50.55, j[n])] for n in "PN"})
    pairs.append(p)
    for p in pairs: match(p)
    return pairs

def length(p, net): return sum(math.dist(a, b) for t in p.tracks[net] for a, b in zip(t[2], t[2][1:]))
def match(p, tol=0.05):
    """Even out P and N with small bumps on the shorter one, on the outside of a long straight run."""
    d = length(p, "P") - length(p, "N"); p.skew0 = d
    if abs(d) < tol or p.name == "AUX": return        # AUX is slow (1 Mbit/s)
    net = "N" if d > 0 else "P"; other = "P" if net == "N" else "N"; need = abs(d)
    ts = [t for t in p.tracks[net] if t[4]]
    t = max(ts, key=lambda t: max(math.dist(a, b) for a, b in zip(t[2], t[2][1:])))
    k = max(range(len(t[2]) - 1), key=lambda k: math.dist(t[2][k], t[2][k + 1])); a, b = t[2][k], t[2][k + 1]
    L = math.dist(a, b); e = ((b[0] - a[0]) / L, (b[1] - a[1]) / L); r = right(a, b); sg = 1 if net == "P" else -1   # P behind
    n = max(1, math.ceil(need / 0.29)); h = need / n / (2 * (S2 - 1)); pitch = 2 * h + 0.75
    if n * pitch > L - 1: raise RuntimeError(f"{p.name}: no room for {n} bumps in {L:.1f} mm")
    x = (L - n * pitch) / 2                                  # middle of the run, or centred on a given u
    if t[4] is not True: x = min(max(abs(t[4] - a[0]) - n * pitch / 2, 0.5), L - n * pitch - 0.5)
    new = []
    for i in range(n):
        for dx, o in ((0, 0), (h, h), (h + 0.45, h), (2 * h + 0.45, 0)):
            q = x + i * pitch + dx; new.append((a[0] + e[0] * q + r[0] * sg * o, a[1] + e[1] * q + r[1] * sg * o))
    t[2][k + 1:k + 1] = new; t[1][k + 1:k + 1] = [t[1][k]] * len(new)

def caps(p, i, v, w, start, uv):
    """From the vias through the lane's two capacitors to J3's inner row, on L1."""
    cu = (-46.8, -44.4)[i % 2]; pad = {"P": v - 0.51, "N": v + 0.51}
    if cu < -46:
        x = uv - VIA - 0.6
        pts = [(x, w), (x - 0.25, w), (x - 0.25 - abs(v - w), v), (cu + 1.2, v)] if abs(v - w) > .01 else [(x, v), (cu + 1.2, v)]
        p.leg(F, pts, TIGHT, "P", "a", start, {n: [(cu + 0.8, pad[n]), (cu + 0.48, pad[n])] for n in "PN"})
    else:
        for n in "PN":
            p.tracks[n].append([F, [0.143] * 9, start[n] + ([(uv - VIA - 0.3, w - BY)] if n == "P" else []) + [(cu + 0.8, pad[n]), (cu + 0.48, pad[n])], "a", False])
    j = {"P": v - 0.25, "N": v + 0.25}
    e = {n: [(-49.6, j[n]), (-50.55, j[n])] for n in "PN"}; s = {n: [(cu - 0.48, pad[n]), (cu - 0.8, pad[n])] for n in "PN"}
    p.leg(F, [(cu - 1.15, v), (-49.35, v)], TIGHT, "P", "b", s, e)
