"""
Armure medievale pour personnage Roblox R6 - generateur Blender.

Lancer dans Blender :  onglet Scripting > Ouvrir ce fichier > Run Script
Ou en ligne de commande :  blender -b -P generer_armure.py -- <dossier_sortie>
(ou avec le module pip "bpy" :  python generer_armure.py <dossier_sortie>)

Unites : 1 unite Blender = 1 stud Roblox.
Repere Blender : Z vers le haut, le personnage regarde vers -Y,
son cote GAUCHE est en +X (convention Blender / Roblox habituelle).

Le rig R6 de reference (centres des membres, en studs) :
  Head (0,0,4.5)  Torso (0,0,3)  Left Arm (1.5,0,3)  Right Arm (-1.5,0,3)
  Left Leg (0.5,0,1)  Right Leg (-0.5,0,1)

Chaque objet exporte s'appelle <Membre>_<Matiere> (ex. "LeftArm_Steel") :
une seule matiere par objet, pour que Roblox puisse lui donner couleur
et Material sans texture. Le script Lua genere a cote (ArmureR6.server.lua)
soude chaque piece au bon membre.
"""
import bpy
import bmesh
import math
import os
import sys
from mathutils import Vector, Matrix

# ---------------------------------------------------------------- sortie
def _out_dir():
    argv = sys.argv
    if "--" in argv:
        rest = argv[argv.index("--") + 1:]
        if rest:
            return os.path.abspath(rest[0])
    if not bpy.app.background and bpy.data.filepath:
        return os.path.dirname(bpy.data.filepath)
    if bpy.app.background and len(argv) > 1 and not argv[-1].endswith((".py", ".blend")):
        return os.path.abspath(argv[-1])
    return os.path.join(os.path.expanduser("~"), "ArmureR6")


OUT = _out_dir()
os.makedirs(OUT, exist_ok=True)
RENDER = os.environ.get("ARMURE_RENDER", "1") != "0"

# ---------------------------------------------------------------- scene
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
scene.unit_settings.system = 'METRIC'
scene.unit_settings.scale_length = 1.0

CENTERS = {
    "Head": Vector((0, 0, 4.5)),
    "Torso": Vector((0, 0, 3.0)),
    "LeftArm": Vector((1.5, 0, 3.0)),
    "RightArm": Vector((-1.5, 0, 3.0)),
    "LeftLeg": Vector((0.5, 0, 1.0)),
    "RightLeg": Vector((-0.5, 0, 1.0)),
}
ROBLOX_PART = {
    "Head": "Head", "Torso": "Torso",
    "LeftArm": "Left Arm", "RightArm": "Right Arm",
    "LeftLeg": "Left Leg", "RightLeg": "Right Leg",
}

# ---------------------------------------------------------------- primitives (bmesh)
def xf(bm, m):
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return bm


def about(pivot, rot):
    p = Vector(pivot)
    return Matrix.Translation(p) @ rot @ Matrix.Translation(-p)


def box(mn, mx, bevel=0.0, segs=2):
    mn, mx = Vector(mn), Vector(mx)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=mx - mn, verts=bm.verts)
    if bevel > 0:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=segs,
                        profile=0.5, affect='EDGES', clamp_overlap=True)
    bmesh.ops.translate(bm, vec=(mn + mx) / 2, verts=bm.verts)
    return bm


