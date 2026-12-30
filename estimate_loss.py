#!/usr/bin/env python3
"""Estimate the PCIe loss and reflections of the adapter board. Run with KiCad's Python:
    python.exe estimate_loss.py [board]

Hand formulas on the routed copper, not a field solver and not a measurement: expect about +-30 %.
Every lane is walked from J1 to J3 and turned into a chain of lossy lines (from the track lengths, widths and
layers), via and pad capacitances (from the pad sizes) and the series part. One leg of the pair is modelled
in the odd mode (42.5 ohm = half of 85 ohm). Crosstalk is not modelled; the gaps between pairs are listed.
Limits (whole path, chip to chip): 22 dB at 4 GHz for PCIe 3.0, 28 dB at 8 GHz for 4.0, of which the laptop's chip
package takes 3.5 / 5.0 dB and the card 6.5 / 8.0 dB (asteralabs.com, "PCI Express 5.0 Architecture Channel
Insertion Loss Budget"). The line loss agrees with AMD UG863's FR4 table (0.7-1.0 dB/inch at 4 GHz
for 8-4 mil lines). An MXM card may use less than the add-in card's share.
"""
import math, os, sys
import numpy as np
C0, MU0, EPS0, SIGMA = 2.998e8, 4e-7 * math.pi, 8.854e-12, 5.8e7
# height to the reference plane, effective Er of the line, Er of the dielectric, share of field in dielectric
LINE = {"F.Cu": (0.0994, 3.1, 4.1, 0.90), "B.Cu": (0.0994, 3.1, 4.1, 0.90), "In2.Cu": (0.35, 4.35, 4.35, 1.0)}
VIA_LEN, VIA_D, VIA_H = 1.14, 0.4, 0.2                      # mm
# case: dielectric loss (standard FR4 0.017-0.025), copper roughness factor, line impedance, interposer + socket contact loss at 8 GHz (dB, assumed; scales with frequency)
CASES = {"good": (0.015, 1.2, 1.00, 0.8), "expected": (0.020, 1.5, 1.05, 1.5), "poor": (0.025, 1.8, 1.10, 3.0)}

def line(f, l_mm, w_mm, layer, z, df, rough):
    h, eeff, er, q = LINE[layer]; w = w_mm * 1e-3; rs = np.sqrt(math.pi * f * MU0 / SIGMA)
    ac = rs / w * (1.5 if layer != "In2.Cu" else 1.3) * rough / (2 * z)       # 1.5 / 1.3: return path and edge crowding
    ad = math.pi * f * math.sqrt(eeff) * df * q * er / eeff * (eeff - 1) / (er - 1) / C0 if layer != "In2.Cu" else math.pi * f * math.sqrt(eeff) * df / C0
    g = (ac + ad) + 1j * 2 * math.pi * f * math.sqrt(eeff) / C0; x = g * l_mm * 1e-3
    return np.array([[np.cosh(x), z * np.sinh(x)], [np.sinh(x) / z, np.cosh(x)]])
def shunt_c(f, c): o = np.ones_like(f) + 0j; return np.array([[o, 0 * o], [2j * math.pi * f * c, o]])
def series(f, z): o = np.ones_like(f) + 0j; return np.array([[o, z * o], [0 * o, o]])
def mul(a, b): return np.einsum("ijf,jkf->ikf", a, b)
def via(f, gap):
    """Via of one leg: inductance with its partner 0.6 mm away, capacitance to the two ground planes (Johnson)."""
    t, d1, d2 = VIA_LEN / 25.4, VIA_D / 25.4, (VIA_D + 2 * gap) / 25.4
    c = 1.41e-12 * 4.3 * t * d1 / (d2 - d1); l = 2e-7 * VIA_LEN * 1e-3 * math.log(2 * 0.6 / VIA_H)
    return mul(mul(shunt_c(f, c / 2), series(f, 2j * math.pi * f * l)), shunt_c(f, c / 2))
def pad_c(area_mm2):
    """Capacitance of a pad over L2 (all of it counted as extra, slightly pessimistic)."""
    return EPS0 * 4.1 * area_mm2 * 1e-6 / 0.0994e-3
def s_params(m, z0=42.5):
    a, b, c, d = m[0, 0], m[0, 1], m[1, 0], m[1, 1]; den = a + b / z0 + c * z0 + d
    return 2 / den, (a + b / z0 - c * z0 - d) / den
