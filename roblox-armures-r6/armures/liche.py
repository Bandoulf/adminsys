"""Armure de liche : couronne noire a pointes, masque crane aux yeux violets, cage thoracique en os,
epaulieres-lames, ceinture a gemmes, tenue violette a motifs, bandes d'acier en chevron."""
import math
import bmesh
from mathutils import Vector
from mathutils.geometry import tessellate_polygon
from armure_lib import (box, limb_box, limb_band, wrap_band, chevron, inset2d, diamond, gem, spike,
                        tube, catmull)

NOM = "Liche"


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


def fleur(cx, cz, s):
    """Motif fleche / fleur-de-lys pointant vers le haut (coordonnees 2D)."""
    pts = [(0, 1.0), (0.11, 0.38), (0.42, 0.0), (0.13, 0.12), (0.08, -0.55), (0, -0.8),
           (-0.08, -0.55), (-0.13, 0.12), (-0.42, 0.0), (-0.11, 0.38)]
    return [(cx + x * s, cz + z * s) for x, z in pts]


def leg_band(z0, z1, pad=0.06, inner=0.01, **kw):
    """Bande autour de la jambe gauche, peu debordante cote interieur (evite le z-fighting)."""
    x0, x1 = -inner, 1.0 + pad
    return wrap_band(((x0 + x1) / 2, 0.0), (x1 - x0) / 2, 0.5 + pad, z0, z1, **kw)


