"""Build Rahul in Blender (headless) and export assets/built/rahul_hq.glb.

    python3 tools/blender/build_rahul.py [out.glb]

Smooth bodies from skin-modifier skeletons and subdivision, a skeleton with the bone names the stage drives
(Hips, Spine.., LeftArm.., LeftUpLeg..), heat-weighted skin, shape keys for the face (mouthOpen, mouthSmile, mouthO,
mouthE, eyeBlink, browUp, browAngry, browSad), fabric normal maps. Rahul: 21, a blue hoodie, grey jeans, white
sneakers with blue soles, black hair with a fringe, round glasses.
"""
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402

import common as C  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets" / "built" / "rahul_hq.glb"

SKIN = (201, 142, 102)
HAIR = (21, 16, 13)
TOP = (61, 127, 217)            # the hoodie (the stage recolours "Top"/"TopDark" for other outfits)
JEANS = (85, 88, 95)

C.reset()
knit = C.knit_normal("knit", rib=40, depth=0.5)
denim = C.knit_normal("denim", rib=56, depth=0.7)
strands = C.knit_normal("strands", rib=70, depth=0.9)
M = dict(
    skin=C.material("Skin", SKIN, 0.55),
    top=C.material("Top", TOP, 0.85, normal_img=knit, normal_scale=6, strength=0.5),
    topd=C.material("TopDark", tuple(int(v * 0.78) for v in TOP), 0.9, normal_img=knit, normal_scale=10, strength=0.8),
    jeans=C.material("Jeans", JEANS, 0.9, normal_img=denim, normal_scale=6, strength=0.6),
    hair=C.material("Hair", HAIR, 0.45, normal_img=strands, normal_scale=3, strength=0.8),
    white=C.material("EyeWhite", (250, 250, 248), 0.25),
    iris=C.material("Iris", (70, 42, 24), 0.3),
    pupil=C.material("Pupil", (14, 10, 9), 0.2),
    shine=C.material("Shine", (255, 255, 255), 0.1, emission=(255, 255, 255)),
    mouth=C.material("Mouth", (92, 30, 34), 0.7),
    lip=C.material("Lip", (165, 98, 82), 0.5),
    frame=C.material("Frame", (30, 30, 34), 0.3, metal=0.6),
    shoe=C.material("Shoe", (246, 246, 244), 0.55),
    sole=C.material("Sole", (44, 99, 179), 0.6),
    lace=C.material("Lace", (230, 230, 228), 0.7),
    string=C.material("String", (240, 240, 236), 0.7),
)

# ---------------------------------------------------------------- joints (metres; the character faces -Y)
HIP_Z = 0.80
SH = 0.19                                   # shoulder half-width
ARM_A = math.radians(50)                    # arms 50 degrees below horizontal (A-pose)


def arm_pts(s):
    d = Vector((math.cos(ARM_A) * s, 0, -math.sin(ARM_A)))
    sh = Vector((SH * s, 0, 1.235))
    el = sh + 0.26 * d
    wr = el + 0.24 * d
    return sh, el, wr, d


# ---------------------------------------------------------------- body: one smooth skin from a stick figure
V, E, R = [], [], []


def node(p, r, parent=None):
    V.append(tuple(p)); R.append(r)
    if parent is not None:
        E.append((parent, len(V) - 1))
    return len(V) - 1


pel = node((0, 0, HIP_Z), (0.15, 0.105))
wai = node((0, 0, 0.95), (0.145, 0.105), pel)
che = node((0, 0, 1.10), (0.168, 0.118), wai)
up = node((0, 0, 1.215), (0.152, 0.105), che)
nb = node((0, 0, 1.30), (0.052, 0.05), up)
nt = node((0, 0.005, 1.40), (0.047, 0.046), nb)
for s in (1, -1):
    sh, el, wr, d = arm_pts(s)
    a = node(sh, 0.066, up)
    b = node(el, 0.054, a)
    node(wr, 0.042, b)