def cascade(f, chain, case):
    df, rough, zr, conn = CASES[case] if isinstance(case, str) else case
    m = np.array([[np.ones_like(f) + 0j, 0j * f], [0j * f, np.ones_like(f) + 0j]])
    for i, x in enumerate(chain):
        # impedance error alternates between layers: the worst realistic pattern for reflections
        if x[0] == "line": e = line(f, x[1], x[2], x[3], 42.5 * (zr if x[3] != "In2.Cu" else 1 / zr), df, rough)
        elif x[0] == "via": e = via(f, x[1])
        else: e = shunt_c(f, pad_c(x[1]))
        m = mul(m, e)
    return m

def openings(b, pcbnew):
    """Distance from each fast via's pad to the copper round it on the inner layers (median over directions, then the
    mean of the four layers), from the filled board."""
    fills = {}; out = {}
    for z in b.Zones():
        if not z.GetIsRuleArea() and b.GetLayerName(z.GetFirstLayer()).startswith("In"): fills.setdefault(z.GetFirstLayer(), []).append(z.GetFilledPolysList(z.GetFirstLayer()))
    for v in b.GetTracks():
        if v.GetClass() != "PCB_VIA" or not v.GetNetname().startswith(("/HOST_", "/MXM_PEX_TX", "/MXM_PEX_RX")): continue
        q = v.GetPosition(); g = []
        for l, ps in fills.items():
            ps = [p for p in ps if p.BBox(10 ** 6).Contains(q)]; hit = []
            for a in np.arange(0, 2 * math.pi, math.pi / 8):
                r = VIA_D / 2 + 0.1
                while r < 0.8 and not any(p.Contains(pcbnew.VECTOR2I(int(q.x + r * 1e6 * math.cos(a)), int(q.y + r * 1e6 * math.sin(a)))) for p in ps): r += 0.02
                hit.append(r - VIA_D / 2)
            g.append(float(np.median(hit)))
        out[v.GetNetname(), round(q.x / 1e4), round(q.y / 1e4)] = sum(g) / len(g)
    return out
def walk(b, nets, pcbnew, gaps):
    """Chain of one leg from J1 to J3: follow the copper from pad to pad."""
    key = lambda p: (round(p.x / 1e4), round(p.y / 1e4)); chain = []
    pads = {}
    for f in b.GetFootprints():
        for p in f.Pads(): pads.setdefault(p.GetNetname(), []).append((f.GetReference(), p))
    for k, net in enumerate(nets):
        tr = [t for t in b.GetTracks() if t.GetNetname() == net]
        lines = [t for t in tr if t.GetClass() != "PCB_VIA"]; vias = {key(t.GetPosition()) for t in tr if t.GetClass() == "PCB_VIA"}
        ends = pads[net]; start = next(q for q in ends if (q[0] == "J1") == (k == 0) and (k == 0 or q[0] != "J3")); area = lambda p: p.GetSize().x * p.GetSize().y / 1e12
        chain.append(("pad", area(start[1])))
        first = min(lines, key=lambda t: min(math.dist(key(t.GetStart()), key(start[1].GetPosition())), math.dist(key(t.GetEnd()), key(start[1].GetPosition()))))
        at = key(start[1].GetPosition()); at = min((key(first.GetStart()), key(first.GetEnd())), key=lambda q: math.dist(q, at)); left = list(lines)
        while left:
            t = min(left, key=lambda t: min(math.dist(key(t.GetStart()), at), math.dist(key(t.GetEnd()), at))); left.remove(t)
            a, c = key(t.GetStart()), key(t.GetEnd()); near, far = (a, c) if math.dist(a, at) <= math.dist(c, at) else (c, a)
            if math.dist(near, at) > 60: raise SystemExit(f"{net}: track chain broken")
            if any(math.dist(near, v) < 2 for v in vias): v = next(v for v in vias if math.dist(near, v) < 2); chain.append(("via", gaps[(net, *v)])); vias.discard(v)
            l, w, n = t.GetLength() / 1e6, t.GetWidth() / 1e6, b.GetLayerName(t.GetLayer())
            if chain[-1][0] == "line" and chain[-1][2:] == (w, n): chain[-1] = ("line", chain[-1][1] + l, w, n)
            else: chain.append(("line", l, w, n))
            at = far
        chain += [("via", gaps[(net, *v)]) for v in vias]
        end = next(q for q in ends if q[1] is not start[1] and q[0] != start[0]); chain.append(("pad", area(end[1])))
    return chain

