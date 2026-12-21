"""
Bibliotheque commune pour generer des armures Roblox R6 texturees dans Blender.

Repere : 1 unite Blender = 1 stud. Z vers le haut, le personnage regarde vers -Y,
son cote GAUCHE est en +X.

Boites des membres R6 (studs) :
  Torso    (-1,-0.5,2) -> (1,0.5,4)
  LeftArm  ( 1,-0.5,2) -> (2,0.5,4)       RightArm = miroir en X
  LeftLeg  ( 0,-0.5,0) -> (1,0.5,2)       RightLeg = miroir en X
  Head     cylindre arrondi r=0.6, z 3.9 -> 5.1 (centre de la piece Head : z=4.5)

Usage dans un fichier d'armure (voir armures/glace.py) :
    def build(A):
        A.style("Plaque", lambda S: S.mix(S.noise(6), "#8fa5d4", "#b9c9e6"))
        A.glow("Gemme", "#3aa0ff")
        A.add("Torso", "Plaque", A.wrap_band(...))
        ...
        A.mirror()          # copie Left* -> Right*
        ...                 # pieces asymetriques apres le miroir
"""
import bpy
import bmesh
import json
import math
import os
import random
from mathutils import Vector, Matrix

# ====================================================================== constantes
CENTERS = {
    "Head": Vector((0, 0, 4.5)), "Torso": Vector((0, 0, 3.0)),
    "LeftArm": Vector((1.5, 0, 3.0)), "RightArm": Vector((-1.5, 0, 3.0)),
    "LeftLeg": Vector((0.5, 0, 1.0)), "RightLeg": Vector((-0.5, 0, 1.0)),
}
ROBLOX_PART = {"Head": "Head", "Torso": "Torso", "LeftArm": "Left Arm",
               "RightArm": "Right Arm", "LeftLeg": "Left Leg", "RightLeg": "Right Leg"}
LIMB = {  # (min, max) de chaque membre
    "Torso": ((-1, -0.5, 2), (1, 0.5, 4)),
    "LeftArm": ((1, -0.5, 2), (2, 0.5, 4)), "RightArm": ((-2, -0.5, 2), (-1, 0.5, 4)),
    "LeftLeg": ((0, -0.5, 0), (1, 0.5, 2)), "RightLeg": ((-1, -0.5, 0), (0, 0.5, 2)),
}
TEX_SIZE = {"Head": 1024, "Torso": 1024, "LeftArm": 512, "RightArm": 512,
            "LeftLeg": 512, "RightLeg": 512}
ORDER = ["Head", "Torso", "LeftArm", "RightArm", "LeftLeg", "RightLeg"]


def hex_srgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def hex_lin(h):
    return tuple(((c + 0.055) / 1.055) ** 2.4 if c > 0.04045 else c / 12.92 for c in hex_srgb(h))


def hex_255(h):
    return tuple(round(c * 255) for c in hex_srgb(h))


# ====================================================================== transformations
def Rx(d): return Matrix.Rotation(math.radians(d), 4, 'X')
def Ry(d): return Matrix.Rotation(math.radians(d), 4, 'Y')
def Rz(d): return Matrix.Rotation(math.radians(d), 4, 'Z')
def T(v): return Matrix.Translation(Vector(v))


def about(pivot, m):
    """Matrice m appliquee autour du point pivot."""
    return T(pivot) @ m @ T(-Vector(pivot))


def frame(origin, xaxis, yaxis):
    """Repere local : x, y donnes, z = x ^ y. Renvoie une Matrix 4x4."""
    x = Vector(xaxis).normalized()
    y = Vector(yaxis)
    y = (y - x * y.dot(x)).normalized()
    z = x.cross(y)
    m = Matrix((x, y, z)).transposed().to_4x4()
    m.translation = Vector(origin)
    return m


def xf(bm, m):
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return bm


def merge(*bms):
    dst = bmesh.new()
    for b in bms:
        vmap = {v: dst.verts.new(v.co) for v in b.verts}
        for f in b.faces:
            try:
                dst.faces.new([vmap[v] for v in f.verts])
            except ValueError:
                pass
        b.free()
    return dst


