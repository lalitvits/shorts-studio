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
from mathutils import Matrix, Vector  # noqa: E402

import common as C  # noqa: E402
from figure import Figure, hair_clumps  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets" / "built" / "riya_hq.glb"

SKIN = (239, 189, 153)
HAIR = (42, 22, 14)
DRESS = (156, 16, 41)
GOLD = (217, 164, 65)

C.reset()
satin = C.knit_normal("satin", rib=12, depth=0.15)
M = dict(
    skin=C.material("Skin", SKIN, 0.5),
    top=C.material("Top", DRESS, 0.32, normal_img=satin, normal_scale=3, strength=0.25),
    hair=C.material("Hair", HAIR, 0.38),
    white=C.material("EyeWhite", (250, 250, 248), 0.25),
    iris=C.material("Iris", (78, 46, 26), 0.3),
    pupil=C.material("Pupil", (14, 10, 9), 0.2),
    shine=C.material("Shine", (255, 255, 255), 0.1, emission=(255, 255, 255)),
    mouth=C.material("Mouth", (52, 14, 20), 0.8),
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
# the head: our own, its big forms (brow, cheekbones, jaw line, chin, profile) taken from a reference sculpt
# ("Stylized Female Bust" by Taylor Medve, CC-BY-4.0, kept local in assets/models); its eyes, nose and lips are ours
BUST = ROOT / "assets" / "models" / "stylized_female_bust.glb"


def own_features(c):
    """Where the reference counts less: round the mouth, the nose and the eyes (ours are bigger)."""
    g = math.exp
    mouth = g(-(c.x / 0.04) ** 2 - ((c.z - 1.425) / 0.022) ** 2)
    nose = g(-(c.x / 0.03) ** 2 - ((c.z - 1.485) / 0.035) ** 2)
    eyes = g(-((abs(c.x) - 0.046) / 0.025) ** 2 - ((c.z - 1.522) / 0.02) ** 2)
    return min(1.0, 0.2 * mouth + 0.85 * nose + 0.5 * eyes) * (c.y < -0.04)


head = F.head_like(BUST, M["skin"], amount=0.8, smooth=6, ear=0.9, eye=1.15, keep=own_features,
                   sculpt=dict(jaw=0.42, chin=(0.012, 0.006), flat=0.12, cheekbone=0.005, temple=0.004, muzzle=0.003, cheek=0.002),
                   nose=dict(out=0.012, width=1.0, up=0.004, size=0.9), ref=dict(scale=0.0126))
print("mouth surface y", F.surface(head, 0, 1.428).y, "eyes", F.EYE_X, F.EYE_Z, F.EYE_R, "lobe", F.lobe)
eyes_o, lids_o = F.eyes(M, lashes=M["lash"], iris_r=F.EYE_R * 0.58)


def lid_close(co, deg):
    c = F.eye_centre(1 if co.x > 0 else -1)
    p = co - c
    p = Vector((p.x, p.y / 0.98, p.z))
    p = Matrix.Rotation(math.radians(deg), 3, "X") @ p
    return Vector((p.x, p.y * 0.98, p.z)) + c


C.shape_key(lids_o, "mouthSmile", lambda co: lid_close(co, 17))      # a real smile reaches the eyes
C.shape_key(lids_o, "browAngry", lambda co: lid_close(co, 16))       # a glare
C.shape_key(lids_o, "browSad", lambda co: lid_close(co, 12))         # heavy, tired lids
ex, ez = F.EYE_X, F.EYE_Z
F.brows(M["hair"], pts=((ex - 0.024, ez + 0.036), (ex + 0.002, ez + 0.047), (ex + 0.028, ez + 0.038)), r=(0.0034, 0.0044, 0.0022))
# the sculpted lips, coloured, and made to move: the faces along the lip line are the mouth (dark, a fine line at
# rest); the jaw shape key drops the lower lip and chin so they open into the mouth; the corners smile and frown
MZ, HW = 1.428, 0.034


def line(x):                                                     # the lip line, lifting a little toward the corners
    u = min(1.0, abs(x) / HW)
    return MZ + 0.0025 * u * u


def lip_region(c):
    u = abs(c.x) / HW
    if u >= 1:
        return False
    bell = (1 - u * u) ** 0.55
    top = MZ + 0.0125 * bell + 0.0012 * math.exp(-((u - 0.28) / 0.12) ** 2) - 0.0012 * math.exp(-(u / 0.08) ** 2)
    return MZ - 0.0145 * bell < c.z < top


bm = bmesh.new(); bm.from_mesh(head.data)                     # finer faces round the mouth, for clean lip edges
for _ in range(2):
    fs = [f for f in bm.faces if abs(f.calc_center_median().x) < HW * 1.25 and abs(f.calc_center_median().z - MZ) < 0.022
          and f.calc_center_median().y < -0.07]
    es = list({e for f in fs for e in f.edges})
    bmesh.ops.subdivide_edges(bm, edges=es, cuts=1, use_grid_fill=True, smooth=0.6)
bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4])
bm.to_mesh(head.data); bm.free()
for v in head.data.vertices:                                     # our own lips: a full upper lip with a bow, a rounder lower lip
    c = v.co
    if c.y > -0.06:
        continue
    u = abs(c.x) / (HW * 1.05)
    if u >= 1.15:
        continue
    bell = max(0.0, 1 - u * u) ** 0.7
    up = math.exp(-((c.z - (MZ + 0.0055 * bell + 0.0008)) / 0.0042) ** 2) * (1 + 0.25 * math.exp(-((u - 0.3) / 0.15) ** 2))
    lo = 1.25 * math.exp(-((c.z - (MZ - 0.0068 * bell)) / 0.0052) ** 2)
    c.y -= 0.0032 * bell * (up + lo)
