"""Armure du Soleil : heaume faucon lapis, nemes raye, disque solaire aile, col ousekh de plumes,
ceinture au scarabee aile, pagne plisse, eventails de soleil levant sur bras et jambes."""
import math
import bmesh
from mathutils import Vector
from armure_lib import (box, limb_box, limb_band, wrap_band, chevron,
                        inset2d, star, regular, gem, leaf, ring, tube, cylinder, ellipsoid,
                        xf, about, Rx, _rrect, _finish)

NOM = "Soleil"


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
def flare_band(levels, thick, radius=0.12, center=(0, 0), nside=8, ncorner=4):
    """Bande epaisse (rectangle arrondi) dont la taille varie par niveau : [(z, hx, hy), ...]."""
    bm = bmesh.new()
    rows = []
    for z, hx, hy in levels:
        row = []
        for p, nrm, _, _ in _rrect(hx, hy, radius, nside, ncorner):
            ip = Vector((center[0] + p.x, center[1] + p.y, z))
            op = ip + Vector((nrm.x, nrm.y, 0)) * thick
            row.append((bm.verts.new(ip), bm.verts.new(op)))
        rows.append(row)
    n = len(rows[0])
    faces = []
    for A, B in zip(rows, rows[1:]):
        for i in range(n):
            j = (i + 1) % n
            faces.append((A[i][1], A[j][1], B[j][1], B[i][1]))
            faces.append((A[i][0], B[i][0], B[j][0], A[j][0]))
    for row in (rows[0], rows[-1]):
        for i in range(n):
            j = (i + 1) % n
            faces.append((row[i][0], row[j][0], row[j][1], row[i][1]))
    for f in faces:
        try:
            bm.faces.new(f)
        except ValueError:
            pass
    return _finish(bm)


def dedupe(pts, eps=1e-4):
    out = []
    for p in pts:
        if not out or (abs(p[0] - out[-1][0]) > eps or abs(p[1] - out[-1][1]) > eps):
            out.append(p)
    if len(out) > 2 and abs(out[0][0] - out[-1][0]) < eps and abs(out[0][1] - out[-1][1]) < eps:
        out.pop()
    return out


def drop(L, w, n=6):
    """Plume en goutte : pointe a l'origine, bout arrondi en u = L (coord. locales u, v)."""
    pts = [(0.0, 0.0)]
    for i in range(n + 1):
        t = -math.pi / 2 + math.pi * i / n
        pts.append((L - w / 2 + w / 2 * math.cos(t), w / 2 * math.sin(t)))
    return pts


def place(pts, c, a, r0):
    """Coordonnees locales (u radial, v tangent) -> 2D monde, direction a, a partir du rayon r0."""
    ca, sa = math.cos(a), math.sin(a)
    return [(c[0] + (r0 + u) * ca - v * sa, c[1] + (r0 + u) * sa + v * ca) for u, v in pts]


def scallop(cx, top, bottom, w, n=6):
    """Ecaille en U (haut plat, bas arrondi)."""
    r = w / 2
    zc = bottom + r
    pts = [(cx - r, top), (cx + r, top)]
    for i in range(n + 1):
        t = -math.pi * i / n
        pts.append((cx + r * math.cos(t), zc + r * math.sin(t)))
    return pts


def ray(c, a, r0, r1, w):
    ca, sa = math.cos(a), math.sin(a)
    px, pz = -sa * w / 2, ca * w / 2
    return [(c[0] + r0 * ca - px, c[1] + r0 * sa - pz), (c[0] + r1 * ca, c[1] + r1 * sa),
            (c[0] + r0 * ca + px, c[1] + r0 * sa + pz)]


def half_disc(c, r, n=10):
    return [(c[0] + r * math.cos(math.pi * i / n), c[1] + r * math.sin(math.pi * i / n)) for i in range(n + 1)]


