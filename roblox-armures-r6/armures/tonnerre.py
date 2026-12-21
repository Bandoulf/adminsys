"""Armure du Tonnerre : heaume marine a crete d'eclair, cornes de belier dorees, fourrure blanche aux
epaules, medaillons octogonaux, bandes d'argent martele en zigzag, lumieres cyan."""
import math
import random
import bmesh
from mathutils import Vector
from armure_lib import (_finish, box, limb_box, limb_band, wrap_band, chevron,
                        inset2d, regular, diamond, gem, leaf, tube, bolt, ellipsoid)

NOM = "Tonnerre"


# ---------------------------------------------------------------- plaques (triangulation corrigee)
def prism(pts, depth, origin=(0, 0, 0), u=(1, 0, 0), v=(0, 0, 1), bevel=0.0):
    """Comme armure_lib.prism, mais calcule les normales AVANT de trianguler : sinon l'ear-clip
    des polygones concaves (zigzags, eclairs, etoiles) produit des triangles hors du contour."""
    o, U, V = Vector(origin), Vector(u), Vector(v)
    N = U.cross(V).normalized()
    bm = bmesh.new()
    P = lambda q, h: bm.verts.new(o + U * q[0] + V * q[1] + N * h)
    layers = [[P(q, 0) for q in pts]]
    if bevel > 0 and depth > bevel:
        layers.append([P(q, depth - bevel) for q in pts])
        layers.append([P(q, depth) for q in inset2d(pts, bevel)])
    else:
        layers.append([P(q, depth) for q in pts])
    n = len(pts)
    bm.faces.new(layers[0][::-1])
    bm.faces.new(layers[-1])
    for A, B in zip(layers, layers[1:]):
        for i in range(n):
            bm.faces.new((A[i], A[(i + 1) % n], B[(i + 1) % n], B[i]))
    bm.normal_update()
    bmesh.ops.triangulate(bm, faces=[f for f in bm.faces if len(f.verts) > 4],
                          quad_method='BEAUTY', ngon_method='EAR_CLIP')
    return _finish(bm)


def front_plate(pts, y, depth=0.06, bevel=0.02):
    return prism(pts, depth, origin=(0, y, 0), u=(1, 0, 0), v=(0, 0, 1), bevel=bevel)


def back_plate(pts, y, depth=0.06, bevel=0.02):
    return prism([(-x, z) for x, z in pts], depth, origin=(0, y, 0), u=(-1, 0, 0), v=(0, 0, 1), bevel=bevel)


def side_plate(pts, x, depth=0.06, bevel=0.02):
    s = 1 if x >= 0 else -1
    return prism([(s * y, z) for y, z in pts], depth, origin=(x, 0, 0), u=(0, s, 0), v=(0, 0, 1), bevel=bevel)


# ====================================================================== aides locales
def zigzag(z0, z1, amp):
    """zfn : bande en eclair (les deux bords zigzaguent ensemble, 2 pointes par face)."""
    def f(side, t):
        g = abs(((t + 1.0) * 2.0) % 2.0 - 1.0)
        return z0 + amp * g, z1 + amp * g
    return f


def leg_band(z0, z1, pad=0.06, thick=0.06, zfn=None, nside=4):
    """Bande autour de la jambe GAUCHE qui ne deborde pas sur l'autre jambe (cote interieur rentre)."""
    hx = (1 + pad - thick - 0.004) / 2
    cx = 1 + pad - hx
    return wrap_band((cx, 0), hx, 0.5 + pad, z0, z1, thick, 0.08, zfn, nside)


def eclair(cx, cz, h, sx=1.0):
    pts = [(0.12, 0.5), (-0.28, -0.02), (-0.02, -0.02), (-0.14, -0.5), (0.3, 0.08), (0.04, 0.08)]
    return [(cx + sx * x * h, cz + z * h) for x, z in pts]


def rect(x0, z0, x1, z1):
    return [(x0, z0), (x1, z0), (x1, z1), (x0, z1)]