for s in (1, -1):
    h = node((0.092 * s, 0, 0.77), (0.092, 0.09), pel)
    k = node((0.097 * s, -0.008, 0.43), (0.066, 0.066), h)
    node((0.10 * s, 0, 0.10), (0.05, 0.05), k)
body = C.skin_tube("Body", V, E, R, level=2)


# ---------------------------------------------------------------- hands: palm and curled fingers
def hand(s, curl=0.32, thumb_in=0.0):
    sh, el, wr, d = arm_pts(s)
    w = Vector((0, 1, 0))                        # across the palm (index finger toward -y, the front)
    pn = Vector((-math.cos(ARM_A + math.pi / 2) * -s, 0, 0)).normalized()
    pn = Vector((-math.sin(ARM_A) * s, 0, -math.cos(ARM_A)))     # the palm faces the body (in and down)
    parts = []
    palm = C.uv_sphere("palm", 1.0, scale=(1, 1, 1), seg=24, rings=12)
    Mx = Matrix(((d.x * 0.052, w.x * 0.047, pn.x * 0.022, 0), (d.y * 0.052, w.y * 0.047, pn.y * 0.022, 0),
                 (d.z * 0.052, w.z * 0.047, pn.z * 0.022, 0), (0, 0, 0, 1)))
    palm.data.transform(Mx)
    palm.data.transform(Matrix.Translation(wr + d * 0.05))
    parts.append(palm)
    for i, (off, ln) in enumerate(((-0.03, 0.07), (-0.01, 0.078), (0.01, 0.074), (0.029, 0.06))):
        base = wr + d * 0.092 + w * off
        pts, p, dirv = [base - d * 0.01], base, d.copy()
        for seg in range(3):                     # three joints, each curled a little toward the palm
            p = p + dirv * (ln / 3)
            pts.append(p.copy())
            dirv = (dirv * math.cos(curl) + pn * math.sin(curl)).normalized()
        f = C.tube("finger", pts, [0.0115, 0.011, 0.0102, 0.0092], seg=10)
        parts.append(f)
    tb = wr + d * 0.035 + w * -0.04 + pn * 0.012           # the thumb, along the front of the palm
    td = (d * 0.55 + w * (-0.55 + thumb_in) + pn * (0.6 + thumb_in)).normalized()
    parts.append(C.tube("thumb", [tb, tb + td * 0.035, tb + td * 0.06 + d * 0.012], [0.0135, 0.012, 0.0105], seg=10))
    for p in parts:
        C.smooth(p, 1)
    return C.join(parts, "Hand%s" % ("L" if s > 0 else "R"))


hands = []
for s_, side in ((1, "Left"), (-1, "Right")):
    h = hand(s_)
    fist = hand(s_, curl=0.95, thumb_in=0.45)         # the same hand closed round a handlebar: a shape key
    assert len(fist.data.vertices) == len(h.data.vertices)
    cos = [v.co.copy() for v in fist.data.vertices]
    bpy.data.objects.remove(fist)
    it = iter(cos)
    C.shape_key(h, "grip" + side, lambda co: next(it))
    C.set_mat(h, M["skin"])
    hands.append(h)


# body materials by region: neck skin, the hoodie with dark cuffs and hem, jeans below
body.data.materials.clear()
for k in ("top", "topd", "jeans", "skin"):
    body.data.materials.append(M[k])
wrists = [arm_pts(s)[2] for s in (1, -1)]
for p in body.data.polygons:
    c = p.center
    if c.z > 1.29 and abs(c.x) < 0.09:
        p.material_index = 3
    elif abs(c.x) > 0.16 and c.z > 0.83:
        p.material_index = 0
    elif c.z >= 0.795:
        p.material_index = 0
    else:
        p.material_index = 2
C.box_uv(body, 0.3)


def surface(obj, x, z, y0=-0.6, out=0.0):
    """The front surface point of obj at (x, z), pushed `out` metres toward the viewer."""
    ok, loc, nrm, _ = obj.ray_cast(Vector((x, y0, z)), Vector((0, 1, 0)))
    if not ok:
        return Vector((x, -0.1, z))
    return loc + nrm * out


