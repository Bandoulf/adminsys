"""Armure Chevalier de la Rose : salade blanc nacre a visiere fendue et grand panache magenta,
filigrane de ronces en or rose, roses sur les epaules et le plastron, jupe de petales roses."""
import math
import random
import bmesh
from mathutils import Vector
from armure_lib import (box, limb_box, limb_band, front_plate, back_plate, side_plate, prism, inset2d,
                        diamond, gem, leaf, tube, ellipsoid, cylinder, catmull, frame, xf, Rx, Ry, T)

NOM = "Rose"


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
    """zfn pour rr_band : milieu de chaque face abaisse (point=down, V) ou releve (up).
    where = bottom (bord bas) | top (bord haut) | shift (toute la bande)."""
    def f(p, n, s):
        q = p - rr.c
        if abs(n.y) > 0.999:
            face, t = ("front" if n.y < 0 else "back"), q.x / max(rr.a, 1e-6)
        elif abs(n.x) > 0.999:
            face, t = ("px" if n.x > 0 else "nx"), q.y / max(rr.b, 1e-6)
        else:
            face, t = None, 1.0
        k = depth * (1 - min(abs(t), 1.0)) if face in faces else 0.0
        dz = -k if point == "down" else k
        zb, zt = z0, z1
        if where in ("bottom", "shift"):
            zb += dz
        if where in ("top", "shift"):
            zt += dz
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


def vine(A, part, style, pts, outn, r=0.022, thorn=0.12, tl=0.065, leaf_every=0, leaf_style=None,
         sub=3):
    """Ronce : tube effile le long d'une courbe, epines alternees, feuilles optionnelles.
    outn : normale de la surface (vecteur ou fonction p -> vecteur)."""
    on = outn if callable(outn) else (lambda p, v=Vector(outn).normalized(): v)
    P, _ = catmull(pts, [0.0] * len(pts), sub=sub)
    n = len(P)
    radii = [r * (1.0 - 0.45 * i / (n - 1)) for i in range(n)]
    A.add(part, style, tube(P, radii, 5, ref=tuple(on(P[0]))))
    acc, nxt, sgn, k = 0.0, thorn * 0.6, 1, 0
    for i in range(1, n - 1):
        seg = P[i] - P[i - 1]
        acc += seg.length
        if acc >= nxt:
            t = seg.normalized()
            o = on(P[i])
            side = t.cross(o).normalized()
            k += 1
            if leaf_every and k % leaf_every == 0:
                d = (side * sgn + t * 0.5).normalized()
                A.add(part, leaf_style or style, leaf(P[i] + o * 0.005, d, o, 0.15, 0.075, 0.02, -0.05, 5,
                                                      shape=0.7))
            else:
                d = (side * sgn + t * 0.6 + o * 0.35).normalized()
                A.add(part, style, cylinder(P[i], P[i] + d * tl, radii[i] * 0.95, 0.0, 4))
            sgn = -sgn
            nxt += thorn


def rose_fleur(A, part, c, axis, k=1.0, petal="Fleur", sepal="RoseOr", seed=0):
    """Rose en couches de petales recourbes autour de l'axe."""
    rnd = random.Random(seed)
    ax = Vector(axis).normalized()
    u = ax.cross(Vector((0, 0, 1))) if abs(ax.z) < 0.9 else ax.cross(Vector((1, 0, 0)))
    u.normalize()
    w = ax.cross(u)
    M = frame(Vector(c), u, w)
    Z = Vector((0, 0, 1))
    A.add(part, petal, xf(ellipsoid((0, 0, 0.04 * k), (0.06 * k, 0.06 * k, 0.085 * k), 10, 6), M))
    layers = [(3, 0.025, 12, 0.13, 0.13, 0.0, 0.25), (4, 0.05, 32, 0.16, 0.17, -0.015, 0.1),
              (5, 0.075, 55, 0.18, 0.2, -0.03, -0.08), (6, 0.095, 75, 0.17, 0.2, -0.05, -0.15)]
    for L, (npet, rad, opn, ln, wd, bz, bend) in enumerate(layers):
        for i in range(npet):
            a = 2 * math.pi * i / npet + L * 0.55 + rnd.uniform(-0.15, 0.15)
            radial = Vector((math.cos(a), math.sin(a), 0))
            tang = Vector((-math.sin(a), math.cos(a), 0))
            o = math.radians(opn + rnd.uniform(-6, 6))
            d = radial * math.sin(o) + Z * math.cos(o)
            nrm = tang.cross(d).normalized()
            base = radial * rad * k + Z * bz * k
            A.add(part, petal, xf(leaf(base, d, nrm, ln * k, wd * k, 0.022 * k, bend, 4,
                                       curl=0.3, shape=0.45), M))
    for i in range(5):
        a = 2 * math.pi * i / 5 + 0.3
        radial = Vector((math.cos(a), math.sin(a), 0))
        tang = Vector((-math.sin(a), math.cos(a), 0))
        d = (radial + Z * -0.15).normalized()
        nrm = tang.cross(d).normalized()
        A.add(part, sepal, xf(leaf(radial * 0.07 * k - Z * 0.06 * k, d, nrm, 0.2 * k, 0.09 * k,
                                   0.02 * k, -0.1, 5, shape=0.7), M))


