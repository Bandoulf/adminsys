"""Armure de la foret : bois sculpte de volutes, mousse, ramure de cerf, epaulieres de feuilles,
col et tabard de tissu vert a embleme d'arbre, gemme d'ambre hexagonale a ailes de feuilles."""
import math
import random
from mathutils import Vector, Matrix
from armure_lib import (box, limb_box, limb_band, wrap_band, chevron, 
                        inset2d, regular, ellipsoid, cylinder, catmull, tube, ring, leaf, rock, gem,
                        xf, _rrect)
import bmesh

NOM = "Foret"


# ====================================================================== aides locales
def _earclip(P):
    """Triangulation 2D par oreilles d'un polygone simple CCW -> liste de triplets d'indices."""
    def cross(o, a, b):
        return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])

    def inside(p, a, b, c):
        return cross(a, b, p) >= -1e-12 and cross(b, c, p) >= -1e-12 and cross(c, a, p) >= -1e-12
    idx = list(range(len(P)))
    tris = []
    guard = 0
    while len(idx) > 3 and guard < 10000:
        guard += 1
        m = len(idx)
        for k in range(m):
            i0, i1, i2 = idx[k - 1], idx[k], idx[(k + 1) % m]
            if cross(P[i0], P[i1], P[i2]) <= 1e-12:
                continue
            if any(inside(P[j], P[i0], P[i1], P[i2]) for j in idx if j not in (i0, i1, i2)):
                continue
            tris.append((i0, i1, i2))
            idx.pop(k)
            break
        else:
            tris.append((idx[-1], idx[0], idx[1]))
            idx.pop(0)
    tris.append(tuple(idx))
    return tris


def solid(pts, depth, origin=(0, 0, 0), u=(1, 0, 0), v=(0, 0, 1)):
    """Prisme robuste (normales explicites, polygones concaves OK). Extrusion selon u^v."""
    pts = [tuple(p) for p in pts]
    area = 0.5 * sum(pts[i][0] * pts[(i + 1) % len(pts)][1] - pts[(i + 1) % len(pts)][0] * pts[i][1]
                     for i in range(len(pts)))
    if area < 0:
        pts = pts[::-1]
    o, U, V = Vector(origin), Vector(u), Vector(v)
    N = U.cross(V).normalized()
    bm = bmesh.new()
    A = [bm.verts.new(o + U * q[0] + V * q[1]) for q in pts]
    B = [bm.verts.new(o + U * q[0] + V * q[1] + N * depth) for q in pts]
    for a, b, c in _earclip(pts):
        bm.faces.new((B[a], B[b], B[c]))
        bm.faces.new((A[c], A[b], A[a]))
    n = len(pts)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((A[i], A[j], B[j], B[i]))
    return bm


def front_plate(pts, y, depth=0.06, bevel=0.0):
    """Plaque avant (pts (x,z)), posee a y, epaisseur vers -Y."""
    return solid(pts, depth, origin=(0, y, 0), u=(1, 0, 0), v=(0, 0, 1))


def back_plate(pts, y, depth=0.06, bevel=0.0):
    return solid([(-x, z) for x, z in pts], depth, origin=(0, y, 0), u=(-1, 0, 0), v=(0, 0, 1))


def side_plate(pts, x, depth=0.06, bevel=0.0):
    s = 1 if x >= 0 else -1
    return solid([(s * y, z) for y, z in pts], depth, origin=(x, 0, 0), u=(0, s, 0), v=(0, 0, 1))


def flare(center, top, bot, thick=0.06, radius=0.1, zfn=None, nside=8, ncorner=4):
    """Bande evasee (tronc de pyramide arrondi) : top/bot = (hx, hy, z). zfn(side,t)->(zb,zt)."""
    cx, cy = center
    (hxt, hyt, zt0), (hxb, hyb, zb0) = top, bot
    St = _rrect(hxt, hyt, radius, nside, ncorner)
    Sb = _rrect(hxb, hyb, radius, nside, ncorner)
    bm = bmesh.new()
    rings = []
    for (pt, nt, side, t), (pb, nb, _, _) in zip(St, Sb):
        zb, ztop = zfn(side, t) if zfn else (zb0, zt0)

        def P(z, out):
            s = (z - zb0) / (zt0 - zb0)
            p = pb.lerp(pt, s)
            n = nb.lerp(nt, s).normalized()
            p = p + n * out
            return bm.verts.new((cx + p.x, cy + p.y, z))
        rings.append((P(zb, 0), P(ztop, 0), P(zb, thick), P(ztop, thick)))
    n = len(rings)
    for i in range(n):
        a, b = rings[i], rings[(i + 1) % n]
        for f in ((a[2], b[2], b[3], a[3]), (a[1], b[1], b[0], a[0]),
                  (a[3], b[3], b[1], a[1]), (a[0], b[0], b[2], a[2])):
            try:
                bm.faces.new(f)
            except ValueError:
                pass
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def shear(bm, slope, z_ref):
    M = Matrix.Identity(4)
    M[1][2] = slope
    M[1][3] = -slope * z_ref
    return xf(bm, M)


