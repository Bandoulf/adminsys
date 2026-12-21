"""Armure de crabe : heaume-carapace a pointes et visiere grillagee, pince geante sur l'epaule
gauche, plaques de carapace a chevrons, sous-couche sarcelle, corde + coquillage + perle."""
import math
import bmesh
from mathutils import Vector, Matrix
from armure_lib import (leaf, box, limb_box, limb_band, wrap_band, 
                        inset2d, ellipsoid, cylinder, spike, catmull, tube, xf, _rrect)

NOM = "Crabe"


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


def flare(center, top, bot, thick=0.06, radius=0.1, zfn=None, nside=4, ncorner=4):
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


def dents(z0, z1, depth, n=2, sides=("front", "back", "px", "nx"), where="bottom", dz=0.0):
    """zfn : bord dentele (n dents par face). dz decale le bord dentele (pour les liserés)."""
    def f(side, t):
        k = 0.0
        if side in sides:
            u = (t + 1) / 2 * n
            fr = u - math.floor(u)
            k = depth * (1 - abs(2 * fr - 1))
        zb, zt = z0, z1
        if where in ("bottom", "both"):
            zb = z0 - k + dz
        if where in ("top", "both"):
            zt = z1 + k + dz
        return zb, zt
    return f


def vband(z0, z1, depth, sides=("front", "back"), up=False):
    """zfn : bande entiere pliee en V (pointe vers le bas, ou le haut si up)."""
    def f(side, t):
        k = depth * (1 - abs(t)) if side in sides else 0.0
        k = -k if up else k
        return z0 - k, z1 - k
    return f


def scallop_poly(x0, x1, ztop, zbase, n, depth):
    """Polygone (x,z) : bord haut droit, bord bas en dents de scie (n dents)."""
    pts = [(x0, ztop), (x1, ztop)]
    m = 2 * n
    for i in range(m + 1):
        x = x1 + (x0 - x1) * i / m
        pts.append((x, zbase(x) - (depth if i % 2 else 0.0)))
    return pts


def shear(bm, slope, z_ref):
    M = Matrix.Identity(4)
    M[1][2] = slope
    M[1][3] = -slope * z_ref
    return xf(bm, M)


def coquille_pts(cx, cz, r, n=7, a0=15, a1=165):
    """Coquille Saint-Jacques : eventail a bord festonne, charniere en bas."""
    pts = [(cx - r * 0.28, cz - r * 0.18), (cx + r * 0.28, cz - r * 0.18), (cx + r * 0.16, cz)]
    k = 4 * n
    for i in range(k + 1):
        a = math.radians(a0 + (a1 - a0) * i / k)
        rr = r * (1 - 0.08 * abs(math.sin(math.pi * n * i / k)) ** 0.5 + 0.0)
        rr = r * (0.92 + 0.08 * abs(math.cos(math.pi * n * i / k)))
        pts.append((cx + rr * math.cos(a) * 1.05, cz + rr * math.sin(a)))
    pts.append((cx - r * 0.16, cz))
    return pts


def coquille(A, part, key_shell, center, r, y, depth=0.05, n=7):
    cx, cz = center
    A.add(part, key_shell, front_plate(coquille_pts(cx, cz, r, n), y, depth, 0.015))
    # cotes en relief
    for i in range(n):
        a = math.radians(15 + 150 * (i + 0.5) / n)
        p0 = (cx, y - depth - 0.005, cz + r * 0.05)
        p1 = (cx + 0.86 * r * math.cos(a) * 1.05, y - depth - 0.005, cz + 0.86 * r * math.sin(a))
        A.add(part, key_shell, tube([p0, p1], [r * 0.05, r * 0.09], 5, ref=(0, 1, 0)))


def band(*a, **k):
    """limb_band economique (nside=2 suffit pour les bords droits et les V)."""
    k.setdefault("nside", 2)
    return limb_band(*a, **k)


def vlen(S):
    n = S.new('ShaderNodeVectorMath', operation='LENGTH')
    S.L.new(S.co(), n.inputs[0])
    return n.outputs['Value']


