"""Build our own motorbike and scooter in Blender (headless) and export assets/built/{bike_hq,scooter_hq}.glb.

    python3 tools/blender/build_vehicles.py

Original designs (no maker's marks). Ground at z=0, front toward -Y, the seat top at 0.84 m (where the stage puts
the rider's hips). The paint is the material "Paint" (the stage recolours it per character), and each wheel is its
own object named Wheel* with its origin on the axle, so it can spin about X.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import common as C  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "assets" / "built"
SEAT = 0.84


def mats(paint):
    tread = C.knit_normal("tread", rib=30, depth=1.2)
    leather = C.knit_normal("leather", rib=90, depth=0.25)
    return dict(
        paint=C.material("Paint", paint, 0.22, metal=0.35),
        black=C.material("Black", (28, 29, 33), 0.55),
        rubber=C.material("Rubber", (24, 24, 26), 0.92, normal_img=tread, normal_scale=4, strength=1.0),
        chrome=C.material("Chrome", (220, 223, 228), 0.12, metal=1.0),
        alloy=C.material("Alloy", (150, 154, 160), 0.3, metal=0.8),
        grey=C.material("Engine", (88, 92, 100), 0.45, metal=0.4),
        seat=C.material("Seat", (34, 30, 28), 0.6, normal_img=leather, normal_scale=8, strength=0.5),
        lamp=C.material("Lamp", (255, 246, 214), 0.1, emission=(255, 240, 200)),
        red=C.material("TailLight", (220, 30, 30), 0.2, emission=(200, 20, 20)),
        amber=C.material("Indicator", (255, 150, 20), 0.2),
        cream=C.material("Cream", (244, 236, 214), 0.5),
        plate=C.material("Plate", (246, 244, 236), 0.5),
    )


def wheel(name, M, R, y, z, width=0.11, spokes=5, wire=False, whitewall=False):
    """Tyre, rim, spokes or wires, hub and brake disc, all built round the axle (origin), the axle along X."""
    parts = []
    t = C.torus("tyre", R - width * 0.45, width * 0.5, rot=(0, math.pi / 2, 0), scale=(1, 1, 1), seg=(64, 18))
    for v in t.data.vertices:                         # a flatter tread than a round torus
        r = math.hypot(v.co.y, v.co.z)
        k = (r - (R - width * 0.45)) / (width * 0.5)
        if k > 0:
            v.co.x *= 1.0 + 0.25 * k
    C.set_mat(t, M["rubber"])
    C.box_uv(t, 0.08)
    parts.append(t)
    if whitewall:
        ww = C.torus("ww", R - width * 0.62, width * 0.16, rot=(0, math.pi / 2, 0), seg=(56, 8))
        ww.data.transform(Matrix.Scale(1.0, 4))
        for v in ww.data.vertices:
            v.co.x *= 2.6
        C.set_mat(ww, M["cream"])
        parts.append(ww)
    rim = C.torus("rim", R - width * 0.95, width * 0.12, rot=(0, math.pi / 2, 0), seg=(56, 10))
    C.set_mat(rim, M["chrome" if wire else "alloy"])
    parts.append(rim)
    hub = C.tube("hub", [(-width * 0.45, 0, 0), (width * 0.45, 0, 0)], R * 0.16, seg=18)
    C.set_mat(hub, M["chrome"])
    parts.append(hub)
    rin = R - width * 0.95
    if wire:
        for i in range(28):
            a = 2 * math.pi * i / 28
            side = 1 if i % 2 else -1
            p0 = Vector((side * width * 0.35, math.cos(a + 0.2) * R * 0.14, math.sin(a + 0.2) * R * 0.14))
            p1 = Vector((0, math.cos(a) * rin, math.sin(a) * rin))
            s = C.tube("spoke", [p0, p1], 0.0028, seg=5, caps=False)
            C.set_mat(s, M["chrome"])
            parts.append(s)
    else:
        for i in range(spokes):
            a = 2 * math.pi * i / spokes
            p0 = Vector((0, math.cos(a) * R * 0.15, math.sin(a) * R * 0.15))
            p1 = Vector((0, math.cos(a + 0.12) * rin * 0.98, math.sin(a + 0.12) * rin * 0.98))
            s = C.tube("spoke", [p0, (p0 + p1) / 2 + Vector((0.008, 0, 0)), p1], [0.02, 0.014, 0.018], seg=10)
            C.set_mat(s, M["alloy"])
            parts.append(s)
    disc = C.tube("disc", [(width * 0.5, 0, 0), (width * 0.53, 0, 0)], R * 0.5, seg=40)
    C.set_mat(disc, M["chrome"])
    parts.append(disc)
    w = C.join(parts, name)
    w.location = (0, y, z)
    return w


def shell(name, profile, width, loc=(0, 0, 0), level=2, taper=None):
    """A smooth body panel: a side profile [(y, z) ...] extruded across X, bevelled and subdivided."""
    bm = bmesh.new()
    n = len(profile)
    L = [bm.verts.new((-width / 2, y, z)) for y, z in profile]
    Rr = [bm.verts.new((width / 2, y, z)) for y, z in profile]
    bm.faces.new(L[::-1])
    bm.faces.new(Rr)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((L[i], L[j], Rr[j], Rr[i]))
    obj = C.mesh_from_bmesh(name, bm)
    if taper:
        for v in obj.data.vertices:
            v.co.x *= taper(v.co.y, v.co.z)
    b = obj.modifiers.new("bev", "BEVEL")
    b.width = width * 0.3
    b.segments = 4
    b.limit_method = "ANGLE"
    C.smooth(obj, level)
    obj.location = loc
    C.activate(obj)
    bpy.ops.object.transform_apply(location=True)
    return obj


def finish(objs, wheels, path):
    body = C.join(objs, "Body")
    for o in bpy.data.objects:
        if o.type == "MESH":
            for p in o.data.polygons:
                p.use_smooth = True
    zs = [(o.matrix_world @ v.co) for o in bpy.data.objects if o.type == "MESH" for v in o.data.vertices]
    print(path.name, "length", round(max(v.y for v in zs) - min(v.y for v in zs), 3),
          "height", round(max(v.z for v in zs), 3))
    path.parent.mkdir(parents=True, exist_ok=True)
    C.export_glb(path)
    print("wrote", path, path.stat().st_size // 1024, "KB")


# ---------------------------------------------------------------- the motorbike: a 150cc street commuter
def build_bike():
    C.reset()
    M = mats((192, 57, 43))
    R, AXZ = 0.31, 0.31
    FY, RY = -0.68, 0.66                               # front and rear axles
    wf = wheel("WheelFront", M, R, FY, AXZ)
    wr = wheel("WheelRear", M, R, RY, AXZ, width=0.13)
    o = []
    # tank: a rounded teardrop with knee dents
    tank = C.uv_sphere("tank", 1.0, seg=48, rings=24)
    for v in tank.data.vertices:
        y, z = v.co.y, v.co.z
        v.co = Vector((v.co.x * 0.17 * (1 - 0.18 * max(0, y)), y * 0.26, z * 0.13 + 0.03 * (y + 1) ** 2 * 0.3))
        if v.co.z < -0.02 and abs(v.co.x) > 0.1:
            v.co.x *= 0.86                             # knee recesses
    tank.location = (0, -0.3, 0.93)
    C.activate(tank); bpy.ops.object.transform_apply(location=True)
    C.set_mat(tank, M["paint"]); o.append(tank)
    cap = C.tube("cap", [(0, -0.33, 1.05), (0, -0.33, 1.07)], 0.03, seg=20); C.set_mat(cap, M["chrome"]); o.append(cap)
    # seat with a raised pillion step
    seat = shell("seat", [(-0.12, SEAT - 0.06), (-0.12, SEAT - 0.01), (0.05, SEAT), (0.28, SEAT + 0.005), (0.36, SEAT + 0.04),
                          (0.62, SEAT + 0.045), (0.7, SEAT + 0.02), (0.7, SEAT - 0.06)], 0.27, level=2,
                 taper=lambda y, z: 0.82 if y < -0.05 else 1.0)
    C.set_mat(seat, M["seat"]); C.box_uv(seat, 0.1); o.append(seat)
    # side panels and tail
    side = shell("side", [(-0.02, SEAT - 0.06), (0.62, SEAT - 0.06), (0.78, SEAT - 0.02), (0.8, SEAT - 0.1), (0.55, SEAT - 0.24),
                          (0.15, SEAT - 0.28), (-0.02, SEAT - 0.2)], 0.25, level=2)
    C.set_mat(side, M["paint"]); o.append(side)
    tl = C.rounded_box("tail", (0.14, 0.03, 0.045), loc=(0, 0.8, SEAT - 0.05), bevel=0.4); C.set_mat(tl, M["red"]); o.append(tl)
    for s in (1, -1):
        ind = C.uv_sphere("ind", 0.022, loc=(0.12 * s, 0.82, SEAT - 0.1), scale=(1, 1.4, 1)); C.set_mat(ind, M["amber"]); o.append(ind)
        ind2 = C.uv_sphere("ind", 0.022, loc=(0.16 * s, -0.58, 0.98), scale=(1, 1.4, 1)); C.set_mat(ind2, M["amber"]); o.append(ind2)
    plate = C.rounded_box("plate", (0.2, 0.01, 0.11), loc=(0, 0.86, SEAT - 0.2), bevel=0.2, level=1); C.set_mat(plate, M["plate"]); o.append(plate)
    # rear fender
    rf = C.torus("rfender", R + 0.04, 0.035, rot=(0, math.pi / 2, 0), scale=(1, 1, 1), seg=(48, 10))
    bm = bmesh.new(); bm.from_mesh(rf.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not (v.co.z > -0.05 and v.co.y > -0.15)], context="VERTS")
    bm.to_mesh(rf.data); bm.free()
    for v in rf.data.vertices:
        v.co.x *= 3.0
    rf.location = (0, RY, AXZ); C.activate(rf); bpy.ops.object.transform_apply(location=True)
    C.set_mat(rf, M["black"]); o.append(rf)
    # front fender
    ff = C.torus("ffender", R + 0.035, 0.03, rot=(0, math.pi / 2, 0), seg=(48, 10))
    bm = bmesh.new(); bm.from_mesh(ff.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not (v.co.z > 0.02 and -0.25 < v.co.y < 0.2)], context="VERTS")
    bm.to_mesh(ff.data); bm.free()
    for v in ff.data.vertices:
        v.co.x *= 2.6
    ff.location = (0, FY, AXZ); C.activate(ff); bpy.ops.object.transform_apply(location=True)
    C.set_mat(ff, M["paint"]); o.append(ff)
    # engine: block, finned cylinder, covers
    eng = C.rounded_box("engine", (0.24, 0.34, 0.24), loc=(0, -0.08, 0.42), bevel=0.25); C.set_mat(eng, M["grey"]); o.append(eng)
    for i in range(6):
        fin = C.rounded_box("fin", (0.26 - 0.006 * i, 0.16, 0.012), loc=(0, -0.24, 0.52 + i * 0.032), bevel=0.4, level=1)
        fin.rotation_euler = (0.35, 0, 0); C.activate(fin); bpy.ops.object.transform_apply(rotation=True)
        C.set_mat(fin, M["alloy"]); o.append(fin)
    for s in (1, -1):
        cov = C.tube("cover", [(0.12 * s, -0.05, 0.4), (0.15 * s, -0.05, 0.4)], 0.1, seg=32); C.set_mat(cov, M["chrome"]); o.append(cov)
    # exhaust
    ex = C.tube("exhaust", [(0.06, -0.33, 0.5), (0.1, -0.38, 0.33), (0.14, -0.2, 0.22), (0.17, 0.2, 0.24), (0.19, 0.45, 0.34)], 0.025, seg=14)
    C.set_mat(ex, M["chrome"]); o.append(ex)
    muf = C.tube("muffler", [(0.19, 0.3, 0.3), (0.2, 0.62, 0.43), (0.2, 0.66, 0.445)], [0.05, 0.05, 0.035], seg=24)
    C.set_mat(muf, M["chrome"]); o.append(muf)
    # frame, swingarm, shocks
    for pts, r in (([(0, -0.5, 0.98), (0, -0.25, 0.86), (0, 0.05, 0.62), (0, 0.1, 0.4)], 0.028),
                   ([(0, -0.5, 0.95), (0, -0.4, 0.55), (0, -0.25, 0.32)], 0.03)):
        f = C.tube("frame", pts, r, seg=12); C.set_mat(f, M["black"]); o.append(f)
    for s in (1, -1):
        sa = C.tube("swing", [(0.1 * s, 0.08, 0.38), (0.1 * s, RY, AXZ)], 0.022, seg=12); C.set_mat(sa, M["black"]); o.append(sa)
        sh = C.tube("shock", [(0.12 * s, RY - 0.08, AXZ + 0.04), (0.12 * s, 0.5, SEAT - 0.08)], 0.02, seg=10); C.set_mat(sh, M["chrome"]); o.append(sh)
        spr = C.tube("spring", [(0.12 * s, RY - 0.075, AXZ + 0.12), (0.12 * s, 0.52, SEAT - 0.16)], 0.032, seg=12); C.set_mat(spr, M["paint"]); o.append(spr)
        # forks
        fk = C.tube("fork", [(0.085 * s, FY, AXZ), (0.085 * s, -0.53, 0.97)], [0.03, 0.026], seg=14); C.set_mat(fk, M["chrome"]); o.append(fk)
        boot = C.tube("boot", [(0.085 * s, FY + 0.02, AXZ + 0.06), (0.085 * s, FY + 0.06, AXZ + 0.3)], 0.034, seg=14); C.set_mat(boot, M["black"]); o.append(boot)
        peg = C.tube("peg", [(0.12 * s, -0.02, 0.36), (0.22 * s, -0.02, 0.36)], 0.016, seg=10); C.set_mat(peg, M["rubber"]); o.append(peg)
        ppeg = C.tube("ppeg", [(0.12 * s, 0.42, 0.42), (0.2 * s, 0.42, 0.42)], 0.012, seg=10); C.set_mat(ppeg, M["chrome"]); o.append(ppeg)
    clamp = C.rounded_box("clamp", (0.24, 0.07, 0.05), loc=(0, -0.53, 0.98), bevel=0.3); C.set_mat(clamp, M["black"]); o.append(clamp)
    # headlight with a chrome bezel, speedo
    hl = C.uv_sphere("hlamp", 0.1, loc=(0, -0.62, 0.9), scale=(1, 0.75, 1)); C.set_mat(hl, M["black"]); o.append(hl)
    bez = C.torus("bezel", 0.088, 0.012, loc=(0, -0.69, 0.9), rot=(math.pi / 2, 0, 0)); C.set_mat(bez, M["chrome"]); o.append(bez)
    lens = C.uv_sphere("lens", 0.085, loc=(0, -0.682, 0.9), scale=(1, 0.25, 1)); C.set_mat(lens, M["lamp"]); o.append(lens)
    sp = C.tube("speedo", [(0, -0.5, 1.03), (0, -0.53, 1.07)], 0.045, seg=24); C.set_mat(sp, M["black"]); o.append(sp)
    # handlebar: risers, a swept bar, grips, levers, mirrors
    bar = C.tube("bar", [(-0.36, -0.42, 1.14), (-0.22, -0.47, 1.12), (0, -0.5, 1.07), (0.22, -0.47, 1.12), (0.36, -0.42, 1.14)], 0.012, seg=10)
    C.set_mat(bar, M["chrome"]); o.append(bar)
    for s in (1, -1):
        g = C.tube("grip", [(0.27 * s, -0.445, 1.13), (0.39 * s, -0.41, 1.145)], 0.02, seg=14); C.set_mat(g, M["rubber"]); o.append(g)
        lv = C.tube("lever", [(0.23 * s, -0.47, 1.13), (0.34 * s, -0.5, 1.12)], 0.006, seg=6); C.set_mat(lv, M["black"]); o.append(lv)
        ms = C.tube("mstem", [(0.24 * s, -0.46, 1.13), (0.3 * s, -0.44, 1.3)], 0.006, seg=6); C.set_mat(ms, M["chrome"]); o.append(ms)
        mr = C.uv_sphere("mirror", 0.05, loc=(0.31 * s, -0.44, 1.32), scale=(1.3, 0.3, 0.9)); C.set_mat(mr, M["black"]); o.append(mr)
    finish(o, (wf, wr), OUT / "bike_hq.glb")


# ---------------------------------------------------------------- the scooter: a rounded retro step-through
def build_scooter():
    C.reset()
    M = mats((240, 143, 177))
    R, AXZ = 0.2, 0.2
    FY, RY = -0.62, 0.6
    wf = wheel("WheelFront", M, R, FY, AXZ, width=0.09, spokes=4, whitewall=True)
    wr = wheel("WheelRear", M, R, RY, AXZ, width=0.1, spokes=4, whitewall=True)
    o = []
    # the rear body: a big rounded cowl over the engine
    cowl = C.uv_sphere("cowl", 1.0, seg=56, rings=28)
    for v in cowl.data.vertices:
        x, y, z = v.co
        v.co = Vector((x * 0.22 * (1 + 0.15 * z), y * 0.44, z * 0.3))
        if v.co.z < -0.16:
            v.co.z = -0.16 + (v.co.z + 0.16) * 0.3
    cowl.location = (0, 0.4, SEAT - 0.25)
    C.activate(cowl); bpy.ops.object.transform_apply(location=True)
    C.set_mat(cowl, M["paint"]); o.append(cowl)
    for s in (1, -1):                                   # louvres on the side covers
        for i in range(4):
            lv = C.rounded_box("louvre", (0.008, 0.12, 0.01), loc=(0.228 * s, 0.4, SEAT - 0.3 + i * 0.03), bevel=0.4, level=1)
            C.set_mat(lv, M["chrome"]); o.append(lv)
        trim = C.tube("trim", [(0.2 * s, 0.02, SEAT - 0.4), (0.235 * s, 0.45, SEAT - 0.39), (0.17 * s, 0.8, SEAT - 0.33)], 0.006, seg=6)
        C.set_mat(trim, M["chrome"]); o.append(trim)
    # floorboard with rubber strips
    floor = C.rounded_box("floor", (0.3, 0.62, 0.05), loc=(0, -0.12, 0.27), bevel=0.3); C.set_mat(floor, M["paint"]); o.append(floor)
    for i in range(5):
        st = C.rounded_box("strip", (0.24, 0.012, 0.008), loc=(0, -0.38 + i * 0.1, 0.298), bevel=0.4, level=1); C.set_mat(st, M["rubber"]); o.append(st)
    # the front apron: a curved shield rising to the headset
    apron = shell("apron", [(-0.62, 0.28), (-0.6, 0.6), (-0.54, 0.95), (-0.5, 1.02), (-0.44, 1.0), (-0.48, 0.8), (-0.52, 0.5), (-0.5, 0.28)],
                  0.42, level=2, taper=lambda y, z: 0.55 + 0.45 * (1 - (z - 0.28) / 0.8) if z > 0.28 else 1.0)
    C.set_mat(apron, M["paint"]); o.append(apron)
    inner = shell("legshield", [(-0.48, 0.3), (-0.45, 0.7), (-0.42, 0.9), (-0.4, 0.86), (-0.43, 0.6), (-0.44, 0.3)], 0.36, level=2,
                  taper=lambda y, z: 0.6 + 0.4 * (1 - (z - 0.3) / 0.6) if z > 0.3 else 1.0)
    C.set_mat(inner, M["cream"]); o.append(inner)
    horn = C.rounded_box("horn", (0.09, 0.02, 0.06), loc=(0, -0.64, 0.82), bevel=0.4); C.set_mat(horn, M["chrome"]); o.append(horn)
    # front fender (mudguard) and the fork
    ff = C.uv_sphere("ffender", 1.0, seg=40, rings=20)
    bm = bmesh.new(); bm.from_mesh(ff.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -0.05], context="VERTS")
    bm.to_mesh(ff.data); bm.free()
    for v in ff.data.vertices:
        v.co = Vector((v.co.x * 0.11, v.co.y * 0.26, v.co.z * 0.22))
    sol = ff.modifiers.new("t", "SOLIDIFY"); sol.thickness = 0.012
    C.apply_mods(ff)
    ff.location = (0, FY, AXZ + 0.02); C.activate(ff); bpy.ops.object.transform_apply(location=True)
    C.set_mat(ff, M["paint"]); o.append(ff)
    fk = C.tube("fork", [(0.07, FY, AXZ), (0.06, -0.58, 0.62), (0, -0.54, 0.98)], 0.022, seg=12); C.set_mat(fk, M["black"]); o.append(fk)
    # seat: a long padded saddle on a cream base, a chrome rack behind
    seat = shell("seat", [(-0.12, SEAT - 0.05), (-0.1, SEAT - 0.005), (0.1, SEAT + 0.012), (0.45, SEAT + 0.015), (0.58, SEAT), (0.6, SEAT - 0.05)],
                 0.27, level=2)
    C.set_mat(seat, M["seat"]); C.box_uv(seat, 0.1); o.append(seat)
    band = C.rounded_box("band", (0.28, 0.7, 0.025), loc=(0, 0.24, SEAT - 0.055), bevel=0.4); C.set_mat(band, M["cream"]); o.append(band)
    rack = C.tube("rack", [(-0.12, 0.62, SEAT - 0.03), (-0.12, 0.8, SEAT - 0.03), (0.12, 0.8, SEAT - 0.03), (0.12, 0.62, SEAT - 0.03)], 0.008, seg=6)
    C.set_mat(rack, M["chrome"]); o.append(rack)
    tl = C.uv_sphere("tail", 0.035, loc=(0, 0.83, SEAT - 0.16), scale=(1.4, 0.6, 1)); C.set_mat(tl, M["red"]); o.append(tl)
    plate = C.rounded_box("plate", (0.16, 0.01, 0.09), loc=(0, 0.84, SEAT - 0.3), bevel=0.2, level=1); C.set_mat(plate, M["plate"]); o.append(plate)
    # headset: a rounded cowl round the bars with a chrome-ringed lamp, grips and mirrors
    hs = C.uv_sphere("headset", 1.0, seg=40, rings=20)
    for v in hs.data.vertices:
        v.co = Vector((v.co.x * 0.15, v.co.y * 0.12, v.co.z * 0.085))
    hs.location = (0, -0.5, 1.07); C.activate(hs); bpy.ops.object.transform_apply(location=True)
    C.set_mat(hs, M["paint"]); o.append(hs)
    bez = C.torus("bezel", 0.07, 0.011, loc=(0, -0.615, 1.075), rot=(math.pi / 2, 0, 0)); C.set_mat(bez, M["chrome"]); o.append(bez)
    lens = C.uv_sphere("lens", 0.066, loc=(0, -0.61, 1.075), scale=(1, 0.3, 1)); C.set_mat(lens, M["lamp"]); o.append(lens)
    bar = C.tube("bar", [(-0.36, -0.47, 1.08), (0, -0.5, 1.08), (0.36, -0.47, 1.08)], 0.014, seg=10); C.set_mat(bar, M["paint"]); o.append(bar)
    for s in (1, -1):
        g = C.tube("grip", [(0.27 * s, -0.48, 1.08), (0.39 * s, -0.465, 1.08)], 0.02, seg=14); C.set_mat(g, M["cream"]); o.append(g)
        lv = C.tube("lever", [(0.22 * s, -0.5, 1.085), (0.34 * s, -0.52, 1.075)], 0.006, seg=6); C.set_mat(lv, M["chrome"]); o.append(lv)
        ms = C.tube("mstem", [(0.2 * s, -0.49, 1.1), (0.27 * s, -0.47, 1.3)], 0.006, seg=6); C.set_mat(ms, M["chrome"]); o.append(ms)
        mr = C.uv_sphere("mirror", 0.045, loc=(0.28 * s, -0.47, 1.32), scale=(1.1, 0.3, 1.1)); C.set_mat(mr, M["chrome"]); o.append(mr)
        ind = C.uv_sphere("ind", 0.02, loc=(0.16 * s, -0.6, 1.04), scale=(1, 1.3, 1)); C.set_mat(ind, M["amber"]); o.append(ind)
        peg = C.tube("ppeg", [(0.18 * s, 0.25, 0.33), (0.26 * s, 0.25, 0.33)], 0.012, seg=8); C.set_mat(peg, M["chrome"]); o.append(peg)
    ex = C.tube("exhaust", [(0.12, 0.3, 0.3), (0.15, 0.55, 0.27), (0.15, 0.72, 0.3)], [0.03, 0.04, 0.03], seg=16); C.set_mat(ex, M["chrome"]); o.append(ex)
    finish(o, (wf, wr), OUT / "scooter_hq.glb")


if __name__ == "__main__":
    build_bike()
    build_scooter()