# ---------------------------------------------------------------- hoodie details
hood = C.torus("Hood", 0.088, 0.036, loc=(0, 0.025, 1.295), rot=(math.radians(-14), 0, 0), scale=(1.25, 1.12, 0.85), seg=(48, 14))
C.set_mat(hood, M["topd"])
strs = []
for s in (1, -1):
    a = surface(body, 0.032 * s, 1.27, out=0.004)
    b = surface(body, 0.036 * s, 1.13, out=0.004)
    mid = (a + b) / 2 + Vector((0, -0.004, 0))
    t = C.tube("string", [a, mid, b], 0.0042, seg=8)
    tip = C.tube("tip", [b, b + Vector((0, -0.002, -0.022))], 0.0055, seg=8)
    C.set_mat(t, M["string"]); C.set_mat(tip, M["frame"])
    strs += [t, tip]
pk_c = surface(body, 0, 0.93, out=0.004)
pocket = C.rounded_box("Pocket", (0.21, 0.02, 0.095), loc=pk_c, bevel=0.35, level=2)
C.set_mat(pocket, M["topd"])
hoodie_bits = C.join([hood, pocket] + strs, "HoodieBits")
# a ribbed hem round the hips and cuffs at the wrists, over the seams between cloth and skin
hem = C.torus("Hem", 0.152, 0.022, loc=(0, 0.0, 0.80), scale=(1.0, 0.73, 1.0), seg=(56, 12))
C.set_mat(hem, M["topd"]); C.box_uv(hem, 0.1)
cuffs = []
for s_ in (1, -1):
    sh_, el_, wr_, d_ = arm_pts(s_)
    cf = C.torus("cuff", 0.041, 0.012, seg=(32, 10))
    q = Vector((0, 0, 1)).rotation_difference(d_)
    cf.data.transform(q.to_matrix().to_4x4())
    cf.data.transform(Matrix.Translation(wr_ - d_ * 0.012))
    C.set_mat(cf, M["topd"]); C.box_uv(cf, 0.1)
    cuffs.append(cf)

# ---------------------------------------------------------------- head
HC = Vector((0, 0, 1.50))
head = C.uv_sphere("Head", 0.14, loc=HC, scale=(0.93, 0.98, 1.08), seg=48, rings=32)
for v in head.data.vertices:                     # a narrower jaw and a soft chin
    t = max(0.0, (HC.z - v.co.z) / 0.15)
    v.co.x *= 1 - 0.22 * t
    if v.co.y < 0:
        v.co.y *= 1 - 0.08 * t
ears = [C.uv_sphere("ear", 0.03, loc=(0.127 * s, 0.012, 1.495), scale=(0.42, 0.8, 1.15), seg=20, rings=12) for s in (1, -1)]
nose = C.uv_sphere("nose", 0.021, loc=(0, -0.134, 1.472), scale=(0.9, 1.0, 1.12), seg=20, rings=12)
head = C.join([head] + ears + [nose], "Head")
C.smooth(head, 1)
C.set_mat(head, M["skin"])

# eyes, lids, brows
EYE_Z, EYE_X = 1.522, 0.047
eye_parts, lids = [], []
for s in (1, -1):
    front = surface(head, EYE_X * s, EYE_Z)
    c = Vector((EYE_X * s, front.y + 0.019, EYE_Z))
    wh = C.uv_sphere("white", 0.029, loc=c, scale=(1, 0.8, 1), seg=24, rings=16); C.set_mat(wh, M["white"])
    ir = C.uv_sphere("iris", 0.0165, loc=c + Vector((0, -0.0215, 0)), scale=(1, 0.3, 1.05), seg=20, rings=10); C.set_mat(ir, M["iris"])
    pu = C.uv_sphere("pupil", 0.0085, loc=c + Vector((0, -0.0255, 0)), scale=(1, 0.3, 1.05), seg=16, rings=8); C.set_mat(pu, M["pupil"])
    hl = C.uv_sphere("shine", 0.0035, loc=c + Vector((0.006, -0.0275, 0.007)), seg=10, rings=6); C.set_mat(hl, M["shine"])
    eye_parts += [wh, ir, pu, hl]
    lid = C.uv_sphere("lid", 0.034, seg=28, rings=18)
    import bmesh
    bm = bmesh.new(); bm.from_mesh(lid.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < 0.034 * 0.66], context="VERTS")
    bm.to_mesh(lid.data); bm.free()
    lid["centre"] = list(c)
    for v in lid.data.vertices:
        v.co = Vector((v.co.x, v.co.y * 0.98, v.co.z)) + c
    C.set_mat(lid, M["skin"])
    lids.append(lid)
