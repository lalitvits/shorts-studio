"""Build Rahul in Blender (headless) and export assets/built/rahul_hq.glb.

    python3 tools/blender/build_rahul.py [out.glb]

Rahul: 21, a blue hoodie, grey jeans, white sneakers with blue soles, black hair with a fringe, round glasses.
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
OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "assets" / "built" / "rahul_hq.glb"

SKIN = (201, 142, 102)
HAIR = (21, 16, 13)
TOP = (61, 127, 217)            # the hoodie (the stage recolours "Top"/"TopDark" for other outfits)
JEANS = (85, 88, 95)

C.reset()
knit = C.knit_normal("knit", rib=40, depth=0.5)
denim = C.knit_normal("denim", rib=56, depth=0.7)
M = dict(
    skin=C.material("Skin", SKIN, 0.55),
    top=C.material("Top", TOP, 0.85, normal_img=knit, normal_scale=6, strength=0.5),
    topd=C.material("TopDark", tuple(int(v * 0.78) for v in TOP), 0.9, normal_img=knit, normal_scale=10, strength=0.8),
    jeans=C.material("Jeans", JEANS, 0.9, normal_img=denim, normal_scale=6, strength=0.6),
    hair=C.material("Hair", HAIR, 0.4),
    white=C.material("EyeWhite", (250, 250, 248), 0.25),
    iris=C.material("Iris", (70, 42, 24), 0.3),
    pupil=C.material("Pupil", (14, 10, 9), 0.2),
    shine=C.material("Shine", (255, 255, 255), 0.1, emission=(255, 255, 255)),
    mouth=C.material("Mouth", (92, 30, 34), 0.7),
    frame=C.material("Frame", (30, 30, 34), 0.3, metal=0.6),
    shoe=C.material("Shoe", (246, 246, 244), 0.55),
    sole=C.material("Sole", (44, 99, 179), 0.6),
    lace=C.material("Lace", (230, 230, 228), 0.7),
    string=C.material("String", (240, 240, 236), 0.7),
)

F = Figure()
body = F.body()
hands = F.hands(M["skin"])

# body materials by region: neck skin, the hoodie, jeans below
body.data.materials.clear()
for k in ("top", "topd", "jeans", "skin"):
    body.data.materials.append(M[k])
for p in body.data.polygons:
    c = p.center
    p.material_index = 3 if (c.z > 1.29 and abs(c.x) < 0.09) else 0 if (abs(c.x) > 0.16 and c.z > 0.83) or c.z >= 0.795 else 2
C.box_uv(body, 0.3)
F.bind_auto(body)

# hoodie: hood, drawstrings, pocket, ribbed hem and cuffs over the cloth/skin seams
hood = C.torus("Hood", 0.088, 0.036, loc=(0, 0.025, 1.295), rot=(math.radians(-14), 0, 0), scale=(1.25, 1.12, 0.85), seg=(48, 14))
C.set_mat(hood, M["topd"])
strs = []
for s in (1, -1):
    a = F.surface(body, 0.032 * s, 1.27, out=0.004)
    b = F.surface(body, 0.036 * s, 1.13, out=0.004)
    t = C.tube("string", [a, (a + b) / 2 + Vector((0, -0.004, 0)), b], 0.0042, seg=8)
    tip = C.tube("tip", [b, b + Vector((0, -0.002, -0.022))], 0.0055, seg=8)
    C.set_mat(t, M["string"]); C.set_mat(tip, M["frame"])
    strs += [t, tip]
pocket = C.rounded_box("Pocket", (0.21, 0.02, 0.095), loc=F.surface(body, 0, 0.93, out=0.004), bevel=0.35, level=2)
C.set_mat(pocket, M["topd"])
F.bind_rigid(C.join([hood, pocket] + strs, "HoodieBits"), "Spine2")
hem = C.torus("Hem", 0.152, 0.022, loc=(0, 0.0, 0.80), scale=(1.0, 0.73, 1.0), seg=(56, 12))
C.set_mat(hem, M["topd"]); C.box_uv(hem, 0.1)
F.bind_rigid(hem, "Hips")
for s, side in ((1, "Left"), (-1, "Right")):
    sh_, el_, wr_, d_ = F.arm_pts(s)
    cf = C.torus("cuff", 0.041, 0.012, seg=(32, 10))
    cf.data.transform(Vector((0, 0, 1)).rotation_difference(d_).to_matrix().to_4x4())
    cf.data.transform(Matrix.Translation(wr_ - d_ * 0.012))
    C.set_mat(cf, M["topd"]); C.box_uv(cf, 0.1)
    F.bind_rigid(cf, side + "ForeArm")

# face
head = F.head(M["skin"])
F.eyes(M)
F.brows(M["hair"])
F.mouth(M["mouth"])

# round glasses
gl = []
cs = [Vector((F.EYE_X * s, F.surface(head, F.EYE_X * s, F.EYE_Z).y - 0.016, F.EYE_Z)) for s in (1, -1)]
for s, c in zip((1, -1), cs):
    gl.append(C.torus("rim", 0.027, 0.0028, loc=c, rot=(math.pi / 2, 0, 0), seg=(36, 8)))
    gl.append(C.tube("temple", [c + Vector((0.027 * s, 0, 0)), c + Vector((0.034 * s, 0.03, 0.002)), Vector((0.124 * s, 0.0, 1.528))], 0.0024, seg=6))
gl.append(C.tube("bridge", [cs[0] - Vector((0.027, 0, -0.004)), Vector((0, cs[0].y - 0.004, F.EYE_Z + 0.008)), cs[1] + Vector((0.027, 0, 0.004))], 0.0024, seg=6))
glasses = C.join(gl, "Glasses")
C.set_mat(glasses, M["frame"])
F.bind_rigid(glasses, "Head")

# hair: short, combed forward from the crown: a fringe above the brows, trimmed above the ears, tapered at the nape


def rahul_end(aw):
    w = abs(aw)
    if w < math.radians(45):                                     # the fringe, above the brows
        return 1.598
    if w < math.radians(95):                                     # the temples, curving up over the ears
        return 1.598 - 0.083 * (w - math.radians(45)) / math.radians(50)
    if w < math.radians(125):                                    # behind the ears, down to the nape
        return 1.515 - 0.125 * (w - math.radians(95)) / math.radians(30)
    return 1.39                                                  # level across the nape


hair = hair_clumps(F, "Hair", pole_tilt=(0.12, -0.2), r=0.014, off=0.011, n_az=52, scalp_end=rahul_end,
                   sweep=lambda aw: -0.35 * max(0.0, math.cos(aw)) ** 2, crown=1.2, hug=True)
C.set_mat(hair, M["hair"]); C.box_uv(hair, 0.2)
F.bind_rigid(hair, "Head")

# sneakers
for s, side in ((1, "Left"), (-1, "Right")):
    up_ = C.rounded_box("upper", (0.105, 0.25, 0.085), loc=(0.1 * s, -0.04, 0.072), bevel=0.45, level=2)
    for v in up_.data.vertices:                    # lower at the toe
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
    F.bind_rigid(C.join([up_, so] + ls, "Shoe" + side[0]), side + "Foot")

F.rig()
F.finish(OUT)