# ====================================================================== armure
def build(A):
    # ------------------------------------------------------------------ matieres
    def taches(S, base, spot_col, scale=4.0, size=0.22, density=0.45):
        d = S.voronoi(scale, 'F1', 'Distance')
        cellc = S.voronoi(scale, 'F1', 'Color')
        r, g, _ = S.sep(cellc)
        on = S.step(r, 1.0 - density)
        sz = S.mrange(g, 0.0, 1.0, size * 0.55, size)
        spot = S.math('LESS_THAN', d, sz)
        f = S.math('MULTIPLY', spot, on)
        return S.mix(f, base, spot_col)

    def carapace_base(S):
        n = S.noise(2.2, 4, 0.6)
        base = S.ramp(n, [(0.25, "#a3201a"), (0.5, "#d23b24"), (0.72, "#ec6a2e"), (0.9, "#f4934a")])
        grain = S.noise(14, 3)
        base = S.mix(S.mrange(grain, 0.3, 0.8, 0.0, 0.18), base, "#7d140f")
        return S.painted(base, "#f07a3c", "#9c1e17", 3.0, 0.35)

    def carapace(S):
        base = carapace_base(S)
        return taches(S, base, "#f6b98a", 3.6, 0.32, 0.55)

    def pince(S):
        base = carapace(S)
        x, _, _ = S.sep()
        f = S.mrange(x, 0.85, 1.45)
        bout = S.painted("#f2c890", "#fbe2b8", "#d79a5c", 4, 0.5)
        return S.mix(f, base, bout)

    def rouge_sombre(S):
        base = S.painted("#9c2219", "#c13a26", "#6e140f", 3.5, 0.55)
        return taches(S, base, "#d8744e", 5.0, 0.18, 0.3)

    def creme(S):
        base = S.painted("#e5c290", "#f7e0b4", "#bf9158", 3.5, 0.55)
        stries = S.noise(9, 3, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.3)))
        return S.mix(S.mrange(stries, 0.35, 0.75, 0.0, 0.25), base, "#c8975e")

    def sarcelle(S):
        coups = S.noise(7, 3, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.18)))
        base = S.ramp(coups, [(0.3, "#1f4547"), (0.5, "#2d5f61"), (0.7, "#3d7a79")])
        return S.painted(base, "#4a8886", "#173638", 3, 0.3)

    def corde(S):
        w = S.wave(28, 'BANDS', 'DIAGONAL', 1.0, 0.0)
        return S.ramp(w, [(0.0, "#9e7a48"), (0.35, "#e2c48e"), (0.6, "#f3deb0"), (1.0, "#a8834f")])

    def nacre(S):
        n = S.noise(5, 3, color=True)
        c = S.ramp(S.noise(3, 2), [(0.3, "#f6eef6"), (0.5, "#e6dcf3"), (0.65, "#dcf0f4"), (0.8, "#fff6e8")])
        return S.mix(0.15, c, n)

    def nageoire(S):
        d = vlen(S)
        base = S.ramp(S.mrange(d, 0.6, 1.15), [(0.0, "#24585a"), (0.45, "#3f8584"), (0.8, "#a9c3a4"),
                                              (1.0, "#f0d6a6")])
        return S.painted(base, "#5fa3a0", "#1e4748", 3, 0.25)

    A.style("Carapace", carapace, edge=0.6, ao=0.5)
    A.style("Pince", pince, edge=0.6, ao=0.45)
    A.style("RougeSombre", rouge_sombre, edge=0.5)
    A.style("Creme", creme, edge=0.7, edge_col="#fff3d6")
    A.style("Sarcelle", sarcelle, edge=0.3, ao=0.6)
    A.style("Corde", corde, edge=0.3, ao=0.4)
    A.style("Nacre", nacre, edge=0.5, ao=0.2, light=0.3)
    A.style("Nageoire", nageoire, edge=0.5)
    A.style("Visiere", lambda S: S.painted("#12292b", "#1d3e40", "#081416", 6, 0.5), edge=0.15)

    # ------------------------------------------------------------------ casque
    A.add("Head", "Carapace", box((-0.64, -0.66, 3.9), (0.64, 0.64, 4.95), bevel=0.1))
    # visiere : cadre creme, fond sombre, barreaux
    vis = [(-0.44, 4.74), (0.44, 4.74), (0.44, 4.22), (0.13, 3.97), (-0.13, 3.97), (-0.44, 4.22)]
    A.add("Head", "Creme", front_plate(inset2d(vis, -0.06), -0.66, 0.04, 0.015))
    A.add("Head", "Visiere", front_plate(inset2d(vis, 0.02), -0.70, 0.006, 0.0))
    for x in (-0.27, -0.09, 0.09, 0.27):
        A.add("Head", "Creme", box((x - 0.035, -0.76, 4.02 if abs(x) < 0.2 else 4.14),
                                   (x + 0.035, -0.69, 4.72), bevel=0.012))
    A.add("Head", "Creme", box((-0.44, -0.75, 4.42), (0.44, -0.7, 4.47), bevel=0.012))
    # joues rouges qui encadrent la visiere
    for s in (-1, 1):
        joue = [(s * 0.52, 4.74), (s * 0.69, 4.74), (s * 0.69, 3.92), (s * 0.22, 3.92), (s * 0.52, 4.2)]
        if s < 0:
            joue = joue[::-1]
        A.add("Head", "Creme", front_plate(inset2d(joue, -0.035), -0.67, 0.03, 0.01))
        A.add("Head", "Carapace", front_plate(joue, -0.7, 0.05, 0.02))
    # dome de carapace
    A.add("Head", "Carapace", ellipsoid((0, 0.02, 4.86), (0.88, 0.86, 0.48), 24, 7, half=True))

    def rebord(side, t):
        zb, zt = 4.72, 4.95
        if side in ("front", "back", "px", "nx"):
            u = (t + 1) / 2 * 3
            fr = u - math.floor(u)
            zb -= 0.1 * (1 - abs(2 * fr - 1))
        if side == "front":
            zb -= 0.2 * max(0.0, 1 - abs(t) * 2.2)  # pointe du front au-dessus de la visiere
        return zb, zt
    A.add("Head", "Carapace", flare((0, 0.0), (0.8, 0.78, 4.95), (0.9, 0.88, 4.72), 0.06, 0.34,
                                    zfn=rebord, nside=6))
    A.add("Head", "Creme", flare((0, 0.0), (0.8, 0.78, 4.95), (0.9, 0.88, 4.72), 0.05, 0.34,
                                 zfn=lambda s, t: (rebord(s, t)[0] - 0.06, 4.85), nside=6))
    # aileron sur le dessus + pointes
    crete, cv = catmull([(0, 0.12, 5.18), (0, 0.04, 5.55), (0, 0.16, 5.86), (0, 0.38, 6.02)],
                        [0.22, 0.14, 0.07, 0.012], 4)
    A.add("Head", "Carapace", tube(crete, cv, 8, ref=(1, 0, 0), aspect=(1.0, 0.55)))
    crete2, cv2 = catmull([(0, -0.55, 5.02), (0, -0.72, 5.2), (0, -0.88, 5.28)], [0.12, 0.07, 0.01], 4)
    A.add("Head", "Carapace", tube(crete2, cv2, 6, ref=(1, 0, 0), aspect=(1.0, 0.5)))
    for a in (-55, -125, -15, -165, 25, 155, 70, 110):
        r = math.radians(a)
        base = Vector((0.74 * math.cos(r), 0.72 * math.sin(r), 4.9))
        tip = base + Vector((math.cos(r) * 0.36, math.sin(r) * 0.36, 0.2))
        A.add("Head", "Carapace", spike(base, tip, 0.09, 6))
    # nageoires laterales
    for s in (-1, 1):
        for d, L, W in (((0.55, 0.45, 0.25), 0.55, 0.2), ((0.7, 0.35, -0.15), 0.6, 0.2),
                        ((0.6, 0.15, -0.55), 0.5, 0.18), ((0.45, 0.6, 0.6), 0.42, 0.17)):
            dv = Vector((s * d[0], d[1], d[2])).normalized()
            o = Vector((s, 0, 0))
            nr = (o - dv * o.dot(dv)).normalized()
            A.add("Head", "Nageoire", leaf((s * 0.6, 0.12, 4.5), dv, nr, L, W, 0.035, 0.05, 6,
                                           shape=0.6))

    # ------------------------------------------------------------------ torse
    A.add("Torso", "Sarcelle", limb_box("Torso", 0.03, bevel=0.05))
    # col montant sarcelle
    col = lambda side, t: (3.92, 4.3 - (0.22 * max(0.0, 1 - abs(t) * 1.6) if side == "front" else 0.0))
    A.add("Torso", "Sarcelle", flare((0, 0.02), (0.76, 0.72, 4.3), (0.96, 0.52, 3.92), 0.06, 0.22,
                                     zfn=col))
    A.add("Torso", "Creme", flare((0, 0.02), (0.76, 0.72, 4.3), (0.96, 0.52, 3.92), 0.075, 0.22,
                                  zfn=lambda s, t: (col(s, t)[1] - 0.06, col(s, t)[1] + 0.015)))
    # abdomen creme a chevrons
    abdo = [(-0.66, 3.3), (0.66, 3.3), (0.66, 2.58), (0.0, 2.44), (-0.66, 2.58)]
    A.add("Torso", "Creme", front_plate(abdo, -0.53, 0.06))
    A.add("Torso", "Creme", back_plate(abdo, 0.53, 0.06))
    for z in (2.66, 2.94):
        strip = [(-0.66, z + 0.07), (0.0, z - 0.07), (0.66, z + 0.07), (0.66, z), (0.0, z - 0.14), (-0.66, z)]
        A.add("Torso", "Creme", front_plate(strip, -0.59, 0.03))
        A.add("Torso", "Creme", back_plate(strip, 0.59, 0.03))
    # carapace de poitrine (bande dentelee + liseré creme)
    A.add("Torso", "Creme", band("Torso", 3.1, 3.4, pad=0.05, thick=0.06, nside=6,
                                      zfn=dents(3.18, 3.4, 0.14, 3, ("front", "back"), dz=-0.06)))
    A.add("Torso", "Carapace", band("Torso", 3.18, 4.02, pad=0.05, thick=0.075, nside=6,
                                         zfn=dents(3.18, 4.02, 0.14, 3, ("front", "back"))))
    zb = lambda x: 3.36 - 0.32 * (1 - abs(x) / 0.82)
    plast = scallop_poly(-0.82, 0.82, 3.98, zb, 5, 0.1)
    plast_c = scallop_poly(-0.87, 0.87, 4.0, lambda x: zb(x) - 0.06, 5, 0.1)
    A.add("Torso", "Creme", front_plate(plast_c, -0.62, 0.03, 0.01))
    A.add("Torso", "Carapace", front_plate(plast, -0.65, 0.045, 0.02))
    A.add("Torso", "Creme", back_plate(plast_c, 0.62, 0.03, 0.01))
    A.add("Torso", "Carapace", back_plate(plast, 0.65, 0.045, 0.02))
    # corde en double guirlande + coquillage + perle
    for s in (-1, 1):
        for (p, zl) in (((0.9, 3.93), 3.6), ((0.9, 3.8), 3.4)):
            pts = [(s * p[0], -0.66, p[1]), (s * 0.62, -0.71, zl + 0.08), (s * 0.34, -0.73, zl),
                   (s * 0.1, -0.74, 3.62)]
            path, rv = catmull(pts, [0.045] * 4, 5)
            A.add("Torso", "Corde", tube(path, rv, 6))
    coquille(A, "Torso", "Creme", (0, 3.56), 0.24, -0.72, 0.05)
    A.add("Torso", "Nacre", ellipsoid((0, -0.8, 3.64), (0.085, 0.07, 0.085), 14, 8))
    # ceinture + boucle coquillage
    A.add("Torso", "RougeSombre", band("Torso", 2.26, 2.5, pad=0.07, thick=0.06))
    coquille(A, "Torso", "Creme", (0, 2.3), 0.27, -0.63, 0.05)
    # jupe de plaques : sarcelle dessous, carapace dessus
    A.add("Torso", "Sarcelle", flare((0, 0), (1.06, 0.56, 2.32), (1.18, 0.68, 1.45), 0.05, 0.12))
    A.add("Torso", "Creme", flare((0, 0), (1.06, 0.56, 2.32), (1.18, 0.68, 1.45), 0.06, 0.12,
                                  zfn=lambda s, t: (1.45, 1.53)))
    skirt = dents(1.66, 2.32, 0.13, 2, ("front", "back", "px", "nx"))
    A.add("Torso", "Creme", flare((0, 0), (1.06, 0.56, 2.32), (1.16, 0.66, 1.66), 0.07, 0.12,
                                  zfn=dents(1.66, 2.0, 0.13, 2, dz=-0.06)))
    A.add("Torso", "Carapace", flare((0, 0), (1.06, 0.56, 2.32), (1.16, 0.66, 1.66), 0.08, 0.12,
                                     zfn=skirt))
    # tassette avant pointue (suit la pente de la jupe)
    tas = [(-0.3, 2.26), (0.3, 2.26), (0.3, 1.66), (0.0, 1.36), (-0.3, 1.66)]
    b = front_plate(inset2d(tas, -0.06), -0.75, 0.03, 0.01)
    A.add("Torso", "Creme", shear(b, 0.16, 2.3))
    b = front_plate(tas, -0.78, 0.045, 0.02)
    A.add("Torso", "Carapace", shear(b, 0.16, 2.3))

    # ------------------------------------------------------------------ bras gauche
    A.add("LeftArm", "Sarcelle", limb_box("LeftArm", 0.03, bevel=0.05))
    # avant-bras rouge sombre a chevron
    fa = lambda side, t: (2.0, 2.62 - (0.14 * (1 - abs(t)) if side in ("front", "back", "px") else 0.0))
    A.add("LeftArm", "RougeSombre", band("LeftArm", 2.0, 2.62, pad=0.05, thick=0.07, zfn=fa))
    A.add("LeftArm", "Creme", band("LeftArm", 2.0, 2.62, pad=0.05, thick=0.085,
                                        zfn=lambda s, t: (fa(s, t)[1] - 0.07, fa(s, t)[1])))
    A.add("LeftArm", "Creme", band("LeftArm", 2.0, 2.07, pad=0.05, thick=0.085))
    # haut du bras : bandes creme a chevrons
    A.add("LeftArm", "Sarcelle", band("LeftArm", 2.55, 3.32, pad=0.04, thick=0.045))
    for z0, z1 in ((2.62, 2.76), (2.92, 3.06), (3.16, 3.3)):
        A.add("LeftArm", "Creme", band("LeftArm", z0, z1, pad=0.04, thick=0.075,
                                       zfn=vband(z0, z1, 0.12, ("front", "back", "px"))))
    # epauliere en couches de carapace
    c = (1.58, 0.0)
    A.add("LeftArm", "Creme", flare(c, (0.58, 0.56, 3.68), (0.66, 0.66, 3.26), 0.06, 0.26,
                                    zfn=dents(3.26, 3.68, 0.1, 2, dz=-0.06)))
    A.add("LeftArm", "Carapace", flare(c, (0.58, 0.56, 3.68), (0.66, 0.66, 3.26), 0.07, 0.26,
                                       zfn=dents(3.26, 3.68, 0.1, 2)))
    A.add("LeftArm", "Creme", flare(c, (0.6, 0.58, 4.06), (0.72, 0.72, 3.6), 0.06, 0.28,
                                    zfn=dents(3.6, 4.06, 0.12, 2, dz=-0.06)))
    A.add("LeftArm", "Carapace", flare(c, (0.6, 0.58, 4.06), (0.72, 0.72, 3.6), 0.075, 0.28,
                                       zfn=dents(3.6, 4.06, 0.12, 2)))
    A.add("LeftArm", "Carapace", ellipsoid((1.58, 0.0, 4.0), (0.69, 0.68, 0.34), 24, 7, half=True))

    # ------------------------------------------------------------------ jambe gauche
    A.add("LeftLeg", "Sarcelle", limb_box("LeftLeg", 0.03, bevel=0.05))
    # cuisse creme a chevrons
    for z0, z1 in ((0.98, 1.3), (1.3, 1.64)):
        A.add("LeftLeg", "Creme", band("LeftLeg", z0, z1, pad=0.04, thick=0.065,
                                            zfn=vband(z0, z1, 0.12, ("front", "back", "px", "nx"))))
        A.add("LeftLeg", "Creme", band("LeftLeg", z0, z0 + 0.06, pad=0.04, thick=0.085,
                                            zfn=vband(z0, z0 + 0.06, 0.12, ("front", "back", "px", "nx"))))
    # tibia en carapace
    sh = lambda side, t: (0.38 - 0.1 * (1 - abs(t)), 0.98 - 0.12 * (1 - abs(t)))
    A.add("LeftLeg", "Carapace", band("LeftLeg", 0.38, 0.98, pad=0.05, thick=0.07, zfn=sh))
    A.add("LeftLeg", "Creme", band("LeftLeg", 0.3, 0.4, pad=0.05, thick=0.085,
                                        zfn=lambda s, t: (sh(s, t)[0] - 0.02, sh(s, t)[0] + 0.05)))
    A.add("LeftLeg", "Creme", band("LeftLeg", 0.9, 1.0, pad=0.05, thick=0.085,
                                        zfn=lambda s, t: (sh(s, t)[1] - 0.05, sh(s, t)[1] + 0.02)))
    # botte sarcelle avec cadre creme
    A.add("LeftLeg", "Sarcelle", band("LeftLeg", 0.0, 0.32, pad=0.06, thick=0.05))
    cadre = [(0.1, 0.04), (0.9, 0.04), (0.78, 0.26), (0.22, 0.26)]
    A.add("LeftLeg", "Creme", front_plate(cadre, -0.61, 0.03, 0.01))
    A.add("LeftLeg", "Sarcelle", front_plate(inset2d(cadre, 0.05), -0.64, 0.01, 0.0))
    A.add("LeftLeg", "Creme", band("LeftLeg", 0.0, 0.05, pad=0.06, thick=0.065))

    A.mirror()

    # ------------------------------------------------------------------ asymetrie
    # epaule droite : pointes de carapace
    for base, tip in (((-1.42, -0.15, 4.28), (-1.3, -0.28, 4.72)),
                      ((-1.82, 0.08, 4.24), (-2.02, 0.12, 4.6)),
                      ((-1.6, 0.25, 4.25), (-1.6, 0.42, 4.55))):
        A.add("RightArm", "Carapace", spike(base, tip, 0.1, 6))
    # epaule gauche : pince geante
    A.add("LeftArm", "Pince", cylinder((1.55, 0.02, 4.1), (1.72, 0.02, 4.42), 0.24, 0.26, 10))
    A.add("LeftArm", "Pince", ellipsoid((1.9, 0.02, 4.58), (0.5, 0.34, 0.42), 16, 10))
    up, uv = catmull([(2.05, 0.02, 4.82), (2.5, 0.02, 4.98), (2.92, 0.02, 4.8), (3.1, 0.02, 4.42),
                      (3.02, 0.02, 4.18)], [0.3, 0.25, 0.17, 0.08, 0.015], 4)
    A.add("LeftArm", "Pince", tube(up, uv, 10, ref=(0, 1, 0), aspect=(1.0, 0.7)))
    lo, lv = catmull([(2.15, 0.02, 4.32), (2.5, 0.02, 4.16), (2.8, 0.02, 4.16), (2.96, 0.02, 4.3)],
                     [0.2, 0.15, 0.08, 0.015], 4)
    A.add("LeftArm", "Pince", tube(lo, lv, 10, ref=(0, 1, 0), aspect=(1.0, 0.7)))
    # dents de la pince
    for x, z, dz in ((2.45, 4.72, -0.13), (2.68, 4.68, -0.12), (2.88, 4.55, -0.1)):
        A.add("LeftArm", "Creme", spike((x, 0.02, z + 0.04), (x + 0.04, 0.02, z + dz), 0.06, 5))
    for x, z, dz in ((2.42, 4.28, 0.12), (2.65, 4.27, 0.11)):
        A.add("LeftArm", "Creme", spike((x, 0.02, z - 0.04), (x + 0.04, 0.02, z + dz), 0.055, 5))
