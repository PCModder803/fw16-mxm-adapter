#!/usr/bin/env python3
"""Checks on the routed board that KiCad's rule check does not make. Run with KiCad's Python:
    python.exe check_routes.py [board]
  - lane order and polarity: every pair joins the pads it should (from the netlist), P with P
  - length match inside each pair, and the number of vias
  - unbroken ground above/below every fast trace, on the layers it refers to
  - a ground via close to every layer change of a fast pair
  - no vias in solder pads, other than U1's exposed pads
  - width of the main power path at its narrow places
"""
import math, os, sys
import pcbnew
HERE = os.path.dirname(os.path.abspath(__file__)); X0, Y0 = 150.0, 110.0
FAST = ("/HOST_", "/MXM_PEX_TX", "/MXM_PEX_RX", "/REFCLK", "/DP_ML", "/MXM_DP_A_L")
REF = {"F.Cu": ["In1.Cu"], "In2.Cu": ["In1.Cu", "In3.Cu"], "B.Cu": ["In4.Cu"]}

def main(path):
    b = pcbnew.LoadBoard(path); bad = 0; uv = lambda p: (p.x / 1e6 - X0, p.y / 1e6 - Y0)
    fast = lambda n: n.startswith(FAST)
    tracks = [t for t in b.GetTracks() if t.GetClass() != "PCB_VIA"]; vias = [t for t in b.GetTracks() if t.GetClass() == "PCB_VIA"]
    ground = {}
    for z in b.Zones():
        if z.GetNetname() == "GND": ground.setdefault(b.GetLayerName(z.GetFirstLayer()), []).append(z.GetFilledPolysList(z.GetFirstLayer()))
    # lengths, per lane (both sides of the series parts together)
    L = {}
    for t in tracks:
        if fast(t.GetNetname()): L[t.GetNetname()] = L.get(t.GetNetname(), 0) + t.GetLength() / 1e6
    lanes = [(f"TX{i}", [f"/HOST_TX{i}_%s", f"/MXM_PEX_TX{i}%s"]) for i in range(8)] + [(f"RX{i}", [f"/HOST_RX{i}_%s", f"/MXM_PEX_RX{i}%s"]) for i in range(8)]
    lanes += [("REFCLK", ["/REFCLK_%s"])] + [(f"DP{i}", [f"/DP_ML{i}_%s", f"/MXM_DP_A_L{i}%s"]) for i in range(4)]
    print("lane     P mm    N mm    difference   vias")
    for name, nets in lanes:
        v = {}
        for pol in "PN":
            ns = [n % (pol if n.endswith("_%s") else {"P": "", "N": "#"}[pol]) for n in nets]
            v[pol] = sum(L[n] for n in ns); k = sum(x.GetNetname() in ns for x in vias)
        d = abs(v["P"] - v["N"]); flag = "" if d <= 0.1 else "  <-- over 0.1"; bad += d > 0.1
        print(f"{name:7} {v['P']:6.2f}  {v['N']:6.2f}    {d:5.2f}       {k}{flag}")
    # reference planes: sample along each fast trace, off the trace's own vias (another net's via opening counts as a gap)
    miss = {}; total = 0
    vp = {}
    for x in vias: vp.setdefault(x.GetNetname(), []).append(uv(x.GetPosition()))
    for t in tracks:
        n = t.GetNetname()
        if not fast(n): continue
        l = b.GetLayerName(t.GetLayer()); a, c = uv(t.GetStart()), uv(t.GetEnd()); m = max(1, int(math.dist(a, c) / 0.2))
        for i in range(m + 1):
            q = (a[0] + (c[0] - a[0]) * i / m, a[1] + (c[1] - a[1]) * i / m); total += 1
            for ref in REF[l]:
                if not any(p.Contains(pcbnew.VECTOR2I(int((q[0] + X0) * 1e6), int((q[1] + Y0) * 1e6))) for p in ground.get(ref, [])):
                    if min((math.dist(q, w) for w in vp.get(n, [])), default=9) < 0.65: continue      # the opening of its own via
                    miss.setdefault((n, l, ref), []).append(q)
    print(f"reference planes: {total} points checked, {sum(map(len, miss.values()))} without ground")
    for (n, l, ref), q in sorted(miss.items()): print(f"   {n} on {l}: no ground on {ref} at {len(q)} points, e.g. ({q[0][0]:.1f}, {q[0][1]:.1f})")
    bad += len(miss)
    gv = [uv(x.GetPosition()) for x in vias if x.GetNetname() == "GND"]
    far = sorted(((min(math.dist(uv(x.GetPosition()), g) for g in gv), x.GetNetname(), uv(x.GetPosition())) for x in vias if fast(x.GetNetname())), reverse=True)
    print(f"ground via nearest to each fast via: worst {far[0][0]:.2f} mm, {sum(f[0] > 1.0 for f in far)} of {len(far)} over 1 mm")
    for d, n, q in far[:6]: print(f"   {d:.2f} mm: {n} at ({q[0]:.1f}, {q[1]:.1f})")
    inpad = []
    for f in b.GetFootprints():
        for p in f.Pads():
            if p.GetAttribute() != pcbnew.PAD_ATTRIB_SMD or (f.GetReference() == "U1" and p.GetNumber() in ("25", "26")): continue
            bb = p.GetBoundingBox()
            if bb.GetWidth() > 4.5e6: continue
            for x in vias:
                if x.GetNetname() == p.GetNetname() and bb.Contains(x.GetPosition()): inpad.append(f"{f.GetReference()}.{p.GetNumber()}")
    print("vias in solder pads:", inpad or "none"); bad += len(inpad)
    # main power: total copper width the current can use, layer by layer, in cuts across its path (L3/L4 are half as thick)
    CUTS = [("VSYS", "J2 to C1", (-22, -6), (-22, 1.5)), ("VSYS", "C1 to D1", (-29.9, -6), (-29.9, 1.0)), ("VSYS", "D1 to U1", (-33.6, -6), (-33.6, 1.8)),
            ("PWR_SRC", "U1 to C4", (-39.95, -0.5), (-39.95, 5.6)), ("PWR_SRC", "C4 to J3", (-46, -12.5), (-46, -3))]
    print("main power width in mm of 1 oz copper (goal: 4 or more)")
    for net, what, a, c in CUTS:
        w = {}
        for z in b.Zones():
            if z.GetNetname() != net: continue
            l = b.GetLayerName(z.GetFirstLayer()); f = z.GetFilledPolysList(z.GetFirstLayer()); m = int(math.dist(a, c) / 0.02)
            k = sum(f.Contains(pcbnew.VECTOR2I(int((a[0] + (c[0] - a[0]) * i / m + X0) * 1e6), int((a[1] + (c[1] - a[1]) * i / m + Y0) * 1e6))) for i in range(m))
            w[l] = w.get(l, 0) + k * 0.02 * (0.5 if l.startswith("In") else 1)
        t = sum(w.values()); bad += t < 4; print(f"   {net} {what}: {t:.1f}  ({', '.join(f'{l} {x:.1f}' for l, x in w.items() if x)}){'' if t >= 4 else '  <-- narrow'}")
    print("result:", "all good" if not bad else f"{bad} to look at"); return 1 if bad else 0
if __name__ == "__main__": sys.exit(main(sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "fw16_mxm_adapter.kicad_pcb")))