head.data.materials.append(M["lip"]); head.data.materials.append(M["mouth"])
V = head.data.vertices
for v in V:                                                      # a clean lip line: the crease's points onto it
    c = v.co
    if abs(c.x) < HW and c.y < -0.08 and abs(c.z - line(c.x)) < 0.0016:
        c.z = line(c.x) + (0.0003 if c.z >= line(c.x) else -0.0003)
lower = [v.co.z < line(v.co.x) for v in V]
for p in head.data.polygons:
    c = p.center
    if p.normal.y > -0.2 or not lip_region(c):
        continue
    sides = {lower[i] for i in p.vertices}
    p.material_index = 2 if (len(sides) == 2 and abs(c.x) < HW * 0.97) else 1
bm = bmesh.new(); bm.from_mesh(head.data)                     # the lip line opens: a real gap into the mouth
bmesh.ops.delete(bm, geom=[f for f in bm.faces if f.material_index == 2], context="FACES_ONLY")
bm.to_mesh(head.data); bm.free()


def jaw_w(co):
    """How much a point goes with the jaw: all of the lower lip and chin, fading out over the cheeks and the neck."""
    u = abs(co.x) / HW
    soft = 0.0004 if u < 0.92 else 0.0004 + 0.02 * min(1.0, (u - 0.92) / 0.6)
    w = max(0.0, min(1.0, (line(co.x) - co.z) / soft + 0.5))
    w *= max(0.0, min(1.0, (-co.y - 0.02) / 0.04))                     # the front of the face
    w *= max(0.0, min(1.0, (0.085 - abs(co.x)) / 0.035))                # not the ears
    w *= max(0.0, min(1.0, (co.z - 1.31) / 0.04))                       # not the neck
    return w


def near(co, sx=0.045, sz=0.03):
    return math.exp(-(co.x / sx) ** 2 - ((co.z - MZ) / sz) ** 2) * max(0.0, min(1.0, (-co.y - 0.04) / 0.03))


PIV = Vector((0, 0.015, 1.462))


def jaw(co, ang, orig=None):
    w = jaw_w(orig if orig is not None else co)
    if w <= 0:
        return co
    r = Matrix.Rotation(ang * w, 3, "X")
    return PIV + r @ (co - PIV)