def build(A):
    # ------------------------------------------------------------------ matieres
    def os_(S):
        grain = S.noise(12, 3, 0.6, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.3)))
        base = S.ramp(grain, [(0.3, "#b3a684"), (0.5, "#d6cbae"), (0.72, "#ece4cd")])
        fis = S.voronoi(4.5, 'DISTANCE_TO_EDGE', 'Distance')
        part = S.step(S.noise(2.5, 2, vec=S.offset(S.co(), (3, 1, 7))), 0.47, 0.1)
        fm = S.math('MULTIPLY', S.mrange(fis, 0.0, 0.022, 0.8, 0.0), part)
        col = S.mix(fm, base, "#5a4c38")
        return S.painted(col, "#f3ecda", "#998a68", 3.5, 0.35)

    def violet(S):
        base = S.painted("#4b1d7c", "#6b34a6", "#2b0e4c", 2.2, 0.6)
        fib = S.mul(S.wave(55, 'BANDS', 'X'), S.wave(55, 'BANDS', 'Z'))
        base = S.mix(0.12, base, S.mul(base, S.gray(S.mrange(fib, 0, 1, 0.6, 1.1))))
        tache = S.mrange(S.noise(6, 5, 0.7), 0.35, 0.75, 0.0, 0.35)
        return S.mix(tache, base, "#7a46b8")

    def violet_clair(S):
        return S.painted("#a983dc", "#cdb3f2", "#7b55b3", 5, 0.4)

    def acier(S):
        base = S.painted("#86848f", "#c3c1cb", "#4f4d58", 4, 0.55)
        ray = S.noise(28, 2, vec=S.scale_vec(S.co(), (1.0, 0.08, 1.0)))
        base = S.mix(S.mrange(ray, 0.55, 0.7, 0.0, 0.25), base, "#e1dfe8")
        pits = S.voronoi(9, 'F1', 'Distance')
        return S.mix(S.mrange(pits, 0.0, 0.08, 0.45, 0.0), base, "#3a3842")

    def lame(S):
        b = S.noise(2.2, 5, 0.65, distortion=1.5)
        base = S.ramp(b, [(0.3, "#7f7d8a"), (0.5, "#aeacb9"), (0.7, "#d6d4e0")])
        ray = S.noise(26, 2, vec=S.scale_vec(S.co(), (0.08, 1.0, 1.0)))
        base = S.mix(S.mrange(ray, 0.58, 0.7, 0.0, 0.3), base, "#f0eef8")
        return S.painted(base, "#eceaf4", "#5d5b68", 4, 0.35)

    def noir(S):
        base = S.painted("#2a2631", "#463f52", "#141218", 3, 0.6)
        v = S.voronoi(5, 'DISTANCE_TO_EDGE', 'Distance')
        return S.mix(S.mrange(v, 0.0, 0.02, 0.35, 0.0), base, "#5a4f6a")

    A.style("Os", os_, edge=0.55, ao=0.6)
    A.style("Violet", violet, edge=0.3, ao=0.6)
    A.style("VioletClair", violet_clair, edge=0.3, ao=0.2)
    A.style("Acier", acier, edge=0.75)
    A.style("Lame", lame, edge=0.8)
    A.style("Noir", noir, edge=0.6, ao=0.55, edge_col="#b38ce0")
    A.glow("Gemme", "#7f22ff", 1.3)
    A.glow("Yeux", "#9440ff", 1.8)

    # ------------------------------------------------------------------ casque
    A.add("Head", "Violet", box((-0.65, -0.62, 3.9), (0.65, 0.66, 4.95), bevel=0.1))
    A.add("Head", "Noir", wrap_band((0, 0.02), 0.65, 0.64, 3.9, 4.0, 0.04, 0.1))
    # dos du casque : arete noire + plaque d'acier
    A.add("Head", "Noir", back_plate([(-0.07, 3.95), (0.07, 3.95), (0.07, 4.9), (-0.07, 4.9)], 0.66, 0.05, 0.02))
    nuque = [(-0.5, 3.95), (0.5, 3.95), (0.5, 4.25), (0, 4.45), (-0.5, 4.25)]
    A.add("Head", "Acier", back_plate(nuque, 0.66, 0.04, 0.015))
    A.add("Head", "Noir", back_plate(inset2d(nuque, 0.07), 0.7, 0.015, 0.0))
    # masque crane
    crane = [(-0.46, 4.86), (0.46, 4.86), (0.53, 4.6), (0.47, 4.38), (0.32, 4.24), (0.3, 3.98),
             (0.18, 3.9), (-0.18, 3.9), (-0.3, 3.98), (-0.32, 4.24), (-0.47, 4.38), (-0.53, 4.6)]
    A.add("Head", "Acier", front_plate(inset2d(crane, -0.07), -0.62, 0.04, 0.015))
    A.add("Head", "Os", front_plate(crane, -0.66, 0.1, 0.035))
    for s in (-1, 1):
        # orbite + oeil lumineux (regard mechant)
        orb = [(s * 0.06, 4.52), (s * 0.41, 4.66), (s * 0.39, 4.42), (s * 0.15, 4.34)]
        A.add("Head", "Noir", front_plate(orb, -0.76, 0.012, 0.0))
        oeil = [(s * 0.12, 4.5), (s * 0.34, 4.58), (s * 0.33, 4.46), (s * 0.18, 4.41)]
        A.add("Head", "Yeux", front_plate(oeil, -0.772, 0.012, 0.0))
        # garde laterale
        A.add("Head", "Acier", side_plate([(-0.62, 3.92), (-0.28, 3.92), (-0.28, 4.18), (-0.42, 4.5),
                                           (-0.62, 4.62)], s * 0.65, 0.03, 0.01))
    A.add("Head", "Noir", front_plate([(0, 4.36), (0.065, 4.22), (0, 4.18), (-0.065, 4.22)], -0.76, 0.012, 0.0))
    for x in (-0.19, -0.065, 0.065, 0.19):
        A.add("Head", "Noir", box((x - 0.017, -0.772, 3.95), (x + 0.017, -0.755, 4.16)))
    A.add("Head", "Noir", box((-0.26, -0.772, 4.155), (0.26, -0.755, 4.18)))
    # couronne
    A.add("Head", "Noir", wrap_band((0, 0.015), 0.69, 0.67, 4.84, 5.1, 0.06, 0.1,
                                    zfn=chevron(4.84, 5.1, 0.1, where="top", point="up")))
    A.add("Head", "Noir", box((-0.66, -0.64, 4.93), (0.66, 0.67, 5.02)))
    orn = [(0, 5.3), (0.23, 5.02), (0.14, 4.86), (0, 4.76), (-0.14, 4.86), (-0.23, 5.02)]
    A.add("Head", "Acier", front_plate(orn, -0.715, 0.045, 0.015))
    A.add("Head", "Gemme", gem((0, -0.76, 5.01), 0.17, 0.28, 0.07))
    for s in (-1, 1):
        A.add("Head", "Acier", front_plate(diamond(0.21, 0.27, (s * 0.42, 4.98)), -0.715, 0.03, 0.01))
        A.add("Head", "Gemme", gem((s * 0.42, -0.745, 4.98), 0.1, 0.15, 0.05))
    pics = [((0, -0.66, 5.1), (0, -0.15, 1), 0.12, 0.75),
            ((-0.36, -0.66, 5.05), (-0.12, -0.15, 1), 0.09, 0.42), ((0.36, -0.66, 5.05), (0.12, -0.15, 1), 0.09, 0.42),
            ((-0.64, -0.6, 5.05), (-0.35, -0.2, 1), 0.1, 0.55), ((0.64, -0.6, 5.05), (0.35, -0.2, 1), 0.1, 0.55),
            ((-0.7, 0.05, 5.04), (-0.35, 0, 1), 0.09, 0.42), ((0.7, 0.05, 5.04), (0.35, 0, 1), 0.09, 0.42),
            ((-0.62, 0.62, 5.04), (-0.3, 0.3, 1), 0.09, 0.4), ((0.62, 0.62, 5.04), (0.3, 0.3, 1), 0.09, 0.4),
            ((0.0, 0.68, 5.05), (0, 0.25, 1), 0.1, 0.5)]
    for base, d, r, L in pics:
        b = Vector(base)
        A.add("Head", "Noir", spike(b, b + Vector(d).normalized() * L, r, 5))

    # ------------------------------------------------------------------ torse
    A.add("Torso", "Violet", limb_box("Torso", 0.03, bevel=0.05))
    A.add("Torso", "Noir", front_plate([(-0.98, 3.98), (0.98, 3.98), (0.98, 2.98), (0, 2.82),
                                        (-0.98, 2.98)], -0.53, 0.04, 0.015))
    A.add("Torso", "Noir", back_plate([(-0.98, 3.98), (0.98, 3.98), (0.98, 2.95), (-0.98, 2.95)],
                                      0.53, 0.04, 0.015))
    # cage thoracique
    sternum = [(-0.24, 3.97), (0.24, 3.97), (0.11, 3.78), (0.1, 3.1), (0, 2.9), (-0.1, 3.1), (-0.11, 3.78)]
    A.add("Torso", "Os", front_plate(sternum, -0.57, 0.09, 0.035))
    for s in (-1, 1):
        clav = [(s * 0.18, -0.62, 3.9), (s * 0.5, -0.62, 3.93), (s * 0.8, -0.6, 3.9), (s * 0.97, -0.57, 3.86)]
        p, r = catmull(clav, [0.05, 0.05, 0.045, 0.04], 3)
        A.add("Torso", "Os", tube(p, r, 6, aspect=(0.6, 1.0)))
        for i, z in enumerate((3.72, 3.52, 3.32, 3.13, 2.96)):
            k = 1.0 - 0.09 * i
            pts = [(s * 0.06, -0.6, z), (s * 0.34 * k, -0.62, z + 0.03), (s * 0.62 * k, -0.62, z - 0.05),
                   (s * 0.84 * k, -0.6, z - 0.19), (s * 0.92 * k, -0.58, z - 0.32 * k)]
            p, r = catmull(pts, [0.05, 0.062, 0.058, 0.048, 0.03], 3)
            A.add("Torso", "Os", tube(p, r, 6, aspect=(0.55, 1.0)))
    # colonne vertebrale + omoplates (dos)
    z = 3.88
    while z > 2.6:
        A.add("Torso", "Os", box((-0.09, 0.56, z - 0.06), (0.09, 0.63, z + 0.06), bevel=0.025))
        A.add("Torso", "Os", box((-0.17, 0.56, z - 0.025), (0.17, 0.6, z + 0.025), bevel=0.01))
        z -= 0.17
    for s in (-1, 1):
        for z in (3.7, 3.45, 3.2):
            pts = [(s * 0.12, 0.6, z), (s * 0.4, 0.62, z - 0.02), (s * 0.68, 0.6, z - 0.12), (s * 0.85, 0.57, z - 0.24)]
            p, r = catmull(pts, [0.05, 0.055, 0.045, 0.03], 3)
            A.add("Torso", "Os", tube(p, r, 6, aspect=(0.55, 1.0)))
    # chevron d'acier sous les cotes
    A.add("Torso", "Acier", front_plate([(-0.99, 2.9), (0, 2.66), (0.99, 2.9), (0.99, 2.76), (0, 2.52),
                                         (-0.99, 2.76)], -0.53, 0.035, 0.012))
    # ceinture
    A.add("Torso", "Violet", limb_band("Torso", 2.26, 2.5, pad=0.08, thick=0.05))
    A.add("Torso", "Acier", limb_band("Torso", 2.22, 2.28, pad=0.09, thick=0.05))
    A.add("Torso", "Acier", limb_band("Torso", 2.48, 2.54, pad=0.09, thick=0.05))
    boucle = [(0, 2.74), (0.13, 2.56), (0.3, 2.38), (0.13, 2.2), (0, 2.02), (-0.13, 2.2), (-0.3, 2.38), (-0.13, 2.56)]
    A.add("Torso", "Acier", front_plate(boucle, -0.63, 0.05, 0.02))
    A.add("Torso", "Noir", front_plate(diamond(0.3, 0.42, (0, 2.38)), -0.68, 0.015, 0.0))
    A.add("Torso", "Gemme", gem((0, -0.695, 2.38), 0.2, 0.32, 0.08))
    for s in (-1, 1):
        for x in (0.52, 0.84):
            A.add("Torso", "Acier", front_plate(diamond(0.17, 0.17, (s * x, 2.38)), -0.63, 0.025, 0.008))
        A.add("Torso", "Gemme", gem((s * 0.52, -0.655, 2.38), 0.09, 0.11, 0.04))
    # tassette centrale
    tas = [(-0.4, 2.24), (0.4, 2.24), (0.4, 1.72), (0, 1.42), (-0.4, 1.72)]
    A.add("Torso", "Acier", front_plate(tas, -0.62, 0.04, 0.015))
    A.add("Torso", "Violet", front_plate(inset2d(tas, 0.07), -0.66, 0.02, 0.008))
    for s in (-1, 1):
        A.add("Torso", "VioletClair", front_plate(fleur(s * 0.15, 1.88, 0.17), -0.68, 0.01, 0.0))

    # ------------------------------------------------------------------ bras gauche
    A.add("LeftArm", "Violet", limb_box("LeftArm", 0.03, bevel=0.05))
    A.add("LeftArm", "Acier", box((0.9, -0.64, 3.52), (2.2, 0.64, 4.18), bevel=0.1))
    aile = [(1.0, 4.14), (1.45, 4.34), (1.95, 4.44), (2.3, 4.6), (2.55, 4.88), (2.5, 4.55), (2.4, 4.4),
            (2.72, 4.22), (2.45, 4.08), (2.31, 3.86), (2.55, 3.6), (2.24, 3.62), (2.18, 3.92),
            (1.9, 4.12), (1.45, 4.14)]
    A.add("LeftArm", "Lame", prism(aile, 0.68, origin=(0, 0.02, 0), bevel=0.04))
    aile2 = [(x + 0.05, z + 0.1) for x, z in aile]
    A.add("LeftArm", "Acier", prism(aile2, 0.62, origin=(0, 0.62, 0), bevel=0.04))
    A.add("LeftArm", "Noir", front_plate(diamond(0.34, 0.42, (1.62, 3.84)), -0.64, 0.03, 0.01))
    A.add("LeftArm", "Gemme", gem((1.62, -0.67, 3.84), 0.16, 0.25, 0.07))
    A.add("LeftArm", "Noir", side_plate(diamond(0.34, 0.42, (0, 3.82)), 2.2, 0.03, 0.01))
    A.add("LeftArm", "Gemme", gem((2.23, 0, 3.82), 0.16, 0.25, 0.07, normal=(1, 0, 0)))
    A.add("LeftArm", "Acier", limb_band("LeftArm", 3.32, 3.46, pad=0.06, thick=0.05,
                                        zfn=chevron(3.32, 3.46, 0.14)))
    A.add("LeftArm", "VioletClair", front_plate(fleur(1.5, 3.0, 0.24), -0.53, 0.012, 0.0))
    A.add("LeftArm", "VioletClair", side_plate(fleur(0, 3.0, 0.24), 2.03, 0.012, 0.0))
    A.add("LeftArm", "Acier", limb_band("LeftArm", 2.66, 2.78, pad=0.07, thick=0.05,
                                        zfn=chevron(2.66, 2.78, 0.1, where="both")))
    A.add("LeftArm", "Noir", limb_box("LeftArm", 0.07, z0=2.0, z1=2.68, bevel=0.04))
    A.add("LeftArm", "Acier", limb_band("LeftArm", 2.0, 2.1, pad=0.07, thick=0.04))

    # ------------------------------------------------------------------ jambe gauche
    A.add("LeftLeg", "Violet", limb_box("LeftLeg", 0.03, bevel=0.05, inner_pad=0.0))
    A.add("LeftLeg", "Acier", leg_band(1.7, 1.83, 0.06, thick=0.05, zfn=chevron(1.7, 1.83, 0.12)))
    A.add("LeftLeg", "VioletClair", front_plate(fleur(0.55, 1.3, 0.28), -0.53, 0.012, 0.0))
    A.add("LeftLeg", "VioletClair", side_plate(fleur(0, 1.3, 0.28), 1.03, 0.012, 0.0))
    A.add("LeftLeg", "Acier", leg_band(0.86, 0.98, 0.08, thick=0.05,
                                       zfn=chevron(0.86, 0.98, 0.11, where="both", sides=("front", "px"))))
    A.add("LeftLeg", "Noir", box((0.0, -0.58, 0.0), (1.08, 0.58, 0.9), bevel=0.04))
    A.add("LeftLeg", "Acier", leg_band(0.4, 0.5, 0.1, thick=0.04,
                                       zfn=chevron(0.4, 0.5, 0.13, where="top", sides=("front", "px"),
                                                   point="up")))
    A.add("LeftLeg", "Acier", box((0.0, -0.68, 0.0), (1.11, 0.61, 0.12), bevel=0.03))

    A.mirror()