def leaf_out(base, d, outward, L, W, thick=0.03, bend=0.12, n=7, curl=0.1):
    """Feuille dont la face regarde vers `outward` (normale orthogonalisee)."""
    d = Vector(d).normalized()
    o = Vector(outward)
    nr = (o - d * o.dot(d)).normalized()
    return leaf(base, d, nr, L, W, thick, bend, n, curl)


def flat_leaf(center, d, normal, L, W, thick=0.03):
    """Feuille plate centree (embleme)."""
    d = Vector(d).normalized()
    c = Vector(center) - d * (L / 2)
    return leaf(c, d, normal, L, W, thick, 0.0, 8, 0.0)


def carve(pts, y, r=0.032, sub=3, taper=True):
    """Sculpture en relief : tube aplati le long de pts (x,z) sur une face avant a y."""
    P = [(x, y, z) for x, z in pts]
    vals = [r] * len(P)
    if taper:
        vals[-1] = r * 0.45
    path, rv = catmull(P, vals, sub)
    return tube(path, rv, 6, ref=(0, 1, 0), aspect=(1.0, 0.55))


def carve_side(pts, x, r=0.032, sub=3):
    """Sculpture sur une face laterale : pts (y,z) a x."""
    P = [(x, y, z) for y, z in pts]
    vals = [r] * len(P)
    vals[-1] = r * 0.45
    path, rv = catmull(P, vals, sub)
    return tube(path, rv, 6, ref=(1, 0, 0), aspect=(1.0, 0.55))


def spiral(cx, cz, r0, turns=1.0, a0=0.0, n=10, sgn=1):
    """Points d'une volute (rayon decroissant)."""
    pts = []
    for i in range(n + 1):
        u = i / n
        a = a0 + sgn * 2 * math.pi * turns * u
        r = r0 * (1 - 0.75 * u)
        pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def rr_ring(center, hx, hy, r, z, rad, nside=2, ncorner=5, sides=7, zfn=None):
    """Bourrelet (tube ferme) le long d'un rectangle arrondi (zfn(side,t) -> z optionnel)."""
    cx, cy = center
    pts = [(cx + p.x, cy + p.y, zfn(sd, t) if zfn else z)
           for p, _, sd, t in _rrect(hx, hy, r, nside, ncorner)]
    return tube(pts, rad, sides, closed=True)


def band(*a, **k):
    k.setdefault("nside", 2)
    return limb_band(*a, **k)


