#!/usr/bin/env python3
"""Route fw16_mxm_adapter.kicad_pcb. Run generate_pcb.py first (it places the parts), then this, both with
KiCad's Python:
    "C:/Program Files/KiCad/10.0/bin/python.exe" route_pcb.py

  - PCIe, REFCLK and DisplayPort pairs: fixed geometry from routes_hs.py
  - power: pours (POWER below), with via groups; ground: L2 and L5 solid, and filled in on every other layer
  - everything else: a grid path-finder (A*) over L1, L3, L4 and L6
Then it fills the zones and saves. Check the result with kicad-cli pcb drc and check_routes.py.
"""
import math, os, sys, time
import numpy as np
import pcbnew
import layout as L
import routes_hs as HS

HERE = os.path.dirname(os.path.abspath(__file__))
PCB = os.path.join(HERE, "fw16_mxm_adapter.kicad_pcb")
X0, Y0 = 150.0, 110.0
mm = pcbnew.FromMM
def P(u, v): return pcbnew.VECTOR2I(mm(float(X0 + u)), mm(float(Y0 + v)))
LAYERS = ["F.Cu", "In2.Cu", "In3.Cu", "B.Cu"]            # signal layers: L1, L3, L4, L6
VIA_D, VIA_H, CLR, EDGE = 0.4, 0.2, 0.1, 0.3

# ------------------------------------------------------------------ power pours: net, layers, polygon, priority
VSYS = [(-38.7, 1.45), (-32.95, 1.45), (-32.95, 0.7), (-24.6, 0.7), (-23.0, -0.45), (-18.4, -0.45), (-17.0, 1.02),
        (-11.35, 1.02), (-11.35, -3.3), (-14.5, -4.55), (-33.5, -4.55), (-34.05, -0.05), (-38.7, 0.12)]
VSYS_IN = [(-37.9, 1.5), (-34.05, 1.5), (-24.6, 0.45), (-23.0, -0.45), (-18.4, -0.45), (-17.0, 1.02),
           (-11.35, 1.02), (-11.35, -3.3), (-14.5, -4.9), (-33.9, -4.9), (-34.6, -0.1), (-37.9, -0.1)]
PWR = [(-58.95, -11.75), (-39.0, -11.75), (-39.0, -1.6), (-38.7, 0.5), (-38.7, 1.6), (-34.8, 1.6), (-34.8, 5.3), (-39.85, 5.3),
       (-39.85, 1.85), (-43.9, 1.95), (-43.9, -4.6), (-49.2, -4.6), (-51.6, -6.5), (-58.95, -6.7)]
# under C4 and J4 the inner and bottom layers can be much wider than L1
PWR_IN = [(-58.95, -11.4), (-39.0, -11.4), (-39.0, -0.2), (-38.3, 1.7), (-34.8, 1.7), (-34.8, 5.3), (-43.9, 5.3), (-43.9, -4.6),
          (-49.2, -4.6), (-51.6, -6.5), (-58.95, -6.7)]
V5 = [(-14.3, -9.6), (-14.3, 2.25), (-12.4, 2.25), (-12.4, 3.4), (-17.2, 3.4), (-17.2, -6.2), (-37.0, -6.2), (-37.0, -11.0),
      (-52.0, -11.9), (-52.0, -18.9), (-48.9, -18.9), (-48.9, -14.4), (-37.2, -14.4), (-33.6, -9.6)]
V33_IN = [(-48.0, -36.0), (31.8, -36.0), (31.8, -1.0), (24.2, -1.0), (24.2, -7.0), (-6.0, -7.0), (-6.0, -2.0), (-10.7, -2.0),
          (-10.7, -7.0), (-48.0, -7.0)]
V33_B = [(-39.8, -30.0), (-35.8, -30.0), (-35.8, -85.2), (-43.8, -85.2), (-43.8, -78.2), (-53.0, -78.2), (-53.0, -87.0),
         (-56.4, -87.0), (-56.4, -75.4), (-39.8, -75.4)]
POWER = [("VSYS", ["F.Cu"], VSYS, 10), ("VSYS", ["In3.Cu", "B.Cu"], VSYS_IN, 10), ("PWR_SRC", ["F.Cu"], PWR, 9), ("PWR_SRC", ["In2.Cu", "B.Cu"], PWR_IN, 9),
         ("+5V", ["In2.Cu"], V5, 8), ("+5V", ["F.Cu"], [(-15.6, 2.3), (-12.4, 2.3), (-12.4, 3.45), (-15.6, 3.45)], 8),
         ("+5V", ["F.Cu"], [(-52.25, -18.95), (-48.8, -18.95), (-48.8, -16.6), (-52.25, -16.6)], 8),
         ("+5V", ["F.Cu"], [(-39.15, -13.7), (-37.0, -13.7), (-37.0, -11.2), (-39.15, -11.2)], 8),
         ("+3V3", ["F.Cu"], [(-58.9, -77.2), (-55.8, -77.2), (-55.8, -76.2), (-58.9, -76.2)], 8),
         ("+3V3", ["F.Cu"], [(-58.9, -86.75), (-55.1, -86.75), (-55.1, -86.0), (-58.9, -86.0)], 8), ("+3V3", ["In3.Cu"], V33_IN, 7), ("+3V3", ["B.Cu"], V33_B, 7)]
