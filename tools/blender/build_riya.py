"""Build Riya in Blender (headless) and export assets/built/riya_hq.glb.

    python3 tools/blender/build_riya.py [out.glb]

Riya: 22, a red satin strap dress with a flared skirt, long wavy dark-brown hair with a side-swept fringe,
lashes and red lips, gold hoops, a necklace and a bracelet, red heels.
The shared body, hands, face (shape keys) and skeleton come from figure.py.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # noqa: E402
import bmesh  # noqa: E402
from mathutils import Vector  # noqa: E402

import common as C  # noqa: E402
from figure import Figure  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets" / "built" / "riya_hq.glb"

SKIN = (239, 189, 153)
HAIR = (42, 22, 14)
DRESS = (156, 16, 41)
GOLD = (217, 164, 65)

C.reset()
satin = C.knit_normal("satin", rib=12, depth=0.15)
strands = C.knit_normal("strands", rib=90, depth=0.9)
M = dict(
    skin=C.material("Skin", SKIN, 0.5),
    top=C.material("Top", DRESS, 0.32, normal_img=satin, normal_scale=3, strength=0.25),
    hair=C.material("Hair", HAIR, 0.4, normal_img=strands, normal_scale=4, strength=0.9),
    white=C.material("EyeWhite", (250, 250, 248), 0.25),
    iris=C.material("Iris", (78, 46, 26), 0.3),
    pupil=C.material("Pupil", (14, 10, 9), 0.2),
    shine=C.material("Shine", (255, 255, 255), 0.1, emission=(255, 255, 255)),
    mouth=C.material("Mouth", (110, 30, 40), 0.7),
    lip=C.material("Lips", (196, 52, 76), 0.35),
    lash=C.material("Lash", (16, 10, 8), 0.5),
    gold=C.material("Gold", GOLD, 0.25, metal=0.9),
    shoe=C.material("Shoe", (170, 18, 40), 0.25),
    sole=C.material("Sole", (40, 20, 22), 0.6),
)

F = Figure(sh=0.165, arm_a=52, upper=0.25, fore=0.225,
           torso=[((0, 0, 0.80), (0.165, 0.118)), ((0, 0, 0.97), (0.122, 0.088)),
                  ((0, 0, 1.06), (0.132, 0.096)), ((0, 0, 1.13), (0.142, 0.112)), ((0, 0, 1.215), (0.138, 0.092))],
           arm=(0.05, 0.042, 0.032), leg=((0.082, 0.08), (0.054, 0.054), (0.038, 0.038)),
           leg_x=(0.088, 0.085, 0.085), hand=0.86, head=(0.9, 0.96, 1.06), jaw=0.3,
           eye=(0.046, 1.522, 0.031), nose=0.016)
body = F.body()
hands = F.hands(M["skin"])


def seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared))
    return (p - (a + ab * t)).length


# body: the dress over the torso (from the neckline down), bare arms, neck and legs
body.data.materials.clear()
body.data.materials.append(M["top"]); body.data.materials.append(M["skin"])
ARMS = [F.arm_pts(s) for s in (1, -1)]
for p in body.data.polygons:
    c = p.center
    on_arm = any(seg_dist(c, sh_, wr_) < 0.075 for sh_, el_, wr_, d_ in ARMS) and abs(c.x) > 0.12
    p.material_index = 0 if (0.62 < c.z < 1.19 and not on_arm) else 1
C.box_uv(body, 0.3)
F.bind_auto(body)


def ring(obj, z, out=0.0, n=48):
    """Points round obj at height z, cast from the axis outward (so the arms are not hit)."""
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        d = Vector((math.sin(a), -math.cos(a), 0))
        ok, loc, nrm, _ = obj.ray_cast(Vector((0, 0, z)), d)
        if not ok or (loc - Vector((0, 0, z))).length > 0.16:      # ran into an arm: stay on the torso
            loc = Vector((math.sin(a) * 0.135, -math.cos(a) * 0.09, z))
        pts.append(loc + d * out)
    return pts


# bust, neckline trim and straps (rigid to the chest)
neck = ring(body, 1.19, out=0.002)
trim = C.tube("trim", neck + [neck[0]], 0.006, seg=8, caps=False)
C.set_mat(trim, M["top"])
straps = []
for s in (1, -1):
    ok, top, _, _ = body.ray_cast(Vector((0.092 * s, 0.0, 2.0)), Vector((0, 0, -1)))
    f = F.surface(body, 0.07 * s, 1.19, out=0.003)
    b = Vector((0.07 * s, -f.y, 1.19))
    st = C.tube("strap", [f, Vector((0.088 * s, f.y * 0.6, 1.235)), top + Vector((0, 0, 0.004)), Vector((0.088 * s, -f.y * 0.6, 1.235)), b], 0.006, seg=8)
    C.set_mat(st, M["top"])
    straps.append(st)
F.bind_rigid(C.join([trim] + straps, "DressTop"), "Spine2")

# the flared skirt, from the waist to just above the knee, with a soft wave at the hem
N, ROWS = 72, 14
prof = [(1.02, 0.132, 0.096), (0.92, 0.152, 0.11), (0.80, 0.19, 0.142), (0.68, 0.225, 0.175), (0.56, 0.255, 0.205)]


def prof_at(z):
    for (z0, a0, b0), (z1, a1, b1) in zip(prof, prof[1:]):
        if z1 <= z <= z0:
            t = (z0 - z) / (z0 - z1)
            return a0 + (a1 - a0) * t, b0 + (b1 - b0) * t
    return prof[-1][1:]


bm = bmesh.new()
rows = []
for j in range(ROWS + 1):
    t = j / ROWS
    z = prof[0][0] + (prof[-1][0] - prof[0][0]) * t
    rx, ry = prof_at(z)
    row = []
    for i in range(N):
        a = 2 * math.pi * i / N
        w = 1 + 0.05 * math.sin(9 * a) * t * t
        row.append(bm.verts.new((math.sin(a) * rx * w, -math.cos(a) * ry * w, z - 0.012 * math.cos(9 * a) * t * t)))
    rows.append(row)
for j in range(ROWS):
    for i in range(N):
        bm.faces.new((rows[j][i], rows[j][(i + 1) % N], rows[j + 1][(i + 1) % N], rows[j + 1][i]))
skirt = C.mesh_from_bmesh("Skirt", bm)
sol = skirt.modifiers.new("thick", "SOLIDIFY"); sol.thickness = 0.006; sol.offset = 1
C.smooth(skirt, 1)
C.set_mat(skirt, M["top"]); C.box_uv(skirt, 0.3)
band = C.torus("Waist", 0.133, 0.008, loc=(0, 0, 1.02), scale=(1.0, 0.73, 1.0), seg=(56, 10))
C.set_mat(band, M["top"])
F.bind_rigid(band, "Hips")


def skirt_w(co):
    t = max(0.0, min(1.0, (0.95 - co.z) / 0.39))       # waist: the hips; the hem: half with the nearer thigh
    side = "LeftUpLeg" if co.x > 0 else "RightUpLeg"
    front = max(0.0, min(1.0, -co.y / 0.12))          # the front drapes over the thighs (sitting), the back stays
    k = (0.35 + 0.6 * front) * t * min(1.0, abs(co.x) / 0.05)
    return {"Hips": 1 - k, side: k} if k > 0 else {"Hips": 1.0}


F.bind_blend(skirt, skirt_w)

# face
head = F.head(M["skin"], ear=0.9)
F.eyes(M, lashes=M["lash"], iris_r=0.0175)
F.brows(M["hair"], pts=((0.024, 1.561), (0.05, 1.573), (0.076, 1.563)), r=(0.0036, 0.0046, 0.0024))
F.mouth(M["mouth"], lips=M["lip"], width=0.027)

# hair: a cap (lower at the back and sides), long wavy locks down the back, a side-swept fringe
HC = F.HC
cap = C.uv_sphere("HairCap", 0.15, loc=HC + Vector((0, 0.006, 0.012)), scale=(0.95, 1.0, 1.07), seg=48, rings=32)
bm = bmesh.new(); bm.from_mesh(cap.data)
kill = []
for v in bm.verts:
    p = v.co - HC
    front = -p.y / 0.15
    cut = 0.088 if front > 0.45 else (-0.03 if front > -0.1 else -0.12)
    if p.z < cut:
        kill.append(v)
bmesh.ops.delete(bm, geom=kill, context="VERTS")
bm.to_mesh(cap.data); bm.free()
sol = cap.modifiers.new("thick", "SOLIDIFY"); sol.thickness = 0.014
C.smooth(cap, 1)
locks = []
NL = 30
for i in range(NL):
    u = -1 + 2 * i / (NL - 1)                   # -1 right of the face .. 0 the back .. 1 left of the face
    a = u * math.radians(122)                    # angle from the back (+Y)
    sx, sy = math.sin(a), math.cos(a)
    r0 = 0.128
    start = HC + Vector((sx * r0 * 0.95, sy * r0, 0.07 - 0.02 * abs(u)))
    pts, rs = [start], [0.026]
    zs = [1.48, 1.40, 1.32, 1.25, 1.19, 1.14]
    for k, z in enumerate(zs):
        f = (k + 1) / len(zs)
        x = sx * (0.138 - 0.05 * f) * 0.95
        # behind the shoulders and the back; the face-framing ones go back over the collarbone
        y = sy * 0.15 * (1 - f) + (0.135 + 0.02 * math.cos(u * 2)) * f if abs(u) < 0.8 else sy * 0.15 * (1 - f) + 0.11 * f
        wave = 0.012 * math.sin(k * 1.9 + i * 0.7)
        pts.append(Vector((x + wave, y, z - 0.03 * abs(u) * f + 0.004 * math.cos(i * 2.3))))
        rs.append(0.026 - 0.014 * f)
    locks.append(C.tube("lock", pts, [r * 1.25 for r in rs], seg=10))
mass = C.join(locks, "HairMass")              # one smooth volume of hair: voxel remesh, then soften
rm = mass.modifiers.new("remesh", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = 0.006
dec = mass.modifiers.new("dec", "DECIMATE"); dec.ratio = 0.3
C.apply_mods(mass)
C.smooth(mass, 1)
locks = [mass]
for i in range(9):                               # the fringe, swept from a side part toward the right
    u = i / 8
    a = HC + Vector((0.045 - 0.02 * u, -0.06 - 0.04 * u, 0.158 - 0.02 * u))
    b = HC + Vector((0.01 - 0.07 * u, -0.128, 0.13 - 0.03 * u))
    c = HC + Vector((-0.03 - 0.085 * u, -0.128 + 0.04 * u, 0.098 - 0.05 * u))
    lk = C.tube("fringe", [a, b, c], [0.022, 0.016, 0.005], seg=10)
    C.smooth(lk, 1)
    locks.append(lk)
hair = C.join([cap] + locks, "Hair")
C.set_mat(hair, M["hair"]); C.box_uv(hair, 0.2)


def hair_w(co):
    t = max(0.0, min(1.0, (1.42 - co.z) / 0.17))     # the head above the neck, the upper back below
    return {"Head": 1 - t, "Spine2": t} if t > 0 else {"Head": 1.0}


F.bind_blend(hair, hair_w)

# jewellery: hoops, a necklace with a pendant, a bracelet
ex = 0.127 * F.HEADS[0] / 0.93
hoops = [C.torus("hoop", 0.017, 0.0022, loc=(ex * s + 0.004 * s, 0.0, 1.452), rot=(0, math.pi / 2, math.radians(25 * s)), seg=(32, 8))
         for s in (1, -1)]
for h in hoops:
    C.set_mat(h, M["gold"])
F.bind_rigid(C.join(hoops, "Hoops"), "Head")
nk = []
for i in range(17):
    u = -1 + 2 * i / 16
    x, z = u * 0.06, 1.285 - 0.06 * (1 - u * u)
    nk.append(F.surface(body, x, z, out=0.004))
chain = C.tube("chain", nk, 0.0018, seg=6)
pend = C.uv_sphere("pendant", 0.008, loc=nk[8] + Vector((0, -0.003, -0.01)), scale=(1, 0.5, 1.3), seg=16, rings=10)
necklace = C.join([chain, pend], "Necklace")
C.set_mat(necklace, M["gold"])
F.bind_rigid(necklace, "Spine2")
sh_, el_, wr_, d_ = F.arm_pts(1)
br = C.torus("bracelet", 0.036, 0.004, seg=(32, 8))
br.data.transform(Vector((0, 0, 1)).rotation_difference(d_).to_matrix().to_4x4())
br.data.transform(__import__("mathutils").Matrix.Translation(wr_ - d_ * 0.02))
C.set_mat(br, M["gold"])
F.bind_rigid(br, "LeftForeArm")

# red heels: a pump tipped toe-down, and a stiletto
for s, side in ((1, "Left"), (-1, "Right")):
    x = F.LEGX[2] * s
    up_ = C.rounded_box("pump", (0.078, 0.2, 0.05), loc=(0, 0, 0), bevel=0.5, level=2)
    for v in up_.data.vertices:                  # open on top behind the toe box
        pass
    up_.data.transform(__import__("mathutils").Matrix.Rotation(math.radians(14), 4, "X"))
    up_.data.transform(__import__("mathutils").Matrix.Translation((x, -0.055, 0.05)))
    C.set_mat(up_, M["shoe"])
    heel = C.tube("heel", [(x, 0.03, 0.07), (x, 0.036, 0.004)], [0.011, 0.0045], seg=10)
    tip = C.uv_sphere("tip", 0.005, loc=(x, 0.036, 0.004), seg=10, rings=6)
    C.set_mat(heel, M["shoe"]); C.set_mat(tip, M["sole"])
    F.bind_rigid(C.join([up_, heel, tip], "Shoe" + side[0]), side + "Foot")

F.rig()
F.finish(OUT)