# ====================================================================== armure
def build(A):
    rnd = random.Random(7)

    # ------------------------------------------------------------------ matieres
    def bois_gen(S, stops, crack="#3a1b0c"):
        v = S.scale_vec(S.co(), (1.0, 1.0, 0.09))
        g = S.wave(5.5, 'BANDS', 'DIAGONAL', 7.0, 3.0, vec=v)
        c = S.ramp(g, stops)
        fibre = S.noise(30, 2, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.12)))
        c = S.mix(S.mrange(fibre, 0.45, 0.75, 0.0, 0.3), c, crack)
        fentes = S.voronoi(2.2, 'DISTANCE_TO_EDGE', 'Distance', vec=S.scale_vec(S.co(), (2.5, 2.5, 0.6)))
        c = S.mix(S.mrange(fentes, 0.0, 0.035, 0.75, 0.0), c, crack)
        return S.painted(c, stops[-1][1], crack, 2.5, 0.3)

    def bois(S):
        return bois_gen(S, [(0.0, "#5b2c15"), (0.35, "#77391c"), (0.65, "#8e4a25"), (1.0, "#a35d32")])

    def bois_clair(S):
        return bois_gen(S, [(0.0, "#94512a"), (0.4, "#b46b36"), (0.75, "#c98143"), (1.0, "#dc9a55")],
                        crack="#6b3416")

    def mousse(S):
        n = S.noise(14, 5, 0.65)
        c = S.ramp(n, [(0.3, "#3f5a16"), (0.48, "#6b8c22"), (0.62, "#93b236"), (0.75, "#b6cf52")])
        bosses = S.voronoi(18, 'F1', 'Distance')
        return S.mix(S.mrange(bosses, 0.2, 0.7, 0.0, 0.45), c, "#33490f")

    def feuille(S, light="#b3d04c", mid="#76a531", dark="#3f6b1d"):
        n = S.noise(3.5, 3)
        c = S.ramp(n, [(0.3, dark), (0.5, mid), (0.72, light)])
        veines = S.voronoi(9, 'DISTANCE_TO_EDGE', 'Distance')
        c = S.mix(S.mrange(veines, 0.0, 0.03, 0.35, 0.0), c, dark)
        return S.painted(c, light, dark, 4, 0.3)

    def tissu(S):
        x, y, z = S.sep()
        t1 = S.wave(70, 'BANDS', 'Z', 0.0, 0.0)
        t2 = S.wave(70, 'BANDS', 'X', 0.0, 0.0)
        base = S.painted("#3b6526", "#4f7e33", "#264719", 2.5, 0.6)
        plis = S.noise(3, 2, vec=S.scale_vec(S.co(), (2.0, 2.0, 0.4)))
        base = S.mix(S.mrange(plis, 0.35, 0.7, 0.0, 0.35), base, "#22401a")
        return S.mix(S.mrange(S.math('MULTIPLY', t1, t2), 0.0, 1.0, 0.0, 0.12), base, "#1c3314")

    def ore(S):
        return S.painted("#c9a23b", "#ecca62", "#8f6a1f", 4, 0.5)

    def ramure(S):
        st = S.noise(16, 3, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.25)))
        c = S.ramp(st, [(0.3, "#cdbb94"), (0.5, "#e9dcbc"), (0.7, "#f8f0dc")])
        return S.painted(c, "#fbf5e6", "#b9a37a", 3, 0.3)

    A.style("Bois", bois, edge=0.5, ao=0.55)
    A.style("BoisClair", bois_clair, edge=0.65, ao=0.45, edge_col="#ffd9a0")
    A.style("Mousse", mousse, edge=0.3, ao=0.4, light=0.4)
    A.style("Feuille", feuille, edge=0.55, ao=0.4, edge_col="#e8f59a")
    A.style("FeuilleClaire", lambda S: feuille(S, "#c9dc5c", "#93bb3c", "#557f24"), edge=0.55, ao=0.4,
            edge_col="#f2f8b0")
    A.style("Tissu", tissu, edge=0.2, ao=0.6)
    A.style("Or", ore, edge=0.7, ao=0.35)
    A.style("Ramure", ramure, edge=0.5, ao=0.35)
    A.glow("Ambre", "#ff8a1c", 5.0)

    def mousse_tache(part, c, size, seed):
        A.add(part, "Mousse", rock(c, size, seed=seed, n=14, jitter=0.3))

    # ------------------------------------------------------------------ casque
    A.add("Head", "Bois", box((-0.7, -0.7, 3.9), (0.7, 0.7, 4.74), bevel=0.12))
    A.add("Head", "Bois", ellipsoid((0, 0, 4.7), (0.74, 0.74, 0.58), 24, 8, half=True))
    # visage : plaque pointue, arete centrale, branches sculptees
    face = [(-0.5, 4.64), (0.5, 4.64), (0.5, 4.2), (0.0, 3.84), (-0.5, 4.2)]
    A.add("Head", "BoisClair", front_plate(inset2d(face, -0.06), -0.7, 0.035))
    A.add("Head", "Bois", front_plate(face, -0.735, 0.045))
    A.add("Head", "BoisClair", box((-0.035, -0.815, 3.9), (0.035, -0.765, 4.6), bevel=0.015))
    for s in (-1, 1):
        A.add("Head", "BoisClair", carve([(0, 4.4), (s * 0.14, 4.33), (s * 0.24, 4.18), (s * 0.24, 4.02)],
                                         -0.78, 0.03))
        A.add("Head", "BoisClair", carve([(s * 0.04, 4.56), (s * 0.2, 4.52), (s * 0.34, 4.4),
                                          (s * 0.38, 4.26)], -0.78, 0.026))
    # bandeau frontal en V + feuille
    A.add("Head", "BoisClair", wrap_band((0, 0), 0.72, 0.72, 4.6, 4.76, 0.06, 0.28,
                                         zfn=chevron(4.6, 4.76, 0.1, sides=("front",))))
    A.add("Head", "Feuille", flat_leaf((0, -0.77, 4.86), (0, 0.3, 1), (0, -1, 0.3), 0.34, 0.18))
    # ramure
    for s in (-1, 1):
        A.add("Head", "BoisClair", cylinder((s * 0.44, 0.05, 4.9), (s * 0.6, 0.05, 5.06), 0.14, 0.12, 10))
        p, v = catmull([(s * 0.52, 0.05, 5.0), (s * 0.72, 0.0, 5.24), (s * 0.86, -0.04, 5.62),
                        (s * 0.8, -0.08, 6.02)], [0.1, 0.08, 0.06, 0.015], 5)
        A.add("Head", "Ramure", tube(p, v, 7))
        p, v = catmull([(s * 0.75, 0.0, 5.3), (s * 0.62, -0.06, 5.6), (s * 0.56, -0.12, 5.86)],
                       [0.06, 0.045, 0.012], 4)
        A.add("Head", "Ramure", tube(p, v, 6))
        p, v = catmull([(s * 0.85, -0.04, 5.52), (s * 1.04, -0.08, 5.74), (s * 1.08, -0.1, 5.94)],
                       [0.05, 0.035, 0.01], 4)
        A.add("Head", "Ramure", tube(p, v, 6))
        # feuille sur la joue
        A.add("Head", "Feuille", flat_leaf((s * 0.735, -0.32, 4.3), (0, 0.15, -1), (s, 0, 0), 0.3, 0.15))
    # mousse
    for i, (c, sz) in enumerate((((0.15, 0.1, 5.27), (0.26, 0.2, 0.07)), ((-0.32, 0.32, 5.13), (0.2, 0.18, 0.08)),
                                  ((-0.68, -0.45, 4.25), (0.06, 0.16, 0.12)), ((0.45, -0.7, 4.66), (0.14, 0.05, 0.06)),
                                  ((0.68, 0.4, 4.0), (0.06, 0.18, 0.1)), ((-0.22, -0.58, 5.03), (0.14, 0.08, 0.07)))):
        mousse_tache("Head", c, sz, 10 + i)

    # ------------------------------------------------------------------ torse
    A.add("Torso", "Tissu", limb_box("Torso", 0.03, bevel=0.05))
    # cuirasse en bois, bord inferieur en arche
    arche = lambda side, t: (2.5 + (0.22 * (1 - abs(t)) if side == "front" else 0.0), 3.8)
    A.add("Torso", "Bois", band("Torso", 2.5, 3.8, pad=0.05, thick=0.07, zfn=arche))
    A.add("Torso", "BoisClair", band("Torso", 2.5, 2.6, pad=0.05, thick=0.09,
                                          zfn=lambda s, t: (arche(s, t)[0], arche(s, t)[0] + 0.08)))
    # volutes sculptees (arbre)
    y = -0.625
    A.add("Torso", "BoisClair", carve([(0, 2.72), (0, 2.95), (0, 3.15)], y, 0.045, taper=False))
    for s in (-1, 1):
        A.add("Torso", "BoisClair", carve([(0, 3.12), (s * 0.18, 3.3), (s * 0.42, 3.36), (s * 0.62, 3.26)]
                                          + spiral(s * 0.5, 3.18, 0.13, 0.9, 0.55 if s > 0 else math.pi - 0.55,
                                                   9, sgn=-s)[1:], y, 0.04))
        A.add("Torso", "BoisClair", carve([(s * 0.3, 3.36), (s * 0.3, 3.5), (s * 0.2, 3.58)], y, 0.03))
        A.add("Torso", "BoisClair", carve([(0, 2.8), (s * 0.25, 2.88), (s * 0.55, 2.86), (s * 0.82, 2.76)],
                                          y, 0.035))
        A.add("Torso", "BoisClair", carve([(s * 0.12, 2.98), (s * 0.3, 3.05), (s * 0.4, 3.0)], y, 0.026))
    # volutes au dos
    yb = 0.625
    A.add("Torso", "BoisClair", carve([(0, 2.7), (0, 3.0), (0, 3.3)], yb, 0.04, taper=False))
    for s in (-1, 1):
        A.add("Torso", "BoisClair", carve([(0, 3.25), (s * 0.22, 3.42), (s * 0.5, 3.4)]
                                          + spiral(s * 0.5, 3.28, 0.12, 0.9, math.pi / 2, 8, sgn=-s)[1:],
                                          yb, 0.035))
        A.add("Torso", "BoisClair", carve([(0, 2.85), (s * 0.3, 2.95), (s * 0.55, 2.9)]
                                          + spiral(s * 0.55, 3.02, 0.12, 0.8, -math.pi / 2, 8, sgn=s)[1:],
                                          yb, 0.03))
    # col / capuche de tissu
    def col_top(sd, t):
        return {"front": 3.9, "back": 4.12, "px": 4.01 + 0.11 * t, "nx": 4.01 - 0.11 * t}[sd]
    A.add("Torso", "Tissu", flare((0, 0.02), (0.86, 0.74, 4.12), (1.1, 0.6, 3.72), 0.12, 0.4,
                                  zfn=lambda s, t: (3.76 - 0.04 * math.sin(3 * math.pi * t), col_top(s, t)),
                                  nside=6))
    A.add("Torso", "Tissu", rr_ring((0, 0.02), 0.86, 0.79, 0.42, 4.1, 0.14, nside=4, sides=6,
                                    zfn=lambda s, t: col_top(s, t) + 0.02))
    # gemme d'ambre + ailes de feuilles dorees
    gz = 3.47
    A.add("Torso", "Or", front_plate(regular(6, 0.2, math.pi / 2, (0, gz)), -0.62, 0.05, 0.02))
    A.add("Torso", "BoisClair", front_plate(regular(6, 0.15, math.pi / 2, (0, gz)), -0.67, 0.015, 0.0))
    A.add("Torso", "Ambre", gem((0, -0.68, gz), 0.22, 0.26, 0.08, sides=6))
    for s in (-1, 1):
        for ang, L, W, yy in ((22, 0.4, 0.13, -0.65), (5, 0.48, 0.14, -0.685), (-14, 0.36, 0.12, -0.655)):
            a = math.radians(ang)
            A.add("Torso", "Or", leaf((s * 0.15, yy, gz), (s * math.cos(a), 0, math.sin(a)), (0, -1, 0),
                                      L, W, 0.03, 0.0, 6))
    # mousse sur la cuirasse
    for i, (c, sz) in enumerate((((-0.42, -0.62, 2.95), (0.16, 0.05, 0.07)), ((0.68, -0.62, 3.1), (0.12, 0.05, 0.09)),
                                  ((1.06, -0.3, 2.9), (0.05, 0.14, 0.1)), ((-0.6, 0.62, 3.3), (0.15, 0.05, 0.08)))):
        mousse_tache("Torso", c, sz, 30 + i)
    # ceinture + embleme feuille
    A.add("Torso", "BoisClair", band("Torso", 2.3, 2.52, pad=0.08, thick=0.06))
    A.add("Torso", "Feuille", flat_leaf((0, -0.67, 2.7), (0, 0, 1), (0, -1, 0), 0.28, 0.17))
    for s in (-1, 1):
        A.add("Torso", "FeuilleClaire", leaf((s * 0.04, -0.68, 2.44), (s * 0.7, -0.1, -0.75), (0, -1, -0.1),
                                             0.32, 0.17, 0.03, 0.05, 7))
    # tabard vert a bordure doree + arbre
    tab = [(-0.33, 2.3), (0.33, 2.3), (0.33, 1.52), (0.0, 1.28), (-0.33, 1.52)]
    A.add("Torso", "Or", shear(front_plate(inset2d(tab, -0.05), -0.62, 0.03, 0.01), 0.06, 2.3))
    A.add("Torso", "Tissu", shear(front_plate(tab, -0.65, 0.03, 0.01), 0.06, 2.3))
    yt = -0.695

    def sh(z):
        return yt + 0.06 * (z - 2.3)
    tree = [[(0, 1.5), (0, 1.8), (0, 2.12)], [(0, 1.72), (0.1, 1.82), (0.19, 1.98)],
            [(0, 1.72), (-0.1, 1.82), (-0.19, 1.98)], [(0, 1.9), (0.08, 1.98), (0.1, 2.06)],
            [(0, 1.9), (-0.08, 1.98), (-0.1, 2.06)], [(0, 1.56), (0.1, 1.52), (0.16, 1.48)],
            [(0, 1.56), (-0.1, 1.52), (-0.16, 1.48)]]
    for br in tree:
        P = [(x, sh(z), z) for x, z in br]
        path, rv = catmull(P, [0.028, 0.022, 0.012][:len(P)], 4)
        A.add("Torso", "Or", tube(path, rv, 6, ref=(0, 1, 0), aspect=(1.0, 0.5)))
    for (x, z, ang) in ((0.21, 2.02, 60), (-0.21, 2.02, 120), (0.11, 2.1, 70), (-0.11, 2.1, 110),
                        (0.0, 2.15, 90), (0.14, 1.86, 20), (-0.14, 1.86, 160)):
        a = math.radians(ang)
        A.add("Torso", "Or", flat_leaf((x, sh(z) - 0.005, z), (math.cos(a), 0, math.sin(a)), (0, -1, 0),
                                       0.12, 0.06, 0.02))
    # jupe de feuilles aux hanches
    for s in (-1, 1):
        for yy in (-0.42, -0.14, 0.14, 0.42):
            L = 0.55 + rnd.uniform(-0.06, 0.06)
            A.add("Torso", "Feuille" if rnd.random() < 0.5 else "FeuilleClaire",
                  leaf_out((s * 1.08, yy, 2.34), (s * 0.35, rnd.uniform(-0.1, 0.1), -1), (s, 0, 0.3),
                           L, 0.28, 0.03, 0.12, 6))
        for xx in (0.48, 0.78):
            A.add("Torso", "Feuille" if xx > 0.6 else "FeuilleClaire",
                  leaf_out((s * xx, -0.6, 2.34), (s * 0.2, -0.3, -1), (0, -1, 0.2), 0.52, 0.27, 0.03, 0.12, 6))
    for xx in (-0.75, -0.38, 0.0, 0.38, 0.75):
        A.add("Torso", "Feuille" if rnd.random() < 0.5 else "FeuilleClaire",
              leaf_out((xx, 0.6, 2.34), (xx * 0.2, 0.3, -1), (0, 1, 0.2), 0.55, 0.28, 0.03, 0.12, 6))

    # ------------------------------------------------------------------ bras gauche
    A.add("LeftArm", "Tissu", limb_box("LeftArm", 0.03, bevel=0.05))
    # brassard sculpte
    A.add("LeftArm", "Bois", band("LeftArm", 2.12, 2.86, pad=0.05, thick=0.07))
    A.add("LeftArm", "BoisClair", band("LeftArm", 2.06, 2.16, pad=0.05, thick=0.09))
    step = lambda side, t: (2.82, 2.92 + (0.08 if (side == "front" and t > 0.1) or side == "px" else 0.0))
    A.add("LeftArm", "BoisClair", band("LeftArm", 2.82, 2.92, pad=0.05, thick=0.09, zfn=step))
    A.add("LeftArm", "BoisClair", carve([(1.1, 2.3), (1.3, 2.5), (1.55, 2.6), (1.75, 2.55)]
                                        + spiral(1.68, 2.42, 0.13, 0.85, math.radians(60), 9, sgn=-1)[1:],
                                        -0.625, 0.035))
    A.add("LeftArm", "BoisClair", carve([(1.3, 2.5), (1.25, 2.68), (1.35, 2.76)], -0.625, 0.025))
    A.add("LeftArm", "BoisClair", carve_side([(-0.4, 2.25), (-0.2, 2.45), (0.05, 2.55), (0.25, 2.48)]
                                             + [(0.25 + 0.1 * math.cos(a), 2.36 + 0.12 * math.sin(a))
                                                for a in (1.2, 0.0, -1.2)], 2.125, 0.03))
    A.add("LeftArm", "Feuille", flat_leaf((1.12, -0.64, 2.45), (0.1, 0, 1), (0, -1, 0), 0.32, 0.15))
    mousse_tache("LeftArm", (2.12, 0.3, 2.2), (0.06, 0.16, 0.08), 51)
    mousse_tache("LeftArm", (1.8, -0.62, 2.88), (0.14, 0.05, 0.06), 52)
    # epauliere : coque de bois + couches de feuilles
    A.add("LeftArm", "Bois", band("LeftArm", 3.3, 3.62, pad=0.06, thick=0.06))
    A.add("LeftArm", "BoisClair", band("LeftArm", 3.26, 3.34, pad=0.06, thick=0.08))
    A.add("LeftArm", "Bois", ellipsoid((1.58, 0.0, 3.6), (0.62, 0.62, 0.55), 12, 5, half=True))
    cx = 1.62
    rows = ((0.62, 3.62, 14, -2.0, 0.52, 0.3, 0.0), (0.5, 3.86, 13, -1.2, 0.6, 0.32, 0.5),
            (0.32, 4.06, 10, -0.7, 0.62, 0.32, 0.0), (0.12, 4.18, 6, -0.3, 0.55, 0.3, 0.5))
    for (rad, z, n, dz, L, W, ph) in rows:
        for i in range(n):
            a = 2 * math.pi * (i + ph) / n + rnd.uniform(-0.12, 0.12)
            Lk = 1.0
            if math.cos(a) < -0.55:
                if rad > 0.4:
                    continue  # cote du torse
                Lk = 0.7
            ca, sa = math.cos(a), math.sin(a)
            p = Vector((cx + rad * ca, rad * 1.02 * sa, z))
            d = Vector((ca, sa * 1.05, dz + rnd.uniform(-0.1, 0.1))).normalized()
            tg = Vector((-sa, ca, 0))
            nrm = d.cross(tg)
            if nrm.z < 0:
                nrm = -nrm
            A.add("LeftArm", "Feuille" if (i + int(z * 10)) % 2 else "FeuilleClaire",
                  leaf(p, d, nrm, Lk * L * rnd.uniform(0.9, 1.1), W, 0.035, 0.2, 6, curl=0.12))

    # ------------------------------------------------------------------ jambe gauche
    A.add("LeftLeg", "Tissu", limb_box("LeftLeg", 0.03, bevel=0.05))
    # genouillere
    A.add("LeftLeg", "Bois", band("LeftLeg", 0.96, 1.46, pad=0.05, thick=0.07))
    A.add("LeftLeg", "BoisClair", band("LeftLeg", 1.42, 1.52, pad=0.05, thick=0.09))
    A.add("LeftLeg", "BoisClair", band("LeftLeg", 0.92, 1.0, pad=0.05, thick=0.09))
    A.add("LeftLeg", "BoisClair", carve([(0.1, 1.38), (0.3, 1.2), (0.5, 1.05)], -0.625, 0.03, taper=False))
    A.add("LeftLeg", "BoisClair", carve([(0.9, 1.38), (0.7, 1.2), (0.5, 1.05)], -0.625, 0.03, taper=False))
    A.add("LeftLeg", "Feuille", flat_leaf((0.5, -0.66, 1.27), (0, 0, 1), (0, -1, 0), 0.26, 0.16))
    # botte
    A.add("LeftLeg", "Bois", band("LeftLeg", 0.0, 0.42, pad=0.06, thick=0.07))
    A.add("LeftLeg", "BoisClair", band("LeftLeg", 0.38, 0.47, pad=0.06, thick=0.09,
                                            zfn=chevron(0.38, 0.47, 0.1, where="top", sides=("front",),
                                                        point="up")))
    A.add("LeftLeg", "BoisClair", band("LeftLeg", 0.0, 0.06, pad=0.06, thick=0.09))
    A.add("LeftLeg", "Feuille", flat_leaf((0.5, -0.69, 0.23), (0, 0, 1), (0, -1, 0), 0.26, 0.17))
    mousse_tache("LeftLeg", (0.12, -0.62, 1.3), (0.1, 0.05, 0.08), 61)
    mousse_tache("LeftLeg", (1.06, 0.1, 0.42), (0.05, 0.16, 0.06), 62)

    A.mirror()

    # ------------------------------------------------------------------ asymetrie : mousse
    mousse_tache("RightArm", (-1.4, -0.62, 2.25), (0.14, 0.05, 0.07), 71)
    mousse_tache("LeftLeg", (0.75, -0.64, 0.12), (0.12, 0.05, 0.05), 72)