def grid(us, vs): return [(u, v) for u in us for v in vs]
POWER_VIAS = [
    ("VSYS", grid((-14.45, -12.1, -11.6), (-2.9, -2.3, -1.7, -1.1, -0.5, 0.1, 0.7)) + grid((-29.8, -29.2, -28.6), (-3.6, -2.9, -2.2, -1.5, -0.8, -0.1))
             + [(-37.5, 1.1), (-36.4, 1.1), (-35.3, 1.1), (-37.5, 0.15), (-36.4, 0.15), (-35.3, 0.15)]),
    ("PWR_SRC", grid((-39.4, -38.7, -38.0, -37.3, -36.6, -35.9, -35.2), (2.7, 3.4, 4.1)) + grid((-43.3, -42.7), (-5.0, -5.7, -6.4, -7.1)) + grid((-48.9, -48.3), (-11.2, -10.4, -9.6, -8.8, -8.0, -7.2))
                + grid((-56.2, -55.6), (-11.2, -10.4, -9.6, -8.8, -8.0)) + [(-43.3, 1.2), (-43.3, 0.4), (-43.3, -0.4)]),
    ("+5V", [(-14.65, 2.5), (-14.65, 3.1), (-15.25, 2.5), (-15.25, 3.1), (-37.4, -11.5), (-38.1, -11.5), (-38.8, -11.5),
             (-49.1, -18.4), (-49.1, -17.8), (-49.1, -17.2), (-51.9, -18.4), (-51.9, -17.8), (-51.9, -17.2)]),
    ("+3V3", [(-38.9, -31.0), (-38.1, -31.0), (-37.3, -31.0), (-36.5, -31.0), (-38.9, -31.8), (-38.1, -31.8), (-37.3, -31.8), (-36.5, -31.8),
              (-56.1, -77.0), (-56.1, -76.4), (-56.1, -86.4), (-55.4, -86.4)]),
    ("GND", [(-37.5, -0.95), (-36.4, -0.95), (-35.3, -0.95), (-33.0, 2.2), (-33.0, 2.8), (-30.1, 1.6), (-30.1, 2.2), (-30.1, 2.8), (-28.6, 2.4), (-28.6, 3.0), (-28.6, 3.6)]
            + grid((-56.0, -55.3), (-16.0, -15.2, -14.4, -13.6)) + grid((-52.2, -48.9), (-16.0, -15.2, -14.4, -13.6, -12.8))),
]
# ------------------------------------------------------------------ slow signals: track width, order (first = hardest)
WIDTH = {"/12V_FAN": 0.4, "+3V3": 0.25, "+5V": 0.4, "VSYS": 0.25}
ORDER = ["/GPU_GPIO0", "/DP_HPD", "/THRM_INT_N", "/PERST_N", "/CLKREQ_N", "/PNL_BL_PWM", "/PNL_BL_EN", "/PNL_PWR_EN", "/PROCHOT_N",
         "/FAN1_PWM", "/FAN1_SPEED", "/BOARD_ID1", "/OT_VSYS", "/PWR_EN", "/EXP_SCL", "/EXP_SDA", "/EB_PIN52", "/FBVDD_PWRGD",
         "/BOARD_ID0", "/12V_FAN", "/FAN0_PWM", "/FAN0_SPEED", "/PWR_GOOD", "/MXM_PEX_RST"]
# Fixed ways out for the pins in the middle of J1, between the guide holes: pad, then the via
EXITS = {"/PNL_PWR_EN": [(7.1, 2.28), (7.4, 2.28), (7.9, 2.8)], "/PNL_BL_PWM": [(9.54, 2.28), (9.0, 2.28), (8.8, 2.8)],
         "/PROCHOT_N": [(7.1, 2.88), (7.1, 4.3)], "/PNL_BL_EN": [(9.54, 2.88), (9.5, 4.3)], "/THRM_INT_N": [(7.1, -2.52), (7.6, -2.5), (7.9, -2.8)], "GND": [(2.94, -1.92), (0.8, -1.92), (0.65, -1.8)]}
# reference planes that must stay whole: L4 under the RX pairs and under the DisplayPort pairs on L3
# (and the neck that brings 3.3 V out of J2)
NO_L4 = [(-11.0, -9.0, -5.6, -1.9), (-43.0, -55.2, -5.0, -39.5), (-44.0, -86.0, -28.5, -78.8)]
ZONE_ONLY = {"GND", "+3V3", "+5V", "VSYS", "PWR_SRC"}