def corne(s):
    """Corne de belier en spirale (plan XZ, vue de face), cote s = +1 (gauche) / -1."""
    C = (1.06, 0.06, 5.06)
    n = 64
    th0, th1 = math.radians(165), math.radians(-250)
    pts, rad = [(s * 0.42, 0.04, 4.98)], [0.19]
    for i in range(n + 1):
        u = i / n
        th = th0 + (th1 - th0) * u
        r = 0.55 - 0.35 * u
        pts.append((s * (C[0] + r * math.cos(th)), C[1] + 0.22 * math.sin(math.pi * u), C[2] + r * math.sin(th)))
        ribs = 1.0 + 0.13 * max(0.0, math.cos(2 * math.pi * 12 * u)) ** 6
        rad.append((0.2 * (1 - u) ** 0.8 + 0.035 * u) * ribs)
    return tube(pts, rad, 10, ref=(0, 1, 0))


# ====================================================================== armure
def build(A):
    # ------------------------------------------------------------------ matieres
    def marine(S):
        base = S.painted("#1f2b66", "#2c3d86", "#121a46", 3.0, 0.6)
        rayures = S.noise(40, 2, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.1)))
        base = S.mix(S.mrange(rayures, 0.62, 0.78, 0.0, 0.25), base, "#4a5ea8")
        return S.mix(S.mrange(S.noise(1.8, 3), 0.55, 0.75, 0.0, 0.3), base, "#0f1436")

    def gold(S):
        n = S.noise(4.5, 4, 0.6)
        c = S.ramp(n, [(0.3, "#a87420"), (0.5, "#d6a43a"), (0.72, "#f3d074")])
        rayures = S.noise(26, 2, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.12)))
        c = S.mix(S.mrange(rayures, 0.58, 0.75, 0.0, 0.35), c, "#fbe7a8")
        return S.mix(S.mrange(S.noise(2.2, 3), 0.58, 0.75, 0.0, 0.35), c, "#6e4a12")

    def corne_or(S):
        n = S.noise(3, 4, 0.6)
        c = S.ramp(n, [(0.3, "#a06d1c"), (0.5, "#cf9b35"), (0.75, "#f0c866")])
        st = S.noise(14, 3, vec=S.scale_vec(S.co(), (0.3, 1.0, 0.3)))
        return S.mix(S.mrange(st, 0.55, 0.72, 0.0, 0.22), c, "#6a4712")

    def argent(S):
        cell = S.voronoi(15, 'F1', 'Color')
        c = S.ramp(cell, [(0.0, "#a5acb9"), (0.5, "#c7ccd6"), (1.0, "#eef1f6")])
        bord = S.voronoi(15, 'DISTANCE_TO_EDGE', 'Distance')
        c = S.mix(S.mrange(bord, 0.0, 0.08, 0.55, 0.0), c, "#7c8494")
        return S.painted(c, "#f4f6fa", "#8a93a5", 4, 0.3)

    def fourrure(S):
        stries = S.noise(24, 2, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.25)))
        c = S.ramp(stries, [(0.3, "#bdb3a8"), (0.5, "#e6e0d7"), (0.7, "#fbf9f5")])
        return S.mix(S.mrange(S.noise(5, 3), 0.5, 0.7, 0.0, 0.25), c, "#a3988c")

    A.style("Marine", marine, edge=0.4, ao=0.55)
    A.style("Or", gold, edge=0.75, edge_col="#fff1c0")
    A.style("Corne", corne_or, edge=0.6, ao=0.45, edge_col="#fff1c0")
    A.style("Argent", argent, edge=0.8)
    A.style("Fourrure", fourrure, edge=0.25, ao=0.55, light=0.45)
    A.style("Visiere", lambda S: S.painted("#0a0e22", "#161c3a", "#05070f", 6, 0.5), edge=0.15)
    A.glow("Eclair", "#38d6ff", 5.0)

    # ------------------------------------------------------------------ heaume
    A.add("Head", "Marine", box((-0.66, -0.68, 3.9), (0.66, 0.66, 5.08), bevel=0.12))
    T = [(-0.52, 4.7), (-0.1, 4.58), (0.1, 4.58), (0.52, 4.7), (0.52, 4.44), (0.13, 4.36), (0.13, 3.98),
         (-0.13, 3.98), (-0.13, 4.36), (-0.52, 4.44)]
    A.add("Head", "Argent", front_plate(inset2d(T, -0.065), -0.675, 0.035, 0.012))
    A.add("Head", "Visiere", front_plate(T, -0.705, 0.012, 0.0))
    for s in (-1, 1):
        eye = [(s * 0.47, 4.64), (s * 0.16, 4.555), (s * 0.16, 4.47), (s * 0.47, 4.52)]
        A.add("Head", "Eclair", front_plate(eye, -0.715, 0.012, 0.0))
        A.add("Head", "Argent", front_plate(rect(s * 0.4 - 0.05, 3.98, s * 0.4 + 0.05, 4.36), -0.675, 0.03, 0.01))
        A.add("Head", "Eclair", front_plate(rect(s * 0.4 - 0.02, 4.02, s * 0.4 + 0.02, 4.32), -0.705, 0.012, 0.0))
        # lignes lumineuses laterales
        A.add("Head", "Argent", side_plate([(-0.45, 4.0), (-0.33, 4.0), (-0.33, 4.62), (-0.45, 4.62)], s * 0.66, 0.03, 0.01))
        A.add("Head", "Eclair", side_plate([(-0.415, 4.05), (-0.365, 4.05), (-0.365, 4.57), (-0.415, 4.57)], s * 0.69, 0.012, 0.0))
    # bandeau d'or a rivets
    A.add("Head", "Or", wrap_band((0, -0.01), 0.67, 0.68, 4.76, 4.9, 0.045, 0.12))
    for s in (-1, 1):
        for y in (-0.42, -0.05, 0.32):
            A.add("Head", "Or", bolt((s * 0.715, y, 4.83), (s, 0, 0), 0.038, 0.03, 6))
    for x in (-0.4, 0.0, 0.4):
        A.add("Head", "Or", bolt((x, 0.725, 4.83), (0, 1, 0), 0.038, 0.03, 6))
    # crete d'argent + eclair
    crest = [(-0.24, 5.12), (0.24, 5.12), (0.24, 4.84), (0.0, 4.62), (-0.24, 4.84)]
    A.add("Head", "Argent", front_plate(crest, -0.72, 0.045, 0.015))
    A.add("Head", "Marine", front_plate(inset2d(crest, 0.05), -0.765, 0.015, 0.005))
    A.add("Head", "Eclair", front_plate(eclair(0.0, 4.9, 0.3), -0.78, 0.012, 0.0))
    fin = [(-0.76, 4.86), (-0.76, 5.13), (-0.55, 5.28), (0.25, 5.24), (0.68, 5.04), (0.68, 4.9), (0.3, 5.0),
           (-0.5, 5.02)]
    A.add("Head", "Argent", prism(fin, 0.13, origin=(-0.065, 0, 0), u=(0, 1, 0), v=(0, 0, 1), bevel=0.03))
    # cornes de belier
    for s in (-1, 1):
        A.add("Head", "Corne", corne(s))
        A.add("Head", "Or", tube([(s * 0.6, 0.04, 4.96), (s * 0.76, 0.04, 5.05)], 0.22, 10, ref=(0, 1, 0)))

    # ------------------------------------------------------------------ torse
    A.add("Torso", "Marine", limb_box("Torso", 0.03, bevel=0.05))

    def plastron(plate, y, front):
        sy = -1 if front else 1
        V = [(-1.0, 3.99), (0.0, 3.78), (1.0, 3.99), (1.0, 3.76), (0.0, 3.5), (-1.0, 3.76)]
        A.add("Torso", "Or", plate(inset2d(V, -0.04), y, 0.03, 0.01))
        A.add("Torso", "Argent", plate(V, y + sy * 0.03, 0.03, 0.012))
        # bande d'eclair
        xs = [-1.02 + 2.04 * i / 8 for i in range(9)]
        off = [0.08 if i % 2 == 0 else -0.08 for i in range(9)]
        base = [3.18 + 0.16 * abs(x) for x in xs]
        top = [(x, b + 0.26 + o) for x, b, o in zip(xs, base, off)]
        bot = [(x, b + o) for x, b, o in zip(xs, base, off)][::-1]
        A.add("Torso", "Argent", plate(top + bot, y, 0.045, 0.015))
        # liseres d'or verticaux
        for s in (-1, 1):
            A.add("Torso", "Or", plate(rect(s * 0.97 - 0.035, 2.55, s * 0.97 + 0.035, 3.3), y, 0.03, 0.01))
        # bandes lumineuses
        for s in (-1, 1):
            A.add("Torso", "Marine", plate(rect(s * 0.56 - 0.06, 2.66, s * 0.56 + 0.06, 3.12), y, 0.02, 0.008))
            A.add("Torso", "Eclair", plate(rect(s * 0.56 - 0.03, 2.69, s * 0.56 + 0.03, 3.09), y + sy * 0.02, 0.012, 0.0))

    plastron(front_plate, -0.53, True)
    plastron(back_plate, 0.53, False)
    # gemme du col
    A.add("Torso", "Or", front_plate(diamond(0.4, 0.5, (0, 3.66)), -0.59, 0.045, 0.015))
    A.add("Torso", "Eclair", gem((0, -0.635, 3.66), 0.24, 0.32, 0.07, sides=4, back=0.2))
    # medaillons octogonaux
    for s in (-1, 1):
        c = (s * 0.76, 3.8)
        octo = regular(8, 0.18, rot=math.pi / 8, center=c)
        A.add("Torso", "Or", front_plate(octo, -0.59, 0.05, 0.018))
        A.add("Torso", "Marine", front_plate(inset2d(octo, 0.045), -0.64, 0.015, 0.005))
        A.add("Torso", "Eclair", front_plate(eclair(c[0], c[1], 0.22), -0.655, 0.012, 0.0))
    # ceinture d'or a clous hexagonaux + boucle
    A.add("Torso", "Or", limb_band("Torso", 2.3, 2.54, pad=0.08, thick=0.05, nside=4))
    A.add("Torso", "Argent", limb_band("Torso", 2.37, 2.47, pad=0.12, thick=0.02, nside=4))
    for x in (-0.82, -0.5, 0.5, 0.82):
        A.add("Torso", "Or", bolt((x, -0.64, 2.42), (0, -1, 0), 0.055, 0.035, 6))
        A.add("Torso", "Or", bolt((x, 0.64, 2.42), (0, 1, 0), 0.055, 0.035, 6))
    buckle = diamond(0.5, 0.56, (0, 2.42))
    A.add("Torso", "Or", front_plate(buckle, -0.62, 0.05, 0.02))
    A.add("Torso", "Marine", front_plate(inset2d(buckle, 0.07), -0.67, 0.012, 0.0))
    A.add("Torso", "Eclair", gem((0, -0.68, 2.42), 0.22, 0.27, 0.07, sides=4, back=0.2))
    # tassettes
    mid = [(-0.3, 2.3), (0.3, 2.3), (0.3, 1.74), (0.0, 1.48), (-0.3, 1.74)]
    A.add("Torso", "Argent", front_plate(mid, -0.6, 0.035, 0.012))
    A.add("Torso", "Marine", front_plate(inset2d(mid, 0.065), -0.635, 0.015, 0.005))
    A.add("Torso", "Argent", back_plate(mid, 0.6, 0.035, 0.012))
    A.add("Torso", "Marine", back_plate(inset2d(mid, 0.065), 0.635, 0.015, 0.005))
    for s in (-1, 1):
        side = [(s * 0.36, 2.3), (s * 1.02, 2.3), (s * 1.02, 1.72), (s * 0.72, 1.56), (s * 0.36, 1.66)]
        A.add("Torso", "Or", front_plate(side, -0.58, 0.035, 0.012))
        A.add("Torso", "Marine", front_plate(inset2d(side, 0.06), -0.615, 0.015, 0.005))
        A.add("Torso", "Eclair", front_plate(rect(s * 0.69 - 0.03, 1.76, s * 0.69 + 0.03, 2.16), -0.63, 0.012, 0.0))
        A.add("Torso", "Or", back_plate(side, 0.58, 0.035, 0.012))
        A.add("Torso", "Marine", back_plate(inset2d(side, 0.06), 0.615, 0.015, 0.005))

    # ------------------------------------------------------------------ bras gauche
    A.add("LeftArm", "Marine", limb_box("LeftArm", 0.03, bevel=0.05))
    A.add("LeftArm", "Marine", box((0.94, -0.58, 3.42), (2.11, 0.58, 3.92), bevel=0.1))
    # fourrure
    A.add("LeftArm", "Fourrure", ellipsoid((1.46, 0, 4.02), (0.7, 0.68, 0.3), segs=14, rings=5, half=True))
    rnd = random.Random(7)
    for layer, (rad, n, L, W, drop, z) in enumerate(((0.56, 26, 0.5, 0.26, 0.95, 4.08),
                                                     (0.42, 20, 0.44, 0.24, 0.6, 4.2),
                                                     (0.26, 14, 0.38, 0.22, 0.25, 4.29),
                                                     (0.08, 7, 0.3, 0.2, -0.4, 4.33))):
        for i in range(n):
            a = 2 * math.pi * (i + 0.5 * layer + rnd.uniform(-0.25, 0.25)) / n
            ca, sa = math.cos(a), math.sin(a)
            p = Vector((1.46 + rad * 1.18 * ca, rad * 1.12 * sa, z + rnd.uniform(-0.03, 0.03)))
            d = Vector((ca, sa, -drop + rnd.uniform(-0.15, 0.15))).normalized()
            tg = Vector((-sa, ca, 0))
            nrm = d.cross(tg)
            if nrm.z < 0:
                nrm = -nrm
            LL = L * rnd.uniform(0.8, 1.15) * (0.6 if ca < -0.5 else 1.0)
            A.add("LeftArm", "Fourrure", leaf(p, d, nrm, LL, W * rnd.uniform(0.85, 1.1), 0.06,
                                              0.3, 5, curl=0.25, shape=0.7))
    # bande d'eclair
    A.add("LeftArm", "Argent", limb_band("LeftArm", 3.06, 3.32, pad=0.07, thick=0.05, zfn=zigzag(3.06, 3.32, 0.1)))
    # lumieres
    A.add("LeftArm", "Marine", front_plate(rect(1.68, 2.76, 1.8, 3.08), -0.53, 0.02, 0.008))
    A.add("LeftArm", "Eclair", front_plate(rect(1.71, 2.79, 1.77, 3.05), -0.55, 0.012, 0.0))
    A.add("LeftArm", "Marine", side_plate(rect(-0.12, 2.76, 0.0, 3.08), 2.03, 0.02, 0.008))
    A.add("LeftArm", "Eclair", side_plate(rect(-0.09, 2.79, -0.03, 3.05), 2.05, 0.012, 0.0))
    # bracelet d'or a clous
    A.add("LeftArm", "Or", limb_band("LeftArm", 2.5, 2.72, pad=0.07, thick=0.05, nside=4))
    for x in (1.22, 1.5, 1.78):
        A.add("LeftArm", "Or", bolt((x, -0.62, 2.61), (0, -1, 0), 0.05, 0.035, 6))
        A.add("LeftArm", "Or", bolt((x, 0.62, 2.61), (0, 1, 0), 0.05, 0.035, 6))
    for y in (-0.28, 0.0, 0.28):
        A.add("LeftArm", "Or", bolt((2.12, y, 2.61), (1, 0, 0), 0.05, 0.035, 6))
    A.add("LeftArm", "Marine", limb_band("LeftArm", 2.0, 2.5, pad=0.05, thick=0.04, nside=4))
    A.add("LeftArm", "Or", limb_band("LeftArm", 2.0, 2.07, pad=0.08, thick=0.03, nside=4))

    # ------------------------------------------------------------------ jambe gauche
    A.add("LeftLeg", "Marine", limb_box("LeftLeg", 0.03, bevel=0.05))
    A.add("LeftLeg", "Argent", leg_band(1.16, 1.4, pad=0.05, thick=0.05, zfn=zigzag(1.16, 1.4, 0.1)))
    A.add("LeftLeg", "Or", leg_band(0.54, 0.65, pad=0.07, thick=0.05,
                                     zfn=chevron(0.54, 0.65, 0.12, where="top", sides=("front",), point="up")))
    dm = diamond(0.32, 0.4, (0.5, 0.82))
    A.add("LeftLeg", "Or", front_plate(dm, -0.585, 0.04, 0.015))
    A.add("LeftLeg", "Marine", front_plate(inset2d(dm, 0.055), -0.625, 0.012, 0.0))
    A.add("LeftLeg", "Eclair", gem((0.5, -0.635, 0.82), 0.17, 0.22, 0.06, sides=4, back=0.2))
    # bottes
    A.add("LeftLeg", "Marine", leg_band(0.0, 0.54, pad=0.06, thick=0.06, nside=4))
    A.add("LeftLeg", "Marine", box((0.04, -0.8, 0.0), (0.96, -0.55, 0.3), bevel=0.07))
    A.add("LeftLeg", "Or", leg_band(0.0, 0.05, pad=0.08, thick=0.05, nside=4))

    A.mirror()