eyes = C.join(eye_parts, "Eyes")


def blink(lid, ang):
    c = Vector(lid["centre"])
    rot = Matrix.Rotation(ang, 3, "X")

    def f(co):
        p = co - c
        p = Vector((p.x, p.y / 0.82, p.z))
        p = rot @ p
        return Vector((p.x, p.y * 0.82, p.z)) + c
    return f


lid_obj = C.join(lids, "Lids")
lid_obj["centre"] = [0, 0, 0]
cents = [Vector((EYE_X * s, surface(head, EYE_X * s, EYE_Z).y + 0.019, EYE_Z)) for s in (1, -1)]


def lid_blink(co):
    c = cents[0] if co.x > 0 else cents[1]
    p = co - c
    p = Vector((p.x, p.y / 0.98, p.z))
    p = Matrix.Rotation(math.radians(84), 3, "X") @ p
    return Vector((p.x, p.y * 0.98, p.z)) + c


C.shape_key(lid_obj, "eyeBlink", lid_blink)

brows = []
for s in (1, -1):
    pts = [surface(head, x * s, z, out=0.003) for x, z in ((0.022, 1.562), (0.048, 1.57), (0.074, 1.562))]
    b = C.tube("brow", pts, [0.0058, 0.0072, 0.0048], seg=10)
    brows.append(b)
brow = C.join(brows, "Brows")
C.set_mat(brow, M["hair"])


def inner(x):
    return max(0.0, min(1.0, (0.08 - abs(x)) / 0.06))


C.shape_key(brow, "browUp", lambda co: co + Vector((0, 0, 0.012)))
C.shape_key(brow, "browAngry", lambda co: co + Vector((0, 0, -0.012 * inner(co.x) + 0.004 * (1 - inner(co.x)))))
C.shape_key(brow, "browSad", lambda co: co + Vector((0, 0, 0.012 * inner(co.x) - 0.004 * (1 - inner(co.x)))))

# mouth: a dark mouth with lips, shaped by shape keys (projected onto the face each time)
MZ, MW, NU = 1.428, 0.03, 17


def mouth_rows(width=1.0, top=0.0015, bot=0.0015, lift=0.0, round_=0.0):
    up_, lo = [], []
    for i in range(NU):
        u = -1 + 2 * i / (NU - 1)
        bell = max(0.0, 1 - u * u) ** 0.6
        x = u * MW * width
        cz = MZ + lift * u * u - 0.002 * (1 - u * u)
        up_.append((x, cz + top * bell))
        lo.append((x, cz - bot * bell))
    return up_, lo


def mouth_mesh(rows):
    import bmesh
    bm = bmesh.new()
    up_, lo = rows
    mid = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(up_, lo)]
    rr = [[bm.verts.new(surface(head, x, z, out=0.0025)) for x, z in row] for row in (up_, mid, lo)]
    for j in range(2):
        for i in range(NU - 1):
            bm.faces.new((rr[j][i], rr[j][i + 1], rr[j + 1][i + 1], rr[j + 1][i]))
    return bm


def key_from_rows(obj, name, rows):
    bm = mouth_mesh(rows)
    cos = [v.co.copy() for v in bm.verts]
    bm.free()
    it = iter(cos)
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis")
    k = obj.shape_key_add(name=name)
    k.value = 0.0
    for i, co in enumerate(cos):
        k.data[i].co = co