def _finish(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


# ====================================================================== primitives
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


def limb_box(part, pad=0.05, z0=None, z1=None, bevel=0.06, inner_pad=None):
    """Boite autour d'un membre (pad = surepaisseur). inner_pad : pad cote interieur des jambes."""
    (a, b) = LIMB[part]
    mn = [a[0] - pad, a[1] - pad, a[2] if z0 is None else z0]
    mx = [b[0] + pad, b[1] + pad, b[2] if z1 is None else z1]
    if inner_pad is not None and part.endswith("Leg"):
        if part == "LeftLeg":
            mn[0] = a[0] - inner_pad
        else:
            mx[0] = b[0] + inner_pad
    return box(mn, mx, bevel=bevel)


def lathe(profile, segs=24, center=(0, 0, 0), sx=1.0, sy=1.0, phase=0.0):
    """Revolution autour de Z. profile = [(rayon, z), ...] du pole bas (r=0) au pole haut (r=0)."""
    cx, cy, cz = center
    bm = bmesh.new()
    rings = []
    for r, z in profile:
        if r < 1e-6:
            rings.append([bm.verts.new((cx, cy, cz + z))])
        else:
            rings.append([bm.verts.new((cx + r * sx * math.cos(phase + 2 * math.pi * i / segs),
                                        cy + r * sy * math.sin(phase + 2 * math.pi * i / segs),
                                        cz + z)) for i in range(segs)])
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
    return _finish(bm)


def ellipsoid(center, radii, segs=20, rings=10, half=False):
    """Ellipsoide (half=True : moitie superieure, fond plat)."""
    rx, ry, rz = radii
    t0 = math.pi / 2 if half else 0.0
    prof = [(0.0, 0.0)] if half else []
    for k in range(rings + 1):
        t = t0 + (math.pi - t0) * k / rings
        prof.append((math.sin(t), -math.cos(t) * rz))
    return lathe(prof, segs, center=center, sx=rx, sy=ry)


def cylinder(p0, p1, r0, r1=None, sides=12, cap=True):
    """Tronc de cone de p0 a p1 (r1=0 -> pointe)."""
    r1 = r0 if r1 is None else r1
    p0, p1 = Vector(p0), Vector(p1)
    d = (p1 - p0)
    L = d.length
    prof = [(0, 0), (r0, 0), (r1, L)] + ([(0, L)] if r1 > 1e-6 else [])
    if r1 <= 1e-6:
        prof[-1] = (0, L)
    bm = lathe(prof, sides)
    q = d.normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
    return xf(bm, T(p0) @ q)


def spike(base, tip, r, sides=6):
    return cylinder(base, tip, r, 0.0, sides)


def catmull(pts, vals, sub=4):
    P = [Vector(p) for p in pts]
    n = len(P)
    op, ov = [], []
    for i in range(n - 1):
        p0, p1, p2, p3 = P[max(i - 1, 0)], P[i], P[i + 1], P[min(i + 2, n - 1)]
        for s in range(sub):
            t = s / sub
            op.append(0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t +
                             (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3))
            ov.append(vals[i] + (vals[i + 1] - vals[i]) * t)
    op.append(P[-1])
    ov.append(vals[-1])
    return op, ov


def tube(path, radii, sides=8, closed=False, ref=(0, 0, 1), aspect=(1.0, 1.0)):
    """Tube le long d'un chemin. radii : nombre ou liste. aspect aplatit la section."""
    pts = [Vector(p) for p in path]
    n = len(pts)
    if isinstance(radii, (int, float)):
        radii = [radii] * n
    ref = Vector(ref)
    bm = bmesh.new()
    rings = []
    for i, p in enumerate(pts):
        t = (pts[(i + 1) % n] - pts[i - 1]) if closed else (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)])
        t.normalize()
        nrm = t.cross(ref)
        if nrm.length < 1e-4:
            nrm = t.cross(Vector((1, 0, 0)))
        nrm.normalize()
        b = t.cross(nrm)
        r = max(radii[i], 1e-4)
        rings.append([bm.verts.new(p + r * (aspect[0] * math.cos(2 * math.pi * k / sides) * nrm +
                                            aspect[1] * math.sin(2 * math.pi * k / sides) * b))
                      for k in range(sides)])
    for i in range(n if closed else n - 1):
        A, B = rings[i], rings[(i + 1) % n]
        for k in range(sides):
            bm.faces.new((A[k], A[(k + 1) % sides], B[(k + 1) % sides], B[k]))
    if not closed:
        bm.faces.new(rings[0][::-1])
        bm.faces.new(rings[-1])
    return _finish(bm)


def ellipse_path(center, rx, ry, n=32, plane='XY', a0=0.0, a1=2 * math.pi, closed=True):
    cx, cy, cz = center
    pts = []
    m = n if closed else n + 1
    for i in range(m):
        a = a0 + (a1 - a0) * i / n
        u, v = rx * math.cos(a), ry * math.sin(a)
        pts.append({'XY': (cx + u, cy + v, cz), 'XZ': (cx + u, cy, cz + v),
                    'YZ': (cx, cy + u, cz + v)}[plane])
    return pts


def ring(center, rx, ry, r, plane='XY', n=32, sides=6):
    ref = {'XY': (0, 0, 1), 'XZ': (0, 1, 0), 'YZ': (1, 0, 0)}[plane]
    return tube(ellipse_path(center, rx, ry, n, plane), r, sides, closed=True, ref=ref)


# ---------------------------------------------------------------- polygones extrudes
def _area2d(pts):
    return 0.5 * sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                     for i in range(len(pts)))


def inset2d(pts, d):
    """Decale un polygone 2D vers l'interieur de d (onglets limites)."""
    ccw = _area2d(pts) > 0
    n = len(pts)
    out = []
    for i in range(n):
        p0, p1, p2 = Vector(pts[i - 1]), Vector(pts[i]), Vector(pts[(i + 1) % n])
        e1, e2 = (p1 - p0).normalized(), (p2 - p1).normalized()
        n1 = Vector((-e1.y, e1.x)) if ccw else Vector((e1.y, -e1.x))
        n2 = Vector((-e2.y, e2.x)) if ccw else Vector((e2.y, -e2.x))
        bis = (n1 + n2)
        if bis.length < 1e-6:
            bis = n1
        bis.normalize()
        c = max(bis.dot(n1), 0.35)
        out.append(tuple(p1 + bis * (d / c)))
    return out