def corners(co, up, out, cheek=0.0):
    u = min(1.0, abs(co.x) / HW)
    n = near(co)
    cw = math.exp(-((abs(co.x) - 0.042) / 0.018) ** 2 - ((co.z - (MZ + 0.022)) / 0.016) ** 2) * max(0.0, min(1.0, (-co.y - 0.07) / 0.03))
    return co + Vector((math.copysign(out * u * u * n, co.x), -0.002 * abs(up) / 0.006 * u * u * n - cheek * 0.6 * cw,
                        up * u * u * n + cheek * cw))


def upper_lift(co, d, orig=None):
    o = orig if orig is not None else co
    return co + Vector((0, 0, d * near(co, 0.04, 0.012) * (1 - jaw_w(o)) * (o.z > MZ)))


ORIG = [v.co.copy() for v in head.data.vertices]                 # which lip a point is on: from where it was sculpted
for v in head.data.vertices:                                     # a relaxed mouth at rest (the sculpt smiles a little)
    v.co = corners(v.co.copy(), -0.0028, 0.0)
_idx = iter(())


def by_orig(fn):
    """A shape key function that knows each point's sculpted position (shape_key walks the points in order)."""
    state = {"i": 0}

    def f(co):
        o = ORIG[state["i"]]; state["i"] += 1
        return fn(co, o)
    return f


C.shape_key(head, "mouthOpen", by_orig(lambda co, o: upper_lift(jaw(co, 0.17, o), 0.002, o)))
def smile(co, o):
    """A grin: corners well up, wider and wrapped back round the face, the lips parted on the upper teeth, the
    cheeks bunched up toward the eyes."""
    u = min(1.0, abs(co.x) / HW)
    n = near(co, 0.05, 0.03)
    cw = math.exp(-((abs(co.x) - 0.045) / 0.02) ** 2 - ((co.z - (MZ + 0.024)) / 0.018) ** 2) * max(0.0, min(1.0, (-co.y - 0.07) / 0.03))
    p = jaw(co, 0.06, o)                                                     # lips apart
    p = upper_lift(p, 0.0022, o)
    lift = 0.017 * u ** 1.6 * n
    return p + Vector((math.copysign(0.007 * u * u * n, co.x), 0.005 * u ** 2 * n - 0.004 * cw, lift + 0.007 * cw))


C.shape_key(head, "mouthSmile", by_orig(smile))
C.shape_key(head, "mouthFrown", lambda co: corners(co, -0.017, -0.003))
C.shape_key(head, "mouthO", by_orig(lambda co, o: jaw(co, 0.09, o) + Vector((-0.35 * co.x * near(co), -0.004 * near(co), 0))))
C.shape_key(head, "mouthE", by_orig(lambda co, o: jaw(co, 0.05, o) + Vector((0.2 * co.x * near(co), 0, 0.001 * near(co)))))
# teeth: an upper row fixed behind the upper lip; the lower row and the tongue go with the jaw
M["teeth"] = C.material("Teeth", (246, 242, 232), 0.3)
M["tongue"] = C.material("Tongue", (178, 62, 76), 0.55)


def tooth_row(name, z_top, z_bot, y0=-0.1405, R=0.03):
    ts = []
    for k, phi in enumerate((0.09, 0.27, 0.45, 0.63, 0.81, 0.99)):
        wd = (0.0074, 0.007, 0.0066, 0.0064, 0.0064, 0.0064)[k]
        for sg in (1, -1):
            t = C.rounded_box("tooth", (wd, 0.0034, z_top - z_bot - 0.0004 * k), bevel=0.45, level=2)
            t.data.transform(Matrix.Rotation(-sg * phi, 4, "Z"))
            t.data.transform(Matrix.Translation((sg * R * 1.25 * math.sin(phi), y0 + R * (1 - math.cos(phi)) + 0.0017,
                                                 (z_top + z_bot) / 2 + (0.0002 * k if z_top > MZ + 0.002 else -0.0002 * k))))
            ts.append(t)
    row = C.join(ts, name)
    C.set_mat(row, M["teeth"])
    return row