def lathe(profile, segs=24, center=(0, 0, 0), sx=1.0, sy=1.0, phase=0.0):
    """Revolution autour de Z. profile = [(rayon, z_absolu), ...] du pole bas au pole haut."""
    cx, cy, cz = center
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-6:
            rings.append([bm.verts.new((cx, cy, cz + z))])
        else:
            ring = []
            for i in range(segs):
                a = phase + 2 * math.pi * i / segs
                ring.append(bm.verts.new((cx + r * sx * math.cos(a),
                                          cy + r * sy * math.sin(a), cz + z)))
            rings.append(ring)
    for A, B in zip(rings, rings[1:]):
        if len(A) == 1 and len(B) == 1:
            continue
        if len(A) == 1:
            for i in range(segs):
                bm.faces.new((A[0], B[(i + 1) % segs], B[i]))
        elif len(B) == 1:
            for i in range(segs):
                bm.faces.new((A[i], A[(i + 1) % segs], B[0]))
        else:
            for i in range(segs):
                bm.faces.new((A[i], A[(i + 1) % segs], B[(i + 1) % segs], B[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def ellipsoid(center, radii, segs=20, rings=10, half=False):
    rx, ry, rz = radii
    t0 = math.pi / 2 if half else 0.0
    prof = []
    if half:
        prof.append((0.0, 0.0))
    for k in range(rings + 1):
        t = t0 + (math.pi - t0) * k / rings
        prof.append((math.sin(t), -math.cos(t) * rz))
    return lathe(prof, segs, center=center, sx=rx, sy=ry)


def catmull(pts, vals, sub=4):
    P = [Vector(p) for p in pts]
    out_p, out_v = [], []
    n = len(P)
    for i in range(n - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, n - 1)]
        for s in range(sub):
            t = s / sub
            t2, t3 = t * t, t * t * t
            out_p.append(0.5 * ((2 * p1) + (-p0 + p2) * t +
                                (2 * p0 - 5 * p1 + 4 * p2 - p3) * t2 +
                                (-p0 + 3 * p1 - 3 * p2 + p3) * t3))
            out_v.append(vals[i] + (vals[i + 1] - vals[i]) * t)
    out_p.append(P[-1])
    out_v.append(vals[-1])
    return out_p, out_v


def tube(path, radii, sides=8, closed=False, ref=(0, 0, 1), aspect=(1.0, 1.0)):
    pts = [Vector(p) for p in path]
    n = len(pts)
    if isinstance(radii, (int, float)):
        radii = [radii] * n
    ref = Vector(ref)
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        if closed:
            t = pts[(i + 1) % n] - pts[i - 1]
        else:
            t = pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]
        t.normalize()
        nrm = t.cross(ref)
        if nrm.length < 1e-4:
            nrm = t.cross(Vector((1, 0, 0)))
        nrm.normalize()
        b = t.cross(nrm)
        ring = []
        for k in range(sides):
            a = 2 * math.pi * k / sides
            ring.append(bm.verts.new(p + radii[i] * (aspect[0] * math.cos(a) * nrm +
                                                     aspect[1] * math.sin(a) * b)))
        rings.append(ring)
    for i in range(n if closed else n - 1):
        A, B = rings[i], rings[(i + 1) % n]
        for k in range(sides):
            bm.faces.new((A[k], A[(k + 1) % sides], B[(k + 1) % sides], B[k]))
    if not closed:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def ellipse_path(center, rx, ry, n=32, plane='XY'):
    cx, cy, cz = center
    pts = []
    for i in range(n):
        a = 2 * math.pi * i / n
        u, v = rx * math.cos(a), ry * math.sin(a)
        if plane == 'XY':
            pts.append((cx + u, cy + v, cz))
        else:  # XZ
            pts.append((cx + u, cy, cz + v))
    return pts


def sheet(fn, nu, nv, thick):
    """Plaque epaisse a partir d'une surface parametrique fn(u,v)->Vector (epaisseur en +Y)."""
    bm = bmesh.new()
    F = [[bm.verts.new(fn(i / nu, j / nv)) for j in range(nv + 1)] for i in range(nu + 1)]
    B = [[bm.verts.new(fn(i / nu, j / nv) + Vector((0, thick, 0))) for j in range(nv + 1)]
         for i in range(nu + 1)]
    for i in range(nu):
        for j in range(nv):
            bm.faces.new((F[i][j], F[i + 1][j], F[i + 1][j + 1], F[i][j + 1]))
            bm.faces.new((B[i][j], B[i][j + 1], B[i + 1][j + 1], B[i + 1][j]))
    border = [(i, 0) for i in range(nu)] + [(nu, j) for j in range(nv)] + \
             [(i, nv) for i in range(nu, 0, -1)] + [(0, j) for j in range(nv, 0, -1)]
    for k in range(len(border)):
        (i0, j0), (i1, j1) = border[k], border[(k + 1) % len(border)]
        bm.faces.new((F[i0][j0], F[i1][j1], B[i1][j1], B[i0][j0]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def boolean_diff(bm_a, bm_b):
    sc = bpy.context.scene.collection
    me_a, me_b = bpy.data.meshes.new("_a"), bpy.data.meshes.new("_b")
    bm_a.to_mesh(me_a)
    bm_b.to_mesh(me_b)
    oa, ob = bpy.data.objects.new("_a", me_a), bpy.data.objects.new("_b", me_b)
    sc.objects.link(oa)
    sc.objects.link(ob)
    mod = oa.modifiers.new("cut", 'BOOLEAN')
    mod.operation = 'DIFFERENCE'
    mod.object = ob
    try:
        mod.solver = 'EXACT'
    except TypeError:
        pass
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(oa.evaluated_get(dg))
    res = bmesh.new()
    res.from_mesh(me)
    for o in (oa, ob):
        bpy.data.objects.remove(o)
    for m in (me_a, me_b, me):
        bpy.data.meshes.remove(m)
    bm_a.free()
    bm_b.free()
    return res


# ---------------------------------------------------------------- groupes (membre, matiere)
GROUPS = {}


def add(part, mat, bm):
    dst = GROUPS.setdefault((part, mat), bmesh.new())
    vmap = {v: dst.verts.new(v.co) for v in bm.verts}
    for f in bm.faces:
        try:
            dst.faces.new([vmap[v] for v in f.verts])
        except ValueError:
            pass
    bm.free()


Ry = lambda deg: Matrix.Rotation(math.radians(deg), 4, 'Y')
Rx = lambda deg: Matrix.Rotation(math.radians(deg), 4, 'X')

# ================================================================ CASQUE (Head)
helm_prof = [(0, 3.92), (0.72, 3.92), (0.735, 4.15), (0.735, 4.85)]
for k in range(1, 9):
    a = k / 8 * math.pi / 2
    helm_prof.append((0.735 * math.cos(a) if k < 8 else 0.0, 4.85 + 0.56 * math.sin(a)))
helm = lathe(helm_prof, 28, phase=math.pi / 28)
helm = boolean_diff(helm, box((-0.42, -1.0, 4.52), (0.42, -0.45, 4.64)))   # fente des yeux
helm = boolean_diff(helm, box((-0.05, -1.0, 4.12), (0.05, -0.45, 4.52)))   # fente respiration
for side in (-1, 1):                                                       # trous d'aeration
    for row in range(3):
        for col in range(2):
            x = side * (0.18 + 0.1 * col)
            z = 4.2 + 0.09 * row
            hole = lathe([(0, 0), (0.025, 0), (0.025, 0.6), (0, 0.6)], 6, center=(0, 0, 0))
            xf(hole, Matrix.Translation((x, -0.4, z)) @ Rx(90))
            helm = boolean_diff(helm, hole)
add("Head", "Steel", helm)
add("Head", "Dark", box((-0.42, -0.55, 4.52), (0.42, -0.45, 4.64)))
add("Head", "Dark", box((-0.05, -0.55, 4.12), (0.05, -0.45, 4.52)))
for side in (-1, 1):
    for row in range(3):
        for col in range(2):
            x = side * (0.18 + 0.1 * col)
            z = 4.2 + 0.09 * row
            add("Head", "Dark", box((x - 0.03, -0.62, z - 0.03), (x + 0.03, -0.55, z + 0.03)))
# bordure doree + crete
add("Head", "Gold", tube(ellipse_path((0, 0, 3.95), 0.74, 0.74, 36), 0.045, 6, closed=True))
crest = [(0, -0.745, 4.68), (0, -0.745, 4.85)]
for k in range(1, 16):
    a = k / 16 * math.pi
    crest.append((0, -0.745 * math.cos(a), 4.85 + 0.57 * math.sin(a)))
crest += [(0, 0.745, 4.85), (0, 0.745, 4.0)]
add("Head", "Gold", tube(crest, 0.1, 6, ref=(1, 0, 0), aspect=(0.35, 0.9)))
add("Head", "Gold", lathe([(0, 5.3), (0.09, 5.3), (0.09, 5.5), (0, 5.5)], 10))
# plumet
pp, pr = catmull([(0, 0.0, 5.35), (0, 0.06, 5.65), (0, 0.26, 5.92), (0, 0.56, 6.03),
                  (0, 0.86, 5.9), (0, 1.05, 5.6), (0, 1.12, 5.25)],
                 [0.07, 0.14, 0.18, 0.17, 0.13, 0.08, 0.025], sub=4)
add("Head", "Cloth", tube(pp, pr, 10, ref=(1, 0, 0), aspect=(1.0, 0.55)))

# ================================================================ PLASTRON (Torso)
add("Torso", "Steel", box((-1.05, -0.6, 2.08), (1.05, 0.6, 4.02), bevel=0.12, segs=3))
add("Torso", "Steel", ellipsoid((0, -0.52, 3.15), (0.95, 0.21, 0.75), 24, 12))
add("Torso", "Steel", lathe([(0, 3.9), (0.68, 3.9), (0.66, 4.05), (0.56, 4.16), (0, 4.16)], 24))
add("Torso", "Gold", tube(ellipse_path((0, 0, 3.93), 0.69, 0.69, 32), 0.035, 6, closed=True))


def breast_y(x, z):
    k = 1 - (x / 0.95) ** 2 - ((z - 3.15) / 0.75) ** 2
    return -0.52 - 0.21 * math.sqrt(max(k, 0.0))


def emblem_bar(mn, mx):
    bm = box((mn[0], -0.9, mn[1]), (mx[0], -0.5, mx[1]))
    bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=6, use_grid_fill=True)
    for v in bm.verts:
        s = breast_y(v.co.x, v.co.z)
        v.co.y = s - 0.035 if v.co.y < -0.7 else s + 0.03
    return bm


add("Torso", "Gold", emblem_bar((-0.07, 2.75), (0.07, 3.6)))
add("Torso", "Gold", emblem_bar((-0.3, 3.22), (-0.07, 3.36)))
add("Torso", "Gold", emblem_bar((0.07, 3.22), (0.3, 3.36)))
# ceinture + boucle
add("Torso", "Leather", box((-1.09, -0.66, 1.98), (1.09, 0.66, 2.24), bevel=0.03))
add("Torso", "Gold", box((-0.17, -0.72, 2.0), (0.17, -0.64, 2.22), bevel=0.02))
add("Torso", "Leather", box((-0.08, -0.74, 2.06), (0.08, -0.70, 2.16)))
# tassettes
for s in (-1, 1):
    for (zc, yc, ang) in ((1.9, -0.68, -12), (1.63, -0.74, -15)):
        lame = box((s * 0.5 - 0.46, yc - 0.035, zc - 0.16), (s * 0.5 + 0.46, yc + 0.035, zc + 0.16),
                   bevel=0.025)
        xf(lame, about((s * 0.5, yc, zc + 0.16), Rx(ang)))
        add("Torso", "Steel", lame)
    for dx in (-0.36, 0.36):
        add("Torso", "Gold", ellipsoid((s * 0.5 + dx, -0.715, 2.0), (0.035, 0.035, 0.035), 8, 4))
# cape
def cape(u, v):
    x = (-1.0 + 2.0 * u) * (1.0 + 0.35 * v)
    z = 3.98 + (0.35 - 3.98) * v
    y = 0.64 + 0.38 * v ** 1.3 + 0.08 * math.sin(math.pi * u) + 0.07 * v * math.sin(u * 2 * math.pi * 3)
    return Vector((x, y, z))


add("Torso", "Cloth", sheet(cape, 18, 12, 0.05))
for s in (-1, 1):  # agrafes
    c = ellipsoid((0, 0, 0), (0.11, 0.04, 0.11), 12, 6)
    xf(c, Matrix.Translation((s * 0.62, -0.62, 3.78)))
    add("Torso", "Gold", c)
    add("Torso", "Leather", box((s * 0.62 - 0.07, -0.63, 3.8), (s * 0.62 + 0.07, 0.66, 4.04)))

# ================================================================ BRAS GAUCHE (+X), miroir pour le droit
P = (1.5, 0, 3.65)
TILT = 12
cap = ellipsoid(P, (0.86, 0.84, 0.72), 24, 8, half=True)
xf(cap, about(P, Ry(TILT)))
add("LeftArm", "Steel", cap)
rim = tube(ellipse_path(P, 0.87, 0.85, 32), 0.04, 6, closed=True)
xf(rim, about(P, Ry(TILT)))
add("LeftArm", "Gold", rim)
stud = ellipsoid((1.5, 0, 4.37), (0.07, 0.07, 0.05), 10, 5)
xf(stud, about(P, Ry(TILT)))
add("LeftArm", "Gold", stud)
for (z0, z1, r0, r1, ang) in ((3.43, 3.65, 0.82, 0.86, 10), (3.21, 3.43, 0.78, 0.82, 8)):
    lm = lathe([(0, z0), (r0, z0), (r1, z1), (0, z1)], 24, center=(1.5, 0, 0), sy=0.95)
    xf(lm, about(P, Ry(ang)))
    add("LeftArm", "Steel", lm)
add("LeftArm", "Steel", box((0.98, -0.56, 2.58), (2.07, 0.56, 3.2), bevel=0.08))
add("LeftArm", "Gold", box((0.97, -0.575, 3.13), (2.08, 0.575, 3.21), bevel=0.02))
add("LeftArm", "Gold", box((0.97, -0.575, 2.58), (2.08, 0.575, 2.65), bevel=0.02))
add("LeftArm", "Steel", box((0.95, -0.6, 2.36), (2.1, 0.6, 2.58), bevel=0.04))
add("LeftArm", "Steel", box((0.98, -0.57, 1.9), (2.07, 0.57, 2.4), bevel=0.1))
add("LeftArm", "Steel", box((1.08, -0.63, 1.98), (1.97, -0.55, 2.12), bevel=0.03))
add("LeftArm", "Leather", box((0.99, -0.58, 2.24), (2.06, 0.58, 2.3)))

# ================================================================ JAMBE GAUCHE (+X), miroir pour la droite
add("LeftLeg", "Steel", box((-0.03, -0.6, 0.0), (1.06, 0.56, 0.34), bevel=0.08))
add("LeftLeg", "Steel", box((0.14, -0.82, 0.0), (0.94, -0.4, 0.22), bevel=0.08))
add("LeftLeg", "Steel", box((-0.04, -0.57, 0.32), (1.07, 0.55, 1.05), bevel=0.1, segs=3))
add("LeftLeg", "Steel", box((-0.04, -0.56, 1.0), (1.06, 0.54, 1.97), bevel=0.08))
add("LeftLeg", "Steel", ellipsoid((0.54, -0.56, 1.12), (0.34, 0.16, 0.24), 16, 8))
add("LeftLeg", "Gold", tube(ellipse_path((0.54, -0.6, 1.12), 0.35, 0.25, 24, 'XZ'), 0.035, 6,
                            closed=True, ref=(0, 1, 0)))
for (z0, z1) in ((0.5, 0.58), (0.82, 0.9), (1.4, 1.48)):
    add("LeftLeg", "Leather", box((-0.035, -0.59, z0), (1.08, 0.57, z1)))
    add("LeftLeg", "Gold", box((1.07, -0.08, z0 - 0.03), (1.11, 0.08, z1 + 0.03), bevel=0.01))
add("LeftLeg", "Gold", box((0.16, -0.86, 0.12), (0.92, -0.78, 0.2), bevel=0.02))

for (part, mat) in list(GROUPS):
    if part.startswith("Left"):
        m = GROUPS[(part, mat)].copy()
        bmesh.ops.scale(m, vec=(-1, 1, 1), verts=m.verts)
        bmesh.ops.reverse_faces(m, faces=m.faces)
        GROUPS[(part.replace("Left", "Right"), mat)] = m

# ---------------------------------------------------------------- materiaux
MATS = {  # couleur Blender (lineaire), metal, rugosite / couleur Roblox, Enum.Material
    "Steel":   ((0.55, 0.56, 0.58), 1.0, 0.32, (163, 162, 165), "Metal"),
    "Gold":    ((0.95, 0.62, 0.18), 1.0, 0.28, (239, 184, 56), "Metal"),
    "Leather": ((0.16, 0.07, 0.03), 0.0, 0.65, (105, 64, 40), "Leather"),
    "Cloth":   ((0.32, 0.01, 0.015), 0.0, 0.9, (117, 0, 0), "Fabric"),
    "Dark":    ((0.01, 0.01, 0.012), 0.0, 0.6, (17, 17, 17), "SmoothPlastic"),
}


def make_mat(name, col, metal, rough):
    m = bpy.data.materials.new("Armure_" + name)
    if bpy.app.version < (5, 0, 0):
        m.use_nodes = True
    bsdf = m.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*col, 1)
    bsdf.inputs["Metallic"].default_value = metal
    bsdf.inputs["Roughness"].default_value = rough
    m.diffuse_color = (*col, 1)
    return m


bl_mats = {k: make_mat(k, v[0], v[1], v[2]) for k, v in MATS.items()}


def box_uv(me, scale=0.5):
    uv = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        n = poly.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for li in poly.loop_indices:
            co = me.vertices[me.loops[li].vertex_index].co
            a, b = [(1, 2), (0, 2), (0, 1)][ax]
            uv.data[li].uv = (co[a] * scale, co[b] * scale)


armor_coll = bpy.data.collections.new("Armure_R6")
scene.collection.children.link(armor_coll)
ref_coll = bpy.data.collections.new("Reference_R6_non_exporte")
scene.collection.children.link(ref_coll)

ORDER = ["Head", "Torso", "LeftArm", "RightArm", "LeftLeg", "RightLeg"]
armor_objs, lua_rows, tris_total = [], [], 0
for part in ORDER:
    for mat in MATS:
        bm = GROUPS.get((part, mat))
        if bm is None:
            continue
        name = f"{part}_{mat}"
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        c = CENTERS[part]
        me.transform(Matrix.Translation(-c))
        for p in me.polygons:
            p.use_smooth = True
        try:
            me.set_sharp_from_angle(angle=math.radians(40))
        except Exception:
            pass
        box_uv(me)
        me.materials.append(bl_mats[mat])
        ob = bpy.data.objects.new(name, me)
        ob.location = c
        armor_coll.objects.link(ob)
        armor_objs.append(ob)
        # boite englobante (repere Blender, relatif au centre du membre)
        xs = [v.co.x for v in me.vertices]
        ys = [v.co.y for v in me.vertices]
        zs = [v.co.z for v in me.vertices]
        mn = Vector((min(xs), min(ys), min(zs)))
        mx = Vector((max(xs), max(ys), max(zs)))
        bc, sz = (mn + mx) / 2, mx - mn
        # Blender (x,y,z) -> Roblox (-x, z, y)  (avant -Y Blender = avant -Z Roblox)
        me.calc_loop_triangles()
        tris = len(me.loop_triangles)
        tris_total += tris
        lua_rows.append((name, ROBLOX_PART[part], mat,
                         (-bc.x, bc.z, bc.y), (sz.x, sz.z, sz.y), tris))

# ---------------------------------------------------------------- mannequin R6 de reference
def ref_part(name, bm, col):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    try:
        me.set_sharp_from_angle(angle=math.radians(40))
    except Exception:
        pass
    m = make_mat("Ref_" + name, col, 0.0, 0.6)
    me.materials.append(m)
    ob = bpy.data.objects.new("REF_" + name, me)
    ref_coll.objects.link(ob)
    return ob


skin = (0.8, 0.62, 0.15)
ref_part("Torso", box((-1, -0.5, 2), (1, 0.5, 4), 0.02), (0.05, 0.2, 0.6))
ref_part("LeftArm", box((1, -0.5, 2), (2, 0.5, 4), 0.02), skin)
ref_part("RightArm", box((-2, -0.5, 2), (-1, 0.5, 4), 0.02), skin)
ref_part("LeftLeg", box((0, -0.5, 0), (1, 0.5, 2), 0.02), (0.15, 0.4, 0.1))
ref_part("RightLeg", box((-1, -0.5, 0), (0, 0.5, 2), 0.02), (0.15, 0.4, 0.1))
ref_part("Head", lathe([(0, 3.9), (0.5, 3.9), (0.6, 4.0), (0.6, 5.0), (0.5, 5.1), (0, 5.1)], 24), skin)

# ---------------------------------------------------------------- export
bpy.ops.object.select_all(action='DESELECT')
for ob in armor_objs:
    ob.select_set(True)
bpy.context.view_layer.objects.active = armor_objs[0]

fbx_path = os.path.join(OUT, "ArmureMedievaleR6.fbx")
bpy.ops.export_scene.fbx(filepath=fbx_path, use_selection=True, object_types={'MESH'},
                         apply_unit_scale=True, global_scale=1.0,
                         axis_forward='-Z', axis_up='Y', bake_anim=False,
                         add_leaf_bones=False, mesh_smooth_type='FACE')
obj_path = os.path.join(OUT, "ArmureMedievaleR6.obj")
bpy.ops.wm.obj_export(filepath=obj_path, export_selected_objects=True,
                      forward_axis='NEGATIVE_Z', up_axis='Y', export_materials=True)

# ---------------------------------------------------------------- script Lua Roblox
def v3(t):
    return "Vector3.new(%.4f, %.4f, %.4f)" % t


styles = "\n".join(
    f'\t{k} = {{ Color = Color3.fromRGB({v[3][0]}, {v[3][1]}, {v[3][2]}), Material = Enum.Material.{v[4]} }},'
    for k, v in MATS.items())
rows = "\n".join(
    f'\t["{n}"] = {{ Part = "{p}", Style = "{m}", Offset = {v3(o)}, Size = {v3(s)} }},'
    for (n, p, m, o, s, _) in lua_rows)

lua = f'''--[[
	Armure medievale R6 - soudure automatique (genere par generer_armure.py)

	Installation :
	  1. Studio > Avatar (ou Accueil) > Importer 3D > ArmureMedievaleR6.fbx
	     (unites du fichier : Studs). Le modele importe doit contenir
	     les MeshParts "Head_Steel", "Torso_Gold", etc.
	  2. Renommez le modele importe "ArmureMedievale" et placez-le dans ServerStorage.
	  3. Placez ce Script dans ServerScriptService.
	  4. Parametres du jeu > Avatar > Type d'avatar : R6.

	Si l'armure apparait tournee de 180 degres (casque a l'envers), mettez ROTATE_180 = true.
]]

local Players = game:GetService("Players")
local ServerStorage = game:GetService("ServerStorage")

local TEMPLATE_NAME = "ArmureMedievale"
local ROTATE_180 = false          -- mettre true si l'armure regarde vers l'arriere
local RETIRER_CHAPEAUX = true     -- retire chapeaux / cheveux qui traverseraient le casque

local STYLES = {{
{styles}
}}

-- Offset = centre de la piece par rapport au centre du membre (studs, repere Roblox)
local PIECES = {{
{rows}
}}

local template = ServerStorage:WaitForChild(TEMPLATE_NAME)

local function trouverInfo(nom)
	if PIECES[nom] then
		return PIECES[nom]
	end
	for cle, info in pairs(PIECES) do
		if string.sub(nom, 1, #cle) == cle then
			return info
		end
	end
	return nil
end

local function equiper(character)
	local humanoid = character:WaitForChild("Humanoid")
	if humanoid.RigType ~= Enum.HumanoidRigType.R6 then
		warn("[Armure] Ce personnage n'est pas en R6, armure ignoree.")
		return
	end
	local ancienne = character:FindFirstChild("ArmureMedievale")
	if ancienne then
		ancienne:Destroy()
	end
	if RETIRER_CHAPEAUX then
		for _, acc in ipairs(character:GetChildren()) do
			if acc:IsA("Accessory") then
				acc:Destroy()
			end
		end
	end

	local armure = Instance.new("Model")
	armure.Name = "ArmureMedievale"

	for _, source in ipairs(template:GetDescendants()) do
		if source:IsA("MeshPart") then
			local info = trouverInfo(source.Name)
			local membre = info and character:WaitForChild(info.Part, 5)
			if info and membre then
				local piece = source:Clone()
				piece.Anchored = false
				piece.CanCollide = false
				piece.CanTouch = false
				piece.CanQuery = false
				piece.Massless = true
				piece.Size = info.Size
				local style = STYLES[info.Style]
				piece.Color = style.Color
				piece.Material = style.Material

				local cf = membre.CFrame * CFrame.new(info.Offset)
				if ROTATE_180 then
					cf = cf * CFrame.Angles(0, math.pi, 0)
				end
				piece.CFrame = cf

				local soudure = Instance.new("WeldConstraint")
				soudure.Part0 = membre
				soudure.Part1 = piece
				soudure.Parent = piece
				piece.Parent = armure
			elseif not info then
				warn("[Armure] Piece inconnue ignoree : " .. source.Name)
			end
		end
	end

	armure.Parent = character
end

local function surJoueur(joueur)
	joueur.CharacterAdded:Connect(function(character)
		task.wait() -- laisse le personnage finir de se charger
		equiper(character)
	end)
	if joueur.Character then
		equiper(joueur.Character)
	end
end

Players.PlayerAdded:Connect(surJoueur)
for _, joueur in ipairs(Players:GetPlayers()) do
	surJoueur(joueur)
end
'''
with open(os.path.join(OUT, "ArmureR6.server.lua"), "w", encoding="utf-8") as f:
    f.write(lua)

# ---------------------------------------------------------------- rendu d'apercu
def look_at(ob, target):
    d = Vector(target) - ob.location
    ob.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


floor_me = bpy.data.meshes.new("Sol")
fbm = lathe([(0, -0.02), (6, -0.02), (6, 0.0), (0, 0.0)], 48)
fbm.to_mesh(floor_me)
fbm.free()
floor_me.materials.append(make_mat("Sol", (0.05, 0.05, 0.055), 0.0, 0.8))
floor = bpy.data.objects.new("Sol_apercu", floor_me)
ref_coll.objects.link(floor)

world = bpy.data.worlds.new("Monde")
scene.world = world
if bpy.app.version < (5, 0, 0):
    world.use_nodes = True
bg = world.node_tree.nodes.get("Background")
if bg:
    bg.inputs["Color"].default_value = (0.32, 0.36, 0.42, 1)
    bg.inputs["Strength"].default_value = 0.7

sun = bpy.data.objects.new("Soleil", bpy.data.lights.new("Soleil", 'SUN'))
sun.data.energy = 3.5
sun.data.angle = math.radians(8)
sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
ref_coll.objects.link(sun)
fill = bpy.data.objects.new("Remplissage", bpy.data.lights.new("Remplissage", 'AREA'))
fill.data.energy = 600
fill.data.size = 6
fill.location = (-6, -4, 6)
look_at(fill, (0, 0, 3))
ref_coll.objects.link(fill)
rim_l = bpy.data.objects.new("Contre", bpy.data.lights.new("Contre", 'AREA'))
rim_l.data.energy = 500
rim_l.data.size = 4
rim_l.location = (3, 6, 6)
look_at(rim_l, (0, 0, 3))
ref_coll.objects.link(rim_l)

cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
cam.data.lens = 50
ref_coll.objects.link(cam)
scene.camera = cam

blend_path = os.path.join(OUT, "ArmureMedievaleR6.blend")
cam.location = (5.2, -9.5, 4.6)
look_at(cam, (0, 0, 2.85))
bpy.ops.wm.save_as_mainfile(filepath=blend_path)

if RENDER:
    scene.render.engine = 'CYCLES'
    scene.cycles.device = 'CPU'
    scene.cycles.samples = int(os.environ.get("ARMURE_SAMPLES", "64"))
    try:
        scene.cycles.use_denoising = True
    except Exception:
        pass
    scene.render.resolution_x = 900
    scene.render.resolution_y = 1100
    scene.render.film_transparent = False
    views = {"apercu_face": ((5.2, -9.5, 4.6), (0, 0, 2.85)),
             "apercu_dos": ((-5.6, 9.2, 4.8), (0, 0, 2.85))}
    for name, (loc, tgt) in views.items():
        cam.location = loc
        look_at(cam, tgt)
        scene.render.filepath = os.path.join(OUT, name + ".png")
        bpy.ops.render.render(write_still=True)

print("\n=== Pieces ===")
for (n, p, m, o, s, t) in lua_rows:
    print(f"{n:18s} -> {p:10s} {m:8s} tris={t:5d} size=({s[0]:.2f},{s[1]:.2f},{s[2]:.2f})")
print("Triangles total :", tris_total)
print("Sortie :", OUT)