def prism(pts, depth, origin=(0, 0, 0), u=(1, 0, 0), v=(0, 0, 1), bevel=0.0):
    """Polygone 2D [(x,y)] dans le plan (u,v) passant par origin, extrude de depth selon u^v.
    Par defaut u=X, v=Z -> extrusion vers -Y (vers l'avant). bevel = chanfrein de la face avant.
    Les faces avant/arriere sont triangulees avec tessellate_polygon (sur pour les contours concaves)."""
    from mathutils.geometry import tessellate_polygon
    if _area2d(pts) < 0:
        pts = pts[::-1]
    o, U, V = Vector(origin), Vector(u), Vector(v)
    N = U.cross(V).normalized()
    bm = bmesh.new()
    P = lambda q, h: bm.verts.new(o + U * q[0] + V * q[1] + N * h)
    caps, layers = [pts], [[P(q, 0) for q in pts]]
    if bevel > 0 and depth > bevel:
        layers.append([P(q, depth - bevel) for q in pts])
        ins = inset2d(pts, bevel)
        caps.append(ins)
        layers.append([P(q, depth) for q in ins])
    else:
        caps.append(pts)
        layers.append([P(q, depth) for q in pts])
    n = len(pts)
    for A, B in zip(layers, layers[1:]):
        for i in range(n):
            bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
    for cap, L, front in ((caps[0], layers[0], False), (caps[-1], layers[-1], True)):
        for t in tessellate_polygon([[Vector((q[0], q[1], 0)) for q in cap]]):
            a, b, c = (cap[i] for i in t)
            ccw = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0]) > 0
            tri = [L[i] for i in t]
            if ccw != front:
                tri = tri[::-1]
            try:
                bm.faces.new(tri)
            except ValueError:
                pass
    return bm


def front_plate(pts, y, depth=0.06, bevel=0.02):
    """Plaque sur la face AVANT (pts en (x,z), posee a y, epaisseur vers -Y)."""
    return prism(pts, depth, origin=(0, y, 0), u=(1, 0, 0), v=(0, 0, 1), bevel=bevel)


def back_plate(pts, y, depth=0.06, bevel=0.02):
    """Plaque sur la face ARRIERE (pts en (x,z) monde, posee a y, epaisseur vers +Y)."""
    return prism([(-x, z) for x, z in pts], depth, origin=(0, y, 0), u=(-1, 0, 0), v=(0, 0, 1),
                 bevel=bevel)


def side_plate(pts, x, depth=0.06, bevel=0.02):
    """Plaque sur une face laterale : pts en (y,z) monde, posee a x, epaisseur vers +X si x>0 sinon -X."""
    s = 1 if x >= 0 else -1
    return prism([(s * y, z) for y, z in pts], depth, origin=(x, 0, 0), u=(0, s, 0), v=(0, 0, 1),
                 bevel=bevel)


def star(n, r_out, r_in, rot=0.0, center=(0, 0)):
    pts = []
    for i in range(2 * n):
        r = r_out if i % 2 == 0 else r_in
        a = rot + math.pi / 2 + math.pi * i / n
        pts.append((center[0] + r * math.cos(a), center[1] + r * math.sin(a)))
    return pts


def regular(n, r, rot=0.0, center=(0, 0), sy=1.0):
    return [(center[0] + r * math.cos(rot + 2 * math.pi * i / n),
             center[1] + sy * r * math.sin(rot + 2 * math.pi * i / n)) for i in range(n)]


def diamond(w, h, center=(0, 0)):
    cx, cy = center
    return [(cx, cy - h / 2), (cx + w / 2, cy), (cx, cy + h / 2), (cx - w / 2, cy)]


# ---------------------------------------------------------------- bandes autour d'un membre
def _rrect(hx, hy, r, nside, ncorner):
    r = min(r, hx - 1e-3, hy - 1e-3)
    out = []
    sides = [  # nom, start, end, normal, demi-longueur
        ("front", Vector((-hx + r, -hy)), Vector((hx - r, -hy)), Vector((0, -1)), hx),
        ("px", Vector((hx, -hy + r)), Vector((hx, hy - r)), Vector((1, 0)), hy),
        ("back", Vector((hx - r, hy)), Vector((-hx + r, hy)), Vector((0, 1)), hx),
        ("nx", Vector((-hx, hy - r)), Vector((-hx, -hy + r)), Vector((-1, 0)), hy),
    ]
    corners = [Vector((hx - r, -hy + r)), Vector((hx - r, hy - r)),
               Vector((-hx + r, hy - r)), Vector((-hx + r, -hy + r))]
    a_start = [-math.pi / 2, 0, math.pi / 2, math.pi]
    for k, (name, s, e, nrm, half) in enumerate(sides):
        for i in range(nside + 1):
            p = s.lerp(e, i / nside)
            t = (p.x / hx) if name == "front" else (p.y / hy) if name == "px" else \
                (-p.x / hx) if name == "back" else (-p.y / hy)
            out.append((p, nrm, name, t))
        c = corners[k]
        nxt = sides[(k + 1) % 4][0]
        for j in range(1, ncorner):
            a = a_start[k] + (math.pi / 2) * j / ncorner
            nv = Vector((math.cos(a), math.sin(a)))
            if j <= ncorner / 2:
                out.append((c + nv * r, nv, name, 1.0))
            else:
                out.append((c + nv * r, nv, nxt, -1.0))
    return out


def wrap_band(center, hx, hy, z0, z1, thick=0.06, radius=0.08, zfn=None, nside=8, ncorner=4,
              out_fn=None):
    """Bande fermee autour d'un rectangle arrondi (centre xy, demi-tailles hx, hy).
    zfn(side, t) -> (zbas, zhaut) permet des bords en V / chevrons ; side in front|px|back|nx,
    t in [-1,1] le long de la face (t=-1 -> gauche vue de l'exterieur).
    out_fn(side, t) -> epaisseur supplementaire (bombe)."""
    cx, cy = center
    samples = _rrect(hx, hy, radius, nside, ncorner)
    bm = bmesh.new()
    rings = []
    for p, nrm, side, t in samples:
        zb, zt = zfn(side, t) if zfn else (z0, z1)
        th = thick + (out_fn(side, t) if out_fn else 0.0)
        ip = Vector((cx + p.x, cy + p.y))
        op = ip + nrm * th
        rings.append((bm.verts.new((ip.x, ip.y, zb)), bm.verts.new((ip.x, ip.y, zt)),
                      bm.verts.new((op.x, op.y, zb)), bm.verts.new((op.x, op.y, zt))))
    n = len(rings)
    for i in range(n):
        a, b = rings[i], rings[(i + 1) % n]
        for f in ((a[2], b[2], b[3], a[3]), (a[1], b[1], b[0], a[0]),
                  (a[3], b[3], b[1], a[1]), (a[0], b[0], b[2], a[2])):
            try:
                bm.faces.new(f)
            except ValueError:
                pass
    return _finish(bm)