DY = F.surface(head, 0, MZ + 0.004).y + 0.151           # teeth and mouth sit behind our lips (made for a face at -0.151)
print("mouth depth offset", DY)
upper_t = tooth_row("TeethUpper", MZ + 0.009, MZ - 0.0028, y0=-0.1425 + DY)
F.bind_rigid(upper_t, "Head")
lower_t = tooth_row("TeethLower", MZ - 0.0016, MZ - 0.0105, y0=-0.137 + DY, R=0.027)
tongue = C.uv_sphere("Tongue", 0.02, loc=(0, -0.118 + DY, MZ - 0.012), scale=(1.05, 1.15, 0.38), seg=24, rings=12)
C.set_mat(tongue, M["tongue"])
jaw_parts = C.join([lower_t, tongue], "Jaw")


def jaw_full(co, ang):
    return PIV + Matrix.Rotation(ang, 3, "X") @ (co - PIV)


C.shape_key(jaw_parts, "mouthOpen", lambda co: jaw_full(co, 0.17))
C.shape_key(jaw_parts, "mouthO", lambda co: jaw_full(co, 0.09))
C.shape_key(jaw_parts, "mouthE", lambda co: jaw_full(co, 0.05))
C.shape_key(jaw_parts, "mouthSmile", lambda co: jaw_full(co, 0.06))
F.bind_rigid(jaw_parts, "Head")
cav = C.uv_sphere("MouthInside", 1.0, loc=(0, 0, 0), seg=32, rings=20)   # the inside of the mouth: open to the front
bm = bmesh.new(); bm.from_mesh(cav.data)
bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.y < -0.62], context="VERTS")
for v in bm.verts:
    v.co = Vector((v.co.x * 0.052, -0.113 + DY + v.co.y * 0.04 + 0.02 * v.co.x ** 2, MZ - 0.005 + v.co.z * 0.021))
bmesh.ops.reverse_faces(bm, faces=bm.faces)
bm.to_mesh(cav.data); bm.free()
C.set_mat(cav, M["mouth"])


def cav_jaw(co, ang):   # the floor of the mouth drops with the jaw
    w = max(0.0, min(1.0, (MZ + 0.002 - co.z) / 0.012))
    return jaw_full(co, ang * w)


for _k, _a in (("mouthOpen", 0.17), ("mouthO", 0.09), ("mouthE", 0.05), ("mouthSmile", 0.06)):
    C.shape_key(cav, _k, lambda co, a=_a: cav_jaw(co, a))
F.bind_rigid(cav, "Head")


# hair: long, from a side parting, a swept fringe, framing the face over the collarbones, down the back
FACE = math.radians(58)


def riya_end(aw):
    w = abs(aw)
    return 1.60 if w < FACE else 1.535


def riya_fall(aw, p):
    w = abs(aw)
    if w < FACE:
        return None                                              # the fringe stops on the forehead
    s = 1 if p.x > 0 else -1
    if w < math.radians(100):                                    # in front of the shoulders
        return Vector((s * 0.115, -0.045, 1.17 + 0.03 * (w - FACE)))
    t = (w - math.radians(100)) / math.radians(80)
    return Vector((p.x * 0.85, max(p.y * 0.97, 0.07 + 0.05 * t), 1.08 - 0.02 * t))   # straight down the back


hair = hair_clumps(F, "Hair", pole_tilt=(0.2, 0.3), r=0.016, off=0.013, n_az=60,
                   scalp_end=riya_end, fall=riya_fall, sweep=lambda aw: -0.8 * max(0.0, math.cos(aw)) ** 2,
                   wave=0.012, collide=[body], face_clear=0.118,
                   thick=lambda aw: 1.3 if FACE < abs(aw) < math.radians(100) else 1.0)
C.set_mat(hair, M["hair"]); C.box_uv(hair, 0.2)


def hair_w(co):
    t = max(0.0, min(1.0, (1.42 - co.z) / 0.17))     # the head above the neck, the upper back below
    return {"Head": 1 - t, "Spine2": t} if t > 0 else {"Head": 1.0}


F.bind_blend(hair, hair_w)

# jewellery: hoops, a necklace with a pendant, a bracelet
lb = F.lobe
hoops = [C.torus("hoop", 0.017, 0.0022, loc=(abs(lb.x) * s, lb.y, lb.z - 0.016), rot=(0, math.pi / 2, math.radians(25 * s)), seg=(32, 8))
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
