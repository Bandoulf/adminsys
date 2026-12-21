"""Armure de glace : heaume a couronne de cristaux, col de fourrure, flocon, cristaux sur l'epaule."""
import math
from mathutils import Vector
from armure_lib import (box, limb_box, limb_band, wrap_band, chevron, front_plate, side_plate,
                        inset2d, star, diamond, gem, crystal, leaf, ring)

NOM = "Glace"


def build(A):
    # ------------------------------------------------------------------ matieres
    def glace(S):
        facettes = S.ramp(S.voronoi(3.2, 'F1', 'Color'),
                          [(0.0, "#91a8da"), (0.5, "#adc0e7"), (1.0, "#c9d6f1")])
        veines = S.voronoi(5.0, 'DISTANCE_TO_EDGE', 'Distance')
        col = S.mix(S.mrange(veines, 0.0, 0.03, 0.55, 0.0), facettes, "#e6eefb")
        return S.mix(S.noise(3, 4) , col, S.painted(col, "#dbe5f7", "#8299cf", 2.5, 0.6))

    def glace_cristaux(S):
        v = S.voronoi(5.5, 'DISTANCE_TO_EDGE', 'Distance', vec=S.scale_vec(S.co(), (1.0, 1.0, 0.45)))
        c = S.ramp(v, [(0.0, "#e8f4ff"), (0.05, "#9fd0ff"), (0.18, "#5f97e6"), (0.4, "#4a78cf")])
        return S.painted(c, "#a9d6ff", "#4067bd", 4, 0.35)

    def argent(S):
        return S.painted("#d4dbe8", "#f2f5fa", "#9aa6bd", 4, 0.45)

    def tenue(S):
        fissures = S.voronoi(2.5, 'DISTANCE_TO_EDGE', 'Distance')
        base = S.painted("#4a67ad", "#5c7cc4", "#334c8c", 3, 0.6)
        return S.mix(S.mrange(fissures, 0.0, 0.02, 0.7, 0.0), base, "#2d427e")

    def fourrure(S):
        stries = S.noise(22, 2, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.25)))
        c = S.ramp(stries, [(0.3, "#bdb6b0"), (0.5, "#e9e5e0"), (0.7, "#fdfcfa")])
        return c

    def cristal(S):
        v = S.voronoi(6, 'F1', 'Color')
        return S.ramp(v, [(0.0, "#2f7fe8"), (0.5, "#59a6f5"), (1.0, "#b4e1ff")])

    A.style("Glace", glace, edge=0.6)
    A.style("GlaceCristaux", glace_cristaux, edge=0.5)
    A.style("Argent", argent, edge=0.8)
    A.style("Tenue", tenue, edge=0.35, ao=0.6)
    A.style("Fourrure", fourrure, edge=0.25, ao=0.55, light=0.45)
    A.style("Cristal", cristal, edge=0.9, ao=0.2)
    A.style("Visiere", lambda S: S.painted("#1b2032", "#2a3150", "#0d1018", 6, 0.5), edge=0.2)
    A.glow("Gemme", "#3a9dff", 5.0)

    # ------------------------------------------------------------------ casque
    A.add("Head", "Glace", box((-0.66, -0.68, 3.92), (0.66, 0.64, 5.06), bevel=0.12))
    face = [(-0.52, 4.8), (0.52, 4.8), (0.52, 4.28), (0.13, 3.96), (-0.13, 3.96), (-0.52, 4.28)]
    A.add("Head", "Argent", front_plate(inset2d(face, -0.05), -0.68, 0.035, 0.015))
    A.add("Head", "Glace", front_plate(face, -0.71, 0.04, 0.02))
    for s in (-1, 1):
        eye = [(s * 0.44, 4.7), (s * 0.07, 4.6), (s * 0.07, 4.2), (s * 0.2, 4.3), (s * 0.44, 4.52)]
        if s < 0:
            eye = eye[::-1]
        A.add("Head", "Visiere", front_plate(eye, -0.745, 0.015, 0.0))
    A.add("Head", "Argent", box((-0.05, -0.79, 4.0), (0.05, -0.73, 4.96), bevel=0.02))
    # couronne
    crown = chevron(4.86, 5.1, 0.12, where="top", sides=("front",), point="up")
    A.add("Head", "Argent", wrap_band((0, -0.02), 0.69, 0.67, 4.86, 5.1, 0.06, 0.1, zfn=crown))
    A.add("Head", "Glace", box((-0.7, -0.705, 4.88), (0.7, 0.665, 5.07)))
    A.add("Head", "Argent", front_plate(diamond(0.34, 0.4, (0, 4.98)), -0.74, 0.03, 0.01))
    A.add("Head", "Gemme", gem((0, -0.78, 4.98), 0.17, 0.24, 0.07))
    pics = [((0, -0.7, 5.15), (0, -0.25, 1), 0.11, 0.62),
            ((-0.36, -0.7, 5.1), (-0.1, -0.2, 1), 0.08, 0.36), ((0.36, -0.7, 5.1), (0.1, -0.2, 1), 0.08, 0.36),
            ((-0.66, -0.6, 5.08), (-0.4, -0.3, 1), 0.08, 0.42), ((0.66, -0.6, 5.08), (0.4, -0.3, 1), 0.08, 0.42),
            ((-0.72, 0.05, 5.06), (-0.4, 0, 1), 0.07, 0.34), ((0.72, 0.05, 5.06), (0.4, 0, 1), 0.07, 0.34),
            ((-0.36, 0.66, 5.06), (-0.1, 0.3, 1), 0.07, 0.3), ((0.36, 0.66, 5.06), (0.1, 0.3, 1), 0.07, 0.3),
            ((0.0, 0.7, 5.06), (0, 0.3, 1), 0.07, 0.36)]
    for base, d, r, L in pics:
        A.add("Head", "Cristal", crystal(base, d, r, L, 6, 0.38))

    # ------------------------------------------------------------------ torse
    A.add("Torso", "Tenue", limb_box("Torso", 0.03, bevel=0.05))
    A.add("Torso", "Glace", limb_band("Torso", 2.72, 4.0, pad=0.05, thick=0.07,
                                      zfn=chevron(2.72, 4.0, 0.3, sides=("front", "back"))))
    plastron = [(-0.6, 3.92), (0.6, 3.92), (0.6, 3.05), (0, 2.6), (-0.6, 3.05)]
    A.add("Torso", "Argent", front_plate(plastron, -0.62, 0.04, 0.015))
    A.add("Torso", "Glace", front_plate(inset2d(plastron, 0.07), -0.66, 0.035, 0.015))
    A.add("Torso", "Argent", front_plate(star(8, 0.38, 0.13, rot=0.0, center=(0, 3.45)), -0.7, 0.05, 0.0))
    A.add("Torso", "Gemme", gem((0, -0.75, 3.45), 0.15, 0.2, 0.06))
    # ceinture + boucle + tassette
    A.add("Torso", "Argent", limb_band("Torso", 2.3, 2.52, pad=0.09, thick=0.05))
    A.add("Torso", "Argent", front_plate(diamond(0.46, 0.5, (0, 2.41)), -0.64, 0.06, 0.02))
    A.add("Torso", "Gemme", gem((0, -0.7, 2.41), 0.17, 0.22, 0.06))
    for s in (-1, 1):
        rect = [(s * 0.6 - 0.12, 2.26), (s * 0.6 + 0.12, 2.26), (s * 0.6 + 0.12, 2.56), (s * 0.6 - 0.12, 2.56)]
        A.add("Torso", "Argent", front_plate(rect if s > 0 else rect, -0.64, 0.04, 0.015))
    tasset = [(-0.4, 2.3), (0.4, 2.3), (0.4, 1.72), (0, 1.45), (-0.4, 1.72)]
    A.add("Torso", "Argent", front_plate(tasset, -0.6, 0.04, 0.015))
    A.add("Torso", "GlaceCristaux", front_plate(inset2d(tasset, 0.06), -0.64, 0.03, 0.01))
    # col de fourrure
    A.add("Torso", "Fourrure", ring((0, 0, 4.12), 0.72, 0.55, 0.2, 'XY', 24, 8))
    for layer, (rad, n, L, W, drop) in enumerate(((1.3, 24, 0.72, 0.4, 0.4), (1.0, 18, 0.55, 0.34, 0.15))):
        for i in range(n):
            a = 2 * math.pi * (i + 0.5 * layer) / n
            if layer == 0 and math.sin(a) < -0.75:
                continue  # degage le plastron
            p = Vector((0.62 * rad * math.cos(a), 0.5 * rad * math.sin(a), 4.2 + 0.06 * layer))
            d = Vector((math.cos(a), 0.85 * math.sin(a), -drop)).normalized()
            tg = Vector((-math.sin(a), math.cos(a), 0))
            nrm = d.cross(tg)
            if nrm.z < 0:
                nrm = -nrm
            A.add("Torso", "Fourrure", leaf(p, d, nrm, L, W, 0.07, 0.25, 7, curl=0.15))

    # ------------------------------------------------------------------ bras gauche
    A.add("LeftArm", "Tenue", limb_box("LeftArm", 0.03, bevel=0.05))
    A.add("LeftArm", "Glace", box((0.9, -0.63, 3.38), (2.17, 0.63, 4.2), bevel=0.13))
    A.add("LeftArm", "Glace", limb_band("LeftArm", 3.08, 3.42, pad=0.12, thick=0.05,
                                        zfn=chevron(3.08, 3.42, 0.1)))
    A.add("LeftArm", "Argent", limb_band("LeftArm", 3.38, 3.46, pad=0.15, thick=0.03))
    cadre = [(-0.5, 3.5), (0.5, 3.5), (0.5, 4.08), (-0.5, 4.08)]
    A.add("LeftArm", "Argent", side_plate(cadre, 2.16, 0.03, 0.01))
    A.add("LeftArm", "Glace", side_plate(inset2d(cadre, 0.06), 2.19, 0.03, 0.01))
    A.add("LeftArm", "GlaceCristaux", limb_band("LeftArm", 2.47, 2.95, pad=0.06, thick=0.06,
                                                zfn=chevron(2.47, 2.95, 0.12)))
    A.add("LeftArm", "Argent", limb_band("LeftArm", 2.37, 2.47, pad=0.06, thick=0.075,
                                         zfn=chevron(2.37, 2.47, 0.12)))
    A.add("LeftArm", "Argent", limb_band("LeftArm", 2.93, 3.02, pad=0.06, thick=0.075))

    # ------------------------------------------------------------------ jambe gauche
    A.add("LeftLeg", "Tenue", limb_box("LeftLeg", 0.03, bevel=0.05))
    genou = lambda side, t: (0.98, 1.42 + (0.16 * (1 - abs(t)) if side in ("front", "px", "nx") else 0))
    genou_t = lambda side, t: (genou(side, t)[1] - 0.01, genou(side, t)[1] + 0.08)
    A.add("LeftLeg", "Glace", limb_band("LeftLeg", 0.98, 1.42, pad=0.05, thick=0.06, zfn=genou))
    A.add("LeftLeg", "Argent", limb_band("LeftLeg", 1.4, 1.5, pad=0.05, thick=0.075, zfn=genou_t))
    A.add("LeftLeg", "GlaceCristaux", limb_band("LeftLeg", 0.36, 0.98, pad=0.05, thick=0.06))
    A.add("LeftLeg", "Argent", limb_band("LeftLeg", 0.9, 0.99, pad=0.05, thick=0.075))
    A.add("LeftLeg", "Glace", limb_band("LeftLeg", 0.0, 0.3, pad=0.07, thick=0.05))
    A.add("LeftLeg", "Argent", limb_band("LeftLeg", 0.28, 0.37, pad=0.07, thick=0.065,
                                         zfn=chevron(0.28, 0.37, 0.08, where="top", sides=("front",),
                                                     point="up")))

    A.mirror()

    # ------------------------------------------------------------------ asymetrie
    # epaule droite : gemme
    A.add("RightArm", "Argent", side_plate(diamond(0.36, 0.44, (0, 3.79)), -2.22, 0.03, 0.01))
    A.add("RightArm", "Gemme", gem((-2.25, 0, 3.79), 0.17, 0.24, 0.07, normal=(-1, 0, 0)))
    # epaule gauche : amas de cristaux
    amas = [((1.75, 0.0, 4.15), (0.35, -0.05, 1), 0.17, 1.05),
            ((1.95, -0.25, 4.1), (0.8, -0.3, 0.9), 0.13, 0.75),
            ((1.95, 0.25, 4.1), (0.8, 0.35, 0.9), 0.13, 0.7),
            ((1.55, -0.3, 4.15), (0.2, -0.5, 1), 0.11, 0.55),
            ((1.6, 0.3, 4.15), (0.1, 0.6, 1), 0.11, 0.5),
            ((2.1, 0.0, 3.95), (1, 0, 0.45), 0.12, 0.62)]
    for base, d, r, L in amas:
        A.add("LeftArm", "Cristal", crystal(base, d, r, L, 6, 0.35))