def limb_band(part, z0, z1, pad=0.06, thick=0.06, radius=0.08, zfn=None, out_fn=None,
              nside=8):
    """Bande autour d'un membre R6 (Torso, LeftArm, LeftLeg, ...)."""
    (a, b) = LIMB[part]
    cx, cy = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    hx, hy = (b[0] - a[0]) / 2 + pad, (b[1] - a[1]) / 2 + pad
    return wrap_band((cx, cy), hx, hy, z0, z1, thick, radius, zfn, nside, out_fn=out_fn)


def chevron(z0, z1, depth, where="bottom", sides=("front", "back", "px", "nx"), point="down"):
    """Fabrique une zfn : bord en V (pointe au milieu de chaque face listee)."""
    def f(side, t):
        k = depth * (1 - abs(t)) if side in sides else 0.0
        zb, zt = z0, z1
        if where in ("bottom", "both"):
            zb = z0 - k if point == "down" else z0 + k
        if where in ("top", "both"):
            zt = z1 + k if point == "up" or where == "both" else z1 - k
        return zb, zt
    return f


# ---------------------------------------------------------------- formes organiques / decor
def gem(center, w, h, depth, normal=(0, -1, 0), sides=4, back=0.3):
    """Gemme taillee : contour a `sides` cotes de taille w x h, pointe avant a depth."""
    c, nrm = Vector(center), Vector(normal).normalized()
    up = Vector((0, 0, 1)) if abs(nrm.z) < 0.9 else Vector((0, 1, 0))
    m = frame(c, up.cross(nrm), up)
    bm = bmesh.new()
    eq = [bm.verts.new(m @ Vector((w / 2 * math.sin(2 * math.pi * i / sides),
                                    h / 2 * math.cos(2 * math.pi * i / sides), 0)))
          for i in range(sides)]
    front = bm.verts.new(c + nrm * depth)
    rear = bm.verts.new(c - nrm * depth * back)
    for i in range(sides):
        bm.faces.new((eq[i], eq[(i + 1) % sides], front))
        bm.faces.new((eq[(i + 1) % sides], eq[i], rear))
    return _finish(bm)


def crystal(base, direction, r, length, sides=6, tip=0.3, twist=0.0):
    """Cristal : prisme a `sides` faces termine en pointe."""
    b, d = Vector(base), Vector(direction).normalized()
    up = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    ax = up.cross(d).normalized()
    m = Matrix((ax, d.cross(ax), d)).transposed().to_4x4()
    m.translation = b
    bm = bmesh.new()
    L0 = length * (1 - tip)
    ring0 = [bm.verts.new(m @ Vector((r * math.cos(twist + 2 * math.pi * i / sides),
                                      r * math.sin(twist + 2 * math.pi * i / sides), 0)))
             for i in range(sides)]
    ring1 = [bm.verts.new(m @ Vector((r * math.cos(twist + 2 * math.pi * i / sides),
                                      r * math.sin(twist + 2 * math.pi * i / sides), L0)))
             for i in range(sides)]
    tipv = bm.verts.new(b + d * length)
    bm.faces.new(ring0[::-1])
    for i in range(sides):
        j = (i + 1) % sides
        bm.faces.new((ring0[i], ring0[j], ring1[j], ring1[i]))
        bm.faces.new((ring1[i], ring1[j], tipv))
    return _finish(bm)


def leaf(base, direction, normal, length, width, thick=0.03, bend=0.1, n=8, curl=0.0,
         shape=0.8, rib=False):
    """Feuille / touffe de fourrure / plume : forme pointue a plat, courbee (bend) vers -normal."""
    d = Vector(direction).normalized()
    nr = Vector(normal).normalized()
    side = nr.cross(d).normalized()
    pts = []
    for i in range(n + 1):
        u = i / n
        pts.append((u * length, width / 2 * math.sin(math.pi * u) ** shape))
    for i in range(n - 1, 0, -1):
        u = i / n
        pts.append((u * length, -width / 2 * math.sin(math.pi * u) ** shape))
    bm = prism(pts, thick, origin=(0, 0, -thick / 2), u=(1, 0, 0), v=(0, 1, 0))
    for v in bm.verts:
        u = v.co.x / length
        v.co.z -= bend * length * u * u
        v.co.z -= curl * (v.co.y / max(width, 1e-6)) ** 2 * width
    m = Matrix((d, side, nr)).transposed().to_4x4()
    m.translation = Vector(base)
    return xf(bm, m)