def main(path):
    import pcbnew
    b = pcbnew.LoadBoard(path); f = np.arange(0.05e9, 10.0001e9, 0.05e9); at = lambda g: int(round(g / 0.05e9)) - 1
    lanes = [(f"TX{i}", [f"/HOST_TX{i}_P", f"/MXM_PEX_TX{i}"]) for i in range(8)] + [(f"RX{i}", [f"/HOST_RX{i}_P", f"/MXM_PEX_RX{i}"]) for i in range(8)]
    res = {}; gaps = openings(b, pcbnew); print(f"via openings on the inner layers: mean {np.mean(list(gaps.values())):.2f} mm, smallest {min(gaps.values()):.2f} mm")
    for name, nets in lanes:
        ch = walk(b, nets, pcbnew, gaps)
        if name in ("TX0", "RX0"): print(name, "chain:", " ".join(f"{x[1]:.1f}mm/{x[3]}" if x[0] == "line" else "VIA" if x[0] == "via" else f"pad{x[1]:.2f}" for x in ch))
        for case, p in CASES.items():
            s21, s11 = s_params(cascade(f, ch, case)); res[name, case] = (-20 * np.log10(abs(s21)), 20 * np.log10(abs(s11)))
    print("\nAdapter board loss, dB (contacts not included)       largest reflection")
    print("lane   " + "".join(f"{c+' 4G / 8G':>19}" for c in CASES) + "    expected, up to 4G / 8G")
    for name, _ in lanes:
        r = res[name, "expected"][1]
        print(f"{name:6}" + "".join(f"{res[name, c][0][at(4e9)]:11.1f} /{res[name, c][0][at(8e9)]:5.1f}" for c in CASES) + f"{r[:at(4e9)+1].max():16.0f} / {r[:at(8e9)+1].max():.0f} dB")
    print("\nLeft for the laptop's mainboard after chip package, card, contacts and the worst lane of this adapter:")
    for gen, fr, total, pkg, card in (("PCIe 3.0", 4e9, 22, 3.5, 6.5), ("PCIe 4.0", 8e9, 28, 5.0, 8.0)):
        for c, p in CASES.items():
            w = max(res[n, c][0][at(fr)] for n, _ in lanes); con = p[3] * fr / 8e9
            print(f"   {gen} {c:9} {total} - {pkg} - {card} - {con:.1f} - {w:.1f} = {total - pkg - card - con - w:5.1f} dB")
    # gaps between neighbouring pairs on the same layer
    near = {}; pair = lambda n: n.replace("_P", "").replace("_N", "").replace("#", "")
    T = [t for t in b.GetTracks() if t.GetClass() != "PCB_VIA" and t.GetNetname().startswith(("/HOST_", "/MXM_PEX_TX", "/MXM_PEX_RX"))]
    q = {}
    for t in T:
        a, c = t.GetStart(), t.GetEnd(); m = max(1, int(t.GetLength() / 0.5e6)); x = np.linspace(0, 1, m + 1)
        q.setdefault((t.GetLayer(), pair(t.GetNetname())), []).append(np.c_[a.x + x * (c.x - a.x), a.y + x * (c.y - a.y), np.full(m + 1, t.GetWidth() / 2)] / 1e6)
    q = {k: np.vstack(v) for k, v in q.items()}
    print("\nGap between pairs (edge to edge), length running closer than 0.3 mm (3x the dielectric height):")
    for (l, n), a in sorted(q.items()):
        for (l2, n2), c in q.items():
            if l2 == l and n < n2:
                d = np.sqrt(((a[:, None, :2] - c[None, :, :2]) ** 2).sum(2)) - a[:, None, 2] - c[None, :, 2]; g = d.min(1)
                if (g < 0.3).sum() > 4: near.setdefault(b.GetLayerName(l), []).append((round((g < 0.3).sum() * 0.25), n, n2, round(g.min(), 2)))
    for l, v in near.items(): print(f"   {l}: {len(v)} neighbours, up to ~{max(v)[0]} mm; tightest {min(x[3] for x in v)} mm")
    if not near: print("   none")
if __name__ == "__main__": main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(os.path.dirname(os.path.abspath(__file__)), "fw16_mxm_adapter.kicad_pcb"))
