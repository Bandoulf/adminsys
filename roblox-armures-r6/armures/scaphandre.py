"""Scaphandre steampunk : casque-dome en cuivre rouille a hublots (verre vert lumineux), col boulonne,
tuyaux, manometre et engrenage sur le torse, sangles de cuir, gros brassards de cuivre,
tenue sarcelle a filets de laiton, genouilleres de cuivre et bottes de laiton."""
import math
import bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from armure_lib import (box, limb_box, limb_band, wrap_band, inset2d, lathe, ellipsoid, cylinder, tube,
                        catmull, ring, bolt, xf, T)

NOM = "Scaphandre"


# ---------------------------------------------------------------------- prisme robuste
# (la triangulation ear-clip de bmesh replie parfois les contours concaves -> triangles noirs)
def _area2(p):
    return 0.5 * sum(p[i][0] * p[(i + 1) % len(p)][1] - p[(i + 1) % len(p)][0] * p[i][1]
                     for i in range(len(p)))


def prism(pts, depth, origin=(0, 0, 0), u=(1, 0, 0), v=(0, 0, 1), bevel=0.0):
    if _area2(pts) < 0:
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
    return prism(pts, depth, origin=(0, y, 0), u=(1, 0, 0), v=(0, 0, 1), bevel=bevel)


def back_plate(pts, y, depth=0.06, bevel=0.02):
    return prism([(-x, z) for x, z in pts], depth, origin=(0, y, 0), u=(-1, 0, 0), v=(0, 0, 1), bevel=bevel)


def side_plate(pts, x, depth=0.06, bevel=0.02):
    s = 1 if x >= 0 else -1
    return prism([(s * y, z) for y, z in pts], depth, origin=(x, 0, 0), u=(0, s, 0), v=(0, 0, 1), bevel=bevel)