def rock(center, size, seed=0, n=16, jitter=0.25):
    """Rocher facette (enveloppe convexe de points aleatoires)."""
    rnd = random.Random(seed)
    c, s = Vector(center), Vector(size)
    bm = bmesh.new()
    for _ in range(n):
        v = Vector((rnd.gauss(0, 1), rnd.gauss(0, 1), rnd.gauss(0, 1))).normalized()
        v *= 1 - jitter * rnd.random()
        bm.verts.new(c + Vector((v.x * s.x, v.y * s.y, v.z * s.z)))
    res = bmesh.ops.convex_hull(bm, input=bm.verts)
    junk = {g for g in res.get("geom_interior", []) + res.get("geom_unused", [])
            if isinstance(g, bmesh.types.BMVert) and g.is_valid}
    if junk:
        bmesh.ops.delete(bm, geom=list(junk), context='VERTS')
    return _finish(bm)


def bolt(center, normal=(0, -1, 0), r=0.05, h=0.03, sides=6):
    c, nrm = Vector(center), Vector(normal).normalized()
    return cylinder(c, c + nrm * h, r, r * 0.75, sides)


def boolean(bm_a, bm_b, op='DIFFERENCE'):
    sc = bpy.context.scene.collection
    me_a, me_b = bpy.data.meshes.new("_a"), bpy.data.meshes.new("_b")
    bm_a.to_mesh(me_a)
    bm_b.to_mesh(me_b)
    oa, ob = bpy.data.objects.new("_a", me_a), bpy.data.objects.new("_b", me_b)
    sc.objects.link(oa)
    sc.objects.link(ob)
    mod = oa.modifiers.new("b", 'BOOLEAN')
    mod.operation = op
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


def mirror_x(bm):
    m = bm.copy()
    bmesh.ops.scale(m, vec=(-1, 1, 1), verts=m.verts)
    bmesh.ops.reverse_faces(m, faces=m.faces)
    return m


# ====================================================================== shaders procéduraux
class NB:
    """Petit constructeur de noeuds. Les couleurs s'ecrivent en hex '#rrggbb' (sRGB)."""

    def __init__(self, mat):
        self.nt = mat.node_tree
        self.N, self.L = self.nt.nodes, self.nt.links
        for n in list(self.N):
            self.N.remove(n)
        self._co = None

    # --- interne
    def _set(self, sock, val):
        if isinstance(val, bpy.types.NodeSocket):
            self.L.new(val, sock)
        elif isinstance(val, str):
            sock.default_value = (*hex_lin(val), 1.0)
        elif isinstance(val, (tuple, list)) and sock.type == 'RGBA' and len(val) == 3:
            sock.default_value = (*val, 1.0)
        else:
            sock.default_value = val

    @staticmethod
    def _sock(socks, ident):
        for s in socks:
            if s.identifier == ident:
                return s
        return socks[ident]

    def new(self, t, **kw):
        n = self.N.new(t)
        for k, v in kw.items():
            setattr(n, k, v)
        return n

    # --- coordonnees
    def co(self):
        """Coordonnees objet (studs, origine = centre du membre)."""
        if self._co is None:
            self._co = self.new('ShaderNodeTexCoord').outputs['Object']
        return self._co

    def offset(self, vec, d):
        n = self.new('ShaderNodeVectorMath', operation='ADD')
        self._set(n.inputs[0], vec)
        n.inputs[1].default_value = d
        return n.outputs['Vector']

    def scale_vec(self, vec, s):
        n = self.new('ShaderNodeVectorMath', operation='MULTIPLY')
        self._set(n.inputs[0], vec)
        n.inputs[1].default_value = s
        return n.outputs['Vector']

    def sep(self, vec=None):
        n = self.new('ShaderNodeSeparateXYZ')
        self._set(n.inputs[0], vec if vec is not None else self.co())
        return n.outputs['X'], n.outputs['Y'], n.outputs['Z']

    def normal(self):
        g = self.new('ShaderNodeNewGeometry')
        n = self.new('ShaderNodeSeparateXYZ')
        self.L.new(g.outputs['Normal'], n.inputs[0])
        return n.outputs['X'], n.outputs['Y'], n.outputs['Z']

    def world_z(self):
        g = self.new('ShaderNodeNewGeometry')
        n = self.new('ShaderNodeSeparateXYZ')
        self.L.new(g.outputs['Position'], n.inputs[0])
        return n.outputs['Z']

    # --- textures (renvoient un facteur 0..1)
    def noise(self, scale=5.0, detail=3.0, rough=0.55, distortion=0.0, vec=None, color=False):
        n = self.new('ShaderNodeTexNoise')
        self._set(n.inputs['Vector'], vec if vec is not None else self.co())
        n.inputs['Scale'].default_value = scale
        n.inputs['Detail'].default_value = detail
        n.inputs['Roughness'].default_value = rough
        n.inputs['Distortion'].default_value = distortion
        return n.outputs['Color' if color else 'Fac']

    def voronoi(self, scale=5.0, feature='F1', out='Distance', rand=1.0, vec=None,
                metric='EUCLIDEAN'):
        n = self.new('ShaderNodeTexVoronoi', feature=feature, distance=metric)
        self._set(n.inputs['Vector'], vec if vec is not None else self.co())
        n.inputs['Scale'].default_value = scale
        n.inputs['Randomness'].default_value = rand
        return n.outputs[out]

    def wave(self, scale=5.0, kind='BANDS', direction='Z', distortion=0.0, detail=0.0,
             profile='SIN', vec=None):
        n = self.new('ShaderNodeTexWave', wave_type=kind, wave_profile=profile)
        if kind == 'BANDS':
            n.bands_direction = direction
        else:
            n.rings_direction = direction if direction in ('X', 'Y', 'Z', 'SPHERICAL') else 'SPHERICAL'
        self._set(n.inputs['Vector'], vec if vec is not None else self.co())
        n.inputs['Scale'].default_value = scale
        n.inputs['Distortion'].default_value = distortion
        n.inputs['Detail'].default_value = detail
        return n.outputs['Fac']

    # --- maths
    def math(self, op, a, b=0.0, clamp=False):
        n = self.new('ShaderNodeMath', operation=op, use_clamp=clamp)
        self._set(n.inputs[0], a)
        self._set(n.inputs[1], b)
        return n.outputs[0]

    def mrange(self, v, a, b, c=0.0, d=1.0, clamp=True):
        n = self.new('ShaderNodeMapRange', clamp=clamp)
        self._set(n.inputs['Value'], v)
        n.inputs['From Min'].default_value = a
        n.inputs['From Max'].default_value = b
        n.inputs['To Min'].default_value = c
        n.inputs['To Max'].default_value = d
        return n.outputs['Result']

    def step(self, v, edge, soft=0.0):
        """0 sous edge, 1 au-dessus (transition douce de largeur soft)."""
        return self.mrange(v, edge - soft / 2 - 1e-4, edge + soft / 2 + 1e-4)

    # --- couleurs
    def ramp(self, fac, stops, interp='LINEAR'):
        """stops = [(position, '#hex'), ...]"""
        n = self.new('ShaderNodeValToRGB')
        cr = n.color_ramp
        cr.interpolation = interp
        cr.elements.remove(cr.elements[1])
        cr.elements[0].position = stops[0][0]
        cr.elements[0].color = (*hex_lin(stops[0][1]), 1.0)
        for pos, col in stops[1:]:
            el = cr.elements.new(pos)
            el.color = (*hex_lin(col), 1.0)
        self._set(n.inputs['Fac'], fac)
        return n.outputs['Color']

    def mix(self, fac, a, b, blend='MIX'):
        n = self.new('ShaderNodeMix', data_type='RGBA', blend_type=blend)
        self._set(self._sock(n.inputs, 'Factor_Float'), fac)
        self._set(self._sock(n.inputs, 'A_Color'), a)
        self._set(self._sock(n.inputs, 'B_Color'), b)
        return self._sock(n.outputs, 'Result_Color')

    def mul(self, a, b, fac=1.0):
        return self.mix(fac, a, b, 'MULTIPLY')

    def add(self, a, b, fac=1.0):
        return self.mix(fac, a, b, 'ADD')

    def gray(self, v):
        """Facteur -> couleur grise (pour multiplier)."""
        n = self.new('ShaderNodeCombineColor')
        for i in range(3):
            self._set(n.inputs[i], v)
        return n.outputs[0]

    # --- utilitaires stylises
    def painted(self, base, light, dark, scale=3.0, amount=0.5):
        """Couleur peinte a la main : base melangee de taches claires/sombres."""
        f = self.noise(scale, 4.0, 0.6)
        c = self.mix(self.mrange(f, 0.3, 0.7, 0, 1), dark, light)
        return self.mix(amount, base, c)


