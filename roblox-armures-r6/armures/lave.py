"""Armure de lave : roche volcanique fissuree de lave, cornes, grille de visiere brulante, bandes de fer rivetees."""
import math
import random
from mathutils import Vector
from armure_lib import (box, limb_box, limb_band, wrap_band, chevron, front_plate, regular, inset2d,
                        rock, ellipsoid, tube, catmull, gem, LIMB)

NOM = "Lave"


def rivets_band(A, part, key, z, pad, r=0.055, per_face=3, faces=("front", "back", "px", "nx")):
    """Rivets hemispheriques repartis sur une bande autour d'un membre."""
    (a, b) = LIMB[part]
    cx, cy = (a[0] + b[0]) / 2, (a[1] + b[1]) / 2
    hx, hy = (b[0] - a[0]) / 2 + pad, (b[1] - a[1]) / 2 + pad
    for face in faces:
        for i in range(per_face):
            t = -0.6 + 1.2 * i / max(per_face - 1, 1)
            if face == "front":
                p, n = (cx + t * hx, cy - hy, z), (0, -1, 0)
            elif face == "back":
                p, n = (cx - t * hx, cy + hy, z), (0, 1, 0)
            elif face == "px":
                p, n = (cx + hx, cy + t * hy, z), (1, 0, 0)
            else:
                p, n = (cx - hx, cy - t * hy, z), (-1, 0, 0)
            e = ellipsoid((0, 0, 0), (r, r, r * 0.8), 8, 4, half=True)
            q = Vector(n).to_track_quat('Z', 'Y').to_matrix().to_4x4()
            q.translation = Vector(p)
            from armure_lib import xf
            A.add(part, key, xf(e, q))


def rocks_on(A, part, key, seed, n, mn, mx, size=(0.25, 0.25, 0.25), skip=None):
    """Seme des blocs de roche sur la surface d'une boite (mn, mx)."""
    rnd = random.Random(seed)
    mn, mx = Vector(mn), Vector(mx)
    for i in range(n):
        face = rnd.choice(["front", "back", "px", "nx", "front", "px"])
        u, v = rnd.random(), rnd.random()
        z = mn.z + (mx.z - mn.z) * (0.1 + 0.8 * v)
        if face == "front":
            p = (mn.x + (mx.x - mn.x) * u, mn.y, z)
        elif face == "back":
            p = (mn.x + (mx.x - mn.x) * u, mx.y, z)
        elif face == "px":
            p = (mx.x, mn.y + (mx.y - mn.y) * u, z)
        else:
            p = (mn.x, mn.y + (mx.y - mn.y) * u, z)
        if skip and skip(face, p):
            continue
        s = rnd.uniform(0.7, 1.2)
        A.add(part, key, rock(p, (size[0] * s, size[1] * s, size[2] * s), seed * 100 + i, 24, 0.18))