# ---------------------------------------------------------------------- aides locales
def closed_lathe(prof, segs=28, center=(0, 0, 0), sx=1.0, sy=1.0):
    """Revolution fermee (tore a section polygonale) : prof = [(r, z), ...] boucle fermee."""
    cx, cy, cz = center
    bm = bmesh.new()
    rings = [[bm.verts.new((cx + r * sx * math.cos(2 * math.pi * i / segs),
                            cy + r * sy * math.sin(2 * math.pi * i / segs), cz + z))
              for i in range(segs)] for r, z in prof]
    n = len(rings)
    for j in range(n):
        A, B = rings[j], rings[(j + 1) % n]
        for i in range(segs):
            bm.faces.new((A[i], A[(i + 1) % segs], B[(i + 1) % segs], B[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def orient(bm, center, normal):
    """Place une geometrie construite autour de +Z local : Z -> normal, Y local -> vers le haut."""
    q = Vector(normal).normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
    return xf(bm, T(center) @ q)


def annulus(r_in, r_out, depth, segs=28):
    return closed_lathe([(r_in, 0), (r_out, 0), (r_out, depth), (r_in, depth)], segs)


def porthole(center, normal, r_in, r_out, depth, bulge, bars, nbolts=8, bolt_r=0.045):
    """Hublot : anneau, verre bombe, grille de barreaux, boulons. Renvoie {cle: [bm]}."""
    R = r_in + 0.01
    zc = depth - 0.03
    out = {"ring": [annulus(r_in, r_out, depth, 32)],
           "glass": [ellipsoid((0, 0, zc), (R, R, bulge), 18, 8)],
           "bars": [], "bolts": []}
    for a in bars:
        for axis in (0, 1):
            lim = math.sqrt(max(R * R - a * a, 0)) * 0.98
            pts = []
            for k in range(9):
                u = -lim + 2 * lim * k / 8
                h = zc + bulge * math.sqrt(max(0.0, 1 - (a * a + u * u) / (R * R))) + 0.012
                pts.append((a, u, h) if axis == 0 else (u, a, h))
            out["bars"].append(tube(pts, 0.022, 6, ref=(1, 0, 0) if axis == 0 else (0, 1, 0)))
    rm = (r_in + r_out) / 2
    for k in range(nbolts):
        a = 2 * math.pi * (k + 0.5) / nbolts
        out["bolts"].append(bolt((rm * math.cos(a), rm * math.sin(a), depth), (0, 0, 1), bolt_r, 0.035, 6))
    for lst in out.values():
        for b in lst:
            orient(b, center, normal)
    return out


def gear(n, r_out, r_in, center=(0, 0)):
    pts = []
    st = 2 * math.pi / n
    for i in range(n):
        a = i * st
        for da, r in ((-0.5, r_in), (-0.22, r_in), (-0.14, r_out), (0.14, r_out), (0.22, r_in)):
            pts.append((center[0] + r * math.cos(a + da * st), center[1] + r * math.sin(a + da * st)))
    return pts


def leg_band(z0, z1, pad=0.06, inner=0.01, **kw):
    x0, x1 = -inner, 1.0 + pad
    return wrap_band(((x0 + x1) / 2, 0.0), (x1 - x0) / 2, 0.5 + pad, z0, z1, **kw)


def rect(x0, z0, x1, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def build(A):
    # ------------------------------------------------------------------ matieres
    def cuivre(dark):
        c0, c1, c2 = ("#4a2010", "#6e3419", "#8a4524") if dark else ("#6a2c13", "#9a4822", "#c26a36")

        def f(S):
            base = S.ramp(S.noise(3.5, 5, 0.6), [(0.25, c0), (0.5, c1), (0.75, c2)])
            rouille = S.noise(5, 6, 0.7, vec=S.offset(S.co(), (5.3, 2.1, 8.7)))
            rcol = S.ramp(S.noise(14, 3), [(0.3, "#4f2411"), (0.7, "#8a3f1c")])
            base = S.mix(S.step(rouille, 0.52, 0.06), base, rcol)
            patine = S.noise(4.2, 6, 0.72, vec=S.offset(S.co(), (11.1, 3.3, 7.7)))
            pcol = S.ramp(S.noise(10, 3), [(0.3, "#2c7566"), (0.7, "#63b29a")])
            base = S.mix(S.step(patine, 0.57, 0.04), base, pcol)
            pts = S.voronoi(16, 'F1', 'Distance')
            base = S.mix(S.mrange(pts, 0.0, 0.07, 0.55, 0.0), base, "#3e1c0c")
            return S.painted(base, "#d4844a", "#4a200e", 3, 0.2)
        return f

    def laiton(dark):
        b, l, d = ("#8f6a22", "#b48a3a", "#5e4314") if dark else ("#c39b3e", "#efcd72", "#86621f")

        def f(S):
            base = S.painted(b, l, d, 5, 0.5)
            crasse = S.noise(8, 4, 0.6, vec=S.offset(S.co(), (2.2, 9.1, 4.4)))
            base = S.mix(S.mrange(crasse, 0.55, 0.78, 0.0, 0.5), base, "#5f4414")
            pat = S.noise(6, 6, 0.7, vec=S.offset(S.co(), (7.7, 1.2, 3.9)))
            base = S.mix(S.mrange(pat, 0.66, 0.72, 0.0, 0.8), base, "#4c9478")
            ray = S.noise(36, 2, vec=S.scale_vec(S.co(), (1.0, 0.06, 1.0)))
            return S.mix(S.mrange(ray, 0.6, 0.72, 0.0, 0.3), base, "#fff0b8")
        return f

    def tissu(S):
        base = S.painted("#1f5c5e", "#2e7a79", "#113b3e", 2.5, 0.6)
        fib = S.mul(S.wave(70, 'BANDS', 'X'), S.wave(70, 'BANDS', 'Z'))
        base = S.mix(0.15, base, S.mul(base, S.gray(S.mrange(fib, 0, 1, 0.6, 1.1))))
        tache = S.noise(5, 5, 0.7, vec=S.offset(S.co(), (4, 4, 4)))
        return S.mix(S.mrange(tache, 0.55, 0.8, 0.0, 0.55), base, "#0d2e31")

    def cuir(S):
        base = S.painted("#6b3b21", "#8d5532", "#3c1f11", 6, 0.5)
        grain = S.noise(30, 2)
        base = S.mul(base, S.gray(S.mrange(grain, 0.3, 0.7, 0.8, 1.05)))
        ray = S.noise(22, 2, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.1)))
        return S.mix(S.mrange(ray, 0.62, 0.72, 0.0, 0.35), base, "#a87650")

    A.style("Cuivre", cuivre(False), edge=0.6, ao=0.55, edge_col="#ffd2a0")
    A.style("CuivreSombre", cuivre(True), edge=0.5, ao=0.55, edge_col="#ffc890")
    A.style("Laiton", laiton(False), edge=0.75, edge_col="#fff2c0")
    A.style("LaitonSombre", laiton(True), edge=0.7, edge_col="#ffe9a8")
    A.style("Tissu", tissu, edge=0.3, ao=0.6)
    A.style("Cuir", cuir, edge=0.35, ao=0.5)
    A.style("Caoutchouc", lambda S: S.painted("#2b2a2f", "#4a4950", "#141317", 5, 0.5), edge=0.4)
    A.style("Cadran", lambda S: S.painted("#eee2c2", "#fbf6e6", "#c4b385", 3, 0.4), edge=0.15, ao=0.4,
            light=0.15)
    A.style("Rouge", lambda S: S.painted("#c0392b", "#e0584a", "#8a2219", 5, 0.3), edge=0.1, light=0.1)
    A.style("Sombre", lambda S: S.painted("#1e1b1a", "#3a3330", "#0c0b0a", 6, 0.4), edge=0.3)
    A.glow("Verre", "#14b67c", 1.4)

    def add_port(part, p):
        for b in p["ring"]:
            A.add(part, "Laiton", b)
        for b in p["glass"]:
            A.add(part, "Verre", b)
        for b in p["bars"]:
            A.add(part, "Laiton", b)
        for b in p["bolts"]:
            A.add(part, "LaitonSombre", b)

    # ------------------------------------------------------------------ casque
    dome = [(0, 3.93), (0.7, 3.93), (0.79, 4.15), (0.83, 4.45), (0.81, 4.75), (0.72, 5.02),
            (0.55, 5.24), (0.32, 5.36), (0, 5.38)]
    A.add("Head", "Cuivre", lathe(dome, 28, sy=0.92))
    A.add("Head", "Laiton", closed_lathe([(0.66, 3.93), (0.76, 3.93), (0.8, 4.03), (0.79, 4.08), (0.66, 4.08)], 28, sy=0.92))
    A.add("Head", "Laiton", cylinder((0, 0, 5.28), (0, 0, 5.46), 0.25, 0.25, 16))
    A.add("Head", "Laiton", closed_lathe([(0.12, 5.46), (0.3, 5.46), (0.3, 5.52), (0.12, 5.52)], 16))
    A.add("Head", "Sombre", cylinder((0, 0, 5.44), (0, 0, 5.49), 0.12, 0.12, 12))
    add_port("Head", porthole((0, -0.6, 4.62), (0, -1, 0), 0.31, 0.43, 0.25, 0.1, (-0.12, 0.12), 8, 0.045))
    for s in (-1, 1):
        a = math.radians(72)
        n = Vector((s * math.sin(a), -math.cos(a), 0))
        add_port("Head", porthole(n * 0.6 + Vector((0, 0, 4.6)), n, 0.17, 0.26, 0.26, 0.06, (0.0,), 6, 0.035))

    # ------------------------------------------------------------------ torse
    A.add("Torso", "Tissu", limb_box("Torso", 0.03, bevel=0.05))
    # col boulonne
    A.add("Torso", "Cuivre", closed_lathe([(0.6, 3.86), (1.0, 3.86), (1.0, 4.07), (0.88, 4.17), (0.6, 4.17)],
                                          32, sy=0.8))
    A.add("Torso", "Laiton", ring((0, 0, 3.88), 1.0, 0.8, 0.035, 'XY', 40, 6))
    A.add("Torso", "Laiton", ring((0, 0, 4.07), 0.99, 0.79, 0.03, 'XY', 40, 6))
    A.add("Torso", "Laiton", ring((0, 0, 4.17), 0.72, 0.58, 0.03, 'XY', 32, 6))
    for k in range(14):
        a = 2 * math.pi * (k + 0.5) / 14
        p = Vector((1.0 * math.cos(a), 0.8 * math.sin(a), 3.975))
        nrm = Vector((math.cos(a) / 1.0, math.sin(a) / 0.8, 0.0))
        A.add("Torso", "Laiton", bolt(p, nrm, 0.055, 0.045, 6))
    # plastron + dos en cuivre, sangles de cuir
    A.add("Torso", "Cuivre", front_plate(rect(-0.98, 3.08, 0.98, 3.98), -0.53, 0.05, 0.02))
    A.add("Torso", "Cuivre", back_plate(rect(-0.98, 3.08, 0.98, 3.98), 0.53, 0.05, 0.02))
    for s in (-1, 1):
        A.add("Torso", "Cuir", front_plate(rect(s * 0.52, 3.0, s * 0.7, 3.99), -0.58, 0.025, 0.008))
        A.add("Torso", "Cuir", back_plate(rect(s * 0.52, 3.0, s * 0.7, 3.99), 0.58, 0.025, 0.008))
        A.add("Torso", "Laiton", front_plate(rect(s * 0.49, 3.5, s * 0.73, 3.64), -0.605, 0.02, 0.006))
        A.add("Torso", "Laiton", back_plate(rect(s * 0.49, 3.5, s * 0.73, 3.64), 0.605, 0.02, 0.006))
        # filets de laiton en diagonale
        A.add("Torso", "Laiton", front_plate([(s * 0.5, 2.72), (s * 0.62, 2.72), (s * 0.99, 3.0),
                                              (s * 0.99, 3.1)], -0.53, 0.02, 0.006))
    # manometre
    gc = (0, 3.4)
    A.add("Torso", "Laiton", orient(annulus(0.2, 0.29, 0.1, 28), (0, -0.56, gc[1]), (0, -1, 0)))
    A.add("Torso", "Cadran", cylinder((0, -0.57, gc[1]), (0, -0.63, gc[1]), 0.21, 0.21, 24))
    zone = []
    for k in range(7):
        a = math.radians(-15 + 55 * k / 6)
        zone.append((0.19 * math.cos(a), gc[1] + 0.19 * math.sin(a)))
    for k in range(6, -1, -1):
        a = math.radians(-15 + 55 * k / 6)
        zone.append((0.145 * math.cos(a), gc[1] + 0.145 * math.sin(a)))
    A.add("Torso", "Rouge", front_plate(zone, -0.63, 0.004, 0.0))
    for k in range(9):
        a = math.radians(225 - 270 * k / 8)
        d, t = Vector((math.cos(a), math.sin(a))), Vector((-math.sin(a), math.cos(a)))
        q = [d * 0.14 - t * 0.012, d * 0.185 - t * 0.012, d * 0.185 + t * 0.012, d * 0.14 + t * 0.012]
        A.add("Torso", "Sombre", front_plate([(v.x, gc[1] + v.y) for v in q], -0.63, 0.008, 0.0))
    a = math.radians(28)
    d, t = Vector((math.cos(a), math.sin(a))), Vector((-math.sin(a), math.cos(a)))
    aig = [-d * 0.03 - t * 0.02, d * 0.17, -d * 0.03 + t * 0.02]
    A.add("Torso", "Sombre", front_plate([(v.x, gc[1] + v.y) for v in aig], -0.635, 0.01, 0.0))
    A.add("Torso", "Laiton", cylinder((0, -0.64, gc[1]), (0, -0.665, gc[1]), 0.035, 0.03, 10))
    for k in range(6):
        a = 2 * math.pi * (k + 0.5) / 6
        A.add("Torso", "LaitonSombre", bolt((0.245 * math.cos(a), -0.66, gc[1] + 0.245 * math.sin(a)),
                                            (0, -1, 0), 0.03, 0.025, 6))
    # tuyaux manometre -> engrenage
    for s in (-1, 1):
        p, r = catmull([(s * 0.25, -0.6, 3.3), (s * 0.43, -0.64, 3.16), (s * 0.43, -0.65, 2.94),
                        (s * 0.25, -0.67, 2.8)], [0.055] * 4, 4)
        A.add("Torso", "Caoutchouc", tube(p, r, 8))
        A.add("Torso", "Laiton", cylinder((s * 0.22, -0.6, 3.33), (s * 0.32, -0.62, 3.27), 0.072, 0.072, 10))
        A.add("Torso", "Laiton", cylinder((s * 0.33, -0.665, 2.84), (s * 0.22, -0.67, 2.79), 0.072, 0.072, 10))
    # ceinture de cuivre + medaillon a engrenage
    def ceint(side, t):
        return 2.32, 2.72 + (0.1 if side == "front" and abs(t) < 0.4 else 0.0)
    A.add("Torso", "Cuivre", limb_band("Torso", 2.32, 2.72, pad=0.07, thick=0.06, zfn=ceint))
    A.add("Torso", "Laiton", limb_band("Torso", 2.3, 2.35, pad=0.075, thick=0.065))
    A.add("Torso", "Laiton", limb_band("Torso", 2.7, 2.74, pad=0.075, thick=0.065,
                                       zfn=lambda side, t: (ceint(side, t)[1] - 0.03, ceint(side, t)[1] + 0.01)))
    for x in (-0.82, -0.48, 0.48, 0.82):
        A.add("Torso", "Laiton", bolt((x, -0.63, 2.52), (0, -1, 0), 0.06, 0.04, 6))
    mc = 2.6
    A.add("Torso", "Laiton", orient(annulus(0.19, 0.27, 0.07, 28), (0, -0.62, mc), (0, -1, 0)))
    A.add("Torso", "CuivreSombre", cylinder((0, -0.62, mc), (0, -0.665, mc), 0.2, 0.2, 24))
    A.add("Torso", "Laiton", front_plate(gear(10, 0.165, 0.125, (0, mc)), -0.665, 0.04, 0.01))
    A.add("Torso", "Sombre", cylinder((0, -0.7, mc), (0, -0.715, mc), 0.05, 0.05, 12))
    for k in range(4):
        a = 2 * math.pi * (k + 0.5) / 4
        A.add("Torso", "LaitonSombre", bolt((0.23 * math.cos(a), -0.69, mc + 0.23 * math.sin(a)),
                                            (0, -1, 0), 0.03, 0.025, 6))
    # tuyaux casque -> epaules
    for s in (-1, 1):
        p, r = catmull([(s * 0.72, 0.25, 4.35), (s * 0.98, 0.28, 4.64), (s * 1.28, 0.25, 4.7),
                        (s * 1.5, 0.18, 4.52), (s * 1.55, 0.12, 4.3)], [0.08] * 5, 4)
        A.add("Torso", "Caoutchouc", tube(p, r, 8))
        A.add("Torso", "Laiton", cylinder((s * 0.74, 0.25, 4.36), (s * 0.88, 0.27, 4.5), 0.1, 0.1, 10))
        A.add("Torso", "Laiton", cylinder((s * 1.55, 0.12, 4.22), (s * 1.55, 0.13, 4.38), 0.11, 0.11, 10))
    # bouteilles dorsales
    for s in (-1, 1):
        cx = s * 0.42
        A.add("Torso", "Cuivre", lathe([(0, 2.45), (0.18, 2.47), (0.25, 2.56), (0.25, 3.68), (0.18, 3.78),
                                        (0, 3.8)], 18, center=(cx, 0.84, 0)))
        for z in (2.78, 3.45):
            A.add("Torso", "Laiton", ring((cx, 0.84, z), 0.255, 0.255, 0.03, 'XY', 18, 6))
        A.add("Torso", "Laiton", cylinder((cx, 0.84, 3.76), (cx, 0.84, 3.92), 0.07, 0.07, 10))
        A.add("Torso", "Laiton", cylinder((cx - 0.1, 0.84, 3.9), (cx + 0.1, 0.84, 3.9), 0.035, 0.035, 8))
    A.add("Torso", "Cuir", back_plate(rect(-0.98, 3.05, 0.98, 3.2), 0.58, 0.02, 0.006))

    # ------------------------------------------------------------------ bras gauche
    A.add("LeftArm", "Tissu", limb_box("LeftArm", 0.03, bevel=0.05))
    A.add("LeftArm", "Cuivre", box((0.88, -0.65, 3.6), (2.24, 0.65, 4.26), bevel=0.06))
    A.add("LeftArm", "Laiton", bolt((1.9, -0.65, 4.02), (0, -1, 0), 0.075, 0.05, 6))
    A.add("LeftArm", "Laiton", bolt((2.24, -0.32, 4.02), (1, 0, 0), 0.075, 0.05, 6))
    A.add("LeftArm", "Laiton", bolt((2.24, 0.32, 4.02), (1, 0, 0), 0.075, 0.05, 6))
    # filets de laiton sur le tissu
    for pl in (rect(1.28, 3.12, 1.35, 3.6), rect(1.28, 3.1, 2.03, 3.17)):
        A.add("LeftArm", "Laiton", front_plate(pl, -0.53, 0.02, 0.006))
    for pl in (rect(-0.38, 3.12, -0.31, 3.6), rect(-0.38, 3.1, 0.38, 3.17), rect(0.31, 3.12, 0.38, 3.6)):
        A.add("LeftArm", "Laiton", side_plate(pl, 2.03, 0.02, 0.006))
    # brassard + gant
    A.add("LeftArm", "Cuivre", box((0.84, -0.68, 2.55), (2.27, 0.68, 3.08), bevel=0.06))
    A.add("LeftArm", "Laiton", limb_band("LeftArm", 3.0, 3.04, pad=0.2, thick=0.03, radius=0.06))
    A.add("LeftArm", "Laiton", limb_band("LeftArm", 2.6, 2.64, pad=0.2, thick=0.03, radius=0.06))
    for x in (1.2, 1.86):
        A.add("LeftArm", "Laiton", bolt((x, -0.71, 2.82), (0, -1, 0), 0.08, 0.05, 6))
        A.add("LeftArm", "Laiton", bolt((x, 0.71, 2.82), (0, 1, 0), 0.08, 0.05, 6))
    for y in (-0.35, 0.35):
        A.add("LeftArm", "Laiton", bolt((2.3, y, 2.82), (1, 0, 0), 0.08, 0.05, 6))
    A.add("LeftArm", "CuivreSombre", box((0.92, -0.6, 2.0), (2.18, 0.6, 2.56), bevel=0.05))

    # ------------------------------------------------------------------ jambe gauche
    A.add("LeftLeg", "Tissu", limb_box("LeftLeg", 0.03, bevel=0.05, inner_pad=0.0))
    A.add("LeftLeg", "Laiton", front_plate([(0.06, 2.0), (0.18, 2.0), (0.62, 1.7), (0.5, 1.7)], -0.53, 0.02, 0.006))
    A.add("LeftLeg", "Laiton", leg_band(1.6, 1.68, 0.05, thick=0.03))
    A.add("LeftLeg", "Laiton", leg_band(1.15, 1.21, 0.05, thick=0.03))
    A.add("LeftLeg", "Cuivre", box((0.05, -0.68, 0.5), (0.95, -0.46, 1.15), bevel=0.05))
    A.add("LeftLeg", "Cuivre", box((0.95, -0.5, 0.55), (1.07, 0.3, 1.1), bevel=0.04))
    for x in (0.2, 0.8):
        for z in (0.65, 1.0):
            A.add("LeftLeg", "Laiton", bolt((x, -0.68, z), (0, -1, 0), 0.06, 0.04, 6))
    # botte
    A.add("LeftLeg", "Laiton", box((0.0, -0.74, 0.0), (1.1, 0.62, 0.3), bevel=0.05))
    A.add("LeftLeg", "Laiton", box((0.0, -0.66, 0.28), (1.06, 0.58, 0.5), bevel=0.04))
    for x in (0.28, 0.8):
        A.add("LeftLeg", "LaitonSombre", bolt((x, -0.74, 0.15), (0, -1, 0), 0.065, 0.04, 6))
        A.add("LeftLeg", "LaitonSombre", bolt((x, -0.66, 0.4), (0, -1, 0), 0.05, 0.035, 6))
    for y in (-0.35, 0.3):
        A.add("LeftLeg", "LaitonSombre", bolt((1.1, y, 0.15), (1, 0, 0), 0.065, 0.04, 6))

    A.mirror()