class Armure:
    def __init__(self, nom, out_dir):
        self.nom = nom
        self.out = out_dir
        self.groups = {}       # (part, layer) -> {'bm': BMesh, 'mats': [cles]}
        self.styles = {}       # cle -> (fn, edge, ao, light)
        self.glows = {}        # cle -> (hex, intensite)
        self.solid = {}        # cle -> (hex, Enum.Material) pieces unies non texturees (optionnel)

    # ------------------------------------------------------------- declaration
    def style(self, key, fn, edge=0.55, ao=0.5, light=0.35, edge_col=None):
        """fn(S) -> socket couleur. edge = surlignage des aretes, ao = occlusion, light = eclairage peint."""
        self.styles[key] = (fn, edge, ao, light, edge_col)

    def glow(self, key, hexcol, strength=4.0):
        """Matiere lumineuse : piece separee, Material Neon dans Roblox (pas de texture)."""
        self.glows[key] = (hexcol, strength)

    def add(self, part, key, bm):
        if key in self.glows:
            layer = "Glow_" + key
        else:
            assert key in self.styles, "style inconnu : " + key
            layer = "Main"
        g = self.groups.setdefault((part, layer), {"bm": bmesh.new(), "mats": []})
        if key not in g["mats"]:
            g["mats"].append(key)
        idx = g["mats"].index(key)
        dst = g["bm"]
        vmap = {v: dst.verts.new(v.co) for v in bm.verts}
        for f in bm.faces:
            try:
                nf = dst.faces.new([vmap[v] for v in f.verts])
                nf.material_index = idx
            except ValueError:
                pass
        bm.free()

    def mirror(self):
        """Copie toutes les pieces Left* vers Right* (miroir X). Appeler avant les ajouts asymetriques."""
        for (part, layer) in list(self.groups):
            if part.startswith("Left"):
                g = self.groups[(part, layer)]
                rp = part.replace("Left", "Right")
                dst = self.groups.setdefault((rp, layer), {"bm": bmesh.new(), "mats": []})
                m = mirror_x(g["bm"])
                remap = {}
                for i, k in enumerate(g["mats"]):
                    if k not in dst["mats"]:
                        dst["mats"].append(k)
                    remap[i] = dst["mats"].index(k)
                vmap = {v: dst["bm"].verts.new(v.co) for v in m.verts}
                for f in m.faces:
                    try:
                        nf = dst["bm"].faces.new([vmap[v] for v in f.verts])
                        nf.material_index = remap[f.material_index]
                    except ValueError:
                        pass
                m.free()

    # ------------------------------------------------------------- shaders
    def _bake_material(self, key):
        fn, edge, ao, light, edge_col = self.styles[key]
        m = bpy.data.materials.new(f"{self.nom}_{key}")
        if bpy.app.version < (5, 0, 0):
            m.use_nodes = True
        S = NB(m)
        col = fn(S)
        if isinstance(col, str):
            col = S.mix(0.0, col, col)
        # eclairage peint (haut plus clair, bas plus sombre)
        if light > 0:
            _, _, nz = S.normal()
            sh = S.mrange(nz, -1.0, 1.0, 1.0 - light, 1.0 + light * 0.45)
            col = S.mul(col, S.gray(sh))
        # occlusion ambiante
        if ao > 0:
            aon = S.new('ShaderNodeAmbientOcclusion', samples=16, only_local=False)
            aon.inputs['Distance'].default_value = 0.25
            a = S.mrange(aon.outputs['AO'], 0.0, 1.0, 1.0 - ao, 1.0)
            col = S.mul(col, S.gray(a))
        # aretes eclaircies (style peint)
        if edge > 0:
            bev = S.new('ShaderNodeBevel', samples=8)
            bev.inputs['Radius'].default_value = 0.035
            geo = S.new('ShaderNodeNewGeometry')
            dot = S.new('ShaderNodeVectorMath', operation='DOT_PRODUCT')
            S.L.new(bev.outputs['Normal'], dot.inputs[0])
            S.L.new(geo.outputs['Normal'], dot.inputs[1])
            e = S.mrange(dot.outputs['Value'], 0.995, 0.93, 0.0, edge)
            light_col = S.mix(0.45, col, edge_col or "#ffffff")
            col = S.mix(e, col, light_col)
        em = S.new('ShaderNodeEmission')
        S.L.new(col, em.inputs['Color'])
        out = S.new('ShaderNodeOutputMaterial')
        S.L.new(em.outputs[0], out.inputs['Surface'])
        return m

    # ------------------------------------------------------------- construction finale
    def build(self, render=True, samples=24):
        os.makedirs(self.out, exist_ok=True)
        tex_dir = os.path.join(self.out, "textures")
        os.makedirs(tex_dir, exist_ok=True)
        sc = bpy.context.scene
        coll = bpy.data.collections.new("Armure_" + self.nom)
        sc.collection.children.link(coll)
        objs, data = [], {"nom": self.nom, "pieces": {}}
        tris_total = 0
        for part in ORDER:
            layers = sorted([l for (p, l) in self.groups if p == part], key=lambda l: l != "Main")
            for layer in layers:
                g = self.groups[(part, layer)]
                bm = g["bm"]
                bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4],
                                      quad_method='BEAUTY', ngon_method='EAR_CLIP')
                name = f"{part}_{'Tex' if layer == 'Main' else layer}"
                me = bpy.data.meshes.new(name)
                bm.to_mesh(me)
                bm.free()
                c = CENTERS[part]
                me.transform(T(-c))
                for p in me.polygons:
                    p.use_smooth = True
                try:
                    me.set_sharp_from_angle(angle=math.radians(38))
                except Exception:
                    pass
                ob = bpy.data.objects.new(name, me)
                ob.location = c
                coll.objects.link(ob)
                if layer == "Main":
                    for k in g["mats"]:
                        me.materials.append(self._bake_material(k))
                else:
                    key = layer[5:]
                    hx, st = self.glows[key]
                    gm = bpy.data.materials.new(f"{self.nom}_{layer}")
                    if bpy.app.version < (5, 0, 0):
                        gm.use_nodes = True
                    b = gm.node_tree.nodes.get("Principled BSDF")
                    b.inputs["Base Color"].default_value = (*hex_lin(hx), 1)
                    b.inputs["Emission Color"].default_value = (*hex_lin(hx), 1)
                    b.inputs["Emission Strength"].default_value = st
                    me.materials.append(gm)
                objs.append((ob, part, layer))
                xs = [v.co.x for v in me.vertices]
                ys = [v.co.y for v in me.vertices]
                zs = [v.co.z for v in me.vertices]
                mn, mx = Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))
                bc, sz = (mn + mx) / 2, mx - mn
                me.calc_loop_triangles()
                tris = len(me.loop_triangles)
                tris_total += tris
                piece = {"Part": ROBLOX_PART[part],
                         "Offset": [round(-bc.x, 4), round(bc.z, 4), round(bc.y, 4)],
                         "Size": [round(sz.x, 4), round(sz.z, 4), round(sz.y, 4)],
                         "Tris": tris}
                if layer == "Main":
                    piece["Kind"] = "Texture"
                else:
                    piece["Kind"] = "Glow"
                    piece["Color"] = list(hex_255(self.glows[layer[5:]][0]))
                data["pieces"][name] = piece

        # ---- UV + cuisson
        sc.render.engine = 'CYCLES'
        sc.cycles.device = 'CPU'
        sc.cycles.samples = 16
        try:
            sc.render.bake.margin = 6
        except Exception:
            pass
        for ob, part, layer in objs:
            bpy.ops.object.select_all(action='DESELECT')
            bpy.context.view_layer.objects.active = ob
            ob.select_set(True)
            bpy.ops.object.mode_set(mode='EDIT')
            bpy.ops.mesh.select_all(action='SELECT')
            bpy.ops.uv.smart_project(angle_limit=math.radians(55), island_margin=0.004)
            bpy.ops.object.mode_set(mode='OBJECT')
            if layer != "Main":
                continue
            size = TEX_SIZE[part]
            img = bpy.data.images.new(f"{self.nom}_{part}", size, size, alpha=False)
            for m in ob.data.materials:
                tn = m.node_tree.nodes.new('ShaderNodeTexImage')
                tn.image = img
                m.node_tree.nodes.active = tn
            bpy.ops.object.bake(type='EMIT', margin=6, use_clear=True)
            path = os.path.join(tex_dir, f"{self.nom}_{part}.png")
            img.filepath_raw = path
            img.file_format = 'PNG'
            img.save()
            # materiau final : texture cuite
            fm = bpy.data.materials.new(f"{self.nom}_{part}_Tex")
            if bpy.app.version < (5, 0, 0):
                fm.use_nodes = True
            nt = fm.node_tree
            b = nt.nodes.get("Principled BSDF")
            b.inputs["Roughness"].default_value = 0.6
            tn = nt.nodes.new('ShaderNodeTexImage')
            tn.image = img
            nt.links.new(tn.outputs['Color'], b.inputs['Base Color'])
            ob.data.materials.clear()
            ob.data.materials.append(fm)
            for p in ob.data.polygons:
                p.material_index = 0
            data["pieces"][ob.name]["Texture"] = f"textures/{self.nom}_{part}.png"
            print(f"  cuit : {ob.name}")

        # ---- export FBX (textures integrees) + OBJ
        bpy.ops.object.select_all(action='DESELECT')
        for ob, _, _ in objs:
            ob.select_set(True)
        bpy.context.view_layer.objects.active = objs[0][0]
        fbx = os.path.join(self.out, f"Armure_{self.nom}.fbx")
        bpy.ops.export_scene.fbx(filepath=fbx, use_selection=True, object_types={'MESH'},
                                 apply_unit_scale=True, global_scale=1.0, axis_forward='-Z',
                                 axis_up='Y', bake_anim=False, add_leaf_bones=False,
                                 mesh_smooth_type='FACE', path_mode='COPY', embed_textures=True)
        data["tris_total"] = tris_total
        with open(os.path.join(self.out, "data.json"), "w", encoding="utf-8") as f:
            json.dump(data, f, indent=1)

        # ---- rendu d'apercu + .blend
        self._preview_scene(coll)
        bpy.ops.file.pack_all()
        bpy.ops.wm.save_as_mainfile(filepath=os.path.join(self.out, f"Armure_{self.nom}.blend"),
                                    compress=True)
        if render:
            sc.cycles.samples = samples
            try:
                sc.cycles.use_denoising = True
            except Exception:
                pass
            sc.render.resolution_x, sc.render.resolution_y = 760, 900
            for nm, loc in (("apercu_face", (4.6, -9.6, 4.4)), ("apercu_dos", (-5.0, 9.4, 4.6))):
                self.cam.location = loc
                self._look(self.cam, (0, 0, 2.95))
                sc.render.filepath = os.path.join(self.out, nm + ".png")
                bpy.ops.render.render(write_still=True)
        print(f"[{self.nom}] triangles : {tris_total}")
        for n, p in data["pieces"].items():
            print(f"   {n:22s} {p['Kind']:7s} tris={p['Tris']}")
        return data

    @staticmethod
    def _look(ob, target):
        ob.rotation_euler = (Vector(target) - ob.location).to_track_quat('-Z', 'Y').to_euler()

    def _preview_scene(self, armor_coll):
        sc = bpy.context.scene
        ref = bpy.data.collections.new("Apercu_non_exporte")
        sc.collection.children.link(ref)

        def mat(col, rough=0.6):
            m = bpy.data.materials.new("ref")
            if bpy.app.version < (5, 0, 0):
                m.use_nodes = True
            b = m.node_tree.nodes.get("Principled BSDF")
            b.inputs["Base Color"].default_value = (*hex_lin(col), 1)
            b.inputs["Roughness"].default_value = rough
            return m

        dummy = mat("#6d7079")
        for part, (a, b) in LIMB.items():
            bm = box(a, b, 0.02)
            me = bpy.data.meshes.new("REF_" + part)
            bm.to_mesh(me)
            bm.free()
            me.materials.append(dummy)
            o = bpy.data.objects.new("REF_" + part, me)
            ref.objects.link(o)
        bm = lathe([(0, 3.9), (0.5, 3.9), (0.6, 4.0), (0.6, 5.0), (0.5, 5.1), (0, 5.1)], 24)
        me = bpy.data.meshes.new("REF_Head")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(dummy)
        ref.objects.link(bpy.data.objects.new("REF_Head", me))
        bm = lathe([(0, -0.02), (6, -0.02), (6, 0.0), (0, 0.0)], 48)
        me = bpy.data.meshes.new("Sol")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat("#f2f2f2", 0.9))
        ref.objects.link(bpy.data.objects.new("Sol", me))
        world = bpy.data.worlds.new("Monde")
        sc.world = world
        if bpy.app.version < (5, 0, 0):
            world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        bg.inputs["Color"].default_value = (1, 1, 1, 1)
        bg.inputs["Strength"].default_value = 0.9
        sun = bpy.data.objects.new("Soleil", bpy.data.lights.new("Soleil", 'SUN'))
        sun.data.energy = 2.2
        sun.data.angle = math.radians(20)
        sun.rotation_euler = (math.radians(45), 0, math.radians(-30))
        ref.objects.link(sun)
        cam = bpy.data.objects.new("Camera", bpy.data.cameras.new("Camera"))
        cam.data.lens = 50
        ref.objects.link(cam)
        sc.camera = cam
        sc.view_settings.view_transform = 'Standard'
        self.cam = cam


def run(module, out_root, render=True):
    """Construit l'armure definie dans `module` (qui expose NOM et build(A))."""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    A = Armure(module.NOM, os.path.join(out_root, module.NOM))
    module.build(A)
    return A.build(render=render)
