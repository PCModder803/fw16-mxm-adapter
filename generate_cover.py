#!/usr/bin/env python3
"""Generate the printed top cover MOCKUP (not for print yet) from Framework's graphics-module model.

It takes the stock top cover (IFGP6_DIS_FRAME_TOP_A) out of FW_GRAPHICS_MODULE_REF_00-1.stp and
- lengthens it 3.7 mm at the rear, to match the printed bottom frame (generate_frame.py);
- raises the roof between the two hinge cutouts, so the inside is flat at h 15.3 (stock: 10.3 to 10.8);
- opens the front wall over the card and the socket, where it hung down to h 9.2;
- moves the two screw ears to the frame's new boss positions.
Then it checks the result against the printed frame, the kept shell parts, the board, the socket and the
card, and writes STEP and STL files. Setup, input file, coordinates and licence are as in
generate_frame.py, which has to be run first (the check uses the frame it writes).
"""
import os, sys
from OCP.BRepFilletAPI import BRepFilletAPI_MakeFillet
from OCP.BRepAdaptor import BRepAdaptor_Curve
from OCP.STEPControl import STEPControl_Reader
from OCP.TopAbs import TopAbs_EDGE
from OCP.TopExp import TopExp_Explorer
from generate_frame import (L, W, DX, DY, DZ, STEP_IN, OUT_DIR, TopoDS, box, cyl, cut, fuse, common, volume,
                            bbox, solids, load_parts, stretch, keepouts, check, write)

COVER_PART = "IFGP6_DIS_FRAME_TOP_A"
KEPT_PARTS = ["IFGP6_DIS_SUPP_FRAME_L", "IFGP6_DIS_SUPP_FRAME_R", "IFGP6_DIS_FRAME_BTM_R", "IFGP6_MXM_BOX_AL"]

# ------------------------------------------------------------------ dimensions
# Stock, from the model: roof h 10.3..11.61 over v -90.7..-70.8; front wall v -70.77..-69.33, h 9.16..15.51,
# between the hinge cutouts; its tabs h 14.63..15.48, reaching forward to v -68.1; end wings up to h 16.71.
CEILING, ROOF_TOP = 15.3, 16.7              # 1.4 mm roof; the top is level with the stock end wings
RAISED_U = (-122.3, 107.8)                  # from hinge cutout to hinge cutout, as the stock front wall
REAR_FACE, ROOF_FRONT = -94.3, -71.0        # the roof stops short of what rests on the front wall (h 15.51)
WALL = 1.5
LEDGE_FRONT = -90.9                         # strip of stock roof kept along the rear: it carries the clips
LIP_REAR, LIP_BOTTOM = -72.2, 14.6          # lip joining the roof to the front wall, as low as the stock tabs
OPENING_U = (-62.5, 51.5)                   # front wall removed up to the lip: socket, card and cooler
FRONT_WALL = (-70.77, -69.33)
EAR_R, EAR_HOLE_R, EAR_H = 3.4, 1.25, (5.02, 6.3)       # as stock (r 3.35, hole dia 2.5, h 5.0..6.26)

def rounded_block(u0, v0, h0, u1, v1, h1, r_corner, r_top):
    """A block with its rear vertical edges and its rear and side top edges rounded."""
    b = box(u0, v0, h0, u1, v1, h1)
    def fillet(shape, r, pick):
        f, ex, seen = BRepFilletAPI_MakeFillet(shape), TopExp_Explorer(shape, TopAbs_EDGE), []
        while ex.More():                                             # every edge comes up once per face
            e = TopoDS.Edge(ex.Current()); ex.Next()
            if any(e.IsSame(x) for x in seen): continue
            seen.append(e); c = BRepAdaptor_Curve(e)
            p, q = c.Value(c.FirstParameter()), c.Value(c.LastParameter())
            if pick([(a.X() - DX, a.Z() - DZ, a.Y() - DY) for a in (p, q)]): f.Add(r, e)
        return f.Shape()
    b = fillet(b, r_corner, lambda e: all(abs(v - v0) < 1e-6 for _, v, _ in e) and abs(e[0][2] - e[1][2]) > 1)
    return fillet(b, r_top, lambda e: all(abs(h - h1) < 1e-6 for *_, h in e) and not all(abs(v - v1) < 1e-6 for _, v, _ in e))