def leg_band(z0, z1, pad=0.06, thick=0.06, zfn=None, nside=4):
    """Bande autour de la jambe GAUCHE qui ne deborde pas sur l'autre jambe (cote interieur rentre)."""
    hx = (1 + pad - thick - 0.004) / 2
    cx = 1 + pad - hx
    return wrap_band((cx, 0), hx, 0.5 + pad, z0, z1, thick, 0.08, zfn, nside)


def radial(S, center, radius):
    v = S.offset(S.co(), tuple(-x for x in center))
    n = S.new('ShaderNodeVectorMath', operation='LENGTH')
    S._set(n.inputs[0], v)
    return S.math('DIVIDE', n.outputs['Value'], radius)


# ====================================================================== armure
def build(A):
    # ------------------------------------------------------------------ matieres
    def lapis(S):
        base = S.painted("#273596", "#3a4cba", "#161e66", 3.0, 0.65)
        veines = S.noise(7, 5, 0.65, distortion=2.0)
        base = S.mix(S.mrange(veines, 0.55, 0.75, 0.0, 0.35), base, "#4a63d0")
        pts = S.voronoi(13, 'F1', 'Distance')
        masque = S.mrange(S.noise(4.5, 2), 0.5, 0.62, 0.0, 1.0)
        fl = S.math('MULTIPLY', S.mrange(pts, 0.12, 0.24, 1.0, 0.0), masque)
        return S.mix(fl, base, "#f0c54e")

    def gold(S):
        n = S.noise(4.5, 4, 0.6)
        c = S.ramp(n, [(0.3, "#e3a228"), (0.5, "#f3bb3a"), (0.7, "#ffd04a")])
        rayures = S.noise(34, 2, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.08)))
        c = S.mix(S.mrange(rayures, 0.6, 0.75, 0.0, 0.3), c, "#fff2b8")
        coups = S.voronoi(9, 'DISTANCE_TO_EDGE', 'Distance')
        return S.mix(S.mrange(coups, 0.0, 0.035, 0.18, 0.0), c, "#b8761a")

    def turquoise(S):
        c = S.ramp(S.voronoi(7, 'F1', 'Color'), [(0.0, "#16917f"), (0.5, "#27b79c"), (1.0, "#4fd9b8")])
        cr = S.voronoi(9, 'DISTANCE_TO_EDGE', 'Distance')
        c = S.mix(S.mrange(cr, 0.0, 0.04, 0.35, 0.0), c, "#0c5c55")
        return S.painted(c, "#6ae6c8", "#117566", 5, 0.35)

    def bleu_plume(S):
        stries = S.noise(18, 2, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.3)))
        c = S.ramp(stries, [(0.3, "#1f47b8"), (0.5, "#2f63d8"), (0.7, "#4f8af0")])
        return S.painted(c, "#5c9cf5", "#1a3590", 4, 0.3)

    def lin(S):
        nx, _, _ = S.normal()
        ax = S.math('ABSOLUTE', nx)
        px = S.wave(4.2, 'BANDS', 'X', profile='SAW', distortion=0.4, detail=1)
        py = S.wave(4.2, 'BANDS', 'Y', profile='SAW', distortion=0.4, detail=1)
        stops = [(0.0, "#cdb98d"), (0.55, "#f4e8c8"), (0.9, "#fffaea"), (1.0, "#d8c69c")]
        c = S.mix(ax, S.ramp(px, stops), S.ramp(py, stops))
        trame = S.noise(60, 2)
        c = S.mix(S.mrange(trame, 0.4, 0.7, 0.0, 0.12), c, "#a89068")
        return S.painted(c, "#fff6dc", "#bda67a", 3, 0.3)

    def nemes(S):
        b = S.wave(1.05, 'BANDS', 'Z', profile='SAW')
        c = S.ramp(b, [(0.0, "#e9b43a"), (0.18, "#2bbba0"), (0.42, "#e9b43a"), (0.6, "#2850c4"),
                       (0.84, "#e9b43a")], interp='CONSTANT')
        return S.painted(c, "#ffffff", "#5a4a30", 4, 0.18)

    def disque(S):
        d = radial(S, (0, 0.05, 1.02), 0.4)
        c = S.ramp(d, [(0.0, "#fff08a"), (0.35, "#ffbb2e"), (0.8, "#f07a1c"), (1.0, "#d2501a")])
        return S.painted(c, "#ffd27a", "#c4461a", 5, 0.25)

    def gemme_soleil(S):
        d = radial(S, (0, -0.7, 0.62), 0.16)
        c = S.ramp(d, [(0.0, "#fff2a0"), (0.4, "#ffb52a"), (1.0, "#e0601a")])
        return S.painted(c, "#ffe08a", "#c84a18", 6, 0.2)

    def coeur(S):
        return S.painted("#ffd23a", "#fff4a0", "#f09a1a", 6, 0.5)

    def scarabee(S):
        c = S.ramp(S.voronoi(10, 'F1', 'Color'), [(0.0, "#0f8f74"), (0.5, "#1fc39b"), (1.0, "#7af0cf")])
        return c

    A.style("Lapis", lapis, edge=0.35, ao=0.55)
    A.style("Or", gold, edge=0.75, edge_col="#fff3c4")
    A.style("Turquoise", turquoise, edge=0.5)
    A.style("Bleu", bleu_plume, edge=0.5)
    A.style("Lin", lin, edge=0.25, ao=0.6)
    A.style("Nemes", nemes, edge=0.45)
    A.style("Disque", disque, edge=0.3, ao=0.25, light=0.15)
    A.style("GemmeSoleil", gemme_soleil, edge=0.6, ao=0.15, light=0.2)
    A.style("Coeur", coeur, edge=0.6, ao=0.2, light=0.15)
    A.style("Scarabee", scarabee, edge=0.9, ao=0.2)
    A.style("Sombre", lambda S: S.painted("#17122c", "#2a2148", "#0a0814", 6, 0.5), edge=0.15)

    # ------------------------------------------------------------------ heaume faucon
    A.add("Head", "Lapis", box((-0.66, -0.68, 3.92), (0.66, 0.64, 5.06), bevel=0.12))
    # nemes : pans lateraux rayes + dos
    for s in (-1, 1):
        flap = [(s * 0.6, 5.0), (s * 0.76, 5.0), (s * 0.98, 4.03), (s * 0.64, 4.03)]
        A.add("Head", "Nemes", front_plate(flap, 0.58, 1.02, 0.03))
    A.add("Head", "Nemes", back_plate([(-0.74, 5.0), (0.74, 5.0), (0.98, 4.03), (-0.98, 4.03)], 0.62, 0.08, 0.02))
    # bandeau d'or
    A.add("Head", "Or", wrap_band((0, -0.02), 0.69, 0.66, 4.93, 5.06, 0.04, 0.12))
    # sourcils d'or en V
    brow = [(-0.62, 4.94), (0.62, 4.94), (0.62, 4.74), (0.14, 4.62), (0.0, 4.66), (-0.14, 4.62), (-0.62, 4.74)]
    A.add("Head", "Or", front_plate(brow, -0.68, 0.045, 0.015))
    # yeux sombres
    for s in (-1, 1):
        eye = [(s * 0.52, 4.68), (s * 0.15, 4.58), (s * 0.15, 4.42), (s * 0.5, 4.5)]
        A.add("Head", "Sombre", front_plate(eye, -0.68, 0.02, 0.0))
        # volute d'or sur la joue
        pts = []
        for i in range(22):
            t = i / 21
            a = math.pi * 0.4 + t * 3.2 * math.pi
            r = 0.13 * (1 - 0.8 * t)
            pts.append((s * (0.36 + r * math.cos(a)) , -0.69, 4.2 + r * math.sin(a)))
        A.add("Head", "Or", tube(pts, [0.022 * (1 - 0.5 * i / 21) for i in range(22)], 5, ref=(0, 1, 0)))
    # bec d'or recourbe
    prof = [(-0.66, 4.74), (-0.8, 4.68), (-0.94, 4.5), (-0.98, 4.3), (-0.92, 4.14), (-0.87, 4.26),
            (-0.82, 4.33), (-0.7, 4.3), (-0.66, 4.36)]
    prof = [(y * 1.25 + 0.66 * 0.25, z) for y, z in prof]
    bk = prism(prof, 0.36, origin=(-0.18, 0, 0), u=(0, 1, 0), v=(0, 0, 1), bevel=0.0)
    for v in bk.verts:
        f = min(max((-0.68 - v.co.y) / 0.38, 0.0), 1.0)
        v.co.x *= 1 - 0.6 * f
    A.add("Head", "Or", bk)
    # disque solaire + support
    A.add("Head", "Or", box((-0.13, -0.05, 4.98), (0.13, 0.15, 5.2), bevel=0.03))
    cz = 5.52
    A.add("Head", "Disque", cylinder((0, 0.12, cz), (0, -0.01, cz), 0.4, sides=28))
    A.add("Head", "Or", ring((0, 0.055, cz), 0.41, 0.41, 0.05, 'XZ', n=32, sides=6))
    for k in range(12):
        a = 2 * math.pi * k / 12 + math.pi / 2
        A.add("Head", "Or", front_plate(ray((0, cz), a, 0.13, 0.34 if k % 2 == 0 else 0.27, 0.1), -0.01, 0.025, 0.0))
        A.add("Head", "Or", back_plate(ray((0, cz), a, 0.13, 0.34 if k % 2 == 0 else 0.27, 0.1), 0.12, 0.025, 0.0))
    A.add("Head", "Coeur", gem((0, -0.035, cz), 0.3, 0.3, 0.08, sides=12, back=0.1))
    # petites ailes d'or
    for s in (-1, 1):
        for k, (phi, L) in enumerate(((14, 0.78), (34, 0.66), (54, 0.54), (74, 0.42))):
            a = math.radians(phi)
            base = (s * (0.34 + 0.05 * k), 0.06, 5.0 + 0.02 * k)
            d = (s * math.sin(a), 0.0, math.cos(a))
            A.add("Head", "Or", leaf(base, d, (0, -1, 0), L, 0.17, 0.05, 0.04, 6, shape=0.6))

    # ------------------------------------------------------------------ torse
    A.add("Torso", "Lapis", limb_box("Torso", 0.03, bevel=0.05))

    def poitrail(plate, y, sgn):
        # rayons du soleil depuis la ceinture
        for k in range(-4, 5):
            a = math.radians(90 + 16 * k)
            ca, sa = math.cos(a), math.sin(a)
            c0, c1 = (0.06 * ca, 2.62 + 0.06 * sa), (1.1 * ca, 2.62 + 1.1 * sa)
            if abs(c1[0]) > 0.96:
                f = 0.96 / abs(c1[0])
                c1 = (c1[0] * f, 2.62 + (c1[1] - 2.62) * f)
            w0, w1 = 0.015, 0.05
            pts = [(c0[0] - sa * w0, c0[1] + ca * w0), (c1[0] - sa * w1, c1[1] + ca * w1),
                   (c1[0] + sa * w1, c1[1] - ca * w1), (c0[0] + sa * w0, c0[1] - ca * w0)]
            A.add("Torso", "Or", plate(pts, y, 0.02, 0.0))
        # col ousekh : fond d'or + rangs de plumes
        C = (0.0, 4.38)
        bg = []
        for i in range(41):
            a = math.pi + math.pi * i / 40
            r = 1.33 + 0.035 * abs(math.cos(i * math.pi / 2))
            x, z = C[0] + r * math.cos(a), C[1] + r * math.sin(a)
            bg.append((max(-1.05, min(1.05, x)), min(4.05, z)))
        A.add("Torso", "Or", plate(dedupe(bg), y, 0.04, 0.015))
        rows = [(0.42, 0.3, 0.17, 0.31, "Or", 0.05), (0.69, 0.32, 0.2, 0.25, "Turquoise", 0.035),
                (0.97, 0.34, 0.22, 0.2, "Bleu", 0.035)]
        for ri, (r0, L, w, da, key, dep) in enumerate(rows):
            nstep = int(math.pi / da)
            for i in range(nstep + 1):
                a = math.pi + (i + 0.5 * (ri % 2)) * math.pi / nstep
                if a > 2 * math.pi:
                    continue
                pts = place(drop(L, w), C, a, r0)
                if max(abs(p[0]) for p in pts) > 1.07 or max(p[1] for p in pts) > 4.06:
                    continue
                if sgn < 0 and ri < 2 and min(abs(p[0]) for p in pts) < 0.12 and min(p[1] for p in pts) < 3.8:
                    continue  # place pour la gemme
                A.add("Torso", key, plate(pts, y + sgn * 0.035, dep, 0.012))
                if key != "Or":
                    A.add("Torso", "Turquoise" if key == "Bleu" else "Bleu",
                          plate(inset2d(pts, 0.045), y + sgn * (0.035 + dep), 0.012, 0.0))

    poitrail(front_plate, -0.535, -1)
    poitrail(back_plate, 0.535, 1)
    # dessus des epaules : collier plat
    top = flare_band([(4.03, 0.62, 0.42), (4.06, 1.04, 0.55)], 0.02, 0.2)
    A.add("Torso", "Or", top)
    for i in range(20):
        a = 2 * math.pi * i / 20
        pts = place(drop(0.26, 0.17), (0, 0), a, 0.62)
        pts = [(x, y * 0.6) for x, y in pts]
        if max(abs(p[0]) for p in pts) > 1.04:
            continue
        A.add("Torso", "Turquoise" if i % 2 else "Bleu",
              prism(pts, 0.03, origin=(0, 0, 4.06), u=(1, 0, 0), v=(0, 1, 0), bevel=0.01))
    # gemme solaire du col
    gs = ellipsoid((0, 0, 0), (0.16, 0.16, 0.09), segs=18, rings=5, half=True)
    xf(gs, Rx(90))
    for v in gs.verts:
        v.co += Vector((0, -0.6, 3.66))
    A.add("Torso", "GemmeSoleil", gs)
    A.add("Torso", "Or", ring((0, -0.62, 3.66), 0.175, 0.175, 0.035, 'XZ', n=20, sides=6))

    # ceinture d'or + scarabee aile
    A.add("Torso", "Or", limb_band("Torso", 2.42, 2.64, pad=0.08, thick=0.05, nside=4))
    A.add("Torso", "Or", limb_band("Torso", 2.4, 2.46, pad=0.1, thick=0.04, nside=4))
    shield = [(0, 2.86), (0.17, 2.74), (0.17, 2.42), (0, 2.3), (-0.17, 2.42), (-0.17, 2.74)]
    A.add("Torso", "Or", front_plate(shield, -0.62, 0.05, 0.02))
    A.add("Torso", "Scarabee", gem((0, -0.67, 2.58), 0.22, 0.34, 0.07, sides=6, back=0.2))
    for s in (-1, 1):
        for k, (dz, L) in enumerate(((0.18, 0.5), (0.0, 0.44), (-0.2, 0.36))):
            d = Vector((s, 0, dz)).normalized()
            A.add("Torso", "Or", leaf((s * 0.12, -0.665, 2.62 - 0.04 * k), d, (0, -1, 0), L, 0.13,
                                      0.035, 0.02, 6, shape=0.6))

    # pagne plisse
    A.add("Torso", "Lin", flare_band([(2.46, 1.05, 0.56), (1.42, 1.13, 0.64)], 0.04, 0.12))
    A.add("Torso", "Or", flare_band([(1.52, 1.13, 0.636), (1.38, 1.14, 0.645)], 0.06, 0.12))
    # tablier central (incline comme le pagne)
    tilt = about((0, -0.61, 2.46), Rx(-4.4))
    ap = [(-0.3, 2.42), (0.3, 2.42), (0.3, 1.3), (0, 1.02), (-0.3, 1.3)]
    pieces = [("Or", front_plate(ap, -0.612, 0.03, 0.01)),
              ("Lapis", front_plate(inset2d(ap, 0.05), -0.64, 0.02, 0.008)),
              ("Lin", front_plate(inset2d(ap, 0.115), -0.658, 0.015, 0.005))]
    for s in (-1, 1):
        z = 2.3
        while z > 1.42:
            rect = [(s * 0.2 - 0.03, z), (s * 0.2 + 0.03, z), (s * 0.2 + 0.03, z - 0.1), (s * 0.2 - 0.03, z - 0.1)]
            pieces.append(("Turquoise", front_plate(rect, -0.658, 0.012, 0.0)))
            z -= 0.15
    sc = (0.0, 1.36)
    pieces.append(("Or", front_plate(half_disc(sc, 0.1), -0.672, 0.025, 0.008)))
    for k in range(7):
        a = math.radians(15 + 25 * k)
        pieces.append(("Or", front_plate(ray(sc, a, 0.13, 0.27 if k % 2 == 0 else 0.21, 0.05), -0.672, 0.015, 0.0)))
    for key, bm in pieces:
        A.add("Torso", key, xf(bm, tilt))

    # ------------------------------------------------------------------ bras gauche
    A.add("LeftArm", "Lapis", limb_box("LeftArm", 0.03, bevel=0.05))
    A.add("LeftArm", "Lapis", box((0.94, -0.64, 3.3), (2.18, 0.64, 4.12), bevel=0.07))
    A.add("LeftArm", "Or", box((0.97, -0.61, 4.08), (2.15, 0.61, 4.2), bevel=0.03))
    A.add("LeftArm", "Or", limb_band("LeftArm", 4.02, 4.16, pad=0.17, thick=0.05, nside=4))
    A.add("LeftArm", "Or", limb_band("LeftArm", 3.22, 3.36, pad=0.17, thick=0.06, nside=4))
    # soleil levant (cote exterieur + avant)
    def sun(plate, pos, c):
        A.add("LeftArm", "Or", plate(half_disc(c, 0.15), pos, 0.035, 0.01))
        for k in range(7):
            a = math.radians(14 + 25.3 * k)
            A.add("LeftArm", "Or", plate(ray(c, a, 0.2, 0.6 if k % 2 == 0 else 0.46, 0.09), pos, 0.025, 0.0))
    sun(side_plate, 2.18, (0.0, 3.38))
    sun(front_plate, -0.64, (1.56, 3.38))
    sun(back_plate, 0.64, (1.56, 3.38))
    # bande d'ecailles-plumes
    A.add("LeftArm", "Lapis", limb_band("LeftArm", 2.52, 3.24, pad=0.05, thick=0.03, nside=4))
    for plate, pos, centers in ((front_plate, -0.58, (1.2, 1.5, 1.8)), (back_plate, 0.58, (1.2, 1.5, 1.8)),
                                (side_plate, 2.08, (-0.3, 0.0, 0.3))):
        for cx in centers:
            sh = scallop(cx, 3.2, 2.66, 0.27)
            A.add("LeftArm", "Or", plate(sh, pos, 0.03, 0.01))
            A.add("LeftArm", "Turquoise", plate(inset2d(sh, 0.035), pos + (0.03 if pos > 0 else -0.03), 0.015, 0.005))
            inner = scallop(cx, 3.0, 2.74, 0.12)
            A.add("LeftArm", "Bleu", plate(inner, pos + (0.045 if pos > 0 else -0.045), 0.012, 0.004))
    # manchette d'or massive
    A.add("LeftArm", "Or", limb_band("LeftArm", 2.0, 2.5, pad=0.1, thick=0.06, nside=4))
    A.add("LeftArm", "Or", limb_band("LeftArm", 2.43, 2.56, pad=0.14, thick=0.05, nside=4))
    A.add("LeftArm", "Or", limb_band("LeftArm", 2.0, 2.1, pad=0.14, thick=0.05, nside=4))

    # ------------------------------------------------------------------ jambe gauche
    A.add("LeftLeg", "Lapis", limb_box("LeftLeg", 0.03, bevel=0.05))
    A.add("LeftLeg", "Or", leg_band(1.2, 1.34, pad=0.05, thick=0.05,
                                     zfn=chevron(1.2, 1.34, 0.08, sides=("front",))))
    # eventail du soleil levant sur le tibia
    c = (0.5, 0.6)
    bg = []
    for i in range(19):
        a = math.pi * i / 18
        bg.append((max(0.05, min(0.95, c[0] + 0.7 * math.cos(a))), min(1.17, c[1] + 0.7 * math.sin(a))))
    A.add("LeftLeg", "Or", front_plate(dedupe(bg), -0.53, 0.025, 0.01))
    for k in range(7):
        a = math.radians(22.5 * (k + 1))
        h = math.radians(8.5)
        lim = []
        for e in (a - h, a + h):
            lim.append(0.66)
            if abs(math.cos(e)) > 1e-3:
                lim.append(0.42 / abs(math.cos(e)))
            lim.append((1.14 - c[1]) / max(math.sin(e), 1e-3))
        r1, r0 = min(lim), 0.24
        pts = [(c[0] + r0 * math.cos(a - h), c[1] + r0 * math.sin(a - h)),
               (c[0] + r1 * math.cos(a - h), c[1] + r1 * math.sin(a - h)),
               (c[0] + r1 * math.cos(a + h), c[1] + r1 * math.sin(a + h)),
               (c[0] + r0 * math.cos(a + h), c[1] + r0 * math.sin(a + h))]
        A.add("LeftLeg", "Turquoise" if k % 2 == 0 else "Bleu", front_plate(pts, -0.555, 0.02, 0.006))
    A.add("LeftLeg", "Lapis", front_plate(half_disc(c, 0.18), -0.555, 0.03, 0.01))
    A.add("LeftLeg", "Or", front_plate(half_disc(c, 0.11), -0.585, 0.02, 0.006))
    # cote exterieur : rayons d'or
    cs = (0.0, 0.6)
    for k in range(5):
        a = math.radians(30 + 30 * k)
        A.add("LeftLeg", "Or", side_plate(ray(cs, a, 0.16, 0.48 if k % 2 == 0 else 0.36, 0.08), 1.03, 0.025, 0.0))
    A.add("LeftLeg", "Or", side_plate(half_disc(cs, 0.12), 1.03, 0.03, 0.01))
    # bottes d'or
    A.add("LeftLeg", "Or", leg_band(0.0, 0.5, pad=0.07, thick=0.06))
    A.add("LeftLeg", "Or", leg_band(0.46, 0.58, pad=0.1, thick=0.05,
                                     zfn=chevron(0.46, 0.58, 0.06, where="top", sides=("front",), point="up")))
    A.add("LeftLeg", "Or", box((0.04, -0.8, 0.0), (0.96, -0.52, 0.3), bevel=0.07))
    A.add("LeftLeg", "Lapis", front_plate([(0.2, 0.06), (0.8, 0.06), (0.8, 0.12), (0.2, 0.12)], -0.8, 0.015, 0.0))

    A.mirror()