mouth = C.mesh_from_bmesh("Mouth", mouth_mesh(mouth_rows()))
C.set_mat(mouth, M["mouth"])
key_from_rows(mouth, "mouthOpen", mouth_rows(1.0, 0.006, 0.03))
key_from_rows(mouth, "mouthSmile", mouth_rows(1.18, 0.0015, 0.004, lift=0.011))
key_from_rows(mouth, "mouthO", mouth_rows(0.55, 0.012, 0.02))
key_from_rows(mouth, "mouthFrown", mouth_rows(0.92, 0.0015, 0.0025, lift=-0.008))
key_from_rows(mouth, "mouthE", mouth_rows(1.25, 0.004, 0.011, lift=0.004))

# glasses
gl = []
for s in (1, -1):
    c = Vector((EYE_X * s, surface(head, EYE_X * s, EYE_Z).y - 0.016, EYE_Z))
    gl.append(C.torus("rim", 0.027, 0.0028, loc=c, rot=(math.pi / 2, 0, 0), seg=(36, 8)))
    ear = Vector((0.124 * s, 0.0, 1.528))
    gl.append(C.tube("temple", [c + Vector((0.027 * s, 0, 0)), c + Vector((0.034 * s, 0.03, 0.002)), ear], 0.0024, seg=6))
cl, cr = [Vector((EYE_X * s, surface(head, EYE_X * s, EYE_Z).y - 0.016, EYE_Z)) for s in (1, -1)]
gl.append(C.tube("bridge", [cl - Vector((0.027, 0, -0.004)), Vector((0, cl.y - 0.004, EYE_Z + 0.008)), cr + Vector((0.027, 0, 0.004))], 0.0024, seg=6))
glasses = C.join(gl, "Glasses")
C.set_mat(glasses, M["frame"])

# hair: a cap over the skull with an uneven surface, and a fringe of tapered locks
cap = C.uv_sphere("HairCap", 0.152, loc=HC + Vector((0, 0.004, 0.012)), scale=(0.95, 1.0, 1.08), seg=48, rings=32)
import bmesh  # noqa: E402
bm = bmesh.new(); bm.from_mesh(cap.data)
kill = []
for v in bm.verts:
    p = v.co - HC
    front = -p.y / 0.15                      # 1 at the face, -1 at the back
    side = abs(p.x) / 0.14
    cut = 0.085 if front > 0.35 else (-0.01 if side > 0.75 and front > -0.2 else -0.085)
    if p.z < cut:
        kill.append(v)
bmesh.ops.delete(bm, geom=kill, context="VERTS")
bm.to_mesh(cap.data); bm.free()
sol = cap.modifiers.new("thick", "SOLIDIFY"); sol.thickness = 0.014
tex = bpy.data.textures.new("tuft", "CLOUDS"); tex.noise_scale = 0.03
dsp = cap.modifiers.new("tufts", "DISPLACE"); dsp.texture = tex; dsp.strength = 0.012
C.smooth(cap, 1)
locks = []
for i in range(11):
    u = -1 + 2 * i / 10
    x0 = u * 0.085
    a = HC + Vector((x0 * 0.6, -0.07, 0.17 - 0.03 * abs(u)))
    b = HC + Vector((x0 * 0.9 - 0.025, -0.135, 0.13 - 0.02 * abs(u)))
    c = HC + Vector((x0 * 1.0 - 0.045, -0.14, 0.098 - 0.02 * abs(u) + 0.008 * math.sin(i * 1.7)))
    locks.append(C.tube("lock", [a, b, c], [0.024, 0.016, 0.004], seg=10))
for lk in locks:
    C.smooth(lk, 1)
hair = C.join([cap] + locks, "Hair")
C.set_mat(hair, M["hair"])
C.box_uv(hair, 0.2)

