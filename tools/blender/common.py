"""Shared helpers for the Blender build scripts (run headless: python3 tools/blender/build_rahul.py).

Blender's own Python module `bpy` (pip install bpy) builds the meshes; nothing here opens a window.
Units are metres, Z up, the character faces -Y (the glTF export turns that into +Z forward, Y up, as the
three.js stage expects).
"""
import math

import bpy  # first: it makes bmesh importable
import bmesh
import numpy as np
from mathutils import Matrix, Vector


def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def link(obj):
    bpy.context.scene.collection.objects.link(obj)
    return obj


def activate(obj):
    for o in bpy.context.selected_objects:
        o.select_set(False)
    obj.select_set(True)
    bpy.context.view_layer.objects.active = obj


def apply_mods(obj):
    activate(obj)
    for m in list(obj.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def smooth(obj, level=2, apply=True):
    m = obj.modifiers.new("sub", "SUBSURF")
    m.levels = m.render_levels = level
    if apply:
        apply_mods(obj)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def mesh_from_bmesh(name, bm):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return link(bpy.data.objects.new(name, me))


def skin_tube(name, verts, edges, radii, level=2):
    """A smooth organic tube body from a skeleton of points: the Skin modifier, then subdivision."""
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], edges, [])
    obj = link(bpy.data.objects.new(name, me))
    obj.modifiers.new("skin", "SKIN")
    sk = me.skin_vertices[0].data
    for i, r in enumerate(radii):
        sk[i].radius = r if isinstance(r, (tuple, list)) else (r, r)
    sk[0].use_root = True
    sub = obj.modifiers.new("sub", "SUBSURF")
    sub.levels = sub.render_levels = level
    apply_mods(obj)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def uv_sphere(name, r, loc=(0, 0, 0), scale=(1, 1, 1), seg=32, rings=16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=rings, radius=r)
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[1], v.co.z * scale[2])) + Vector(loc)
    obj = mesh_from_bmesh(name, bm)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def rounded_box(name, size, loc=(0, 0, 0), bevel=0.3, level=2):
    """A box with soft edges (bevel then subdivision): shoes, pockets, seats."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    obj = mesh_from_bmesh(name, bm)
    b = obj.modifiers.new("bev", "BEVEL")
    b.width = min(size) * bevel
    b.segments = 3
    smooth(obj, level)
    obj.location = loc
    activate(obj)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return obj


def torus(name, R, r, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), seg=(40, 12)):
    bm = bmesh.new()
    verts = []
    for i in range(seg[0]):
        a = 2 * math.pi * i / seg[0]
        for j in range(seg[1]):
            b = 2 * math.pi * j / seg[1]
            verts.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
    for i in range(seg[0]):
        for j in range(seg[1]):
            a = verts[i * seg[1] + j]
            b = verts[((i + 1) % seg[0]) * seg[1] + j]
            c = verts[((i + 1) % seg[0]) * seg[1] + (j + 1) % seg[1]]
            d = verts[i * seg[1] + (j + 1) % seg[1]]
            bm.faces.new((a, b, c, d))
    obj = mesh_from_bmesh(name, bm)
    obj.scale = scale
    obj.rotation_euler = rot
    obj.location = loc
    activate(obj)
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def tube(name, pts, r, seg=12, caps=True):
    """A round tube along a polyline (r: one radius or one per point)."""
    rs = r if isinstance(r, (list, tuple)) else [r] * len(pts)
    bm = bmesh.new()
    rings = []
    P = [Vector(p) for p in pts]
    for i, p in enumerate(P):
        d = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        a = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
        u = d.cross(a).normalized()
        w = d.cross(u).normalized()
        rings.append([bm.verts.new(p + rs[i] * (math.cos(2 * math.pi * k / seg) * u + math.sin(2 * math.pi * k / seg) * w))
                      for k in range(seg)])
    for i in range(len(rings) - 1):
        for k in range(seg):
            bm.faces.new((rings[i][k], rings[i][(k + 1) % seg], rings[i + 1][(k + 1) % seg], rings[i + 1][k]))
    if caps:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])
    obj = mesh_from_bmesh(name, bm)
    for p in obj.data.polygons:
        p.use_smooth = True
    return obj


def join(objs, name=None):
    activate(objs[0])
    for o in objs[1:]:
        o.select_set(True)
    bpy.ops.object.join()
    o = bpy.context.view_layer.objects.active
    if name:
        o.name = o.data.name = name
    return o


# ---------------------------------------------------------------- materials
def _img(name, arr):
    h, w = arr.shape[:2]
    img = bpy.data.images.new(name, w, h, alpha=False)
    rgba = np.ones((h, w, 4), np.float32)
    rgba[..., :3] = arr[..., :3]
    img.pixels.foreach_set(rgba.ravel())
    img.pack()
    return img


def knit_normal(name="knit", n=256, rib=24, depth=0.35):
    """A tiling knit/denim weave normal map (numpy), so fabric catches the light like cloth."""
    y, x = np.mgrid[0:n, 0:n] / n
    hgt = np.sin(2 * np.pi * rib * x) * 0.5 + 0.25 * np.sin(2 * np.pi * rib * 2 * y + 1.3 * np.sin(2 * np.pi * rib * x))
    rng = np.random.default_rng(3)
    hgt += 0.15 * rng.standard_normal((n, n))
    gx = np.roll(hgt, -1, 1) - np.roll(hgt, 1, 1)
    gy = np.roll(hgt, -1, 0) - np.roll(hgt, 1, 0)
    nx, ny, nz = -gx * depth, -gy * depth, np.ones_like(hgt)
    L = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2)
    return _img(name, np.dstack([nx / L * 0.5 + 0.5, ny / L * 0.5 + 0.5, nz / L * 0.5 + 0.5]))


def material(name, color, rough=0.6, metal=0.0, normal_img=None, normal_scale=8.0, strength=0.6, emission=None):
    """A Principled BSDF material the glTF exporter understands (base colour, roughness, metal, normal map)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    c = [((v / 255.0) ** 2.2) for v in color] + [1.0]          # sRGB -> linear
    bsdf.inputs["Base Color"].default_value = c
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    if emission:
        bsdf.inputs["Emission Color"].default_value = [((v / 255.0) ** 2.2) for v in emission] + [1.0]
        bsdf.inputs["Emission Strength"].default_value = 1.0
    if normal_img is not None:
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.image = normal_img
        tex.image.colorspace_settings.name = "Non-Color"
        mapn = nt.nodes.new("ShaderNodeMapping")
        mapn.inputs["Scale"].default_value = (normal_scale, normal_scale, normal_scale)
        coord = nt.nodes.new("ShaderNodeTexCoord")
        nt.links.new(coord.outputs["UV"], mapn.inputs["Vector"])
        nt.links.new(mapn.outputs["Vector"], tex.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = strength
        nt.links.new(tex.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def set_mat(obj, m):
    obj.data.materials.clear()
    obj.data.materials.append(m)


def box_uv(obj, size=0.25):
    """Simple cube-projection UVs (for the tiling fabric normal maps)."""
    activate(obj)
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.select_all(action="SELECT")
    bpy.ops.uv.cube_project(cube_size=size)
    bpy.ops.object.mode_set(mode="OBJECT")


# ---------------------------------------------------------------- rig
def add_bones(arm_obj, bones):
    """bones: [(name, head, tail, parent or None)], in edit mode."""
    activate(arm_obj)
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm_obj.data.edit_bones
    for name, h, t, parent in bones:
        b = eb.new(name)
        b.head, b.tail = Vector(h), Vector(t)
        if parent:
            b.parent = eb[parent]
            b.use_connect = (Vector(h) - eb[parent].tail).length < 1e-4
    bpy.ops.object.mode_set(mode="OBJECT")


def bind_auto(obj, arm_obj):
    """Skin weights from bone heat (smooth falloff round the joints)."""
    activate(obj)
    arm_obj.select_set(True)
    bpy.context.view_layer.objects.active = arm_obj
    bpy.ops.object.parent_set(type="ARMATURE_AUTO")
    # any piece the bone heat missed (a loose thumb, say) follows its nearest bone
    heads = {b.name: (arm_obj.matrix_world @ b.head_local, arm_obj.matrix_world @ b.tail_local) for b in arm_obj.data.bones}

    def seg_d(p, a, b):
        ab = b - a
        t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
        return (a + ab * t - p).length
    groups = {g.index: g for g in obj.vertex_groups}
    for v in obj.data.vertices:
        if sum(g.weight for g in v.groups if g.group in groups) < 1e-3:
            p = obj.matrix_world @ v.co
            best = min(heads, key=lambda n: seg_d(p, *heads[n]))
            vg = obj.vertex_groups.get(best) or obj.vertex_groups.new(name=best)
            vg.add([v.index], 1.0, "REPLACE")


def bind_rigid(obj, arm_obj, bone):
    """The whole object follows one bone (eyes, hair, glasses, shoes...)."""
    vg = obj.vertex_groups.new(name=bone)
    vg.add(list(range(len(obj.data.vertices))), 1.0, "REPLACE")
    obj.parent = arm_obj
    m = obj.modifiers.new("arm", "ARMATURE")
    m.object = arm_obj


def shape_key(obj, name, fn):
    """Add shape key `name`: fn(co: Vector) -> new co (in object space)."""
    if not obj.data.shape_keys:
        obj.shape_key_add(name="Basis")
    k = obj.shape_key_add(name=name)
    k.value = 0.0
    for i, v in enumerate(obj.data.vertices):
        k.data[i].co = fn(v.co.copy())
    return k


def export_glb(path):
    bpy.ops.export_scene.gltf(filepath=str(path), export_format="GLB", export_skins=True, export_morph=True,
                              export_apply=False, export_yup=True, export_animations=False)