# ------------------------------------------------------------------ copper bookkeeping
G = 0.1
U0, V0, U1, V1 = -59.6, -93.0, 47.8, 6.2
NU, NV = int(round((U1 - U0) / G)) + 1, int(round((V1 - V0) / G)) + 1
gu, gv = U0 + G * np.arange(NU), V0 + G * np.arange(NV)
class Copper:
    """Everything on the board as rounded boxes and capsules, for clearance maps."""
    def __init__(self): self.items = []                           # (layers, net, kind, data)
    def box(self, layers, net, u, v, w, h, c=CLR): self.items.append((layers, net, "box", (u, v, w / 2, h / 2), c))
    def seg(self, layers, net, a, b, w, c=CLR): self.items.append((layers, net, "seg", (*a, *b, w / 2), c))
    def hole(self, u, v, r): self.items.append((LAYERS, None, "hole", (u, v, u, v, r), 0.2))
    def via(self, net, u, v): self.seg(LAYERS, net, (u, v), (u, v), VIA_D)
def dist(kind, d, U, V):
    if kind == "box":
        dx, dy = np.maximum(np.abs(U - d[0]) - d[2], 0), np.maximum(np.abs(V - d[1]) - d[3], 0); return np.hypot(dx, dy)
    ax, ay, bx, by, r = d; ex, ey = bx - ax, by - ay; n = ex * ex + ey * ey
    t = np.clip(((U - ax) * ex + (V - ay) * ey) / n, 0, 1) if n > 0 else 0
    return np.hypot(U - ax - t * ex, V - ay - t * ey) - r
def extent(kind, d):
    if kind == "box": return d[0] - d[2], d[1] - d[3], d[0] + d[2], d[1] + d[3]
    return min(d[0], d[2]) - d[4], min(d[1], d[3]) - d[4], max(d[0], d[2]) + d[4], max(d[1], d[3]) + d[4]
def poly_mask(poly):
    m = np.zeros((NV, NU), bool); x, y = np.meshgrid(gu, gv); n = len(poly)
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if y1 == y2: continue
        m ^= ((y1 > y) != (y2 > y)) & (x < (x2 - x1) * (y - y1) / (y2 - y1) + x1)
    return m
def inner(m, n=4):
    """The part of a mask at least n cells inside it, so a track ends well within the poured copper."""
    out = m.copy()
    for a in range(1, n + 1):
        for ax in (0, 1): out &= np.roll(m, a, ax) & np.roll(m, -a, ax)
    return out
OUTLINE = L.outline_polygon(5.0)
def edge_distance():
    x, y = np.meshgrid(gu, gv); d = np.full((NV, NU), 9.0)
    for i in range(len(OUTLINE)):
        a, b = OUTLINE[i], OUTLINE[(i + 1) % len(OUTLINE)]
        lo = [max(0, int((min(a[k], b[k]) - 1 - o) / G)) for k, o in ((0, U0), (1, V0))]
        hi = [int((max(a[k], b[k]) + 1 - o) / G) + 2 for k, o in ((0, U0), (1, V0))]
        s = (slice(lo[1], hi[1]), slice(lo[0], hi[0])); d[s] = np.minimum(d[s], dist("seg", (*a, *b, 0), x[s], y[s]))
    return np.where(poly_mask(OUTLINE), d, -1)
EDGE_D = edge_distance()
HSNETS = set()
def blocked(cop, net, r_track, extra=0.0):
    """Per layer: grid points where a track centre / a via centre of this net may not go."""
    T = np.stack([EDGE_D < EDGE + r_track] * 4); Vm = EDGE_D < EDGE + VIA_D / 2
    for layers, n, kind, d, own in cop.items:
        if n is not None and n == net:
            if kind == "box":                                         # no vias in solder pads
                i0, i1 = max(0, int((d[0] - d[2] - .3 - U0) / G)), int((d[0] + d[2] + .3 - U0) / G) + 2
                j0, j1 = max(0, int((d[1] - d[3] - .3 - V0) / G)), int((d[1] + d[3] + .3 - V0) / G) + 2
                Vm[j0:j1, i0:i1] |= dist(kind, d, gu[None, i0:i1], gv[j0:j1, None]) < VIA_D / 2 + 0.02
            continue
        c = own + (extra if n in HSNETS else 0)
        rt, rv = r_track + c + 0.005, VIA_D / 2 + c + 0.005
        if kind == "hole": rv = max(rv, VIA_H / 2 + 0.25)
        a, b, e, f = extent(kind, d); m = max(rt, rv)
        i0, i1 = max(0, int((a - m - U0) / G)), min(NU, int((e + m - U0) / G) + 2)
        j0, j1 = max(0, int((b - m - V0) / G)), min(NV, int((f + m - V0) / G) + 2)
        if i0 >= i1 or j0 >= j1: continue
        D = dist(kind, d, gu[None, i0:i1], gv[j0:j1, None])
        s = (slice(j0, j1), slice(i0, i1))
        for k, l in enumerate(LAYERS):
            if l in layers: T[k][s] |= D < rt
        Vm[s] |= D < rv
    # a via may not sit too close to a via of its own net either (hole to hole)
    for layers, n, kind, d, own in cop.items:
        if n == net and kind == "seg" and d[4] == VIA_D / 2 and len(layers) == 4 and d[:2] == d[2:4]:
            i, j = int(round((d[0] - U0) / G)), int(round((d[1] - V0) / G)); s = (slice(max(0, j - 5), j + 6), slice(max(0, i - 5), i + 6))
            Vm[s] |= np.hypot(gu[None, s[1]] - d[0], gv[s[0], None] - d[1]) < 0.42
    return T, Vm