def modify(cover):
    u0, u1 = RAISED_U
    # 1. Lengthen at the rear, at the same plane and by the same amount as the frame.
    cover = stretch(cover, L.REAR_STRETCH_AT, L.REAR_STRETCH)
    # 2. Raise the roof: take the stock roof out, except the strip that carries the rear clips, and put a
    #    hollow block over it.
    cover = cut(cover, box(u0 + WALL, LEDGE_FRONT, 9.0, u1 - WALL, FRONT_WALL[0] - 0.05, 12.5))
    block = rounded_block(u0, REAR_FACE, 11.0, u1, ROOF_FRONT, ROOF_TOP, 3.0, 1.0)
    block = cut(block, box(u0 + WALL, REAR_FACE + WALL, 10.0, u1 - WALL, ROOF_FRONT + 1.0, CEILING))
    cover = fuse(cover, block)
    cover = fuse(cover, box(u0 + 0.5, LIP_REAR, LIP_BOTTOM, u1 - 0.5, FRONT_WALL[0] + 0.7, 15.45))
    # 3. Open the front wall over the socket and the card, and take the stock screw ears off.
    cover = cut(cover, box(OPENING_U[0], -72.0, 4.0, OPENING_U[1], -60.0, LIP_BOTTOM))
    cover = cut(cover, box(-66.5, -72.0, 4.0, OPENING_U[0] + 0.1, -60.0, 9.2))
    cover = cut(cover, box(OPENING_U[1] - 0.1, -72.0, 4.0, 54.5, -60.0, 9.2))
    # 4. Screw ears at the frame's new bosses, on legs down from the front wall.
    for u, v in L.COVER_BOSSES:
        ear = fuse(cyl(u, v, *EAR_H, EAR_R), box(u - EAR_R, FRONT_WALL[0], EAR_H[0], u + EAR_R, v, EAR_H[1]))
        ear = fuse(ear, box(u - EAR_R, FRONT_WALL[0], EAR_H[0], u + EAR_R, FRONT_WALL[1], 10.0))
        cover = fuse(cover, cut(ear, cyl(u, v, EAR_H[0] - 1, EAR_H[1] + 1, EAR_HOLE_R)))
    return cover

def read_step(path):
    r = STEPControl_Reader()
    if r.ReadFile(path) != 1: raise SystemExit(f"cannot read {path} (run generate_frame.py first)")
    r.TransferRoots(); return r.OneShape()

def cover_keepouts():
    """What must stay clear of the cover, besides the frame and the kept shell parts."""
    cu0, cv0, cu1, cv1 = L.CARD
    return keepouts()[:3] + [
        ("MXM card and its tallest parts (h 10.3)", box(cu0, cv0, 1.2, cu1, cv1, 10.5)),
        ("cooler space over the card, to h 14.5", box(cu0, cv0, 1.2, cu1, cv1, LIP_BOTTOM - 0.1)),
        ("cooler space under the flat ceiling, to h 15.2",
         box(RAISED_U[0] + WALL + 0.1, LEDGE_FRONT + 0.1, 9.0, RAISED_U[1] - WALL - 0.1, LIP_REAR - 0.1, CEILING - 0.1)),
    ]

def main():
    if not os.path.exists(STEP_IN): raise SystemExit(f"missing {STEP_IN} (get it from FrameworkComputer/ExpansionBay)")
    stock, stock_frame, *kept = load_parts(STEP_IN, [COVER_PART, "IFGP6_DIS_FRAME_BTM"] + KEPT_PARTS)
    frame = read_step(os.path.join(OUT_DIR, "printed_frame_mockup.step"))
    kept = list(zip(KEPT_PARTS, kept))
    print("stock cover on the stock shell (Framework's own overlaps), and against the adapter layout")
    check(stock, [("stock frame", stock_frame)] + kept + cover_keepouts())
    cover = modify(stock)
    print("printed cover mockup on the printed frame, and against the adapter layout")
    check(cover, [("printed frame", frame)])
    bad = check(cover, kept + cover_keepouts())
    (a, b), (c, d), (e, f) = bbox(cover)
    print(f"cover: {len(solids(cover))} solid(s), {volume(cover) / 1000:.1f} cm3, "
          f"u {a:.1f}..{b:.1f}, v {c:.1f}..{d:.1f}, h {e:.1f}..{f:.1f}")
    write(cover, "printed_cover_mockup", "printed_top_cover_mockup")
    print("wrote", os.path.join(OUT_DIR, "printed_cover_mockup.step"), "and .stl")
    return 1 if bad or len(solids(cover)) != 1 else 0

if __name__ == "__main__":
    sys.exit(main())