def petal_pts(w, L, n=7, up=False):
    right, left = [], []
    for i in range(n + 1):
        u = i / n
        hw = w / 2 * max(1 - u ** 1.8, 0.0) ** 0.75
        y = u * L if up else -u * L
        right.append((hw, y))
        left.append((-hw, y))
    pts = right + left[::-1][1:-1]
    if up:
        pts = pts[::-1]
    return pts


def skirt_petal(A, rr, s, z_top, w, L, off, tilt, style, rim="RoseOr"):
    p, n = rr.ev(s)
    n3 = Vector((n.x, n.y, 0.0))
    Z = Vector((0, 0, 1))
    o = Vector((p.x + n.x * off, p.y + n.y * off, z_top))
    M = frame(o, Z.cross(n3), Z - n3 * tilt)
    pts = petal_pts(w, L, 5)
    A.add("Torso", rim, local_plate(inset2d(pts, -0.035), 0.035, M, 0.0))
    A.add("Torso", style, local_plate(pts, 0.035, M, 0.012, z0=0.02))


# ====================================================================== armure
def build(A):
    # ------------------------------------------------------------------ matieres
    def wpos(S):
        g = S.new('ShaderNodeNewGeometry')
        return S.sep(g.outputs['Position'])

    def grain(S, col, scale=9.0, lo=0.9, hi=1.07):
        return S.mul(col, S.gray(S.mrange(S.noise(scale, 4.0, 0.6), 0.3, 0.7, lo, hi)))

    def perle(S):
        n = S.noise(2.2, 3.0, 0.55)
        c = S.ramp(n, [(0.3, "#eadfe5"), (0.48, "#f5eef2"), (0.62, "#fcf9fb"), (0.75, "#ffffff")])
        iri = S.noise(1.3, 2.0, 0.5, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.6)))
        tint = S.mix(S.mrange(iri, 0.35, 0.65), "#f7dfe9", "#e6e4f6")
        c = S.mix(0.35, c, S.mul(c, tint))
        swirl = S.wave(2.2, 'RINGS', 'SPHERICAL', 4.0, 2.0)
        c = S.mix(S.mrange(swirl, 0.0, 1.0, 0.0, 0.12), c, "#ffffff")
        return grain(S, c, 22, 0.975, 1.02)

    def roseor(S):
        n = S.noise(5.0, 3.0, 0.6, vec=S.scale_vec(S.co(), (1.0, 1.0, 3.0)))
        return S.ramp(n, [(0.28, "#9c5640"), (0.45, "#cf8a6c"), (0.6, "#e9b293"), (0.72, "#fbdcc8")])

    def panneau(S):
        return grain(S, S.painted("#d9658c", "#ee93b1", "#b44570", 2.8, 0.5), 14, 0.93, 1.05)

    def fonce(S):
        return grain(S, S.painted("#b8406b", "#cf5c86", "#8e2a50", 3.0, 0.5), 14, 0.93, 1.05)

    def petale(top, bot):
        def f(S):
            x, y, z = wpos(S)
            g = S.mrange(z, 1.55, 2.55)
            c = S.ramp(g, [(0.0, bot), (1.0, top)])
            c = S.painted(c, "#f6a9c4", "#a83463", 3.0, 0.18)
            vein = S.wave(14.0, 'BANDS', 'Z', 2.0, 1.0, vec=S.scale_vec(S.co(), (1.0, 1.0, 0.15)))
            return S.mul(c, S.gray(S.mrange(vein, 0.0, 1.0, 0.93, 1.04)))
        return f

    def fleur(S):
        n = S.noise(9.0, 3.0, 0.6)
        c = S.ramp(n, [(0.3, "#8f1240"), (0.47, "#c42a5e"), (0.6, "#e0517f"), (0.72, "#f28aa9")])
        return c

    def plume(S):
        n = S.noise(3.0, 2.0, 0.5)
        c = S.ramp(n, [(0.3, "#8a0d3c"), (0.48, "#b8164f"), (0.62, "#d72a66"), (0.75, "#ec5a8b")])
        st = S.noise(45.0, 2.0, 0.5, vec=S.scale_vec(S.co(), (1.0, 0.3, 1.0)))
        return S.mul(c, S.gray(S.mrange(st, 0.3, 0.7, 0.85, 1.1)))

    def sombre(S):
        return S.painted("#2a1822", "#3d2431", "#160b12", 6, 0.5)

    A.style("Perle", perle, edge=0.45, ao=0.45, light=0.3)
    A.style("RoseOr", roseor, edge=0.85, ao=0.35, edge_col="#fff0e6")
    A.style("Panneau", panneau, edge=0.4, ao=0.55)
    A.style("Fonce", fonce, edge=0.35, ao=0.55)
    A.style("Petale", petale("#c2426f", "#f08bb0"), edge=0.5, ao=0.5)
    A.style("PetaleFonce", petale("#a52c58", "#db6a93"), edge=0.45, ao=0.55)
    A.style("Fleur", fleur, edge=0.4, ao=0.7, light=0.4)
    A.style("Plume", plume, edge=0.25, ao=0.45, light=0.45)
    A.style("Sombre", sombre, edge=0.1, ao=0.3)
    A.glow("Gemme", "#ff4d8f", 3.0)

    Zv = Vector((0, 0, 1))

    # ================================================================== CASQUE (salade)
    A.add("Head", "Fonce", box((-0.62, -0.62, 3.92), (0.62, 0.62, 4.65), bevel=0.1))
    DC, DR = Vector((0, 0.04, 4.64)), Vector((0.72, 0.76, 0.7))
    A.add("Head", "Perle", ellipsoid(tuple(DC), tuple(DR), segs=28, rings=9, half=True))
    circ = RR(0, 0.04, 0.72, 0.76, 0.6)
    # queue evasee de la salade (cotes + nuque)
    side0 = circ.a + circ.q + 0.2
    tail = lambda p, n, s: (4.12 - 0.2 * min(max((p.y + 0.1) / 0.85, 0.0), 1.0), 4.64)
    A.add("Head", "Perle", rr_band(circ, side0, circ.P - side0, 0, 0, 0.06, -0.01, 0.13, zfn=tail,
                                   step=0.2))
    A.add("Head", "RoseOr", rr_band(circ, side0, circ.P - side0, 0, 0, 0.075, 0.115, 0.135,
                                    zfn=lambda p, n, s: (tail(p, n, s)[0] - 0.01, tail(p, n, s)[0] + 0.06),
                                    step=0.2))
    # rebord avant + bandeau
    A.add("Head", "RoseOr", rr_band(circ, 0, 0, 4.57, 4.69, 0.07, 0.0, closed=True))
    # visiere a fentes
    vis = RR(0, 0, 0.6, 0.6, 0.28)
    v0 = vis.a + vis.q + 0.45
    A.add("Head", "Perle", rr_band(vis, -v0, v0, 3.95, 4.47, 0.1, 0.03, step=0.25))
    A.add("Head", "RoseOr", rr_band(vis, -v0, v0, 4.44, 4.5, 0.12, 0.03, step=0.25))
    A.add("Head", "RoseOr", rr_band(vis, -v0, v0, 3.92, 3.98, 0.12, 0.03, step=0.25))
    A.add("Head", "Sombre", rr_band(vis, -v0, v0, 4.49, 4.58, 0.06, 0.03, step=0.25))
    for x in (-0.24, -0.08, 0.08, 0.24):
        A.add("Head", "Sombre", box((x - 0.035, -0.745, 4.06), (x + 0.035, -0.72, 4.34)))
    # rosaces de pivot
    for s in (-1, 1):
        A.add("Head", "RoseOr", cylinder((s * 0.66, -0.12, 4.4), (s * 0.79, -0.12, 4.4), 0.13, 0.12, 16))
        A.add("Head", "Gemme", gem((s * 0.79, -0.12, 4.4), 0.1, 0.1, 0.05, normal=(s, 0, 0)))
    # filigrane de ronces sur le bol
    def dome_pt(phi, e, sc=1.015):
        f, el = math.radians(phi), math.radians(e)
        return (DC.x + sc * DR.x * math.cos(el) * math.cos(f), DC.y + sc * DR.y * math.cos(el) * math.sin(f),
                DC.z + sc * DR.z * math.sin(el))

    def dome_n(p):
        q = Vector(p) - DC
        return Vector((q.x / DR.x ** 2, q.y / DR.y ** 2, q.z / DR.z ** 2)).normalized()
    for s in (-1, 1):
        pts = [dome_pt(-90 + s * a, e) for a, e in ((4, 18), (25, 30), (45, 24), (65, 34), (88, 30),
                                                     (110, 40), (130, 34))]
        vine(A, "Head", "RoseOr", pts, dome_n, 0.024, 0.12, 0.06, leaf_every=3)
    vine(A, "Head", "RoseOr", [dome_pt(-90, e) for e in (22, 45, 65, 82)] + [dome_pt(90, 70)],
         dome_n, 0.026, 0.13, 0.06)
    rose_fleur(A, "Head", dome_pt(-90, 20, 1.04), (0, -0.85, 0.5), 0.55, seed=3)
    # panache
    A.add("Head", "RoseOr", cylinder((0, 0.3, 5.18), (0.02, 0.38, 5.42), 0.08, 0.06, 10))
    A.add("Head", "RoseOr", ellipsoid((0.02, 0.38, 5.42), (0.08, 0.08, 0.05), 10, 5))
    spine, _ = catmull([(0.02, 0.38, 5.4), (0.1, 0.46, 5.8), (0.38, 0.56, 6.08), (0.75, 0.62, 6.06),
                        (1.02, 0.64, 5.78), (1.12, 0.62, 5.42), (1.04, 0.56, 5.1)], [0] * 7, sub=2)
    rnd = random.Random(7)
    ns = len(spine)
    core = [0.03 + 0.11 * math.sin(math.pi * min(i / (ns - 1) * 1.1, 1.0)) ** 0.7 for i in range(ns)]
    A.add("Head", "Plume", tube(spine, core, 8))
    for i in range(1, ns - 1):
        p = spine[i]
        t = (spine[i + 1] - p).normalized()
        side = t.cross(Vector((0, 1, 0))).normalized()
        u = i / (ns - 1)
        Lb = 0.3 + 0.32 * math.sin(math.pi * min(u * 1.1, 1.0)) ** 0.6
        for j in (-1, 0, 1):
            for yy in (-1, 1):
                d = (t * 1.0 + side * (0.45 * j + rnd.uniform(-0.12, 0.12)) - Zv * (0.15 + 0.35 * u)
                     + Vector((0, 0.25 * yy, 0))).normalized()
                nrm = d.cross(side).normalized()
                if nrm.y * yy < 0:
                    nrm = -nrm
                off = Vector((rnd.uniform(-0.03, 0.03), 0.05 * yy, rnd.uniform(-0.03, 0.03)))
                A.add("Head", "Plume", leaf(p + off, d, nrm, Lb * rnd.uniform(0.85, 1.15), 0.17, 0.03,
                                            0.45, 5, curl=0.3, shape=0.75))

    # ================================================================== TORSE
    A.add("Torso", "Panneau", limb_box("Torso", 0.03, bevel=0.05))
    plast = [(-0.6, 3.95), (0.6, 3.95), (0.76, 3.55), (0.64, 3.0), (0.52, 2.7), (-0.52, 2.7),
             (-0.64, 3.0), (-0.76, 3.55)]
    A.add("Torso", "RoseOr", front_plate(inset2d(plast, -0.045), -0.53, 0.04, 0.015))
    A.add("Torso", "Perle", front_plate(plast, -0.565, 0.05, 0.03))
    A.add("Torso", "RoseOr", back_plate(inset2d(plast, -0.045), 0.53, 0.04, 0.015))
    A.add("Torso", "Perle", back_plate(plast, 0.565, 0.05, 0.03))
    # gorgerin
    col = RR(0, 0, 0.78, 0.5, 0.22)
    A.add("Torso", "Perle", rr_band(col, 0, 0, 3.86, 4.12, 0.06, 0.04, 0.08,
                                    zfn=chev(col, 3.86, 4.12, 0.2, faces=("front",)), closed=True,
                                    step=0.25))
    A.add("Torso", "RoseOr", rr_band(col, 0, 0, 4.1, 4.15, 0.075, 0.035, closed=True))
    A.add("Torso", "RoseOr", rr_band(col, 0, 0, 3.84, 3.9, 0.075, 0.075, 0.085,
                                     zfn=chev(col, 3.84, 3.9, 0.2, where="shift", faces=("front",)),
                                     closed=True, step=0.25))
    A.add("Torso", "RoseOr", front_plate(diamond(0.2, 0.3, (0, 3.74)), -0.63, 0.03, 0.01))
    A.add("Torso", "Gemme", gem((0, -0.66, 3.74), 0.12, 0.22, 0.06))
    # rose du plastron + ronces
    rose_fleur(A, "Torso", (0, -0.67, 3.3), (0, -0.9, 0.45), 0.9, seed=5)
    yv = -0.63
    vine(A, "Torso", "RoseOr", [(0, yv, 3.2), (0.0, yv, 3.0), (0.03, yv, 2.85), (0.0, yv, 2.76)],
         (0, -1, 0), 0.026, 0.1, 0.05)
    for s in (-1, 1):
        vine(A, "Torso", "RoseOr", [(0, yv, 3.1), (s * 0.2, yv, 3.25), (s * 0.38, yv, 3.5),
                                    (s * 0.5, yv, 3.75), (s * 0.42, yv, 3.88)], (0, -1, 0), 0.024,
             0.11, 0.055, leaf_every=2)
        vine(A, "Torso", "RoseOr", [(0, yv, 2.95), (s * 0.22, yv, 2.98), (s * 0.42, yv, 3.1),
                                    (s * 0.55, yv, 3.3)], (0, -1, 0), 0.022, 0.11, 0.05, leaf_every=2)
        vine(A, "Torso", "RoseOr", [(s * 0.1, -yv, 2.85), (s * 0.3, -yv, 3.2), (s * 0.5, -yv, 3.5),
                                    (s * 0.35, -yv, 3.85)], (0, 1, 0), 0.022, 0.12, 0.05, leaf_every=2)
    # ceinture
    A.add("Torso", "Perle", rr_band(RR(0, 0, 1.0, 0.5, 0.1), 0, 0, 2.5, 2.72, 0.05, 0.08, closed=True))
    A.add("Torso", "RoseOr", rr_band(RR(0, 0, 1.0, 0.5, 0.1), 0, 0, 2.69, 2.75, 0.065, 0.08, closed=True))
    A.add("Torso", "RoseOr", rr_band(RR(0, 0, 1.0, 0.5, 0.1), 0, 0, 2.47, 2.53, 0.065, 0.08, closed=True))
    A.add("Torso", "RoseOr", front_plate(diamond(0.3, 0.42, (0, 2.61)), -0.63, 0.04, 0.015))
    A.add("Torso", "Gemme", gem((0, -0.67, 2.61), 0.15, 0.27, 0.07))
    # jupe de petales
    tor = RR(0, 0, 1.0, 0.5, 0.12)
    P = tor.P
    for s, tl in ((-1.35, 0.08), (1.35, 0.08), (-0.62, 0.22), (0.62, 0.22), (P / 2 - 0.62, 0.22),
                  (P / 2 + 0.62, 0.22), (P / 2, 0.22), (-1.95, 0.1), (1.95, 0.1)):
        skirt_petal(A, tor, s, 2.55, 0.62, 0.95, 0.06, tl, "PetaleFonce")
    for s, tl, w in ((-0.36, 0.25, 0.6), (0.36, 0.25, 0.6), (-0.98, 0.1, 0.46), (0.98, 0.1, 0.46),
                     (P / 2 - 0.3, 0.25, 0.6), (P / 2 + 0.3, 0.25, 0.6)):
        skirt_petal(A, tor, s, 2.5, w, 0.85, 0.11, tl, "Petale")
    skirt_petal(A, tor, 0.0, 2.5, 0.5, 0.88, 0.2, 0.26, "Perle")

    # ================================================================== BRAS GAUCHE
    A.add("LeftArm", "Panneau", limb_box("LeftArm", 0.03, bevel=0.05))
    arm = RR(1.5, 0, 0.5, 0.5, 0.1)
    s0, s1 = -0.45, arm.P / 2 + 0.45
    # spalliere : calotte + lame a pointes
    A.add("LeftArm", "Perle", box((0.86, -0.66, 3.78), (2.22, 0.66, 4.22), bevel=0.14))
    A.add("LeftArm", "RoseOr", rr_band(arm, s0 - 0.05, s1 + 0.05, 3.75, 3.82, 0.05, 0.17, step=0.25))
    pf = ("front", "px", "back")
    A.add("LeftArm", "Perle", rr_band(arm, s0, s1, 3.3, 3.8, 0.05, 0.09, 0.15,
                                      zfn=chev(arm, 3.3, 3.8, 0.15, faces=pf), step=0.25))
    A.add("LeftArm", "RoseOr", rr_band(arm, s0, s1, 3.28, 3.35, 0.065, 0.14, 0.15,
                                       zfn=chev(arm, 3.28, 3.35, 0.15, where="shift", faces=pf),
                                       step=0.25))
    vine(A, "LeftArm", "RoseOr", [(2.235, -0.5, 3.9), (2.235, -0.25, 4.05), (2.235, 0.05, 3.95),
                                  (2.235, 0.3, 4.08), (2.235, 0.52, 3.95)], (1, 0, 0), 0.022, 0.11,
         0.05, leaf_every=2)
    vine(A, "LeftArm", "RoseOr", [(1.0, -0.675, 3.9), (1.25, -0.675, 4.02), (1.55, -0.675, 3.93),
                                  (1.85, -0.675, 4.05), (2.1, -0.675, 3.92)], (0, -1, 0), 0.022, 0.11,
         0.05, leaf_every=2)
    rose_fleur(A, "LeftArm", (1.58, -0.22, 4.27), (0.25, -0.45, 0.86), 1.65, seed=11)
    # bande rose a chevron
    ra = RR(1.5, 0, 0.5, 0.5, 0.1)
    A.add("LeftArm", "RoseOr", rr_band(ra, 0, 0, 3.0, 3.06, 0.05, 0.04,
                                       zfn=chev(ra, 3.0, 3.06, 0.1, where="shift"), closed=True,
                                       step=0.25))
    # avant-bras nacre
    A.add("LeftArm", "Perle", rr_band(ra, 0, 0, 2.32, 2.9, 0.05, 0.04,
                                      zfn=chev(ra, 2.32, 2.9, 0.1, where="top", point="down"),
                                      closed=True, step=0.25))
    A.add("LeftArm", "RoseOr", rr_band(ra, 0, 0, 2.86, 2.92, 0.065, 0.035,
                                       zfn=chev(ra, 2.86, 2.92, 0.1, where="shift", point="down"),
                                       closed=True, step=0.25))
    A.add("LeftArm", "RoseOr", rr_band(ra, 0, 0, 2.29, 2.34, 0.065, 0.035, closed=True))
    A.add("LeftArm", "Fonce", rr_band(ra, 0, 0, 2.0, 2.3, 0.04, 0.035, closed=True))
    A.add("LeftArm", "RoseOr", rr_band(ra, 0, 0, 2.0, 2.05, 0.055, 0.035, closed=True))
    vine(A, "LeftArm", "RoseOr", [(2.095, -0.45, 2.45), (2.095, -0.2, 2.62), (2.095, 0.05, 2.5),
                                  (2.095, 0.3, 2.66), (2.095, 0.45, 2.55)], (1, 0, 0), 0.022, 0.1, 0.05,
         leaf_every=2)
    vine(A, "LeftArm", "RoseOr", [(1.05, -0.595, 2.45), (1.3, -0.595, 2.62), (1.55, -0.595, 2.5),
                                  (1.8, -0.595, 2.66), (1.95, -0.595, 2.55)], (0, -1, 0), 0.022, 0.1,
         0.05, leaf_every=2)

    # ================================================================== JAMBE GAUCHE
    A.add("LeftLeg", "Panneau", limb_box("LeftLeg", 0.03, bevel=0.05, inner_pad=0.0))
    r1 = leg_rr(0.05, 0.05)
    A.add("LeftLeg", "Perle", rr_band(r1, 0, 0, 1.15, 1.8, 0.05, zfn=chev(r1, 1.15, 1.8, 0.13),
                                      closed=True, step=0.25))
    rt = leg_rr(0.05, 0.065)
    A.add("LeftLeg", "RoseOr", rr_band(rt, 0, 0, 1.12, 1.19, 0.065,
                                       zfn=chev(rt, 1.12, 1.19, 0.13, where="shift"), closed=True,
                                       step=0.25))
    r2 = leg_rr(0.04, 0.05)
    A.add("LeftLeg", "Perle", rr_band(r2, 0, 0, 0.32, 0.9, 0.05,
                                      zfn=chev(r2, 0.32, 0.9, 0.13, where="top", point="down"),
                                      closed=True, step=0.25))
    rt2 = leg_rr(0.04, 0.065)
    A.add("LeftLeg", "RoseOr", rr_band(rt2, 0, 0, 0.87, 0.94, 0.065,
                                       zfn=chev(rt2, 0.87, 0.94, 0.13, where="shift", point="down"),
                                       closed=True, step=0.25))
    r3 = leg_rr(0.07, 0.05)
    A.add("LeftLeg", "Fonce", rr_band(r3, 0, 0, 0.0, 0.3, 0.05, closed=True))
    rt3 = leg_rr(0.07, 0.065)
    A.add("LeftLeg", "RoseOr", rr_band(rt3, 0, 0, 0.29, 0.35, 0.065, closed=True))
    A.add("LeftLeg", "RoseOr", rr_band(rt3, 0, 0, 0.0, 0.05, 0.065, closed=True))
    # bouton de rose stylise sur le tibia
    bud = [(0.5 + x, 0.4 + z) for x, z in petal_pts(0.28, 0.36, 6, up=True)]
    A.add("LeftLeg", "RoseOr", front_plate(inset2d(bud, -0.03), -0.59, 0.025, 0.008))
    A.add("LeftLeg", "Petale", front_plate(bud, -0.605, 0.02, 0.008))
    # ronces sur la cuisse
    yl = -0.605
    vine(A, "LeftLeg", "RoseOr", [(0.08, yl, 1.3), (0.3, yl, 1.5), (0.5, yl, 1.42), (0.72, yl, 1.6),
                                  (0.92, yl, 1.7)], (0, -1, 0), 0.022, 0.1, 0.05, leaf_every=2)
    vine(A, "LeftLeg", "RoseOr", [(1.105, -0.4, 1.35), (1.105, -0.1, 1.55), (1.105, 0.2, 1.45),
                                  (1.105, 0.45, 1.65)], (1, 0, 0), 0.022, 0.1, 0.05, leaf_every=2)
    vine(A, "LeftLeg", "RoseOr", [(0.12, yl + 0.01, 0.55), (0.3, yl + 0.01, 0.75), (0.5, yl + 0.01, 0.8),
                                  (0.7, yl + 0.01, 0.75), (0.88, yl + 0.01, 0.55)], (0, -1, 0), 0.02,
         0.1, 0.045)

    A.mirror()