def build(A):
    def roche(S):
        fiss = S.voronoi(1.6, 'DISTANCE_TO_EDGE', 'Distance',
                         vec=S.offset(S.co(), (0.37, 0.11, 0.0)))
        fines = S.voronoi(5.5, 'DISTANCE_TO_EDGE', 'Distance')
        pierre = S.painted("#3b2b2c", "#5a4443", "#201617", 3.5, 0.75)
        pierre = S.mix(S.mrange(fines, 0.0, 0.025, 0.35, 0.0), pierre, "#1a1112")
        lave = S.ramp(fiss, [(0.0, "#ffe27a"), (0.014, "#ffb21f"), (0.032, "#ff5a00"),
                              (0.055, "#6a1a08"), (0.075, "#3b2b2c")])
        return S.mix(S.mrange(fiss, 0.045, 0.075, 1.0, 0.0), pierre, lave)

    def fer(S):
        c = S.painted("#6e5a50", "#8d776b", "#433630", 5, 0.7)
        rouille = S.noise(9, 3)
        return S.mix(S.mrange(rouille, 0.55, 0.7, 0, 0.35), c, "#5b3a2a")

    A.style("Roche", roche, edge=0.45, ao=0.55, edge_col="#8a6a60")
    A.style("Fer", fer, edge=0.75, ao=0.5)
    A.style("Sombre", lambda S: S.painted("#1a1010", "#2b1a16", "#0a0505", 6, 0.5), edge=0.2)
    A.glow("Lave", "#ff7a12", 6.0)

    # ------------------------------------------------------------------ casque
    A.add("Head", "Roche", box((-0.68, -0.68, 3.9), (0.68, 0.66, 5.12), bevel=0.1))
    rocks_on(A, "Head", "Roche", 1, 10, (-0.68, -0.66, 3.95), (0.68, 0.66, 5.1), (0.2, 0.2, 0.2),
             skip=lambda f, p: f == "front")
    for s in (-1, 1):
        A.add("Head", "Roche", rock((s * 0.35, 0.0, 5.13), (0.32, 0.45, 0.14), 7 + s, 14, 0.25))
    # visiere : creux sombre + barreaux brulants + cadre de fer
    A.add("Head", "Sombre", box((-0.42, -0.74, 4.18), (0.42, -0.66, 4.68)))
    for i in range(5):
        x = -0.32 + 0.16 * i
        A.add("Head", "Lave", box((x - 0.035, -0.77, 4.2), (x + 0.035, -0.73, 4.66)))
    A.add("Head", "Fer", wrap_band((0, -0.01), 0.7, 0.68, 4.66, 4.84, 0.05, 0.1))
    A.add("Head", "Fer", front_plate([(-0.5, 4.1), (0.5, 4.1), (0.5, 4.2), (0.12, 4.2), (0, 4.05),
                                      (-0.12, 4.2), (-0.5, 4.2)], -0.7, 0.05, 0.015))
    A.add("Head", "Fer", front_plate([(-0.5, 4.08), (-0.42, 4.08), (-0.42, 4.84), (-0.5, 4.84)],
                                     -0.7, 0.05, 0.015))
    A.add("Head", "Fer", front_plate([(0.42, 4.08), (0.5, 4.08), (0.5, 4.84), (0.42, 4.84)],
                                     -0.7, 0.05, 0.015))
    # arceau du dessus (avant -> arriere)
    arc = [(0, -0.72, 4.8), (0, -0.7, 5.08), (0, -0.4, 5.24), (0, 0.0, 5.28), (0, 0.4, 5.24),
           (0, 0.7, 5.08), (0, 0.72, 4.8)]
    A.add("Head", "Fer", tube(arc, 0.11, 4, ref=(1, 0, 0), aspect=(0.45, 1.0)))
    for p, n in (((0, -0.79, 4.75), (0, -1, 0)), ((0, -0.6, 5.2), (0, -0.6, 1)), ((0, 0, 5.33), (0, 0, 1))):
        e = ellipsoid((0, 0, 0), (0.05, 0.05, 0.04), 8, 4, half=True)
        q = Vector(n).normalized().to_track_quat('Z', 'Y').to_matrix().to_4x4()
        q.translation = Vector(p)
        from armure_lib import xf
        A.add("Head", "Fer", xf(e, q))
    rivets_band(A, "Head", "Fer", 4.75, 0.0, 0.045, 2, faces=("px", "nx")) if False else None
    # cornes
    for s in (-1, 1):
        pts = [(s * 0.6, -0.1, 4.75), (s * 0.95, -0.05, 4.9), (s * 1.2, 0.0, 5.25),
               (s * 1.28, 0.02, 5.65), (s * 1.15, 0.05, 5.95)]
        pp, rr = catmull(pts, [0.2, 0.18, 0.14, 0.09, 0.02], 4)
        A.add("Head", "Roche", tube(pp, rr, 6, ref=(0, 1, 0)))
        A.add("Head", "Fer", tube([(s * 0.78, -0.1, 4.6), (s * 0.78, -0.1, 4.98)], 0.21, 8,
                                  ref=(1, 0, 0)))

    # ------------------------------------------------------------------ torse
    A.add("Torso", "Roche", limb_box("Torso", 0.05, bevel=0.08))
    rocks_on(A, "Torso", "Roche", 2, 12, (-1.03, -0.55, 2.0), (1.03, 0.55, 4.0), (0.34, 0.2, 0.3))
    col = lambda side, t: (3.72 - (0.3 * (1 - abs(t)) if side in ("front", "back") else 0.0), 3.92
                           - (0.3 * (1 - abs(t)) if side in ("front", "back") else 0.0))
    A.add("Torso", "Fer", limb_band("Torso", 3.7, 3.92, pad=0.1, thick=0.06, zfn=col))
    A.add("Torso", "Fer", limb_band("Torso", 3.92, 4.02, pad=0.1, thick=0.06))
    A.add("Torso", "Fer", front_plate(regular(6, 0.2, math.pi / 2, (0, 3.5), 1.1), -0.68, 0.07, 0.025))
    for t in (-0.75, -0.45, 0.45, 0.75):
        e = ellipsoid((0, 0, 0), (0.055, 0.055, 0.045), 8, 4, half=True)
        from armure_lib import xf, Rx, T
        z = 3.81 - 0.3 * (1 - abs(t))
        A.add("Torso", "Fer", xf(e, T((t * 1.1, -0.72, z)) @ Rx(90)))
    # ceinture + boucle octogonale
    A.add("Torso", "Fer", limb_band("Torso", 2.0, 2.3, pad=0.1, thick=0.06))
    rivets_band(A, "Torso", "Fer", 2.15, 0.16, 0.055, 4, faces=("front", "back"))
    octo = regular(8, 0.3, math.pi / 8, (0, 2.15))
    A.add("Torso", "Fer", front_plate(octo, -0.66, 0.08, 0.03))
    A.add("Torso", "Roche", front_plate(inset2d(octo, 0.09), -0.72, 0.04, 0.0))
    A.add("Torso", "Lave", front_plate(regular(4, 0.06, math.pi / 4, (0, 2.15)), -0.765, 0.01, 0.0))

    # ------------------------------------------------------------------ bras gauche
    A.add("LeftArm", "Roche", limb_box("LeftArm", 0.06, bevel=0.08))
    for i, (p, s) in enumerate((((1.5, -0.1, 4.05), (0.6, 0.55, 0.32)), ((1.95, 0.05, 3.78), (0.28, 0.55, 0.42)),
                                ((1.55, 0.35, 3.85), (0.45, 0.3, 0.35)), ((1.6, -0.45, 3.75), (0.45, 0.25, 0.35)),
                                ((2.0, -0.2, 3.35), (0.22, 0.4, 0.3)))):
        A.add("LeftArm", "Roche", rock(p, s, 30 + i, 16, 0.25))
    rocks_on(A, "LeftArm", "Roche", 3, 9, (0.94, -0.56, 2.0), (2.06, 0.56, 3.3), (0.26, 0.2, 0.26),
             skip=lambda f, p: f == "nx")
    for z0, z1 in ((3.12, 3.34), (2.08, 2.3)):
        A.add("LeftArm", "Fer", limb_band("LeftArm", z0, z1, pad=0.12, thick=0.06))
        rivets_band(A, "LeftArm", "Fer", (z0 + z1) / 2, 0.18, 0.05, 3, faces=("front", "px", "back"))

    # ------------------------------------------------------------------ jambe gauche
    A.add("LeftLeg", "Roche", limb_box("LeftLeg", 0.05, bevel=0.08))
    rocks_on(A, "LeftLeg", "Roche", 4, 10, (-0.02, -0.55, 0.35), (1.05, 0.55, 1.95), (0.26, 0.18, 0.26),
             skip=lambda f, p: f == "nx")
    A.add("LeftLeg", "Fer", limb_band("LeftLeg", 1.05, 1.27, pad=0.1, thick=0.06))
    A.add("LeftLeg", "Fer", gem((0.5, -0.66, 1.16), 0.42, 0.34, 0.2, sides=4, back=0.2))
    rivets_band(A, "LeftLeg", "Fer", 1.16, 0.16, 0.05, 2, faces=("px", "back"))
    A.add("LeftLeg", "Fer", limb_band("LeftLeg", 0.0, 0.32, pad=0.12, thick=0.06))
    rivets_band(A, "LeftLeg", "Fer", 0.16, 0.18, 0.05, 3, faces=("front", "px"))

    A.mirror()