def search(T, Vm, src, dst, cost):
    """A* from the src cells to the dst cells; cells are (layer, j, i). Whole cost rings are expanded at once with
    numpy, which keeps it fast. Returns the path or None."""
    N = NU * NV; blk = np.ascontiguousarray(T).ravel(); vb = Vm.ravel(); cc = np.ascontiguousarray(cost).ravel().astype(np.int32)
    e = lambda cs: np.unique(np.array([k * N + j * NU + i for k, j, i in cs], np.int64))
    s, t = e(src), e(dst); goal = np.zeros(4 * N, bool); goal[t] = True
    tj, ti = np.divmod(t % N, NU); J, I = np.arange(NV)[:, None], np.arange(NU)[None, :]
    y = np.maximum(0, np.maximum(tj.min() - J, J - tj.max())); x = np.maximum(0, np.maximum(ti.min() - I, I - ti.max()))
    h = (10 * np.maximum(x, y) + 4 * np.minimum(x, y)).ravel().astype(np.int32)
    g = np.full(4 * N, 1 << 30, np.int32); frm = np.full(4 * N, -1, np.int64); done = np.zeros(4 * N, bool); g[s] = 0
    buckets = {}
    def push(q, f):
        o = np.argsort(f, kind="stable"); q, f = q[o], f[o]; cut = np.flatnonzero(np.diff(f)) + 1
        for part, val in zip(np.split(q, cut), f[np.r_[0, cut]].tolist()): buckets.setdefault(val, []).append(part)
    push(s, h[s % N])
    moves = [(1, 10), (-1, 10), (NU, 10), (-NU, 10), (NU + 1, 14), (NU - 1, 14), (-NU + 1, 14), (-NU - 1, 14)]
    while buckets:
        f = min(buckets); n = np.unique(np.concatenate(buckets.pop(f))); n = n[~done[n]]; n = n[g[n] + h[n % N] <= f]
        if not n.size: continue
        done[n] = True; hit = n[goal[n]]
        if hit.size:
            m = int(hit[0]); out = [m]
            while frm[m] >= 0: m = int(frm[m]); out.append(m)
            return [(m // N, (m % N) // NU, (m % N) % NU) for m in reversed(out)]
        gn = g[n]
        for d, w in moves:
            q = n + d; ng = gn + w * cc[q] // 4; ok = ~blk[q] & ~done[q] & (ng < g[q])
            if ok.any(): q, ng = q[ok], ng[ok]; g[q] = ng; frm[q] = n[ok]; push(q, ng + h[q % N])
        v = ~vb[n % N]
        if v.any():
            nv, gv_ = n[v], gn[v] + 90
            for k in range(4):
                q = k * N + nv % N; ok = ~blk[q] & ~done[q] & (gv_ < g[q])
                if ok.any(): z, ng = q[ok], gv_[ok]; g[z] = ng; frm[z] = nv[ok]; push(z, ng + h[z % N])
    return None

def straighten(path, T):
    """Replace the staircase parts of a path by one straight and one 45 degree piece wherever that is free."""
    out, i = [path[0]], 0
    while i < len(path) - 1:
        if path[i + 1][0] != path[i][0]: i += 1; out.append(path[i]); continue
        end = i + 1
        while end + 1 < len(path) and path[end + 1][0] == path[i][0]: end += 1
        best = [path[i + 1]]; k, j0, i0 = path[i]
        for step in sorted({end} | set(range(end, i + 1, -max(1, (end - i) // 24)))) [::-1]:
            _, j1, i1 = path[step]; dj, di = j1 - j0, i1 - i0; sj, si = (dj > 0) - (dj < 0), (di > 0) - (di < 0); dg = min(abs(dj), abs(di)); st = max(abs(dj), abs(di)) - dg
            a, b = [(sj, si)] * dg, [(sj, 0) if abs(dj) > abs(di) else (0, si)] * st; good = None
            for order in (a + b, b + a):
                c, cells = (j0, i0), []
                for q in order: c = (c[0] + q[0], c[1] + q[1]); cells.append((k, *c))
                if cells and not any(T[k][c[1], c[2]] for c in cells): good = cells; break
            if good and len(good) <= step - i: best = good; i = step; break
        else: i += 1
        out += best
    return out

# ------------------------------------------------------------------ main
class Router:
    def __init__(self, board):
        self.laid, self.current = {}, None                 # slow net -> [(board item, copper item)], for rip-up
        self.b, self.cop = board, Copper(); self.nets = board.GetNetsByName(); self.pads = {}; self.fail = []
        for f in board.GetFootprints():
            for p in f.Pads():
                if f.GetReference() in ("J1", "J2", "U1"): p.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
                q, bb = p.GetPosition(), p.GetBoundingBox(); c = bb.GetCenter()
                u, v = c.x / 1e6 - X0, c.y / 1e6 - Y0; w, h = bb.GetWidth() / 1e6, bb.GetHeight() / 1e6
                ls = [l for l in LAYERS if p.IsOnLayer(board.GetLayerID(l))]; net = p.GetNetname() or "~" + f.GetReference() + p.GetNumber()
                if p.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH: self.cop.hole(u, v, p.GetDrillSize().x / 2e6)
                elif p.GetNumber() == "" and w > 4: self.cop.seg(ls, net, (u, v), (u, v), w, max(CLR, f.GetLocalClearance() / 1e6 if f.GetLocalClearance() else 0))
                elif ls:
                    own = p.GetLocalClearance() or f.GetLocalClearance() or 0
                    self.cop.box(ls, net, u, v, w, h, max(CLR, own / 1e6))
                    self.pads.setdefault(net, []).append((f.GetReference(), p.GetNumber(), u, v, w, h, ls))
        # metal parts that sit on the board: card standoffs (dia 6.8 on Foxconn's drawing) and their screw heads,
        # the frame screw and the rear insert. Only ground copper goes under them.
        for f in board.GetFootprints():
            if f.GetReference() in ("H1", "H2", "H3", "H4"):
                q = f.GetPosition(); u, v = q.x / 1e6 - X0, q.y / 1e6 - Y0; card = f.GetReference() in ("H3", "H4")
                self.cop.seg(["F.Cu"], "GND", (u, v), (u, v), 6.8 if card else 5.0); self.cop.seg(["B.Cu"], "GND", (u, v), (u, v), 4.6 if card else 5.0)
    def track(self, net, layer, a, b, w):
        if math.dist(a, b) < 1e-6: return
        t = pcbnew.PCB_TRACK(self.b); t.SetStart(P(*a)); t.SetEnd(P(*b)); t.SetWidth(mm(w)); t.SetLayer(self.b.GetLayerID(layer))
        t.SetNet(self.nets[net]); self.b.Add(t); self.cop.seg([layer], net, a, b, w); self.note(t)
    def via(self, net, u, v):
        t = pcbnew.PCB_VIA(self.b); t.SetPosition(P(u, v)); t.SetWidth(mm(VIA_D)); t.SetDrill(mm(VIA_H)); t.SetNet(self.nets[net])
        self.b.Add(t); self.cop.via(net, u, v); self.note(t)
    def note(self, t):
        if self.current: self.laid.setdefault(self.current, []).append((t, self.cop.items[-1]))
    def free(self, net, u, v, in_pad=False):
        """Room for a via of this net here?"""
        j, i = int(round((v - V0) / G)), int(round((u - U0) / G))
        if not (0 <= i < NU and 0 <= j < NV) or EDGE_D[j, i] < EDGE + VIA_D / 2 + 0.05: return False
        for layers, n, kind, d, own in self.cop.items:
            a, b, e, f = extent(kind, d)
            if u < a - .7 or u > e + .7 or v < b - .7 or v > f + .7: continue
            x = float(dist(kind, d, np.float64(u), np.float64(v)))
            if n != net:
                if x < (0.35 if kind == "hole" else VIA_D / 2 + own + 0.01): return False
            elif kind == "box" and not in_pad and x < VIA_D / 2 + 0.02: return False
            elif kind == "seg" and d[4] == VIA_D / 2 and d[:2] == d[2:4] and x < 0.42 - VIA_D / 2: return False
        return True
    def clear_track(self, net, layer, a, b, w):
        n = max(2, int(math.dist(a, b) / 0.05)); U = np.linspace(a[0], b[0], n); V = np.linspace(a[1], b[1], n)
        for layers, m, kind, d, own in self.cop.items:
            if m == net or layer not in layers: continue
            x0, y0, x1, y1 = extent(kind, d)
            if max(a[0], b[0]) < x0 - .5 or min(a[0], b[0]) > x1 + .5 or max(a[1], b[1]) < y0 - .5 or min(a[1], b[1]) > y1 + .5: continue
            if dist(kind, d, U, V).min() < w / 2 + own + 0.005: return False
        return True

    def high_speed(self):
        for p in HS.build():
            for n in "PN":
                for l, w, pts, sec, _ in p.tracks[n]:
                    HSNETS.add(p.nets[n][sec])
                    for a, b, ww in zip(pts, pts[1:], w): self.track(p.nets[n][sec], l, a, b, ww)
                for u, v, sec in p.vias[n]: self.via(p.nets[n][sec], u, v)
            print(f"  {p.name}: P {HS.length(p, 'P'):.2f} N {HS.length(p, 'N'):.2f} mm, {len(p.vias['P'])} vias")
    def zones(self):
        self.zcells = {}; self.v5 = poly_mask(V5)                # nothing may cut through the 5 V pour
        for net, layers, poly, prio in POWER: self.zone(net, layers, poly, prio)
        out = [(-59.5, -92.8), (47.6, -92.8), (47.6, 6.0), (-59.5, 6.0)]
        self.zone("GND", ["In1.Cu", "In4.Cu"], out, 0); self.zone("GND", LAYERS, out, 0)
        for net, spots in POWER_VIAS:
            for u, v in spots:
                if self.free(net, u, v, in_pad=-38 < u < -35 and -1.4 < v < 1.4): self.via(net, u, v)      # U1's exposed pads (TI's pattern)
                else: print("  no room for a", net, "via at", (u, v))
    def zone(self, net, layers, poly, prio):
        for l in layers:
            z = pcbnew.ZONE(self.b); z.SetLayer(self.b.GetLayerID(l)); z.SetNet(self.nets[net]); z.SetAssignedPriority(prio)
            o = z.Outline(); o.NewOutline()
            for q in poly: o.Append(P(*q))
            z.SetLocalClearance(mm(0.15 if net == "GND" else 0.2)); z.SetMinThickness(mm(0.15)); z.SetThermalReliefGap(mm(0.2)); z.SetThermalReliefSpokeWidth(mm(0.2))
            z.SetPadConnection(pcbnew.ZONE_CONNECTION_THERMAL if net == "GND" else pcbnew.ZONE_CONNECTION_FULL)
            z.SetIslandRemovalMode(pcbnew.ISLAND_REMOVAL_MODE_ALWAYS); self.b.Add(z)
            if l in LAYERS and prio: self.zcells.setdefault(net, []).append((LAYERS.index(l), poly_mask(poly)))
    def ground_pads(self):
        """A via beside every ground pad that has room for one."""
        k = 0; self.grounded = []
        for pad in self.pads["GND"]:
            ref, num, u, v, w, h, ls = pad
            near = sorted((math.dist(d[:2], (u, v)), d[:2]) for _, n, kind, d, _ in self.cop.items if n == "GND" and kind == "seg" and d[4] == VIA_D / 2 and d[:2] == d[2:4])
            near = next((q for x, q in near if x < max(w, h) / 2 + 0.9 and self.clear_track("GND", ls[0], (u, v), q, min(0.2, w, h))), None) if len(ls) == 1 else None
            if near: self.track("GND", ls[0], (u, v), near, min(0.2, w, h)); self.grounded.append(pad); k += 1; continue
            if len(ls) != 1 or (ref == "U1" and num == "26"): self.grounded.append(pad); continue
            for du, dv in ((w / 2 + .25, 0), (-w / 2 - .25, 0), (0, h / 2 + .25), (0, -h / 2 - .25), (w / 2 + .3, .15), (w / 2 + .3, -.15), (-w / 2 - .3, .15),
                           (-w / 2 - .3, -.15), (w / 2 + .5, 0), (-w / 2 - .5, 0), (0, h / 2 + .5), (0, -h / 2 - .5)):
                q = (u + du, v + dv); tw = min(0.25, w, h)
                if self.free("GND", *q) and self.clear_track("GND", ls[0], (u, v), q, tw):
                    self.via("GND", *q); self.track("GND", ls[0], (u, v), q, tw); k += 1; self.grounded.append(pad); break
        print(f"  ground vias at {k} of {len(self.pads['GND'])} ground pads")
    def cells(self, pad, T):
        ref, num, u, v, w, h, ls = pad; out = []
        i0, i1 = math.ceil((u - w / 2 + .04 - U0) / G), math.floor((u + w / 2 - .04 - U0) / G)
        j0, j1 = math.ceil((v - h / 2 + .04 - V0) / G), math.floor((v + h / 2 - .04 - V0) / G)
        for l in ls:
            k = LAYERS.index(l); out += [(k, j, i) for j in range(j0, j1 + 1) for i in range(i0, i1 + 1) if not T[k][j, i]]
        return out
    def connect(self, net, dst_zone=False):
        """Join all pads of a net (or bring each pad to its pour)."""
        w = WIDTH.get(net, 0.15); pads = self.pads[net]; ok = True
        cost = np.full((4, NV, NU), 4, np.uint8)
        for n, zs in self.zcells.items():
            if n != net:
                for k, m in zs: cost[k][m] = 12 if n != "+3V3" else 7
        for a, b, c, d in NO_L4: cost[2][int((b - V0) / G):int((d - V0) / G), int((a - U0) / G):int((c - U0) / G)] = 60
        todo = sorted(pads, key=lambda p: (p[2], p[3]))
        T = Vm = None; tree = []
        cache = {}
        def maps():
            for t in ((0.1, w), (0.0, w), (0.0, 0.13)):
                if t not in cache: cache[t] = blocked(self.cop, net, t[1] / 2, t[0])
                yield cache[t], t[1]
        if not dst_zone: tree = [todo.pop(0)]; treecells = None
        done = [] if dst_zone else [tree[0]]; path_cells = []
        if net in EXITS and net != "GND":                                        # join up with the fixed way out of J1
            u, v = EXITS[net][-1]; path_cells = [(k, int(round((v - V0) / G)), int(round((u - U0) / G))) for k in range(4)]
            tree = done = [next(q for q in pads if q[0] == "J1")]; todo = [q for q in pads if q[0] != "J1"]
        if net == "GND": done = list(self.grounded); todo = [q for q in todo if q not in done]
        while todo:
            hit = None
            for (T, Vm), ww in maps():
                if net != "+5V": T[1] |= self.v5
                for a, b, c, d in NO_L4[1 if net == "+3V3" else 0:]: T[2][int((b - V0) / G):int((d - V0) / G), int((a - U0) / G):int((c - U0) / G)] = True
                if dst_zone:
                    pad = todo[0]; src = self.cells(pad, T)
                    if any(m[int((pad[3] - V0) / G), int((pad[2] - U0) / G)] and LAYERS[k] in pad[6] for k, m in self.zcells.get(net, [])): hit = "in"; break
                    dst = [(k, j, i) for k, m in self.zcells.get(net, []) for j, i in zip(*np.nonzero(inner(m & ~T[k])))]
                    dst += [c for c in path_cells if not T[c[0]][c[1], c[2]]] + [c for q in done for c in self.cells(q, T)]
                    path = search(T, Vm, src, dst, cost) if src and dst else None
                else:
                    src = path_cells + [c for q in done for c in self.cells(q, T)]; dst = [c for q in todo for c in self.cells(q, T)]
                    path = search(T, Vm, dst, src, cost) if src and dst else None      # from the loose pads: they are the boxed-in end
                    path = path and path[::-1]
                if path: hit = path; break
            if hit is None:
                ok = False; self.fail.append((net, [f"{q[0]}.{q[1]}" for q in todo])); print("  FAILED", net, [f"{q[0]}.{q[1]}" for q in todo][:4])
                if dst_zone: todo.pop(0); continue
                break
            if hit == "in": done.append(todo.pop(0)); continue
            hit = straighten(hit, T); self.lay(net, hit, ww); path_cells += hit
            for x, y in zip(hit, hit[1:]):
                if x[0] != y[0]:                     # keep later vias of this net off this one
                    for _, V in cache.values(): V[max(0, y[1] - 4):y[1] + 5, max(0, y[2] - 4):y[2] + 5] = True
            if dst_zone: done.append(todo.pop(0))
            else:
                k, j, i = hit[-1]; u, v = gu[i], gv[j]
                q = next(q for q in todo if abs(q[2] - u) <= q[4] / 2 + .01 and abs(q[3] - v) <= q[5] / 2 + .01 and LAYERS[k] in q[6]); todo.remove(q); done.append(q)
        return ok
    def rip(self, net):
        gone = self.laid.pop(net, []); ids = {id(c) for _, c in gone}
        for t, _ in gone: self.b.Delete(t)
        self.cop.items = [c for c in self.cop.items if id(c) not in ids]
    def slow(self, names):
        """Route the slow nets; one that gets stuck may push others aside, which are then routed again."""
        queue, tries = list(names), {}
        while queue:
            n = queue.pop(0); self.current = n; before = len(self.fail)
            if self.connect(n): continue
            self.fail = self.fail[:before]; tries[n] = tries.get(n, 0) + 1; self.rip(n)
            if tries[n] > 4: self.fail.append((n, "gave up")); print("  gave up on", n); continue
            keep = self.cop.items; mine = {id(c): m for m, l in self.laid.items() for _, c in l}
            self.cop.items = [c for c in keep if id(c) not in mine]; self.connect(n)          # as if no slow net were there
            new = [c for _, c in self.laid.get(n, [])]; self.cop.items = keep + new; hit = set()
            for c in keep:
                if id(c) in mine:
                    for x in new:
                        if not set(x[0]) & set(c[0]): continue
                        a, b = np.array(x[3][:2]), np.array(x[3][2:4]); t = np.linspace(0, 1, max(2, int(np.hypot(*(b - a)) / .05)))[:, None]; q = a + t * (b - a)
                        if dist("seg", c[3], q[:, 0], q[:, 1]).min() < x[3][4] + CLR: hit.add(mine[id(c)]); break
            print(f"  {n} pushes {sorted(hit)} aside")
            for m in hit: self.rip(m)
            queue = sorted(hit) + queue
        self.current = None
    def lay(self, net, path, w):
        pt = lambda c: (round(float(gu[c[2]]), 3), round(float(gv[c[1]]), 3)); a = path[0]
        for x, y, z in zip(path, path[1:], path[2:] + [None]):
            if x[0] != y[0]: self.via(net, *pt(y)); a = y; continue
            if z is None or z[0] != y[0] or (z[1] - y[1], z[2] - y[2]) != (y[1] - x[1], y[2] - x[2]):
                self.track(net, LAYERS[y[0]], pt(a), pt(y), w); a = y
    def return_vias(self, v_max):
        """A ground via as close as there is room to every layer change of a fast pair (behind v_max)."""
        is_via = lambda kind, d: kind == "seg" and d[4] == VIA_D / 2 and d[:2] == d[2:4]; k = 0
        for q in [d for _, n, kind, d, _ in self.cop.items if n in HSNETS and is_via(kind, d) and d[1] < v_max]:
            for rad in (0.55, 0.65, 0.75, 0.85, 0.95, 1.15, 1.35, 1.6, 1.9, 2.2, 2.6, 3.0):
                if any(n == "GND" and is_via(kind, d) and math.dist(d[:2], q[:2]) < rad + 0.05 for _, n, kind, d, _ in self.cop.items): break
                spot = next(((q[0] + rad * math.cos(a), q[1] + rad * math.sin(a)) for a in np.arange(0, 6.28, 0.26 if rad < 1 else 0.13) if self.free("GND", q[0] + rad * math.cos(a), q[1] + rad * math.sin(a))), None)
                if spot: self.via("GND", *spot); k += 1; break
        print("  ground vias beside layer changes:", k)
    def stitch(self):
        """Ground vias on a 3 mm grid."""
        k = 0; spots = []
        spots += [(u, v) for u in np.arange(-58, 47, 3.0) for v in np.arange(-91, 5.5, 3.0)]
        for u, v in spots:
            if any(m[int((v - V0) / G), int((u - U0) / G)] for zs in self.zcells.values() for l, m in zs if 0 <= int((v - V0) / G) < NV): continue
            if self.free("GND", u, v): self.via("GND", u, v); k += 1
        print("  stitching vias:", k)

def via_openings(b, fast):
    """Wider openings (up to 0.3 mm from the pad) in the inner copper round the vias of the fast pairs, for less
    capacitance. Smaller where another fast trace runs past, so that it keeps the ground it refers to."""
    REFS = {"In1.Cu": ("F.Cu", "In2.Cu"), "In2.Cu": (), "In3.Cu": ("In2.Cu",), "In4.Cu": ("B.Cu",)}
    uv = lambda q: (q.x / 1e6 - X0, q.y / 1e6 - Y0); vias = {}; pts = {}
    for t in b.GetTracks():
        if t.GetNetname() in fast and t.GetClass() == "PCB_VIA": vias.setdefault(t.GetNetname(), []).append(uv(t.GetPosition()))
    for t in b.GetTracks():
        n = t.GetNetname()
        if n not in fast or t.GetClass() == "PCB_VIA": continue
        a, c = np.array(uv(t.GetStart())), np.array(uv(t.GetEnd())); q = a + np.linspace(0, 1, max(2, int(math.dist(a, c) / .05)))[:, None] * (c - a)
        for v in vias.get(n, []): q = q[np.hypot(*(q - v).T) > 0.65]               # the trace's own way into its via
        pts.setdefault(b.GetLayerName(t.GetLayer()), []).append(np.c_[q, np.full(len(q), t.GetWidth() / 2e6)])
    pts = {l: np.vstack(x) for l, x in pts.items()}; sizes = []
    for v in (v for l in vias.values() for v in l):
        for layer, seen in REFS.items():
            r = VIA_D / 2 + 0.3
            for l in seen:
                q = pts[l]; r = min(r, (np.hypot(q[:, 0] - v[0], q[:, 1] - v[1]) - q[:, 2]).min() - 0.1)
            sizes.append((layer, round(max(r - VIA_D / 2, 0.15), 2)))
            if r < VIA_D / 2 + 0.17: continue
            z = pcbnew.ZONE(b); z.SetIsRuleArea(True); z.SetLayer(b.GetLayerID(layer)); z.SetDoNotAllowZoneFills(True)
            for f in (z.SetDoNotAllowTracks, z.SetDoNotAllowVias, z.SetDoNotAllowPads, z.SetDoNotAllowFootprints): f(False)
            o = z.Outline(); o.NewOutline()
            for k in range(24): o.Append(P(v[0] + r / math.cos(math.pi / 24) * math.cos(k * math.pi / 12), v[1] + r / math.cos(math.pi / 24) * math.sin(k * math.pi / 12)))
            b.Add(z)
    for l in REFS:
        x = [g for m, g in sizes if m == l]; print(f"  openings on {l}: {sum(g >= 0.29 for g in x)} of {len(x)} at 0.3 mm, smallest {min(x)}")

def main(path=PCB, out=PCB):
    t0 = time.time(); b = pcbnew.LoadBoard(path)
    if b.GetTracks(): sys.exit("this board already has tracks: run generate_pcb.py first")
    r = Router(b); print("high-speed pairs"); r.high_speed()
    print("power"); r.zones()
    slow = [n for n in ORDER if n in r.pads] + sorted((n for n, p in r.pads.items() if len(p) > 1 and n not in ORDER and n not in HSNETS and n not in ZONE_ONLY and n[0] != "~"),
           key=lambda n: max(math.dist(a[2:4], c[2:4]) for a in r.pads[n] for c in r.pads[n]))
    print("slow signals:", len(slow))
    for n in ("VSYS", "PWR_SRC", "+5V", "+3V3"): r.connect(n, True)
    first = [n for n in slow if any(q[0] == "J1" for q in r.pads[n])]; slow = [n for n in slow if n not in first]
    for n, pts in EXITS.items():
        for a, c in zip(pts, pts[1:]): r.track(n, "F.Cu", a, c, 0.15)
        r.via(n, *pts[-1])
    r.return_vias(-6); r.slow(first); r.return_vias(9); r.ground_pads(); r.connect("GND", True)
    r.slow(slow)
    print(f"  slow signals done, {time.time() - t0:.0f} s"); r.stitch(); via_openings(b, HSNETS)
    pcbnew.ZONE_FILLER(b).Fill(b.Zones()); b.Save(out)
    print(f"wrote {out}: {len(b.GetTracks())} tracks and vias, not joined: {r.fail or 'none'}, {time.time() - t0:.0f} s")
    return 1 if r.fail else 0

if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
