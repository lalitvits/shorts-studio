"""The parts every Blender-built character shares: a smooth body from a stick figure, hands with a fist shape key,
the head with eyes, blinking lids, brows and a mouth with shape keys, the skeleton the stage drives, and binding.

    F = Figure(sh=0.19, arm=(0.066, 0.054, 0.042), ...)      # proportions (metres, Z up, facing -Y)
    body = F.body(); hands = F.hands(M["skin"]); head = F.head(M["skin"]) ...
    F.rig(); F.bind_auto(body); F.bind_rigid(obj, "Head"); F.export(path)
"""
import math

import bpy  # first: it makes bmesh importable
import bmesh
from mathutils import Matrix, Vector

import common as C

HIP_Z = 0.80          # the stage puts the hips here (sitting, riding)


class Figure:
    def __init__(self, sh=0.19, arm_a=50, upper=0.26, fore=0.24, torso=None, arm=(0.066, 0.054, 0.042),
                 leg=((0.092, 0.09), (0.066, 0.066), (0.05, 0.05)), leg_x=(0.092, 0.097, 0.10), hand=1.0,
                 head=(0.93, 0.98, 1.08), jaw=0.22, eye=(0.047, 1.522, 0.029), nose=0.021):
        self.SH, self.A, self.UP, self.FO = sh, math.radians(arm_a), upper, fore
        self.TORSO = torso or [((0, 0, HIP_Z), (0.15, 0.105)), ((0, 0, 0.95), (0.145, 0.105)),
                               ((0, 0, 1.10), (0.168, 0.118)), ((0, 0, 1.215), (0.152, 0.105))]
        self.ARM, self.LEG, self.LEGX, self.HAND = arm, leg, leg_x, hand
        self.HEADS, self.JAW, self.NOSE = head, jaw, nose
        self.EYE_X, self.EYE_Z, self.EYE_R = eye
        self.HC = Vector((0, 0, 1.50))
        self.rigid = []
        self.auto = []
        self.arm = None

    # ------------------------------------------------------------ joints
    def arm_pts(self, s):
        d = Vector((math.cos(self.A) * s, 0, -math.sin(self.A)))
        sh = Vector((self.SH * s, 0, 1.235))
        el = sh + self.UP * d
        wr = el + self.FO * d
        return sh, el, wr, d

    def body(self, name="Body"):
        V, E, R = [], [], []

        def node(p, r, parent=None):
            V.append(tuple(p)); R.append(r)
            if parent is not None:
                E.append((parent, len(V) - 1))
            return len(V) - 1
        prev = None
        ids = []
        for p, r in self.TORSO:
            prev = node(p, r, prev); ids.append(prev)
        pel, up = ids[0], ids[-1]
        nb = node((0, 0, 1.30), (0.052, 0.05), up)
        node((0, 0.005, 1.40), (0.047, 0.046), nb)
        for s in (1, -1):
            sh, el, wr, d = self.arm_pts(s)
            a = node(sh, self.ARM[0], up)
            b = node(el, self.ARM[1], a)
            node(wr, self.ARM[2], b)
        for s in (1, -1):
            h = node((self.LEGX[0] * s, 0, 0.77), self.LEG[0], pel)
            k = node((self.LEGX[1] * s, -0.008, 0.43), self.LEG[1], h)
            node((self.LEGX[2] * s, 0, 0.10), self.LEG[2], k)
        return C.skin_tube(name, V, E, R, level=2)

    # ------------------------------------------------------------ hands
    def _hand(self, s, curl=0.32, thumb_in=0.0):
        sh, el, wr, d = self.arm_pts(s)
        k = self.HAND
        w = Vector((0, 1, 0))                                     # across the palm (index finger toward the front)
        pn = Vector((-math.sin(self.A) * s, 0, -math.cos(self.A)))  # the palm faces the body (in and down)
        parts = []
        palm = C.uv_sphere("palm", 1.0, seg=24, rings=12)
        Mx = Matrix(((d.x * 0.052 * k, w.x * 0.047 * k, pn.x * 0.022 * k, 0), (d.y * 0.052 * k, w.y * 0.047 * k, pn.y * 0.022 * k, 0),
                     (d.z * 0.052 * k, w.z * 0.047 * k, pn.z * 0.022 * k, 0), (0, 0, 0, 1)))
        palm.data.transform(Mx)
        palm.data.transform(Matrix.Translation(wr + d * 0.05 * k))
        parts.append(palm)
        for off, ln in ((-0.03, 0.07), (-0.01, 0.078), (0.01, 0.074), (0.029, 0.06)):
            base = wr + d * 0.092 * k + w * off * k
            pts, p, dirv = [base - d * 0.01 * k], base, d.copy()
            for _ in range(3):                                    # three joints, each curled toward the palm
                p = p + dirv * (ln * k / 3)
                pts.append(p.copy())
                dirv = (dirv * math.cos(curl) + pn * math.sin(curl)).normalized()
            parts.append(C.tube("finger", pts, [r * k for r in (0.0115, 0.011, 0.0102, 0.0092)], seg=10))
        tb = wr + (d * 0.035 + w * -0.04 + pn * 0.012) * k        # the thumb, along the front of the palm
        td = (d * 0.55 + w * (-0.55 + thumb_in) + pn * (0.6 + thumb_in)).normalized()
        parts.append(C.tube("thumb", [tb, tb + td * 0.035 * k, tb + (td * 0.06 + d * 0.012) * k],
                            [r * k for r in (0.0135, 0.012, 0.0105)], seg=10))
        for p in parts:
            C.smooth(p, 1)
        return C.join(parts, "Hand%s" % ("L" if s > 0 else "R"))

    def hands(self, skin):
        out = []
        for s, side in ((1, "Left"), (-1, "Right")):
            h = self._hand(s)
            fist = self._hand(s, curl=0.95, thumb_in=0.45)         # closed round a handlebar: a shape key
            cos = [v.co.copy() for v in fist.data.vertices]
            bpy.data.objects.remove(fist)
            it = iter(cos)
            C.shape_key(h, "grip" + side, lambda co: next(it))
            C.set_mat(h, skin)
            out.append(h)
        self.auto += out
        return out

    # ------------------------------------------------------------ head and face
    def surface(self, obj, x, z, y0=-0.6, out=0.0):
        """The front surface point of obj at (x, z), pushed `out` metres toward the viewer."""
        ok, loc, nrm, _ = obj.ray_cast(Vector((x, y0, z)), Vector((0, 1, 0)))
        if not ok:
            return Vector((x, -0.1, z))
        return loc + nrm * out

    def head(self, skin, ear=1.0, sculpt=None):
        """The head. sculpt (a dict, see sculpt_face) shapes a face onto it: a tapering jaw, a chin, a flatter face,
        cheekbones, temples, and a modelled nose instead of a ball."""
        HC = self.HC
        h = C.uv_sphere("Head", 0.14, loc=HC, scale=self.HEADS, seg=64, rings=44)
        if sculpt:
            self.sculpt_face(h, **sculpt)
        else:
            for v in h.data.vertices:                              # a narrower jaw and a soft chin
                t = max(0.0, (HC.z - v.co.z) / 0.15)
                v.co.x *= 1 - self.JAW * t
                if v.co.y < 0:
                    v.co.y *= 1 - 0.08 * t
        ears = [C.uv_sphere("ear", 0.03 * ear, loc=(0.127 * s * self.HEADS[0] / 0.93, 0.012, 1.495), scale=(0.42, 0.8, 1.15), seg=20, rings=12)
                for s in (1, -1)]
        if sculpt:
            nose = self.sculpt_nose(h, **sculpt.get("nose", {}))
        else:
            nose = [C.uv_sphere("nose", self.NOSE, loc=(0, -0.134 * self.HEADS[1] / 0.98, 1.472), scale=(0.9, 1.0, 1.12), seg=20, rings=12)]
        h = C.join([h] + ears + nose, "Head")
        if sculpt:                                                # one surface: the nose and ears grow out of the face
            rm = h.modifiers.new("remesh", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = 0.0022
            sm = h.modifiers.new("blend", "SMOOTH"); sm.factor = 0.5; sm.iterations = 9
            dm = h.modifiers.new("dec", "DECIMATE"); dm.ratio = 0.6
            C.apply_mods(h)
            for p in h.data.polygons:
                p.use_smooth = True
        else:
            C.smooth(h, 1)
        C.set_mat(h, skin)
        self.head_obj = h
        self.rigid.append((h, "Head"))
        return h

    def sculpt_face(self, h, jaw=0.42, chin=(0.012, 0.008), flat=0.12, cheekbone=0.006, temple=0.004, muzzle=0.004,
                    cheek=0.0, nose=None):
        """Shape the head sphere into a face (all in metres or fractions of the head's size)."""
        HC = self.HC
        rx, ry, rz = (0.14 * k for k in self.HEADS)

        def g(x, c, w):
            return math.exp(-((x - c) / w) ** 2)
        for v in h.data.vertices:
            p = v.co - HC
            u, f, w = p.x / rx, -p.y / ry, p.z / rz
            fr = max(0.0, f) ** 1.5                                  # how much this point faces forward
            below = max(0.0, -w)
            n = p.normalized()
            # the jaw tapers to the chin: more toward the bottom, and more at the front (a soft V)
            p.x *= 1 - jaw * below ** 1.35 * (0.55 + 0.45 * fr)
            p.y *= 1 - 0.22 * below ** 2 * (1 - fr)                  # the underside of the jaw tucks in toward the neck
            # the chin: the bottom front drawn down and a little forward
            cw = g(u, 0, 0.32) * g(w, -0.92, 0.22) * fr
            p.z -= chin[0] * cw
            p.y -= chin[1] * cw
            # a flatter face (less of a ball), most across the eyes and cheeks
            p.y *= 1 - flat * fr * g(w, -0.1, 0.75)
            # cheekbones below the outer eyes; temples a little hollow; fuller round the mouth; soft cheeks
            p += n * (cheekbone * g(abs(u), 0.68, 0.2) * g(w, -0.08, 0.2) * g(f, 0.55, 0.4)
                      - temple * g(abs(u), 0.93, 0.18) * g(w, 0.32, 0.22)
                      + muzzle * g(u, 0, 0.32) * g(w, -0.52, 0.2) * fr
                      + cheek * g(abs(u), 0.5, 0.22) * g(w, -0.35, 0.2) * fr)
            v.co = HC + p

    def sculpt_nose(self, h, top=1.528, tip=1.468, out=0.02, width=1.0, up=0.004, size=1.0):
        """A nose: a bridge between the eyes, a rounded tip (turned up by `up`), and the wings round the nostrils."""
        def front(x, z):
            ok, loc, _, _ = h.ray_cast(Vector((x, -0.6, z)), Vector((0, 1, 0)))
            return loc if ok else Vector((x, -0.12, z))
        k = size
        a = front(0, top) + Vector((0, 0.004, 0))
        t = front(0, tip) + Vector((0, -out * k, up))
        mid = a.lerp(t, 0.55) + Vector((0, -0.002, 0))
        bridge = C.tube("bridge", [a, mid, t + Vector((0, 0.004, 0.006))], [0.0055 * k * width, 0.0068 * k * width, 0.0085 * k * width], seg=12)
        tipb = C.uv_sphere("tip", 0.0105 * k, loc=t, scale=(1.05 * width, 0.95, 0.9), seg=20, rings=12)
        wings = [C.uv_sphere("wing", 0.0072 * k, loc=t + Vector((0.0098 * s * k * width, 0.0075 * k, -0.0035 * k)), scale=(0.9, 1.0, 0.85), seg=16, rings=10)
                 for s in (1, -1)]
        return [bridge, tipb] + wings

    def _ref(self, path, mesh="Object_4", eye_mesh="Object_3", cut=21.0, ref=None):
        """A sculpted head (.glb, front -Y, Z up), its skin cut below the neck, scaled and placed so its eyes sit at
        this figure's eye height and its skull is centred on the head bone. Returns (object, eye centres, eye radius)."""
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=str(path))
        new = [o for o in bpy.data.objects if o not in before]
        by = {o.name: o for o in new}
        src, eyes = by[mesh], by.get(eye_mesh)
        ev = [eyes.matrix_world @ v.co for v in eyes.data.vertices] if eyes else []
        sv = [src.matrix_world @ v.co for v in src.data.vertices]
        top = max(v.z for v in sv)
        side = {}
        for sg in (1, -1):
            vs = [v for v in ev if v.x * sg > 0]
            c = sum(vs, Vector()) / len(vs)
            side[sg] = (c, max((v - c).length for v in vs))
        ez = side[1][0].z
        band = [v for v in sv if abs(v.z - (ez + (top - ez) * 0.25)) < (top - ez) * 0.05]
        ymid = (min(v.y for v in band) + max(v.y for v in band)) / 2
        chin = ref.get("chin") if ref else None
        sc = (ref or {}).get("scale") or (self.HEADS[2] * 0.14 * 2.0) / (top - (chin if chin is not None else ez - (top - ez) * 1.2))

        def T(v):
            return Vector((v.x * sc, (v.y - ymid) * sc, self.EYE_Z + (v.z - ez) * sc))
        me = src.data.copy()
        me.transform(src.matrix_world)
        bm = bmesh.new(); bm.from_mesh(me)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < cut], context="VERTS")
        for v in bm.verts:
            v.co = T(v.co)
        bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-5)
        h = C.mesh_from_bmesh("Head", bm)
        for o in new:
            bpy.data.objects.remove(o)
        for o in [o for o in bpy.data.objects if o.name.startswith("Icosphere")]:   # the importer's bone-shape helper
            bpy.data.objects.remove(o)
        self.top = T(Vector((0, 0, top))).z
        return h, {sg: T(c) for sg, (c, r) in side.items()}, side[1][1] * sc

    def head_from(self, path, skin, mesh="Object_4", eye_mesh="Object_3", cut=21.0, ref=None, smooth=0):
        """The head (and neck) taken as it is from a sculpted model (see _ref). Its eye sockets take this figure's eyes."""
        h, eye_c, er = self._ref(path, mesh, eye_mesh, cut, ref)
        for p in h.data.polygons:
            p.use_smooth = True
        if smooth:
            C.smooth(h, smooth)
        C.set_mat(h, skin)
        self.eye_c = eye_c
        self.EYE_X, self.EYE_Z, self.EYE_R = self.eye_c[1].x, self.eye_c[1].z, er * 0.96
        xs = [v.co for v in h.data.vertices]
        ear = [v for v in xs if abs(v.x) > 0.8 * max(abs(w.x) for w in xs if w.z > self.EYE_Z - 0.06) and v.z < self.EYE_Z and v.y > -0.05]
        self.lobe = min(ear, key=lambda v: v.z).copy() if ear else Vector((0.12, 0.0, 1.45))
        self.head_obj = h
        neck_top = self.EYE_Z - 0.13

        def w(co):                                              # the head turns on the neck; the neck bends
            t = max(0.0, min(1.0, (neck_top - co.z) / 0.06))
            return {"Head": 1 - t, "Neck": t} if t > 0 else {"Head": 1.0}
        self.bind_blend(h, w)
        return h

    def head_like(self, path, skin, amount=0.7, detail=0.0, smooth=14, ear=0.9, eye=1.12, socket=0.012, sculpt=None, nose=None,
                  mesh="Object_4", eye_mesh="Object_3", cut=21.0, ref=None, keep=None):
        """Our own head, shaped after a reference sculpt: a clean sphere head (sculpt_face) drawn `amount` of the way
        to the reference's surface, then smoothed so only its big forms carry over (brow, cheekbones, jaw line, chin,
        profile) and none of its features. The eyes, nose, ears and mouth are this figure's own: eyes `eye` times the
        reference's, in the same places; keep(co) -> 0..1 says where the reference counts less (e.g. round the mouth)."""
        from mathutils.bvhtree import BVHTree
        HC = self.HC
        rh, eye_c, er = self._ref(path, mesh, eye_mesh, cut, ref)
        bvh = BVHTree.FromObject(rh, bpy.context.evaluated_depsgraph_get())
        h = C.uv_sphere("Head", 0.14, loc=HC, scale=self.HEADS, seg=96, rings=64)
        self.sculpt_face(h, **(sculpt or {}))
        xs = [v.co.x for v in rh.data.vertices if v.co.z > self.EYE_Z - 0.02]
        half = max(abs(x) for x in xs)
        for v in h.data.vertices:
            d = (v.co - HC).normalized()
            loc, _, _, dist = bvh.ray_cast(HC, d, 1.0)
            if loc is None:
                continue
            m = amount
            m *= max(0.0, min(1.0, (loc.z - (self.EYE_Z - 0.2)) / 0.08)) ** 0.7                    # not the neck
            m *= 1 - max(0.0, min(1.0, (abs(loc.x) - 0.82 * half) / (0.1 * half))) * (self.EYE_Z - 0.1 < loc.z < self.EYE_Z + 0.02) * (loc.y > -0.06)   # not the ears
            if keep:
                m *= 1 - keep(loc)
            v.co = v.co.lerp(loc, m)
        R = er * 0.96 * eye
        ys = {}
        for sg, c in eye_c.items():                              # the eyes sit on our surface, in sockets
            ok, loc, _, _ = h.ray_cast(Vector((c.x, -0.6, c.z)), Vector((0, 1, 0)))
            ys[sg] = loc.y if ok else c.y - R
        for v in h.data.vertices:
            for sg, c in eye_c.items():
                g = math.exp(-((v.co.x - c.x) / (R * 1.15)) ** 2 - ((v.co.z - c.z) / (R * 1.05)) ** 2)
                if v.co.y < -0.04:
                    v.co.y += socket * g
        bm = bmesh.new(); bm.from_mesh(h.data)
        for _ in range(smooth):                                  # big forms only
            bmesh.ops.smooth_vert(bm, verts=bm.verts, factor=0.5, use_axis_x=True, use_axis_y=True, use_axis_z=True)
        bm.to_mesh(h.data); bm.free()
        bpy.data.objects.remove(rh)
        self.head_obj = h
        ears = [C.uv_sphere("ear", 0.03 * ear, loc=(0.127 * s * self.HEADS[0] / 0.93, 0.012, 1.495), scale=(0.42, 0.8, 1.15), seg=20, rings=12)
                for s in (1, -1)]
        for e in ears:                                           # ears onto the side of the head
            ok, loc, _, _ = h.ray_cast(Vector((e.location.x * 3, e.location.y, e.location.z)), Vector((-math.copysign(1, e.location.x), 0, 0)))
            if ok:
                e.location.x = loc.x + math.copysign(0.004, loc.x)
        parts = [h] + ears + self.sculpt_nose(h, **(nose or {}))
        h = C.join(parts, "Head")
        rm = h.modifiers.new("remesh", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = 0.0022
        sm = h.modifiers.new("blend", "SMOOTH"); sm.factor = 0.5; sm.iterations = 9
        dm = h.modifiers.new("dec", "DECIMATE"); dm.ratio = 0.6
        C.apply_mods(h)
        for p in h.data.polygons:
            p.use_smooth = True
        C.set_mat(h, skin)
        self.EYE_X, self.EYE_Z, self.EYE_R = eye_c[1].x, eye_c[1].z, er * 0.96 * eye
        self.eye_c = {sg: Vector((c.x, ys[sg] + R * 0.72, c.z)) for sg, c in eye_c.items()}
        lobe = Vector((0.127 * self.HEADS[0] / 0.93, 0.012, 1.495 - 0.03 * ear))
        ok, loc, _, _ = h.ray_cast(Vector((0.4, lobe.y, lobe.z)), Vector((-1, 0, 0)))
        self.lobe = loc.copy() if ok else lobe
        self.head_obj = h
        self.rigid.append((h, "Head"))
        return h

    def eye_centre(self, s):
        if getattr(self, "eye_c", None):
            return self.eye_c[s].copy()
        return Vector((self.EYE_X * s, self.surface(self.head_obj, self.EYE_X * s, self.EYE_Z).y + 0.019, self.EYE_Z))

    def eyes(self, M, lashes=None, iris_r=0.0165):
        """Eye whites, irises, pupils, highlights; lids (with lashes, if given a material) that close on eyeBlink."""
        R = self.EYE_R
        parts, lids = [], []
        for s in (1, -1):
            c = self.eye_centre(s)
            wh = C.uv_sphere("white", R, loc=c, scale=(1, 0.8, 1), seg=24, rings=16); C.set_mat(wh, M["white"])
            ir = C.uv_sphere("iris", iris_r, loc=c + Vector((0, -R * 0.74, 0)), scale=(1, 0.3, 1.05), seg=20, rings=10); C.set_mat(ir, M["iris"])
            pu = C.uv_sphere("pupil", iris_r * 0.52, loc=c + Vector((0, -R * 0.88, 0)), scale=(1, 0.3, 1.05), seg=16, rings=8); C.set_mat(pu, M["pupil"])
            hl = C.uv_sphere("shine", 0.0035, loc=c + Vector((0.006, -R * 0.95, 0.007)), seg=10, rings=6); C.set_mat(hl, M["shine"])
            parts += [wh, ir, pu, hl]
            lr = R * 1.17
            lid = C.uv_sphere("lid", lr, seg=28, rings=18)
            bm = bmesh.new(); bm.from_mesh(lid.data)
            bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < lr * 0.66], context="VERTS")
            bm.to_mesh(lid.data); bm.free()
            for v in lid.data.vertices:
                v.co = Vector((v.co.x, v.co.y * 0.98, v.co.z)) + c
            C.set_mat(lid, M["skin"])
            lids.append(lid)
            if lashes is not None:                              # lashes along the lid's front edge, flicked out
                pts = []
                for i in range(9):
                    a = math.radians(-70 + 140 * i / 8)
                    p = Vector((math.sin(a) * lr * 0.74, -math.cos(a) * lr * 0.74 * 0.98, lr * 0.68))
                    pts.append(c + p)
                lash = C.tube("lash", pts, [0.0012, 0.0016, 0.0019, 0.002, 0.002, 0.002, 0.0019, 0.0016, 0.0012], seg=6, caps=True)
                flick = C.tube("flick", [pts[-1 if s > 0 else 0], pts[-1 if s > 0 else 0] + Vector((0.008 * s, -0.002, 0.004))], [0.0016, 0.0006], seg=6)
                C.set_mat(lash, lashes); C.set_mat(flick, lashes)
                lids += [lash, flick]
        eyes = C.join(parts, "Eyes")
        lid_obj = C.join(lids, "Lids")
        cents = [self.eye_centre(s) for s in (1, -1)]

        def blink(co):
            c = cents[0] if co.x > 0 else cents[1]
            p = co - c
            p = Vector((p.x, p.y / 0.98, p.z))
            p = Matrix.Rotation(math.radians(84), 3, "X") @ p
            return Vector((p.x, p.y * 0.98, p.z)) + c
        C.shape_key(lid_obj, "eyeBlink", blink)
        self.rigid += [(eyes, "Head"), (lid_obj, "Head")]
        return eyes, lid_obj

    def brows(self, mat, pts=((0.022, 1.562), (0.048, 1.57), (0.074, 1.562)), r=(0.0058, 0.0072, 0.0048)):
        bs = []
        for s in (1, -1):
            bs.append(C.tube("brow", [self.surface(self.head_obj, x * s, z, out=0.003) for x, z in pts], list(r), seg=10))
        b = C.join(bs, "Brows")
        C.set_mat(b, mat)

        def inner(x):
            return max(0.0, min(1.0, (0.08 - abs(x)) / 0.06))
        C.shape_key(b, "browUp", lambda co: co + Vector((0, 0, 0.012)))
        C.shape_key(b, "browAngry", lambda co: co + Vector((0, 0, -0.012 * inner(co.x) + 0.004 * (1 - inner(co.x)))))
        C.shape_key(b, "browSad", lambda co: co + Vector((0, 0, 0.017 * inner(co.x) - 0.005 * (1 - inner(co.x)))))
        self.rigid.append((b, "Head"))
        return b

    def mouth(self, inside, lips=None, z=1.428, width=0.03, n=17):
        """A dark mouth (and, given a material, lips round it) on the face, with shape keys mouthOpen, mouthSmile,
        mouthO, mouthFrown, mouthE (the stage drives them from speech and mood)."""
        head = self.head_obj

        def rows(wd=1.0, top=0.0015, bot=0.0015, lift=0.0, grow=0.0):
            up_, lo = [], []
            for i in range(n):
                u = -1 + 2 * i / (n - 1)
                bell = max(0.0, 1 - u * u) ** 0.6
                x = u * width * wd * (1 + grow * 0.25)
                cz = z + lift * u * u - 0.002 * (1 - u * u)
                up_.append((x, cz + (top + grow * 0.0042) * bell))
                lo.append((x, cz - (bot + grow * 0.0055) * bell))
            return up_, lo

        def mesh(rw, out):
            bm = bmesh.new()
            up_, lo = rw
            mid = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(up_, lo)]
            rr = [[bm.verts.new(self.surface(head, x, zz, out=out)) for x, zz in row] for row in (up_, mid, lo)]
            for j in range(2):
                for i in range(n - 1):
                    bm.faces.new((rr[j][i], rr[j][i + 1], rr[j + 1][i + 1], rr[j + 1][i]))
            return bm
        SHAPES = [("mouthOpen", (1.0, 0.006, 0.03)), ("mouthSmile", (1.18, 0.0015, 0.004, 0.011)),
                  ("mouthO", (0.55, 0.012, 0.02)), ("mouthFrown", (0.92, 0.0015, 0.0025, -0.008)),
                  ("mouthE", (1.25, 0.004, 0.011, 0.004))]
        objs = []
        for mat, grow, out, nm in ((inside, 0.0, 0.0026, "Mouth"), (lips, 1.0, 0.0021, "Lips")):
            if mat is None:
                continue
            o = C.mesh_from_bmesh(nm, mesh(rows(grow=grow), out))
            C.set_mat(o, mat)
            o.shape_key_add(name="Basis")
            for key, args in SHAPES:
                a = list(args) + [0.0] * (4 - len(args))
                bm = mesh(rows(a[0], a[1], a[2], a[3], grow=grow), out)
                cos = [v.co.copy() for v in bm.verts]
                bm.free()
                k = o.shape_key_add(name=key)
                k.value = 0.0
                for i, co in enumerate(cos):
                    k.data[i].co = co
            self.rigid.append((o, "Head"))
            objs.append(o)
        return objs

    # ------------------------------------------------------------ skeleton, binding, export
    def rig(self):
        arm = bpy.data.objects.new("Rig", bpy.data.armatures.new("Rig"))
        C.link(arm)
        B = [("Hips", (0, 0, HIP_Z), (0, 0, 0.9), None),
             ("Spine", (0, 0, 0.9), (0, 0, 1.0), "Hips"),
             ("Spine1", (0, 0, 1.0), (0, 0, 1.1), "Spine"),
             ("Spine2", (0, 0, 1.1), (0, 0, 1.27), "Spine1"),
             ("Neck", (0, 0, 1.30), (0, 0.003, 1.40), "Spine2"),
             ("Head", (0, 0.003, 1.40), (0, 0, 1.64), "Neck")]
        for s, n in ((1, "Left"), (-1, "Right")):
            sh, el, wr, d = self.arm_pts(s)
            lx = self.LEGX
            B += [(n + "Shoulder", (0.03 * s, 0, 1.25), tuple(sh), "Spine2"),
                  (n + "Arm", tuple(sh), tuple(el), n + "Shoulder"),
                  (n + "ForeArm", tuple(el), tuple(wr), n + "Arm"),
                  (n + "Hand", tuple(wr), tuple(wr + d * 0.09), n + "ForeArm"),
                  (n + "HandMiddle1", tuple(wr + d * 0.09), tuple(wr + d * 0.17), n + "Hand"),
                  (n + "UpLeg", (lx[0] * s, 0, HIP_Z - 0.03), (lx[1] * s, -0.008, 0.43), "Hips"),
                  (n + "Leg", (lx[1] * s, -0.008, 0.43), (lx[2] * s, 0, 0.1), n + "UpLeg"),
                  (n + "Foot", (lx[2] * s, 0, 0.1), (lx[2] * s, -0.13, 0.03), n + "Leg"),
                  (n + "ToeBase", (lx[2] * s, -0.13, 0.03), (lx[2] * s, -0.17, 0.03), n + "Foot")]
        C.add_bones(arm, B)
        self.arm = arm
        return arm

    def bind_rigid(self, obj, bone):
        self.rigid.append((obj, bone))

    def bind_auto(self, obj):
        self.auto.append(obj)

    def bind_blend(self, obj, fn):
        """Weights from a function of the vertex position: fn(co) -> {bone: weight} (long hair: head, then back)."""
        self.blend = getattr(self, "blend", []) + [(obj, fn)]

    def finish(self, path):
        arm = self.arm or self.rig()
        for o in self.auto:
            C.bind_auto(o, arm)
        for o, bone in self.rigid:
            C.bind_rigid(o, arm, bone)
        for o, fn in getattr(self, "blend", []):
            groups = {}
            for v in o.data.vertices:
                for bone, wt in fn(o.matrix_world @ v.co).items():
                    g = groups.get(bone) or o.vertex_groups.new(name=bone)
                    groups[bone] = g
                    g.add([v.index], wt, "REPLACE")
            o.parent = arm
            m = o.modifiers.new("arm", "ARMATURE"); m.object = arm
        zs = [(o.matrix_world @ v.co).z for o in bpy.data.objects if o.type == "MESH" for v in o.data.vertices]
        print("height", round(max(zs) - min(zs), 3), "min", round(min(zs), 3))
        path.parent.mkdir(parents=True, exist_ok=True)
        C.export_glb(path)
        print("wrote", path, path.stat().st_size // 1024, "KB")


# ---------------------------------------------------------------- hair
def _push_out(p, objs, gap):
    """Move p out of (or `gap` metres clear of) the surfaces of objs."""
    for o in objs:
        ok, loc, nrm, _ = o.closest_point_on_mesh(p)
        if not ok:
            continue
        d = p - loc
        inside = d.dot(nrm) < 0
        if inside or d.length < gap:
            p = loc + nrm * gap
    return p


def hair_clumps(F, name, *, pole_tilt=(0.25, 0.3), r=0.015, off=0.012, step=0.06, n_az=56,
                scalp_end=lambda aw: 1.45, fall=None, sweep=lambda aw: 0.0, wave=0.0, voxel=0.0035,
                collide=(), crown=1.0, dec=0.3, seed=1, face_clear=0.0, thick=lambda aw: 1.0, hug=False):
    """A head of hair as one smooth volume: clumps start at a parting (a pole on the scalp, tilted to the side and
    the front by pole_tilt radians), follow the scalp `off` metres out until they are below scalp_end(aw) metres
    (aw: the clump's direction round the head, 0 the face, +-pi the back), then fall(aw, p) -> end point or None
    (short hair), keeping clear of the collide objects. Joined, voxel-remeshed (the clumps leave grooves), lightly
    smoothed and decimated."""
    import random
    rnd = random.Random(seed)
    HC = F.HC
    rx, ry, rz = (0.14 * k for k in F.HEADS)
    tilt = Matrix.Rotation(pole_tilt[0], 3, "Y") @ Matrix.Rotation(-pole_tilt[1], 3, "X")  # pole toward +x, front

    def scalp(th, a, o):
        d = tilt @ Vector((math.sin(th) * math.sin(a), -math.sin(th) * math.cos(a), math.cos(th)))
        k = 1 + o / 0.14
        return HC + Vector((d.x * rx * k, d.y * ry * k, d.z * rz * k))

    tubes = []
    for layer, (o_, rr, th0) in enumerate(((off, r, 0.05), (off * 0.45, r * 0.85, 0.25))):
        for i in range(n_az):
            a0 = 2 * math.pi * (i + 0.5 * layer + rnd.uniform(-0.2, 0.2)) / n_az
            mid = scalp(1.0, a0, 0)
            aw = math.atan2(mid.x, -(mid.y))
            sw = sweep(aw)
            rr = (r if layer == 0 else r * 0.85) * thick(aw)
            pts, th = [scalp(th0, a0, o_ * 0.6)], th0
            zend = scalp_end(aw)
            if layer:                                                   # the under layer: volume on the crown only
                zend = max(zend + 0.03, 1.6)
            while th < 2.9:
                th += step
                p = scalp(th, a0 + sw * (th - th0), o_ * (1 + 0.5 * crown * math.sin(min(th, 1.6))))
                if hug:                                                  # short hair: hug the skull where it narrows
                    ok, loc, nrm, _ = F.head_obj.closest_point_on_mesh(p)
                    if ok:
                        p = loc + nrm * o_ * (1 + 0.5 * crown * max(0.0, nrm.z))
                else:
                    p = _push_out(p, [F.head_obj], o_)
                if face_clear and fall is not None and p.z < 1.6 and p.y < -0.04 and abs(p.x) < face_clear + 0.01 and len(pts) > 2:
                    break                                          # at the edge of the face: fall from here
                pts.append(p)
                zhere = scalp_end(math.atan2(p.x, -(p.y - HC.y)))       # the trim line where the clump is now
                if layer:
                    zhere = max(zhere + 0.03, 1.6)
                if p.z < zhere:
                    break
            if fall is not None and layer == 0:
                end = fall(aw, pts[-1])
                if end is not None:
                    a = pts[-1]
                    tan = (pts[-1] - pts[-2]).normalized()
                    tan.z = min(tan.z, -0.6); tan.normalize()                # onward and down, never back up
                    L = (a - end).length
                    n = max(4, int(L / 0.03))
                    b1, b2 = a + tan * L * 0.35, end + Vector((0, 0, L * 0.45))
                    side = Vector((math.cos(aw), math.sin(aw), 0))
                    for k in range(1, n + 1):
                        t = k / n
                        u = 1 - t                                          # a cubic curve: leaves the scalp smoothly
                        q = a * u ** 3 + b1 * 3 * u * u * t + b2 * 3 * u * t * t + end * t ** 3
                        q += side * wave * math.sin(t * 7 + i) * t
                        if face_clear and abs(q.x) < face_clear and q.y < 0.0 and 1.3 < q.z < 1.62:
                            q.x = math.copysign(face_clear, q.x if abs(q.x) > 1e-4 else aw)
                        q = _push_out(q, list(collide) + [F.head_obj], rr * 1.1)
                        pts.append(q)
            m = len(pts)
            tipr = 0.25 if (len(pts) > 12 or layer) else 0.5                     # long clumps taper to a point, a fringe stays soft
            rs = [rr * (1.0 if j < m * 0.7 else max(tipr, 1 - (j - m * 0.7) / (m * 0.3) * 0.75)) for j in range(m)]
            rs[0] = rr * 0.7
            for _ in range(3):                                        # round the corners (Chaikin), so no pinches
                if len(pts) < 3:
                    break
                P2, R2 = [pts[0]], [rs[0]]
                for j in range(len(pts) - 1):
                    P2 += [pts[j].lerp(pts[j + 1], 0.25), pts[j].lerp(pts[j + 1], 0.75)]
                    R2 += [rs[j] * 0.75 + rs[j + 1] * 0.25, rs[j] * 0.25 + rs[j + 1] * 0.75]
                P2.append(pts[-1]); R2.append(rs[-1])
                pts, rs = P2, R2
            if m >= 2:
                tubes.append(C.tube("clump", pts, rs, seg=8))
    capm = C.uv_sphere("undercap", 1.0, loc=HC, seg=64, rings=40)       # a shell under the clumps, trimmed like them
    k = 1 + off * 0.9 / 0.14
    for v in capm.data.vertices:
        d = v.co - HC
        v.co = HC + Vector((d.x * rx * k, d.y * ry * k, d.z * rz * k))
        ok, loc, nrm, _ = F.head_obj.closest_point_on_mesh(v.co)
        if ok and hug:
            v.co = loc + nrm * off * 0.5
    bm = bmesh.new(); bm.from_mesh(capm.data)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < scalp_end(math.atan2(v.co.x, -(v.co.y - HC.y))) + 0.006],
                     context="VERTS")
    bm.to_mesh(capm.data); bm.free()
    sol = capm.modifiers.new("thick", "SOLIDIFY"); sol.thickness = 0.01; sol.offset = 1
    C.apply_mods(capm)
    tubes.append(capm)
    tubes.append(C.uv_sphere("crown", r * 1.6, loc=scalp(0.0, 0.0, off * 0.5), seg=16, rings=10))
    h = C.join(tubes, name)
    rm = h.modifiers.new("remesh", "REMESH"); rm.mode = "VOXEL"; rm.voxel_size = voxel
    sm = h.modifiers.new("soft", "SMOOTH"); sm.factor = 0.7; sm.iterations = 8
    dm = h.modifiers.new("dec", "DECIMATE"); dm.ratio = dec
    C.apply_mods(h)
    for p in h.data.polygons:
        p.use_smooth = True
    return h
