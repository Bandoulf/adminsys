"""Armure Samourai du lapin lunaire : kabuto violet/creme a croissant d'or, oreilles de lapin,
plaques lamellaires degradees violet -> rose, cordes nouees, disque lunaire au lapin sur le plastron."""
import math
import bmesh
from mathutils import Vector
from armure_lib import (box, limb_box, limb_band, front_plate, back_plate, side_plate, prism, inset2d,
                        star, regular, leaf, ring, tube, ellipsoid, cylinder, catmull, frame, xf,
                        Rx, Ry, Rz, T, about)

NOM = "Samourai"


# ====================================================================== outils locaux
def _fin(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


class RR:
    """Rectangle arrondi (centre cx,cy ; demi-tailles hx,hy ; rayon r) parcouru par abscisse
    curviligne s depuis le milieu de la face avant (-Y) vers +X (sens trigo vu de dessus)."""

    def __init__(self, cx, cy, hx, hy, r):
        r = min(r, hx, hy)
        self.c = Vector((cx, cy))
        self.hx, self.hy, self.r = hx, hy, r
        a, b = hx - r, hy - r
        self.a, self.b = a, b
        q = math.pi * r / 2
        self.q = q
        segs = []

        def line(p0, p1, n):
            p0, p1, n = Vector(p0), Vector(p1), Vector(n)
            segs.append(('L', (p1 - p0).length, lambda t, p0=p0, p1=p1, n=n: (p0.lerp(p1, t), n)))

        def arc(cc, a0):
            cc = Vector(cc)

            def f(t, cc=cc, a0=a0):
                ang = a0 + t * math.pi / 2
                nv = Vector((math.cos(ang), math.sin(ang)))
                return cc + r * nv, nv
            segs.append(('A', q, f))

        line((0, -hy), (a, -hy), (0, -1))
        arc((a, -b), -math.pi / 2)
        line((hx, -b), (hx, b), (1, 0))
        arc((a, b), 0)
        line((a, hy), (-a, hy), (0, 1))
        arc((-a, b), math.pi / 2)
        line((-hx, b), (-hx, -b), (-1, 0))
        arc((-a, -b), math.pi)
        line((-a, -hy), (0, -hy), (0, -1))
        self.segs = segs
        self.P = sum(s[1] for s in segs)

    def ev(self, s):
        s = s % self.P
        for kind, L, fn in self.segs:
            if L < 1e-9:
                continue
            if s <= L + 1e-9:
                p, n = fn(min(s / L, 1.0))
                return self.c + p, n
            s -= L
        p, n = self.segs[-1][2](1.0)
        return self.c + p, n

    def params(self, s0, s1, step=0.3, arc_n=3):
        base, acc = [], 0.0
        for kind, L, fn in self.segs:
            if L < 1e-9:
                continue
            n = arc_n if kind == 'A' else 2 * max(1, math.ceil(L / (2 * step)))
            for i in range(n):
                base.append(acc + L * i / n)
            acc += L
        out = [s0]
        for k in range(math.floor(s0 / self.P) - 1, math.ceil(s1 / self.P) + 2):
            for b in base:
                v = b + k * self.P
                if s0 + 1e-5 < v < s1 - 1e-5:
                    out.append(v)
        out.append(s1)
        return sorted(out)

    def path(self, z, off=0.0, step=0.2):
        ss = self.params(0.0, self.P, step)[:-1]
        pts = []
        for s in ss:
            p, n = self.ev(s)
            q = p + n * off
            pts.append((q.x, q.y, z))
        return pts


def rr_band(rr, s0, s1, z0, z1, thick=0.05, off_top=0.0, off_bot=None, zfn=None, step=0.3,
            closed=False):
    """Bande (ouverte ou fermee) le long du rectangle arrondi. off_bot > off_top -> evasee vers le bas."""
    if off_bot is None:
        off_bot = off_top
    if closed:
        s0, s1 = 0.0, rr.P
    ss = rr.params(s0, s1, step)
    if closed:
        ss = ss[:-1]
    bm = bmesh.new()
    rings = []
    for s in ss:
        p, n = rr.ev(s)
        zb, zt = zfn(p, n, s) if zfn else (z0, z1)
        ib, it = p + n * off_bot, p + n * off_top
        ob, ot = ib + n * thick, it + n * thick
        rings.append((bm.verts.new((ib.x, ib.y, zb)), bm.verts.new((it.x, it.y, zt)),
                      bm.verts.new((ob.x, ob.y, zb)), bm.verts.new((ot.x, ot.y, zt))))
    m = len(rings)
    for i in range(m if closed else m - 1):
        a, b = rings[i], rings[(i + 1) % m]
        for f in ((a[2], b[2], b[3], a[3]), (a[1], b[1], b[0], a[0]),
                  (a[3], b[3], b[1], a[1]), (a[0], b[0], b[2], a[2])):
            try:
                bm.faces.new(f)
            except ValueError:
                pass
    if not closed:
        a, b = rings[0], rings[-1]
        bm.faces.new((a[0], a[2], a[3], a[1]))
        bm.faces.new((b[1], b[3], b[2], b[0]))
    return _fin(bm)


def chev(rr, z0, z1, depth, where="bottom", point="down", faces=("front", "back", "px", "nx")):
    """zfn pour rr_band : pointe en V au milieu de chaque face. where = bottom|top|both|shift."""
    def f(p, n, s):
        q = p - rr.c
        if abs(n.y) > 0.999:
            face, t = ("front" if n.y < 0 else "back"), q.x / max(rr.a, 1e-6)
        elif abs(n.x) > 0.999:
            face, t = ("px" if n.x > 0 else "nx"), q.y / max(rr.b, 1e-6)
        else:
            face, t = None, 1.0
        k = depth * (1 - min(abs(t), 1.0)) if face in faces else 0.0
        k = k if point == "down" else -k
        zb, zt = z0, z1
        if where in ("bottom", "both", "shift"):
            zb = z0 - k
        if where == "top":
            zt = z1 + k
        if where == "both":
            zt = z1 + k
        if where == "shift":
            zt = z1 - k
        return zb, zt
    return f


def leg_rr(pad, thick, r=0.08):
    """Rectangle arrondi autour de la jambe gauche, face interieure affleurant x=0."""
    ip = -thick + 0.005
    return RR((1 + pad - ip) / 2, 0.0, (1 + pad + ip) / 2, 0.5 + pad, r)


def facing(o, n):
    n = Vector(n).normalized()
    x = Vector((0, 0, 1)).cross(n)
    if x.length < 1e-4:
        x = Vector((1, 0, 0))
    x.normalize()
    return frame(o, x, n.cross(x))


def local_plate(pts, depth, M, bevel=0.0, z0=0.0):
    """Polygone 2D extrude selon +Z local (de z0 a z0+depth), puis place par la matrice M."""
    bm = prism(pts, depth, origin=(0, 0, z0), u=(1, 0, 0), v=(0, 1, 0), bevel=bevel)
    return xf(bm, M)


def crescent(R, w, cx, cz, a0=160, a1=380, n=20):
    outer, inner = [], []
    for i in range(n + 1):
        t = i / n
        a = math.radians(a0 + (a1 - a0) * t)
        ww = w * math.sin(math.pi * t) ** 0.8 + 0.006
        outer.append((cx + R * math.cos(a), cz + R * math.sin(a)))
        inner.append((cx + (R - ww) * math.cos(a), cz + (R - ww) * math.sin(a)))
    return outer + inner[::-1]


def strip_plate(outer, inner, depth, M=None, y0=0.0):
    """Plaque en bande (croissant...) sans n-gone : outer/inner [(x,z)] de meme longueur,
    posee a y0 et epaisse de depth vers -Y, puis transformee par M."""
    bm = bmesh.new()
    V = lambda p, y: bm.verts.new((p[0], y, p[1]))
    yb, yf = y0, y0 - depth
    ob, of = [V(p, yb) for p in outer], [V(p, yf) for p in outer]
    ib, iff = [V(p, yb) for p in inner], [V(p, yf) for p in inner]
    n = len(outer)
    for i in range(n - 1):
        for f in ((of[i], of[i + 1], iff[i + 1], iff[i]), (ob[i], ib[i], ib[i + 1], ob[i + 1]),
                  (ob[i], ob[i + 1], of[i + 1], of[i]), (ib[i], iff[i], iff[i + 1], ib[i + 1])):
            bm.faces.new(f)
    bm.faces.new((ob[0], of[0], iff[0], ib[0]))
    bm.faces.new((ob[-1], ib[-1], iff[-1], of[-1]))
    _fin(bm)
    return xf(bm, M) if M is not None else bm


def crescent2(R, w, cx, cz, a0=150, a1=390, n=20):
    outer, inner = [], []
    for i in range(n + 1):
        t = i / n
        a = math.radians(a0 + (a1 - a0) * t)
        ww = w * math.sin(math.pi * t) ** 0.8 + 0.01
        outer.append((cx + R * math.cos(a), cz + R * math.sin(a)))
        inner.append((cx + (R - ww) * math.cos(a), cz + (R - ww) * math.sin(a)))
    return outer, inner


def ellipse2d(cx, cz, rx, rz, rot=0.0, n=12):
    r = math.radians(rot)
    return [(cx + rx * math.cos(2 * math.pi * i / n) * math.cos(r) - rz * math.sin(2 * math.pi * i / n) * math.sin(r),
             cz + rx * math.cos(2 * math.pi * i / n) * math.sin(r) + rz * math.sin(2 * math.pi * i / n) * math.cos(r))
            for i in range(n)]


def lapin(cx, cz, k):
    """Silhouette de lapin bondissant (vers +X) en pieces convexes."""
    parts = [(-0.1, 0.03, 0.5, 0.2, 5, 16), (0.52, 0.2, 0.17, 0.13, -10, 12),
             (0.36, 0.45, 0.2, 0.05, 125, 10), (0.26, 0.42, 0.19, 0.045, 138, 10),
             (0.62, -0.1, 0.28, 0.05, -18, 10), (-0.62, -0.17, 0.32, 0.06, 22, 10),
             (-0.6, 0.12, 0.07, 0.07, 0, 8)]
    return [[(cx + k * x, cz + k * z) for x, z in ellipse2d(px, pz, rx, rz, rot, n)]
            for px, pz, rx, rz, rot, n in parts]


def lam_rows(A, part, style, rr, s0, s1, z_top, nrows, h, off0=0.04, dstep=0.035, flare=0.07,
             thick=0.035, ext=0.07, trim="Or", corners=True, closed=False, step=0.3):
    """Rangees lamellaires superposees (chaque rangee recouvre le haut de la suivante)."""
    zb = z_top
    ob = off0
    for i in range(nrows):
        zt = z_top - i * h
        zb = zt - h
        ot = off0 + i * dstep
        ob = ot + flare
        A.add(part, style, rr_band(rr, s0, s1, zb, zt + ext, thick, ot - flare * ext / h, ob,
                                   closed=closed, step=step))
        if corners and not closed:
            ch = 0.1
            for (a, b) in ((s0 - 0.012, s0 + 0.1), (s1 - 0.1, s1 + 0.012)):
                A.add(part, trim, rr_band(rr, a, b, zb - 0.012, zb + ch, thick + 0.03,
                                          ob - flare * ch / h - 0.008, ob - 0.008, step=step))
    if trim:
        th = 0.055
        A.add(part, trim, rr_band(rr, s0, s1, zb - 0.012, zb + th, thick + 0.018,
                                  ob - flare * th / h - 0.006, ob - 0.006, closed=closed, step=step))


def rope_bow(A, part, c, scale=1.0, tail=0.3, style="Corde", cap="Or"):
    """Noeud papillon de corde (face avant) avec deux glands pendants."""
    cx, cy, cz = c
    k = scale
    A.add(part, style, ellipsoid((cx, cy - 0.01, cz), (0.08 * k, 0.06 * k, 0.075 * k), 12, 6))
    for s in (-1, 1):
        lp = []
        for i in range(14):
            a = 2 * math.pi * i / 14
            u, v = 0.13 * k * (1 + math.cos(a)), 0.075 * k * math.sin(a)
            # boucle inclinee vers le haut
            ang = math.radians(18)
            x = u * math.cos(ang) - v * math.sin(ang)
            z = u * math.sin(ang) + v * math.cos(ang)
            lp.append((cx + s * (x + 0.03 * k), cy, cz + z))
        A.add(part, style, tube(lp, 0.034 * k, 5, closed=True, ref=(0, 1, 0)))
        # queue + gland
        p0 = Vector((cx + s * 0.03 * k, cy - 0.01, cz - 0.03 * k))
        p1 = Vector((cx + s * 0.09 * k, cy - 0.025, cz - tail * 0.55))
        p2 = Vector((cx + s * 0.1 * k, cy - 0.03, cz - tail))
        A.add(part, style, tube([p0, p1, p2], 0.028 * k, 6))
        A.add(part, cap, cylinder(p2 + Vector((0, 0, 0.02)), p2 - Vector((0, 0, 0.05 * k)),
                                  0.045 * k, 0.045 * k, 8))
        A.add(part, style, cylinder(p2 - Vector((0, 0, 0.05 * k)), p2 - Vector((0, 0, 0.22 * k)),
                                    0.04 * k, 0.075 * k, 8))


def fleur(A, part, style, base, normal, up, size=1.0, angles=(-70, -35, 0, 35, 70)):
    """Motif de feuilles en eventail (creme) pose a plat sur une face."""
    nrm = Vector(normal).normalized()
    upv = Vector(up).normalized()
    side = upv.cross(nrm).normalized()
    for a in angles:
        r = math.radians(a)
        d = upv * math.cos(r) + side * math.sin(r)
        L = size * (0.26 if a == 0 else 0.22 if abs(a) < 50 else 0.17)
        A.add(part, style, leaf(Vector(base) + nrm * 0.012, d, nrm, L, L * 0.42, 0.022, 0.0, 6,
                                shape=0.75))


RABBIT = [(-0.95, 0.0), (-0.7, 0.2), (-0.2, 0.28), (0.25, 0.3), (0.0, 0.6), (0.1, 0.62),
          (0.42, 0.38), (0.62, 0.32), (0.78, 0.18), (0.7, 0.1), (0.5, 0.08), (0.85, -0.12),
          (1.0, -0.14), (0.95, -0.2), (0.45, -0.15), (0.15, -0.05), (-0.25, -0.1), (-0.6, -0.25),
          (-0.95, -0.3), (-0.9, -0.18), (-0.6, -0.1)]


# ====================================================================== armure
def build(A):
    # ------------------------------------------------------------------ matieres
    def wpos(S):
        g = S.new('ShaderNodeNewGeometry')
        return S.sep(g.outputs['Position'])

    def grain(S, col, scale=9.0, lo=0.9, hi=1.07):
        return S.mul(col, S.gray(S.mrange(S.noise(scale, 4.0, 0.6), 0.3, 0.7, lo, hi)))

    def nuages(S, base, cloud, line, scale=2.4, seuil=0.6):
        v = S.scale_vec(S.co(), (1.0, 1.0, 2.0))
        n = S.noise(scale, 0.6, 0.4, vec=v)
        m = S.step(n, seuil, 0.012)
        d = S.math('ABSOLUTE', S.math('SUBTRACT', n, seuil))
        contour = S.mrange(d, 0.007, 0.014, 1.0, 0.0)
        d2 = S.math('ABSOLUTE', S.math('SUBTRACT', n, seuil + 0.055))
        contour2 = S.mrange(d2, 0.004, 0.009, 0.8, 0.0)
        vo = S.voronoi(scale * 2.2, 'F1', 'Distance', vec=v)
        spir = S.mrange(S.math('ABSOLUTE', S.math('SUBTRACT', vo, 0.16)), 0.018, 0.035, 1.0, 0.0)
        spir = S.math('MULTIPLY', spir, S.step(n, seuil + 0.035, 0.01))
        cl = S.mix(S.mrange(n, seuil, seuil + 0.1), cloud, "#e6d8f7")
        col = S.mix(m, base, cl)
        col = S.mix(contour, col, line)
        col = S.mix(S.math('MULTIPLY', contour2, m), col, line)
        col = S.mix(spir, col, line)
        return col

    def marine(S):
        return grain(S, S.painted("#2d2a62", "#3d3a80", "#1d1b45", 3.0, 0.45), 18, 0.92, 1.05)

    def marine_nuage(S):
        return nuages(S, marine(S), "#a68ad8", "#5a44a0", 2.0, 0.61)

    def violet_nuage(S):
        base = S.painted("#6b4fb0", "#7d62c2", "#56409a", 2.5, 0.45)
        return nuages(S, base, "#c9b0ee", "#4d388e", 2.4, 0.585)

    def lamelle(per, off):
        def f(S):
            x, y, z = wpos(S)
            fz = S.math('FRACT', S.math('DIVIDE', S.math('SUBTRACT', z, off), per))
            col = S.ramp(fz, [(0.0, "#dba6e6"), (0.35, "#b085dc"), (0.75, "#7553b8"),
                              (0.93, "#563c98"), (1.0, "#3e2a74")])
            h = S.math('FRACT', S.math('DIVIDE', S.math('ADD', x, y), 0.21))
            sl = S.mrange(S.math('ABSOLUTE', S.math('SUBTRACT', h, 0.5)), 0.43, 0.48, 0.0, 0.75)
            col = S.mix(sl, col, "#33235f")
            return grain(S, col, 7.0, 0.9, 1.06)
        return f

    def creme(S):
        return grain(S, S.painted("#eee5cf", "#fbf6ea", "#cfc09c", 3.5, 0.5), 14, 0.94, 1.04)

    def ors(S):
        n = S.noise(5.0, 3.0, 0.6, vec=S.scale_vec(S.co(), (1.0, 1.0, 3.0)))
        return S.ramp(n, [(0.28, "#a06a1c"), (0.45, "#d29f3e"), (0.6, "#ecc463"), (0.72, "#f8e3a0")])

    def lune(S):
        return grain(S, S.painted("#ecc865", "#f7dd8c", "#c99d3c", 2.5, 0.45), 6, 0.93, 1.05)

    def corde(S):
        w = S.wave(9.0, 'BANDS', 'DIAGONAL', 1.5, 1.0)
        c = S.ramp(w, [(0.0, "#4d1030"), (0.45, "#862858"), (0.8, "#a8406f"), (1.0, "#c0598a")])
        return grain(S, c, 25, 0.9, 1.05)

    def masque(S):
        return grain(S, S.painted("#221f48", "#322f66", "#13122c", 5, 0.5), 20, 0.92, 1.04)

    A.style("Marine", marine, edge=0.35, ao=0.55)
    A.style("MarineNuage", marine_nuage, edge=0.35, ao=0.5)
    A.style("Nuage", violet_nuage, edge=0.5, ao=0.45)
    A.style("Lam20", lamelle(0.2, 0.02), edge=0.45, ao=0.55)
    A.style("Lam25", lamelle(0.25, 0.125), edge=0.45, ao=0.55)
    A.style("Creme", creme, edge=0.55)
    A.style("Or", ors, edge=0.85, ao=0.35, edge_col="#fff4c4")
    A.style("Lune", lune, edge=0.4, ao=0.3)
    A.style("Corde", corde, edge=0.25, ao=0.5, light=0.4)
    A.style("Masque", masque, edge=0.3, ao=0.4)

    # ================================================================== CASQUE (kabuto)
    A.add("Head", "Marine", box((-0.63, -0.63, 3.92), (0.63, 0.63, 4.75), bevel=0.1))
    # bol
    A.add("Head", "Nuage", ellipsoid((0, 0, 4.64), (0.75, 0.75, 0.66), segs=24, rings=8, half=True))
    # bandeau creme + jonc d'or
    circ = RR(0, 0, 0.74, 0.74, 0.74)
    A.add("Head", "Creme", rr_band(circ, 0, 0, 4.6, 4.82, 0.05, -0.01, closed=True))
    A.add("Head", "Or", rr_band(circ, 0, 0, 4.56, 4.63, 0.08, -0.01, closed=True))
    A.add("Head", "Or", rr_band(circ, 0, 0, 4.8, 4.85, 0.06, -0.01, closed=True))
    # cotes du bol (meridiens creme)
    for phi in range(0, 360, 60):
        f = math.radians(phi)
        pts = []
        for k in range(7):
            e = math.radians(18 + 70 * k / 6)
            pts.append((0.765 * math.cos(e) * math.cos(f), 0.765 * math.cos(e) * math.sin(f),
                        4.64 + 0.675 * math.sin(e)))
        A.add("Head", "Creme", tube(pts, 0.034, 4, ref=(math.cos(f), math.sin(f), 0), aspect=(1.0, 0.45)))
    A.add("Head", "Or", cylinder((0, 0, 5.24), (0, 0, 5.36), 0.13, 0.09, 12))
    A.add("Head", "Or", ellipsoid((0, 0, 5.36), (0.07, 0.07, 0.05), 10, 5))
    # visiere (mabizashi)
    brim = [(-0.55, 4.68), (-0.55, 4.57), (-0.9, 4.44), (-0.93, 4.5)]
    A.add("Head", "Creme", prism(brim, 1.26, origin=(-0.63, 0, 0), u=(0, 1, 0), v=(0, 0, 1)))
    A.add("Head", "Or", cylinder((-0.65, -0.915, 4.47), (0.65, -0.915, 4.47), 0.035, 0.035, 8))
    # croissant de lune (maedate)
    co, ci = crescent2(0.5, 0.12, 0.0, 5.17, 150, 390, 24)
    A.add("Head", "Or", strip_plate(co, ci, 0.06, about((0, -0.79, 4.66), Rx(-12)), y0=-0.76))
    A.add("Head", "Or", ellipsoid((0, -0.78, 4.68), (0.09, 0.06, 0.07), 10, 5))
    # oreilles de lapin
    ear = [(-0.15, 0.0), (0.15, 0.0), (0.22, 0.85), (0.02, 1.48), (-0.21, 0.88)]
    for s in (-1, 1):
        M = T((s * 0.3, 0.06, 5.06)) @ Ry(s * 14) @ Rx(-8)
        pts = ear if s > 0 else [(-x, z) for x, z in ear]
        A.add("Head", "Creme", xf(prism(pts, 0.09, origin=(0, 0.045, 0), bevel=0.02), M))
        A.add("Head", "Nuage", xf(prism(inset2d(pts, 0.065), 0.12, origin=(0, 0.06, 0)), M))
    # masque (menpo)
    face = [(-0.5, 4.47), (0.5, 4.47), (0.5, 4.12), (0.22, 3.93), (-0.22, 3.93), (-0.5, 4.12)]
    A.add("Head", "Or", front_plate(inset2d(face, -0.045), -0.62, 0.05, 0.015))
    A.add("Head", "Masque", front_plate(face, -0.66, 0.05, 0.015))
    for x in (-0.19, 0.19):
        A.add("Head", "Or", box((x - 0.028, -0.735, 3.99), (x + 0.028, -0.69, 4.44), bevel=0.012))
    A.add("Head", "Or", box((-0.47, -0.735, 4.4), (0.47, -0.69, 4.45), bevel=0.012))
    # couvre-nuque lamellaire (shikoro), ouvert devant
    nuque = RR(0, 0.04, 0.7, 0.7, 0.7)
    s0 = 0.7 * math.radians(48)
    lam_rows(A, "Head", "Lam20", nuque, s0, nuque.P - s0, 4.62, 3, 0.2, off0=0.03, dstep=0.04,
             flare=0.085, thick=0.035, step=0.15)
    # fukigaeshi : plaques carrees a fleur d'or
    for s in (-1, 1):
        M = facing((s * 0.66, -0.5, 4.5), (s * 0.75, -0.65, 0.0))
        sq = [(-0.2, -0.17), (0.2, -0.17), (0.2, 0.19), (-0.2, 0.19)]
        A.add("Head", "Or", local_plate(sq, 0.05, M, 0.015))
        A.add("Head", "Creme", local_plate(inset2d(sq, 0.035), 0.06, M, 0.015))
        A.add("Head", "Masque", local_plate(inset2d(sq, 0.075), 0.07, M, 0.01))
        for k in range(5):
            ang = 90 + 72 * k
            px, py = 0.055 * math.cos(math.radians(ang)), 0.01 + 0.055 * math.sin(math.radians(ang))
            A.add("Head", "Or", local_plate(ellipse2d(px, py, 0.05, 0.035, ang, 8), 0.085, M))
        A.add("Head", "Creme", local_plate(regular(8, 0.028, center=(0, 0.01)), 0.095, M))

    # ================================================================== TORSE
    A.add("Torso", "Marine", limb_box("Torso", 0.03, bevel=0.05))
    plast = [(-0.88, 2.86), (0.88, 2.86), (0.88, 3.68), (0.68, 3.95), (-0.68, 3.95), (-0.88, 3.68)]
    A.add("Torso", "Or", front_plate(plast, -0.53, 0.04, 0.015))
    A.add("Torso", "MarineNuage", front_plate(inset2d(plast, 0.065), -0.565, 0.035, 0.012))
    A.add("Torso", "Or", back_plate(plast, 0.53, 0.04, 0.015))
    A.add("Torso", "MarineNuage", back_plate(inset2d(plast, 0.065), 0.565, 0.035, 0.012))
    # coins d'or
    for x in (-0.78, 0.78):
        A.add("Torso", "Or", box((x - 0.07, -0.615, 2.9), (x + 0.07, -0.585, 2.99), bevel=0.01))
    # disque lunaire + lapin
    A.add("Torso", "Or", front_plate(regular(32, 0.33, center=(0.0, 3.24)), -0.6, 0.02, 0.0))
    A.add("Torso", "Lune", front_plate(regular(32, 0.3, center=(0.0, 3.24)), -0.615, 0.02, 0.0))
    for i, pc in enumerate(lapin(0.04, 3.2, 0.4)):
        A.add("Torso", "Creme", front_plate(pc, -0.632, 0.02 + 0.002 * i, 0.0))
    # flancs lamellaires du ventre
    tor = RR(0, 0, 1.0, 0.5, 0.1)
    A.add("Torso", "Lam25", rr_band(tor, 0, 0, 2.62, 2.88, 0.035, 0.035, 0.05, closed=True))
    # corde de cou + noeud
    A.add("Torso", "Corde", tube(RR(0, 0.02, 0.6, 0.48, 0.3).path(4.03, 0.0, 0.25), 0.062, 6,
                                 closed=True))
    for s in (-1, 1):
        A.add("Torso", "Corde", tube([(s * 0.32, -0.47, 4.02), (s * 0.18, -0.6, 3.93),
                                      (s * 0.04, -0.66, 3.84)], 0.05, 6))
    rope_bow(A, "Torso", (0, -0.67, 3.84), 0.85, 0.12)
    # corde de ceinture + noeud
    A.add("Torso", "Corde", tube(RR(0, 0, 1.08, 0.58, 0.14).path(2.66, 0.0, 0.3), 0.085, 7,
                                 closed=True))
    A.add("Torso", "Corde", tube(RR(0, 0, 1.07, 0.57, 0.14).path(2.53, 0.0, 0.3), 0.06, 6,
                                 closed=True))
    rope_bow(A, "Torso", (0, -0.71, 2.62), 1.35, 0.42)
    # kusazuri : panneaux lamellaires
    a, q, b = tor.a, tor.q, tor.b
    side_s = a + q + b
    panels = [(-side_s, -0.33), (0.33, side_s), (side_s + 0.05, tor.P / 2 - 0.03),
              (tor.P / 2 + 0.03, tor.P - side_s - 0.05)]
    for s0, s1 in panels:
        lam_rows(A, "Torso", "Lam25", tor, s0, s1, 2.625, 4, 0.25, off0=0.05, dstep=0.035,
                 flare=0.07, thick=0.035)
    # panneau central creme / nuages
    A.add("Torso", "Creme", rr_band(tor, -0.3, 0.3, 1.6, 2.6, 0.05, 0.07, 0.2))
    A.add("Torso", "Nuage", rr_band(tor, -0.235, 0.235, 1.7, 2.5, 0.02, 0.135, 0.237))
    for (u0, u1) in ((-0.31, -0.21), (0.21, 0.31)):
        A.add("Torso", "Or", rr_band(tor, u0, u1, 1.59, 1.69, 0.07, 0.187, 0.198))

    # ================================================================== BRAS GAUCHE
    A.add("LeftArm", "Marine", limb_box("LeftArm", 0.03, bevel=0.05))
    # kanmuri-ita (plaque haute du sode)
    A.add("LeftArm", "Creme", box((0.9, -0.66, 3.88), (2.2, 0.66, 4.17), bevel=0.04))
    A.add("LeftArm", "Nuage", box((1.0, -0.56, 4.15), (2.1, 0.56, 4.195), bevel=0.015))
    A.add("LeftArm", "Nuage", front_plate([(1.0, 3.93), (2.1, 3.93), (2.1, 4.12), (1.0, 4.12)],
                                          -0.655, 0.025, 0.008))
    A.add("LeftArm", "Nuage", back_plate([(1.0, 3.93), (2.1, 3.93), (2.1, 4.12), (1.0, 4.12)],
                                         0.655, 0.025, 0.008))
    A.add("LeftArm", "Nuage", side_plate([(-0.56, 3.93), (0.56, 3.93), (0.56, 4.12), (-0.56, 4.12)],
                                         2.19, 0.025, 0.008))
    co, ci = crescent2(0.075, 0.035, 1.55, 4.025, 100, 330, 14)
    A.add("LeftArm", "Or", strip_plate(co, ci, 0.025, y0=-0.67))
    co, ci = crescent2(0.075, 0.035, 0.0, 4.025, 100, 330, 14)
    A.add("LeftArm", "Or", strip_plate(co, ci, 0.025, T((2.205, 0, 0)) @ Rz(90)))
    for y in (-0.66, 0.66):
        for x in (0.92, 2.18):
            A.add("LeftArm", "Or", box((x - 0.05, y - 0.05, 3.86), (x + 0.05, y + 0.05, 3.96), bevel=0.012))
    # sode : rangees lamellaires
    arm = RR(1.5, 0, 0.5, 0.5, 0.1)
    lam_rows(A, "LeftArm", "Lam25", arm, -0.42, arm.P / 2 + 0.42, 3.875, 3, 0.25, off0=0.06,
             dstep=0.035, flare=0.07, thick=0.035)
    # avant-bras (kote) : panneau marine encadre d'or
    A.add("LeftArm", "Marine", rr_band(arm, 0, 0, 2.22, 3.1, 0.04, 0.06, closed=True))
    A.add("LeftArm", "Or", rr_band(arm, 0, 0, 3.04, 3.11, 0.06, 0.06, closed=True))
    A.add("LeftArm", "Or", rr_band(arm, 0, 0, 2.17, 2.25, 0.06, 0.06, closed=True))
    A.add("LeftArm", "Or", rr_band(arm, 0, 0, 2.0, 2.06, 0.05, 0.05, closed=True))
    fleur(A, "LeftArm", "Creme", (2.1, 0.0, 2.33), (1, 0, 0), (0, 0, 1), 1.0)
    fleur(A, "LeftArm", "Creme", (1.5, -0.6, 2.33), (0, -1, 0), (0, 0, 1), 1.0)
    fleur(A, "LeftArm", "Creme", (1.5, 0.6, 2.33), (0, 1, 0), (0, 0, 1), 1.0)
    # corde de bras + noeud
    A.add("LeftArm", "Corde", tube(RR(1.5, 0, 0.6, 0.6, 0.12).path(2.82, 0.0, 0.25), 0.045, 6,
                                   closed=True))
    A.add("LeftArm", "Corde", ring((2.19, 0.0, 2.82), 0.085, 0.085, 0.035, 'YZ', 14, 6))

    # ================================================================== JAMBE GAUCHE
    A.add("LeftLeg", "Marine", limb_box("LeftLeg", 0.03, bevel=0.05, inner_pad=0.0))
    # cuisse : bande violette aux nuages, bord en V, joncs d'or
    r1 = leg_rr(0.05, 0.05)
    cv = chev(r1, 1.2, 1.62, 0.13)
    A.add("LeftLeg", "Nuage", rr_band(r1, 0, 0, 1.2, 1.62, 0.05, zfn=cv, closed=True, step=0.25))
    rt = leg_rr(0.05, 0.065)
    A.add("LeftLeg", "Or", rr_band(rt, 0, 0, 1.6, 1.67, 0.065, closed=True))
    cvt = chev(rt, 1.17, 1.24, 0.13, where="shift")
    A.add("LeftLeg", "Or", rr_band(rt, 0, 0, 1.17, 1.24, 0.065, zfn=cvt, closed=True, step=0.25))
    # tibia : marine, chevron d'or, fleur creme
    r2 = leg_rr(0.04, 0.04)
    A.add("LeftLeg", "Marine", rr_band(r2, 0, 0, 0.42, 1.2, 0.04, closed=True))
    rt2 = leg_rr(0.04, 0.06)
    A.add("LeftLeg", "Or", rr_band(rt2, 0, 0, 0.86, 0.93, 0.06, zfn=chev(rt2, 0.86, 0.93, 0.12,
                                                                     where="shift"),
                                   closed=True, step=0.25))
    fleur(A, "LeftLeg", "Creme", (0.52, -0.585, 0.47), (0, -1, 0), (0, 0, 1), 1.05)
    fleur(A, "LeftLeg", "Creme", (1.085, 0.0, 0.47), (1, 0, 0), (0, 0, 1), 1.0)
    # cheville + pied
    r3 = leg_rr(0.08, 0.05)
    A.add("LeftLeg", "Creme", rr_band(r3, 0, 0, 0.27, 0.41, 0.05, closed=True))
    rt3 = leg_rr(0.08, 0.065)
    A.add("LeftLeg", "Or", rr_band(rt3, 0, 0, 0.395, 0.445, 0.065, closed=True))
    A.add("LeftLeg", "Or", rr_band(rt3, 0, 0, 0.24, 0.285, 0.065, closed=True))
    r4 = leg_rr(0.07, 0.05)
    A.add("LeftLeg", "Marine", rr_band(r4, 0, 0, 0.0, 0.25, 0.05, closed=True))
    r5 = leg_rr(0.09, 0.045)
    A.add("LeftLeg", "Or", rr_band(r5, 0, 0, 0.0, 0.05, 0.045, closed=True))

    A.mirror()