# ---------------------------------------------------------------- sneakers
shoes = []
for s in (1, -1):
    up_ = C.rounded_box("upper", (0.105, 0.25, 0.085), loc=(0.1 * s, -0.04, 0.072), bevel=0.45, level=2)
    for v in up_.data.vertices:                    # lower and narrower at the toe
        if v.co.y < -0.08:
            t = (-0.08 - v.co.y) / 0.09
            v.co.z -= 0.025 * t * max(0, (v.co.z - 0.04) / 0.05)
    C.set_mat(up_, M["shoe"])
    so = C.rounded_box("sole", (0.112, 0.262, 0.03), loc=(0.1 * s, -0.04, 0.018), bevel=0.3, level=2)
    C.set_mat(so, M["sole"])
    ls = [C.tube("lace", [(0.1 * s - 0.03, y, 0.112 + 0.25 * (y + 0.04)), (0.1 * s + 0.03, y, 0.112 + 0.25 * (y + 0.04))], 0.004, seg=6)
          for y in (-0.03, -0.06, -0.09)]
    for l in ls:
        C.set_mat(l, M["lace"])
    shoes.append(C.join([up_, so] + ls, "Shoe%s" % ("L" if s > 0 else "R")))

# ---------------------------------------------------------------- skeleton
arm = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
C.link(arm)
B = [("Hips", (0, 0, HIP_Z), (0, 0, 0.9), None),
     ("Spine", (0, 0, 0.9), (0, 0, 1.0), "Hips"),
     ("Spine1", (0, 0, 1.0), (0, 0, 1.1), "Spine"),
     ("Spine2", (0, 0, 1.1), (0, 0, 1.27), "Spine1"),
     ("Neck", (0, 0, 1.30), (0, 0.003, 1.40), "Spine2"),
     ("Head", (0, 0.003, 1.40), (0, 0, 1.64), "Neck")]
for s, n in ((1, "Left"), (-1, "Right")):
    sh, el, wr, d = arm_pts(s)
    B += [(n + "Shoulder", (0.03 * s, 0, 1.25), tuple(sh), "Spine2"),
          (n + "Arm", tuple(sh), tuple(el), n + "Shoulder"),
          (n + "ForeArm", tuple(el), tuple(wr), n + "Arm"),
          (n + "Hand", tuple(wr), tuple(wr + d * 0.09), n + "ForeArm"),
          (n + "HandMiddle1", tuple(wr + d * 0.09), tuple(wr + d * 0.17), n + "Hand"),
          (n + "UpLeg", (0.093 * s, 0, HIP_Z - 0.03), (0.097 * s, -0.008, 0.43), "Hips"),
          (n + "Leg", (0.097 * s, -0.008, 0.43), (0.1 * s, 0, 0.1), n + "UpLeg"),
          (n + "Foot", (0.1 * s, 0, 0.1), (0.1 * s, -0.13, 0.03), n + "Leg"),
          (n + "ToeBase", (0.1 * s, -0.13, 0.03), (0.1 * s, -0.17, 0.03), n + "Foot")]
C.add_bones(arm, B)

C.bind_auto(body, arm)
for h in hands:
    C.bind_auto(h, arm)
for obj, bone in ((head, "Head"), (eyes, "Head"), (lid_obj, "Head"), (brow, "Head"), (mouth, "Head"), (glasses, "Head"),
                  (hair, "Head"), (hoodie_bits, "Spine2"), (hem, "Hips"), (cuffs[0], "LeftForeArm"), (cuffs[1], "RightForeArm"), (shoes[0], "LeftFoot"), (shoes[1], "RightFoot")):
    C.bind_rigid(obj, arm, bone)

zs = [ (o.matrix_world @ v.co).z for o in bpy.data.objects if o.type == "MESH" for v in o.data.vertices]
print("height", round(max(zs) - min(zs), 3), "min", round(min(zs), 3))
OUT.parent.mkdir(parents=True, exist_ok=True)
C.export_glb(OUT)
print("wrote", OUT, OUT.stat().st_size // 1024, "KB")
