"""
Musou R6 - generateur Blender (5.x)
===================================
Construit, a partir de rien :
  * un personnage Roblox R6 (6 parts) + rig dont les pivots = Motor6D R6 de Roblox
  * 4 actions : R6_Idle (boucle), R6_Run (boucle), R6_Attack_Combo, R6_Ultimate_Musou
  * une grosse epee, des VFX (trainees d'epee, aura, tornade, ondes de choc,
    pilier de lumiere, cercle magique, eclats, debris, braises, poussiere,
    images remanentes), une camera de demo avec tremblements
  * l'export Roblox : un KeyframeSequence .rbxmx par animation (a inserer dans Studio)
    + des FBX (armature seule) en alternative

Usage :
  blender -b -P build_musou_r6.py            (Blender installe)
  python build_musou_r6.py                   (module pip "bpy")
Le .blend et les exports sont ecrits a cote du script.
"""
import bpy, bmesh, math, random, os, sys
from mathutils import Vector, Matrix, Euler
from bpy_extras import anim_utils

HERE = os.path.dirname(os.path.abspath(__file__))
rad = math.radians
FPS = 30
random.seed(1337)

# ---------------------------------------------------------------- utilitaires
def srgb(h):
    h = h.lstrip('#'); c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(((x + 0.055) / 1.055) ** 2.4 if x > 0.04045 else x / 12.92 for x in c)

def g(v): return (v, v, v, 1.0)

def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    try: bpy.ops.preferences.addon_enable(module='cycles')
    except Exception: pass

def coll(name):
    c = bpy.data.collections.new(name); bpy.context.scene.collection.children.link(c); return c

def upd(): bpy.context.view_layer.update()

def fcurves_of(idb):
    ad = idb.animation_data
    if not ad or not ad.action: return []
    cb = anim_utils.action_get_channelbag_for_slot(ad.action, ad.action_slot)
    return list(cb.fcurves) if cb else []

def mesh_from_bm(name, bm, mats=(), smooth=False):
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    for m in mats: me.materials.append(m)
    if smooth:
        for p in me.polygons: p.use_smooth = True
    return me

def obj(name, data, c, loc=(0, 0, 0)):
    o = bpy.data.objects.new(name, data); c.objects.link(o); o.location = loc; return o

def bm_box(sx, sy, sz, ctr=(0, 0, 0), bm=None):
    bm = bm or bmesh.new()
    r = bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=r['verts'])
    bmesh.ops.translate(bm, vec=ctr, verts=r['verts'])
    return bm

def bm_cyl(r1, r2, depth, seg=48, caps=True, z0=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=caps, segments=seg, radius1=r1, radius2=r2, depth=depth)
    if z0 is not None: bmesh.ops.translate(bm, vec=(0, 0, z0 + depth / 2), verts=bm.verts)
    return bm

def bm_plane():
    bm = bmesh.new()
    vs = [bm.verts.new(p) for p in ((-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0))]
    bm.faces.new(vs); return bm

def bm_sphere(r=1.0, ico=None):
    bm = bmesh.new()
    if ico is not None: bmesh.ops.create_icosphere(bm, subdivisions=ico, radius=r)
    else: bmesh.ops.create_uvsphere(bm, u_segments=32, v_segments=16, radius=r)
    return bm

def bevel(o, w=0.04, seg=2):
    m = o.modifiers.new('Bevel', 'BEVEL'); m.width = w; m.segments = seg; m.limit_method = 'ANGLE'
    return m

def parent_keep(child, par, bone=None):
    upd(); mw = child.matrix_world.copy()
    child.parent = par
    if bone: child.parent_type = 'BONE'; child.parent_bone = bone
    upd(); child.matrix_world = mw

# ---------------------------------------------------------------- materiaux
def new_mat(name):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    nt = m.node_tree
    for n in list(nt.nodes): nt.nodes.remove(n)
    return m, nt

def plastic(name, hexcol, rough=0.45, metal=0.0, emit=None):
    m, nt = new_mat(name)
    out = nt.nodes.new('ShaderNodeOutputMaterial'); b = nt.nodes.new('ShaderNodeBsdfPrincipled')
    b.inputs['Base Color'].default_value = (*srgb(hexcol), 1)
    b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    if emit:
        b.inputs['Emission Color'].default_value = (*srgb(emit[0]), 1); b.inputs['Emission Strength'].default_value = emit[1]
    nt.links.new(b.outputs[0], out.inputs[0]); m.diffuse_color = (*srgb(hexcol), 1)
    return m

class NT:
    """mini-DSL pour cabler des node trees de shader"""
    def __init__(s, nt): s.nt = nt
    def n(s, t, **kw):
        node = s.nt.nodes.new(t)
        for k, v in kw.items(): setattr(node, k, v)
        return node
    def L(s, a, b): s.nt.links.new(a, b)
    def put(s, sock, v):
        if isinstance(v, (int, float)): sock.default_value = v
        elif isinstance(v, tuple): sock.default_value = v
        else: s.L(v, sock)
    def m(s, op, a, b=None, clamp=False):
        x = s.n('ShaderNodeMath', operation=op); x.use_clamp = clamp
        s.put(x.inputs[0], a)
        if b is not None: s.put(x.inputs[1], b)
        return x.outputs[0]
    def ramp(s, fac, stops):
        r = s.n('ShaderNodeValToRGB'); s.put(r.inputs['Fac'], fac)
        e = r.color_ramp.elements
        e[0].position, e[0].color = stops[0]
        e[1].position, e[1].color = stops[-1]
        for p, c in stops[1:-1]:
            x = e.new(p); x.color = c
        return r.outputs['Color']
    def coords(s, kind='Object'):
        if not hasattr(s, '_tc'): s._tc = s.n('ShaderNodeTexCoord')
        return s._tc.outputs[kind]
    def sep(s):
        if not hasattr(s, '_sep'):
            s._sep = s.n('ShaderNodeSeparateXYZ'); s.L(s.coords(), s._sep.inputs[0])
        return s._sep.outputs
    def length(s):
        v = s.n('ShaderNodeVectorMath', operation='LENGTH'); s.L(s.coords(), v.inputs[0])
        return v.outputs['Value']
    def angle01(s):
        o = s.sep(); a = s.m('ARCTAN2', o['Y'], o['X'])
        return s.m('ADD', s.m('DIVIDE', a, 2 * math.pi), 0.5)
    def time(s):
        """valeur = numero de frame (cle lineaire) -> anime les textures"""
        if not hasattr(s, '_time'):
            v = s.n('ShaderNodeValue'); sock = v.outputs[0]
            sock.default_value = 0.0; sock.keyframe_insert('default_value', frame=0)
            sock.default_value = 1000.0; sock.keyframe_insert('default_value', frame=1000)
            for fc in fcurves_of(s.nt):
                fc.extrapolation = 'LINEAR'
                for k in fc.keyframe_points: k.interpolation = 'LINEAR'
            s._time = sock
        return s._time
    def noise(s, vec, scale=4.0, detail=3.0):
        x = s.n('ShaderNodeTexNoise'); s.put(x.inputs['Scale'], scale); s.put(x.inputs['Detail'], detail)
        s.L(vec, x.inputs['Vector']); return x.outputs['Fac']
    def combine(s, a, b, c):
        x = s.n('ShaderNodeCombineXYZ'); s.put(x.inputs[0], a); s.put(x.inputs[1], b); s.put(x.inputs[2], c)
        return x.outputs[0]
    def facing(s, blend=0.5):
        x = s.n('ShaderNodeLayerWeight'); x.inputs['Blend'].default_value = blend
        return x.outputs['Facing']

def fx_mat(name, build=None, strength=6.0, mode='ADD'):
    """materiau VFX : couleur + alpha pilotes par object.color (cle par objet)
       mode ADD = lumiere additive, MIX = fondu, SMOKE = fumee eclairee"""
    m, nt = new_mat(name); X = NT(nt)
    oi = X.n('ShaderNodeObjectInfo')
    res = build(X) if build else {}
    a = oi.outputs['Alpha']
    if res.get('mask') is not None: a = X.m('MULTIPLY', a, res['mask'])
    col = res.get('color') or oi.outputs['Color']
    tr = X.n('ShaderNodeBsdfTransparent')
    out = X.n('ShaderNodeOutputMaterial')
    if mode == 'SMOKE':
        d = X.n('ShaderNodeBsdfDiffuse'); X.L(col, d.inputs['Color'])
        mx = X.n('ShaderNodeMixShader'); X.L(X.m('MINIMUM', a, 1.0), mx.inputs[0])
        X.L(tr.outputs[0], mx.inputs[1]); X.L(d.outputs[0], mx.inputs[2]); X.L(mx.outputs[0], out.inputs[0])
    else:
        em = X.n('ShaderNodeEmission'); X.L(col, em.inputs['Color'])
        X.L(X.m('MULTIPLY', a, strength), em.inputs['Strength'])
        if mode == 'ADD':
            sh = X.n('ShaderNodeAddShader'); X.L(tr.outputs[0], sh.inputs[0]); X.L(em.outputs[0], sh.inputs[1])
        else:
            sh = X.n('ShaderNodeMixShader'); X.L(X.m('MINIMUM', a, 1.0), sh.inputs[0])
            X.L(tr.outputs[0], sh.inputs[1]); X.L(em.outputs[0], sh.inputs[2])
        X.L(sh.outputs[0], out.inputs[0])
    try: m.surface_render_method = 'BLENDED'
    except Exception: pass
    m.use_backface_culling = False
    return m

# ---- masques procedurals des VFX
def mk_ring(X):
    return {'mask': X.ramp(X.length(), [(0, g(0)), (0.6, g(0)), (0.88, g(1)), (0.95, g(.5)), (1, g(0))])}

def mk_soft(X):
    return {'mask': X.ramp(X.facing(0.4), [(0, g(1)), (0.7, g(0.25)), (1, g(0))])}

def mk_shell(X):
    return {'mask': X.ramp(X.facing(0.5), [(0, g(0.02)), (0.6, g(0.25)), (1, g(1))])}

def mk_pillar(X, speed=0.06, thr=(0.4, 0.7), edge=False):
    o = X.sep()
    vf = X.ramp(o['Z'], [(0, g(0)), (0.03, g(1)), (0.55, g(0.55)), (1, g(0))])
    v = X.combine(X.m('MULTIPLY', o['X'], 1.5), X.m('MULTIPLY', o['Y'], 1.5),
                  X.m('SUBTRACT', X.m('MULTIPLY', o['Z'], 3.0), X.m('MULTIPLY', X.time(), speed)))
    st = X.ramp(X.noise(v, 3.5, 4), [(0, g(0)), (thr[0], g(0)), (thr[1], g(1)), (1, g(1))])
    if edge: prof = X.ramp(X.facing(0.5), [(0, g(0.15)), (1, g(1))])
    else: prof = X.ramp(X.facing(0.5), [(0, g(1)), (1, g(0.1))])
    return {'mask': X.m('MULTIPLY', X.m('MULTIPLY', vf, X.m('ADD', 0.3, X.m('MULTIPLY', st, 0.7))), prof)}

def mk_aura(X):
    o = X.sep()
    vf = X.ramp(o['Z'], [(0, g(0)), (0.04, g(1)), (0.4, g(0.45)), (1, g(0))])
    v = X.combine(X.m('MULTIPLY', o['X'], 1.3), X.m('MULTIPLY', o['Y'], 1.3),
                  X.m('SUBTRACT', X.m('MULTIPLY', o['Z'], 2.4), X.m('MULTIPLY', X.time(), 0.12)))
    st = X.ramp(X.noise(v, 4.0, 6), [(0, g(0)), (0.53, g(0)), (0.7, g(1)), (1, g(1))])
    edge = X.ramp(X.facing(0.5), [(0, g(0)), (0.5, g(0.12)), (1, g(1))])
    return {'mask': X.m('MULTIPLY', X.m('MULTIPLY', vf, st), edge)}

def mk_tornado(X):
    o = X.sep()
    nz = X.noise(X.coords(), 2.5, 3)
    v = X.m('ADD', X.m('ADD', X.m('MULTIPLY', X.angle01(), 2.0), X.m('MULTIPLY', o['Z'], 1.6)),
            X.m('MULTIPLY', nz, 0.5))
    band = X.ramp(X.m('FRACT', X.m('MULTIPLY', v, 3.0)), [(0, g(0)), (0.12, g(1)), (0.45, g(0.12)), (1, g(0))])
    vf = X.ramp(o['Z'], [(0, g(0)), (0.12, g(1)), (0.7, g(0.7)), (1, g(0))])
    return {'mask': X.m('MULTIPLY', band, vf)}

def mk_crack(X):
    vo = X.n('ShaderNodeTexVoronoi'); vo.feature = 'DISTANCE_TO_EDGE'; vo.inputs['Scale'].default_value = 3.2
    dv = X.n('ShaderNodeVectorMath', operation='ADD'); X.L(X.coords(), dv.inputs[0])
    nn = X.n('ShaderNodeTexNoise'); nn.inputs['Scale'].default_value = 1.5; X.L(X.coords(), nn.inputs['Vector'])
    sc_ = X.n('ShaderNodeVectorMath', operation='SCALE'); X.L(nn.outputs['Color'], sc_.inputs[0]); sc_.inputs['Scale'].default_value = 0.45
    X.L(sc_.outputs[0], dv.inputs[1]); X.L(dv.outputs[0], vo.inputs['Vector'])
    edges = X.ramp(vo.outputs['Distance'], [(0, g(1)), (0.035, g(0.7)), (0.08, g(0))])
    L = X.length()
    rad_ = X.ramp(L, [(0, g(1)), (0.65, g(0.75)), (1, g(0))])
    ctr = X.ramp(L, [(0, g(0.8)), (0.35, g(0))])
    return {'mask': X.m('ADD', X.m('MULTIPLY', edges, rad_), ctr)}

def mk_magic(X):
    L = X.length()
    rings = X.ramp(X.m('FRACT', X.m('MULTIPLY', L, 5.0)), [(0, g(1)), (0.1, g(0)), (1, g(0))])
    rings = X.m('MULTIPLY', rings, X.m('LESS_THAN', L, 0.99))
    sp = X.ramp(X.m('FRACT', X.m('MULTIPLY', X.angle01(), 16.0)), [(0, g(1)), (0.07, g(0)), (0.93, g(0)), (1, g(1))])
    band = X.m('MULTIPLY', X.m('GREATER_THAN', L, 0.4), X.m('LESS_THAN', L, 0.6))
    outer = X.ramp(L, [(0, g(0)), (0.9, g(0)), (0.96, g(1)), (1, g(0))])
    ctr = X.ramp(L, [(0, g(0.6)), (0.3, g(0))])
    return {'mask': X.m('ADD', X.m('ADD', X.m('MULTIPLY', rings, 0.7), X.m('MULTIPLY', sp, band)), X.m('ADD', outer, ctr))}

TRAIL_LEN = 6.0
def mk_trail(X, length=TRAIL_LEN, core=False):
    at = {}
    for nme in ('t', 'w', 'spd'):
        a = X.n('ShaderNodeAttribute'); a.attribute_type = 'GEOMETRY'; a.attribute_name = nme
        at[nme] = a.outputs['Fac']
    age = X.m('SUBTRACT', X.time(), at['t'])
    vis = X.m('MULTIPLY', X.m('GREATER_THAN', age, -0.05), X.m('LESS_THAN', age, length))
    an = X.m('DIVIDE', age, length, clamp=True)
    fade = X.m('POWER', X.m('SUBTRACT', 1.0, an, clamp=True), 1.7)
    if core: prof = X.ramp(at['w'], [(0, g(0)), (0.75, g(0)), (0.95, g(1)), (1, g(0.4))])
    else: prof = X.ramp(at['w'], [(0, g(0)), (0.2, g(0.35)), (0.85, g(1)), (1, g(0.5))])
    mask = X.m('MULTIPLY', X.m('MULTIPLY', vis, fade), X.m('MULTIPLY', at['spd'], prof))
    col = X.ramp(an, [(0, (1, .95, .8, 1)), (0.3, (1, .55, .12, 1)), (0.7, (.9, .12, .02, 1)), (1, (.4, .02, .01, 1))])
    return {'mask': mask, 'color': col}

# ---------------------------------------------------------------- personnage
BONES = {'T': 'Torso', 'H': 'Head', 'RA': 'Right Arm', 'LA': 'Left Arm', 'RL': 'Right Leg', 'LL': 'Left Leg'}
# Pivots = positions C0 des Motor6D R6 (convertis en Blender : avant = -Y, bras DROIT = -X)
PIVOT = {'HumanoidRootPart': (0, 0, 3), 'Torso': (0, 0, 3), 'Head': (0, 0, 4),
         'Right Arm': (-1, 0, 3.5), 'Left Arm': (1, 0, 3.5), 'Right Leg': (-1, 0, 2), 'Left Leg': (1, 0, 2)}

def build_character(C):
    M = {
        'skin': plastic('R6_Skin_BrightYellow', '#F5CD30', 0.5),
        'torso': plastic('R6_Torso_Crimson', '#A3161F', 0.45),
        'legs': plastic('R6_Legs_Night', '#262A36', 0.5),
        'gold': plastic('Gold', '#E8B54A', 0.28, 1.0),
        'belt': plastic('Belt', '#3A2215', 0.6),
        'black': plastic('Face_Black', '#111111', 0.3),
        'band': plastic('Headband_Red', '#E0262F', 0.5),
        'steel': plastic('Blade_Steel', '#E4E9EF', 0.3, 0.45, emit=('#FF8A3A', 0.45)),
        'grip': plastic('Grip_Wrap', '#2A1A12', 0.7),
    }
    P = {}
    P['Torso'] = obj('Torso', mesh_from_bm('Torso', bm_box(2, 1, 2), [M['torso']]), C, (0, 0, 3))
    P['Left Arm'] = obj('Left Arm', mesh_from_bm('LArm', bm_box(1, 1, 2), [M['skin']]), C, (1.5, 0, 3))
    P['Right Arm'] = obj('Right Arm', mesh_from_bm('RArm', bm_box(1, 1, 2), [M['skin']]), C, (-1.5, 0, 3))
    P['Left Leg'] = obj('Left Leg', mesh_from_bm('LLeg', bm_box(1, 1, 2), [M['legs']]), C, (0.5, 0, 1))
    P['Right Leg'] = obj('Right Leg', mesh_from_bm('RLeg', bm_box(1, 1, 2), [M['legs']]), C, (-0.5, 0, 1))
    for o in P.values(): bevel(o, 0.035, 2)
    head = obj('Head', mesh_from_bm('Head', bm_cyl(0.62, 0.62, 1.2, 40), [M['skin']], smooth=True), C, (0, 0, 4.5))
    bevel(head, 0.2, 5); wn = head.modifiers.new('WN', 'WEIGHTED_NORMAL'); wn.keep_sharp = True
    P['Head'] = head
    # visage "musou" : yeux, sourcils fronces, bouche
    extras = []
    for sx in (-1, 1):
        e = obj('Eye', mesh_from_bm('Eye', bm_cyl(0.075, 0.075, 0.08, 16), [M['black']]), C, (sx * 0.2, -0.585, 4.61))
        e.rotation_euler = (rad(90), 0, 0); extras.append((e, head))
        b = obj('Brow', mesh_from_bm('Brow', bm_box(0.28, 0.06, 0.065), [M['black']]), C, (sx * 0.21, -0.59, 4.81))
        b.rotation_euler = (0, rad(-22 * sx), rad(-8 * sx)); extras.append((b, head))
    mo = obj('Mouth', mesh_from_bm('Mouth', bm_box(0.3, 0.06, 0.06), [M['black']]), C, (0, -0.6, 4.31)); extras.append((mo, head))
    hb = obj('Headband', mesh_from_bm('Headband', bm_cyl(0.655, 0.655, 0.16, 40), [M['band']], smooth=True), C, (0, 0, 4.87))
    extras.append((hb, head))
    for i, sx in enumerate((-1, 1)):
        t = obj('HeadbandTail', mesh_from_bm('Tail', bm_box(0.16, 0.06, 1.1), [M['band']]), C, (sx * 0.14, 0.72, 4.5))
        t.rotation_euler = (rad(-35), rad(8 * sx), 0); extras.append((t, head))
    for sx, part in ((1, 'Left Arm'), (-1, 'Right Arm')):
        pad = obj('ShoulderPad', mesh_from_bm('Pad', bm_box(1.25, 1.25, 0.32), [M['gold']]), C, (sx * 1.55, 0, 4.05))
        pad.rotation_euler = (0, rad(-14 * sx), 0); bevel(pad, 0.06, 2); extras.append((pad, P[part]))
    belt = obj('Belt', mesh_from_bm('Belt', bm_box(2.08, 1.08, 0.32), [M['belt']]), C, (0, 0, 2.2)); extras.append((belt, P['Torso']))
    bk = obj('Buckle', mesh_from_bm('Buckle', bm_box(0.45, 0.1, 0.34), [M['gold']]), C, (0, -0.56, 2.2)); extras.append((bk, P['Torso']))
    chest = obj('ChestPlate', mesh_from_bm('Chest', bm_box(1.5, 0.08, 0.9), [M['gold']]), C, (0, -0.52, 3.45))
    bevel(chest, 0.05, 2); extras.append((chest, P['Torso']))

    # ---- epee "musou" (tenue main droite, lame vers l'avant quand le bras pend : comme un Tool Roblox)
    hx, hz = -1.5, 2.05
    sword = bpy.data.objects.new('Sword', None); C.objects.link(sword); sword.location = (hx, 0, hz)
    sword.empty_display_size = 0.3
    bm = bmesh.new()
    st = [(-0.5, 0.34, 0.07), (-1.2, 0.40, 0.075), (-3.7, 0.30, 0.06), (-4.75, 0.01, 0.01)]
    rings = []
    for y, w, t in st:
        rings.append([bm.verts.new(p) for p in ((0, y, w), (t, y, 0), (0, y, -w), (-t, y, 0))])
    for a, b in zip(rings, rings[1:]):
        for i in range(4):
            bm.faces.new((a[i], a[(i + 1) % 4], b[(i + 1) % 4], b[i]))
    bm.faces.new(rings[0][::-1])
    blade_me = mesh_from_bm('Blade', bm, [M['steel']])
    blade = obj('Blade', blade_me, C, (hx, 0, hz))
    grip = obj('Grip', mesh_from_bm('Grip', bm_box(0.2, 0.85, 0.2, (0, 0.02, 0)), [M['grip']]), C, (hx, 0, hz))
    guard = obj('Guard', mesh_from_bm('Guard', bm_box(0.32, 0.16, 1.05, (0, -0.45, 0)), [M['gold']]), C, (hx, 0, hz))
    pom = obj('Pommel', mesh_from_bm('Pommel', bm_sphere(0.14, 2), [M['gold']], smooth=True), C, (hx, 0.5, hz))
    bevel(guard, 0.04, 2)
    for o in (blade, grip, guard, pom): extras.append((o, sword))
    tip = bpy.data.objects.new('SwordTip', None); C.objects.link(tip); tip.location = (hx, -4.75, hz)
    base = bpy.data.objects.new('SwordBase', None); C.objects.link(base); base.location = (hx, -0.9, hz)
    mid = bpy.data.objects.new('SwordMid', None); C.objects.link(mid); mid.location = (hx, -2.9, hz)
    for e in (tip, base, mid): e.empty_display_size = 0.15; extras.append((e, sword))
    feet = {}
    for nme, sx in (('Right Leg', -1), ('Left Leg', 1)):
        f = bpy.data.objects.new('Foot_' + nme, None); C.objects.link(f); f.location = (sx * 0.5, -0.1, 0.05)
        f.empty_display_size = 0.1; extras.append((f, P[nme])); feet[nme] = f

    # ---- armature R6
    ad = bpy.data.armatures.new('R6_Rig'); ad.display_type = 'STICK'
    arm = obj('R6_Character', ad, C)
    bpy.context.view_layer.objects.active = arm; arm.select_set(True)
    bpy.ops.object.mode_set(mode='EDIT')
    def eb(name, head_, tail_, parent=None):
        b = ad.edit_bones.new(name); b.head = head_; b.tail = tail_; b.roll = 0
        if parent: b.parent = ad.edit_bones[parent]
        return b
    eb('HumanoidRootPart', (0, 0, 3), (0, 0, 3.6))
    eb('Torso', (0, 0, 3), (0, 0, 4), 'HumanoidRootPart')
    eb('Head', (0, 0, 4), (0, 0, 5), 'Torso')
    eb('Right Arm', PIVOT['Right Arm'], (-1, 0, 2.0), 'Torso')
    eb('Left Arm', PIVOT['Left Arm'], (1, 0, 2.0), 'Torso')
    eb('Right Leg', PIVOT['Right Leg'], (-1, 0, 0.3), 'Torso')
    eb('Left Leg', PIVOT['Left Leg'], (1, 0, 0.3), 'Torso')
    bpy.ops.object.mode_set(mode='OBJECT')
    upd()
    for o, par in extras: parent_keep(o, par)
    parent_keep(sword, arm, 'Right Arm')
    for nme, o in P.items(): parent_keep(o, arm, nme)
    upd()
    return arm, P, dict(sword=sword, blade=blade, guard=guard, tip=tip, base=base, mid=mid, feet=feet), M

# ---------------------------------------------------------------- systeme de poses
def bone_maps(arm):
    """chaque os est aligne sur les axes : on mappe (X,Y,Z monde) -> canaux Euler locaux
       => les courbes restent lisibles et les rotations multi-tours (spins) sont possibles"""
    maps = {}
    for k, n in BONES.items():
        B = arm.data.bones[n].matrix_local.to_3x3(); mp = []
        for i in range(3):
            found = None
            for j in range(3):
                v = B.col[j][i]
                if abs(abs(v) - 1) < 1e-3: found = (j, 1.0 if v > 0 else -1.0)
            assert found, (n, B)
            mp.append(found)
        maps[k] = (mp, ''.join('XYZ'[mp[i][0]] for i in range(3)))
    return maps

# Conventions (degres, repere du parent au repos) :
#  torse/tete : lean>0 = penche en avant, tilt>0 = penche vers SA gauche, turn>0 = tourne vers SA gauche
#  membres    : fwd>0 = leve vers l'avant, out>0 = ecarte du corps, sweep>0 = balaye vers l'avant/interieur
#  jambes     : exprimees "par rapport a la verticale" (compensation auto du penche du torse)
def TT(lean=0, tilt=0, turn=0): return (lean, tilt, turn)
def LIMB(side, fwd=0, out=0, sweep=0):
    return (-fwd, out, sweep) if side == 'R' else (-fwd, -out, -sweep)
def RA(*a, **k): return LIMB('R', *a, **k)
def LA(*a, **k): return LIMB('L', *a, **k)
RL, LL = RA, LA

def pose(base=None, **kw):
    p = dict(base) if base else {}
    p.update(kw); return p

class Animator:
    def __init__(s, arm):
        s.arm = arm; s.maps = bone_maps(arm)
        for k, (mp, mode) in s.maps.items(): arm.pose.bones[BONES[k]].rotation_mode = mode

    def begin(s, name, start, end, loop=False):
        act = bpy.data.actions.new(name); act.use_fake_user = True
        s.arm.animation_data_create(); s.arm.animation_data.action = act
        s.act, s.loop, s.prev, s.ease = act, loop, {}, {}
        act.use_frame_range = True; act.frame_start = start; act.frame_end = end
        act.use_cyclic = loop
        return act

    def key(s, f, P, ease=None):
        T = P.get('T', (0, 0, 0))
        Rc = Euler((rad(T[0]), rad(T[1]), 0), 'XYZ').to_matrix()
        legs = {}
        for k in ('RL', 'LL'):
            Rw = Euler([rad(a) for a in P.get(k, (0, 0, 0))], 'XYZ').to_matrix()
            e = (Rc.inverted() @ Rw).to_euler('XYZ', s.prev.get(k)) if k in s.prev else (Rc.inverted() @ Rw).to_euler('XYZ')
            s.prev[k] = e; legs[k] = e
        # contact au sol automatique : le pied le plus bas touche z=0 (+ lift)
        Rt = Euler([rad(a) for a in T], 'XYZ').to_matrix()
        c = Vector((0, 0, 3)); minz = 1e9
        for k, sx in (('RL', -1), ('LL', 1)):
            h = Vector((sx, 0, 2)); Rl = legs[k].to_matrix()
            for cx in (sx * 0.5 - 0.5, sx * 0.5 + 0.5):
                for cy in (-0.5, 0.5):
                    w = c + Rt @ (h + Rl @ (Vector((cx, cy, 0)) - h) - c); minz = min(minz, w.z)
        off = Vector(P.get('loc', (0, 0, 0)))
        off.z = -minz + P.get('lift', 0.0)
        world = {'T': [rad(a) for a in T], 'H': [rad(a) for a in P.get('H', (0, 0, 0))],
                 'RA': [rad(a) for a in P.get('RA', (0, 0, 0))], 'LA': [rad(a) for a in P.get('LA', (0, 0, 0))],
                 'RL': list(legs['RL']), 'LL': list(legs['LL'])}
        for k, wv in world.items():
            mp, mode = s.maps[k]; pb = s.arm.pose.bones[BONES[k]]
            e = [0.0, 0.0, 0.0]
            for i in range(3): j, sg = mp[i]; e[j] = sg * wv[i]
            pb.rotation_euler = e; pb.keyframe_insert('rotation_euler', frame=f, group=BONES[k])
            if k == 'T':
                l = [0.0, 0.0, 0.0]
                for i in range(3): j, sg = mp[i]; l[j] = sg * off[i]
                pb.location = l; pb.keyframe_insert('location', frame=f, group=BONES[k])
        if ease: s.ease[f] = ease

    def end(s):
        for fc in fcurves_of(s.arm):
            for kp in fc.keyframe_points:
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
                e = s.ease.get(int(round(kp.co[0])))
                if e:
                    kp.interpolation = e[0]
                    if len(e) > 1: kp.easing = e[1]
                    if e[0] == 'BACK': kp.back = e[2] if len(e) > 2 else 1.6
                else: kp.interpolation = 'BEZIER'
            if s.loop: fc.modifiers.new('CYCLES')
            fc.update()
        s.arm.animation_data.action = None
        for pb in s.arm.pose.bones:
            pb.location = (0, 0, 0); pb.rotation_euler = (0, 0, 0)

SNAP = ('QUART', 'EASE_OUT')     # coup sec : ~70% du mouvement sur la 1ere frame
SNAP_Q = ('QUART', 'EASE_OUT')
DROP = ('QUAD', 'EASE_IN')       # chute qui accelere jusqu'a l'impact
POP = ('BACK', 'EASE_OUT', 2.2)  # depassement elastique

def READY(turn=0.0):
    return dict(T=TT(10, 0, -20 + turn), H=TT(-8, 0, 16),
                RA=RA(fwd=-8, out=55, sweep=-28), LA=LA(fwd=52, out=24, sweep=34),
                RL=RL(fwd=-24, out=13), LL=LL(fwd=27, out=13))

def anim_idle(A):
    act = A.begin('R6_Idle', 1, 61, loop=True)
    r = READY()
    A.key(1, r)
    A.key(16, pose(r, T=TT(13, 3, -22), H=TT(-6, -3, 18), RA=RA(-6, 57, -33), LA=LA(56, 22, 30),
                  RL=RL(-26, 15), LL=LL(29, 15)))
    A.key(31, pose(r, T=TT(19, 0, -18), H=TT(-1, 0, 13), RA=RA(-14, 60, -36), LA=LA(46, 27, 40),
                  RL=RL(-30, 18), LL=LL(33, 18)))
    A.key(46, pose(r, T=TT(13, -3, -17), H=TT(-6, 3, 15), RA=RA(-9, 56, -24), LA=LA(55, 22, 36),
                  RL=RL(-26, 15), LL=LL(29, 15)))
    A.key(61, r)
    A.end(); return act

def anim_run(A):
    act = A.begin('R6_Run', 1, 21, loop=True)
    def c(side, f):
        s = 1 if side == 'L' else -1
        A.key(f, dict(T=TT(34, 0, 15 * s), H=TT(-28, 0, -13 * s),
                      RA=RA(-62 + 6 * s, 30, -12), LA=LA(-65 * s, 14, 10 if s > 0 else -15),
                      LL=LL(58 * s if s > 0 else -48, 6), RL=RL(-48 if s > 0 else 58, 6), lift=0.0))
    def air(side, f):
        s = 1 if side == 'L' else -1
        A.key(f, dict(T=TT(30, 2 * s, 0), H=TT(-24, 0, 0), RA=RA(-70, 34, -16), LA=LA(-5 * s, 12),
                      LL=LL(-12 * s if s > 0 else 26, 4), RL=RL(26 if s > 0 else -12, 4), lift=0.55))
    c('L', 1); air('L', 6); c('R', 11); air('R', 16); c('L', 21)
    A.end(); return act

ATTACK_EVENTS = {'Hit1': 8, 'Hit2': 24, 'Hit3': 47}
def anim_attack(A):
    act = A.begin('R6_Attack_Combo', 1, 70)
    A.key(1, READY())
    # --- coup 1 : grand revers horizontal (droite -> gauche)
    A.key(5, dict(T=TT(2, -10, -62), H=TT(0, 8, 46), RA=RA(5, 88, -58), LA=LA(80, 5, 22),
                  RL=RL(-30, 18), LL=LL(32, 18), loc=(0, 0.35, 0)), ease=SNAP)
    A.key(9, dict(T=TT(18, 6, 56), H=TT(-10, -6, -36), RA=RA(0, 84, 126), LA=LA(-32, 46, -20),
                  RL=RL(-40, 16), LL=LL(46, 16), loc=(0, -1.3, 0)))
    A.key(15, dict(T=TT(21, 7, 63), H=TT(-12, -6, -39), RA=RA(-3, 83, 134), LA=LA(-38, 50, -22),
                   RL=RL(-41, 17), LL=LL(47, 17), loc=(0, -1.42, 0)))
    # --- coup 2 : toupie 360 avec saut
    A.key(19, dict(T=TT(8, -4, 86), H=TT(-5, 0, -48), RA=RA(0, 92, 152), LA=LA(20, 70, 0),
                   RL=RL(-30, 20), LL=LL(30, 20), loc=(0, -1.45, 0)), ease=('QUAD', 'EASE_IN'))
    A.key(21, dict(T=TT(10, 0, 40), H=TT(-5, 0, -10), RA=RA(0, 90, 62), LA=LA(0, 85, -10),
                   RL=RL(-12, 10), LL=LL(18, 10), loc=(0, -1.55, 0), lift=0.25))
    A.key(23, dict(T=TT(12, 6, -55), H=TT(-6, 0, 10), RA=RA(0, 90, 48), LA=LA(0, 90, -10),
                   RL=RL(-4, 8), LL=LL(28, 8), loc=(0, -1.7, 0), lift=0.7))
    A.key(25, dict(T=TT(12, 8, -160), H=TT(-6, 0, 15), RA=RA(0, 90, 44), LA=LA(0, 90, -10),
                   RL=RL(0, 8), LL=LL(32, 8), loc=(0, -1.85, 0), lift=0.9))
    A.key(27, dict(T=TT(14, 6, -255), H=TT(-8, 0, 15), RA=RA(0, 88, 40), LA=LA(-10, 80, -10),
                   RL=RL(-12, 12), LL=LL(30, 12), loc=(0, -1.95, 0), lift=0.6))
    A.key(30, dict(T=TT(27, 8, -322), H=TT(-15, -4, 14), RA=RA(-2, 85, 30), LA=LA(-22, 62, -15),
                   RL=RL(-42, 23), LL=LL(42, 23), loc=(0, -2.05, 0)))
    A.key(36, dict(T=TT(25, 7, -328), H=TT(-14, -4, 16), RA=RA(-4, 84, 26), LA=LA(-26, 64, -15),
                   RL=RL(-43, 24), LL=LL(43, 24), loc=(0, -2.05, 0)))
    # --- coup 3 : saut + enorme coup ecrase au sol
    A.key(40, dict(T=TT(-12, 0, -358), H=TT(16, 0, 0), RA=RA(205, 12, 0), LA=LA(196, 4, 0),
                   RL=RL(-36, 26), LL=LL(36, 26), loc=(0, -2.1, 0)), ease=('SINE', 'EASE_OUT'))
    A.key(44, dict(T=TT(-26, 0, -360), H=TT(22, 0, 0), RA=RA(222, 6, 0), LA=LA(212, 2, 0),
                   RL=RL(8, 5), LL=LL(56, 5), loc=(0, -2.7, 0), lift=2.3), ease=DROP)
    A.key(47, dict(T=TT(48, 0, -360), H=TT(-35, 0, 0), RA=RA(24, 6, 10), LA=LA(22, 42, -22),
                   RL=RL(-46, 21), LL=LL(51, 21), loc=(0, -3.25, 0)), ease=SNAP)
    A.key(49, dict(T=TT(55, 0, -360), H=TT(-38, 0, 0), RA=RA(20, 7, 12), LA=LA(18, 46, -24),
                   RL=RL(-51, 25), LL=LL(55, 25), loc=(0, -3.3, 0)))
    A.key(57, dict(T=TT(50, 2, -362), H=TT(-34, 0, 2), RA=RA(22, 8, 10), LA=LA(20, 44, -22),
                   RL=RL(-49, 24), LL=LL(53, 24), loc=(0, -3.3, 0)))
    A.key(63, dict(T=TT(6, 0, -372), H=TT(-4, 0, 10), RA=RA(-20, 60, -10), LA=LA(30, 30, 20),
                   RL=RL(-10, 8), LL=LL(30, 8), loc=(0, -1.4, 0), lift=0.6))
    A.key(70, READY(-360))
    A.end(); return act

ULT_EVENTS = {'Charge': 30, 'Rise': 48, 'Apex': 92, 'Impact': 101}
def anim_ult(A):
    act = A.begin('R6_Ultimate_Musou', 1, 151)
    A.key(1, READY())
    # --- charge : on se replie... puis explosion de puissance
    A.key(10, dict(T=TT(36, 0, -20), H=TT(30, 0, 10), RA=RA(52, 0, 72), LA=LA(62, 0, 62),
                   RL=RL(-20, 22), LL=LL(22, 22)))
    A.key(19, dict(T=TT(42, 0, -20), H=TT(34, 0, 10), RA=RA(55, -4, 78), LA=LA(65, -4, 66),
                   RL=RL(-22, 24), LL=LL(24, 24)), ease=SNAP)
    burst = dict(T=TT(-24, 0, -20), H=TT(-32, 0, 20), RA=RA(18, 108, -6), LA=LA(18, 108, -6),
                 RL=RL(-26, 31), LL=LL(26, 31))
    A.key(30, burst)
    rnd = random.Random(4)
    for f in range(32, 43, 2):   # tremblement de puissance
        j = lambda a: a + rnd.uniform(-3, 3)
        A.key(f, pose(burst, T=TT(j(-24), j(0), j(-20)), H=TT(j(-32), j(0), j(20)),
                      RA=RA(j(18), j(108), j(-6)), LA=LA(j(18), j(108), j(-6)), lift=rnd.uniform(0, 0.05)),
              ease=('LINEAR',))
    A.key(44, dict(T=TT(-12, 0, -20), H=TT(-22, 0, 18), RA=RA(100, 18, 4), LA=LA(28, 62, 0),
                   RL=RL(-24, 28), LL=LL(24, 28)), ease=('SINE', 'EASE_IN_OUT'))
    # --- tornade ascendante : 3 tours complets en s'elevant
    A.key(48, dict(T=TT(0, 8, -20), H=TT(0, 0, 0), RA=RA(0, 90, 62), LA=LA(0, 90, -15),
                   RL=RL(6, 2), LL=LL(-4, 2), lift=0.3), ease=('QUAD', 'EASE_IN'))
    for f, turn, lift in ((58, -230, 1.5), (68, -590, 2.8), (78, -950, 3.7), (86, -1100, 4.1)):
        A.key(f, dict(T=TT(4, 10, turn), H=TT(-4, 0, 0), RA=RA(0, 90, 56), LA=LA(0, 92, -12),
                      RL=RL(10, 3), LL=LL(-2, 3), lift=lift))
    # --- apex : on arme...
    A.key(92, dict(T=TT(-30, 0, -1100), H=TT(26, 0, 0), RA=RA(214, 10, 0), LA=LA(200, 2, 0),
                   RL=RL(14, 8), LL=LL(60, 8), loc=(0, -0.5, 0), lift=4.6))
    A.key(96, dict(T=TT(-35, 0, -1100), H=TT(28, 0, 0), RA=RA(224, 8, 0), LA=LA(208, 2, 0),
                   RL=RL(12, 8), LL=LL(64, 8), loc=(0, -0.7, 0), lift=4.75), ease=DROP)
    # --- IMPACT
    A.key(101, dict(T=TT(50, 0, -1100), H=TT(-36, 0, 0), RA=RA(24, 5, 10), LA=LA(30, 56, -30),
                    RL=RL(-48, 24), LL=LL(52, 24), loc=(0, -1.5, 0)), ease=SNAP)
    A.key(103, dict(T=TT(57, 0, -1100), H=TT(-40, 0, 0), RA=RA(20, 6, 12), LA=LA(26, 60, -32),
                    RL=RL(-53, 28), LL=LL(56, 28), loc=(0, -1.5, 0)))
    A.key(118, dict(T=TT(52, 2, -1102), H=TT(-36, 0, 2), RA=RA(22, 7, 10), LA=LA(28, 58, -30),
                    RL=RL(-51, 27), LL=LL(54, 27), loc=(0, -1.5, 0)), ease=POP)
    # --- pose de victoire
    A.key(127, dict(T=TT(-6, 0, -1125), H=TT(-12, 0, 26), RA=RA(8, 80, -46), LA=LA(92, 0, 12),
                    RL=RL(-22, 21), LL=LL(24, 21), loc=(0, -1.2, 0)))
    A.key(140, dict(T=TT(-4, 0, -1124), H=TT(-10, 0, 24), RA=RA(10, 78, -44), LA=LA(88, 2, 12),
                    RL=RL(-22, 21), LL=LL(24, 21), loc=(0, -1.15, 0)))
    A.key(151, READY(-1080))
    A.end(); return act

# ---------------------------------------------------------------- export Roblox
# Motor6D R6 (repere Roblox : Y haut, avant = -Z, bras droit = +X)
def cf_rot(*r): return Matrix((r[0:3], r[3:6], r[6:9]))
RBX_C0 = {
    'Torso': ((0, 0, 0), cf_rot(-1, 0, 0, 0, 0, 1, 0, 1, 0)),
    'Head': ((0, 1, 0), cf_rot(-1, 0, 0, 0, 0, 1, 0, 1, 0)),
    'Right Arm': ((1, 0.5, 0), cf_rot(0, 0, 1, 0, 1, 0, -1, 0, 0)),
    'Left Arm': ((-1, 0.5, 0), cf_rot(0, 0, -1, 0, 1, 0, 1, 0, 0)),
    'Right Leg': ((1, -1, 0), cf_rot(0, 0, 1, 0, 1, 0, -1, 0, 0)),
    'Left Leg': ((-1, -1, 0), cf_rot(0, 0, -1, 0, 1, 0, 1, 0, 0)),
}
RBX_C1 = {
    'Torso': ((0, 0, 0), RBX_C0['Torso'][1]), 'Head': ((0, -0.5, 0), RBX_C0['Head'][1]),
    'Right Arm': ((-0.5, 0.5, 0), RBX_C0['Right Arm'][1]), 'Left Arm': ((0.5, 0.5, 0), RBX_C0['Left Arm'][1]),
    'Right Leg': ((0.5, 1, 0), RBX_C0['Right Leg'][1]), 'Left Leg': ((-0.5, 1, 0), RBX_C0['Left Leg'][1]),
}
B2R = Matrix(((-1, 0, 0), (0, 0, 1), (0, 1, 0)))   # Blender -> Roblox

def m4(pos, rot):
    m = rot.to_4x4(); m.translation = Vector(pos); return m

def joint_transforms(arm):
    """Motor6D.Transform de chaque articulation a la frame courante"""
    out = {}
    for n in BONES.values():
        pb = arm.pose.bones[n]; B = arm.data.bones[n].matrix_local.to_3x3()
        mb = pb.matrix_basis
        Rb = B @ mb.to_3x3() @ B.inverted(); db = B @ mb.translation
        Rr = B2R @ Rb @ B2R.transposed(); dr = B2R @ db
        Q = RBX_C0[n][1]
        out[n] = m4(Q.transposed() @ dr, Q.transposed() @ Rr @ Q)
    return out

def verify_roblox(arm, parts, tr):
    """reconstruit les CFrames Roblox et compare avec Blender (doit etre ~0)"""
    upd(); err = 0.0
    hrp = Matrix.Identity(4); world = {'HumanoidRootPart': hrp}
    order = ['Torso', 'Head', 'Right Arm', 'Left Arm', 'Right Leg', 'Left Leg']
    for n in order:
        p0 = world['HumanoidRootPart' if n == 'Torso' else 'Torso']
        c0 = m4(*RBX_C0[n]); c1 = m4(*RBX_C1[n])
        world[n] = p0 @ c0 @ tr[n] @ c1.inverted()
        pb_ = arm.matrix_world.inverted() @ parts[n].matrix_world
        expect = B2R @ (pb_.translation - Vector((0, 0, 3)))
        err = max(err, (world[n].translation - expect).length)
    return err

def write_rbxmx(path, name, frames_tr, loop, priority, markers):
    ref = [0]
    def nid(): ref[0] += 1; return 'RBX%08X' % ref[0]
    def cf(m):
        t = m.translation; r = m.to_3x3()
        s = '<X>%.6f</X><Y>%.6f</Y><Z>%.6f</Z>' % tuple(t)
        for i in range(3):
            for j in range(3): s += '<R%d%d>%.6f</R%d%d>' % (i, j, r[i][j], i, j)
        return s
    def pose_xml(n, m, kids=''):
        return ('<Item class="Pose" referent="%s"><Properties><CoordinateFrame name="CFrame">%s</CoordinateFrame>'
                '<token name="EasingDirection">0</token><token name="EasingStyle">0</token>'
                '<string name="Name">%s</string><float name="Weight">1</float></Properties>%s</Item>') % (nid(), cf(m), n, kids)
    L = ['<roblox xmlns:xmime="http://www.w3.org/2005/05/xmlmime" xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
         'xsi:noNamespaceSchemaLocation="http://www.roblox.com/roblox.xsd" version="4">',
         '<External>null</External><External>nil</External>',
         '<Item class="KeyframeSequence" referent="%s"><Properties><bool name="Loop">%s</bool>'
         '<token name="Priority">%d</token><string name="Name">%s</string></Properties>' % (nid(), 'true' if loop else 'false', priority, name)]
    mk = {v: k for k, v in markers.items()}
    for i, (f, tr) in enumerate(frames_tr):
        limbs = ''.join(pose_xml(n, tr[n]) for n in ('Head', 'Right Arm', 'Left Arm', 'Right Leg', 'Left Leg'))
        body = pose_xml('HumanoidRootPart', Matrix.Identity(4), pose_xml('Torso', tr['Torso'], limbs))
        marker = ''
        if f in mk:
            marker = ('<Item class="KeyframeMarker" referent="%s"><Properties><string name="Name">%s</string>'
                      '<string name="Value">%d</string></Properties></Item>') % (nid(), mk[f], f)
        L.append('<Item class="Keyframe" referent="%s"><Properties><string name="Name">Keyframe</string>'
                 '<float name="Time">%.5f</float></Properties>%s%s</Item>' % (nid(), (f - frames_tr[0][0]) / FPS, body, marker))
    L.append('</Item></roblox>')
    with open(path, 'w') as fh: fh.write('\n'.join(L))

def export_roblox(arm, parts, acts):
    sc = bpy.context.scene
    os.makedirs(os.path.join(HERE, 'roblox'), exist_ok=True); os.makedirs(os.path.join(HERE, 'fbx'), exist_ok=True)
    spec = {'R6_Idle': (True, 0, {}), 'R6_Run': (True, 1, {}),
            'R6_Attack_Combo': (False, 2, ATTACK_EVENTS), 'R6_Ultimate_Musou': (False, 5, ULT_EVENTS)}
    ad = arm.animation_data; worst = 0.0
    for act in acts:
        ad.action = act
        loop, prio, markers = spec[act.name]
        fr = []
        for f in range(int(act.frame_start), int(act.frame_end) + 1):
            sc.frame_set(f); tr = joint_transforms(arm); fr.append((f, tr))
            worst = max(worst, verify_roblox(arm, parts, tr))
        write_rbxmx(os.path.join(HERE, 'roblox', act.name + '.rbxmx'), act.name, fr, loop, prio, markers)
        # FBX (armature seule, os = noms des parts R6)
        for o in bpy.context.selected_objects: o.select_set(False)
        arm.select_set(True); bpy.context.view_layer.objects.active = arm
        try:
            bpy.ops.export_scene.fbx(filepath=os.path.join(HERE, 'fbx', act.name + '.fbx'), use_selection=True,
                                     object_types={'ARMATURE'}, add_leaf_bones=False, bake_anim=True,
                                     bake_anim_use_all_actions=False, bake_anim_use_nla_strips=False,
                                     bake_anim_simplify_factor=0.0, bake_anim_force_startend_keying=True)
        except Exception as e: print('FBX export failed', act.name, e)
    ad.action = None
    print('[roblox] ecart max reconstruction CFrame vs Blender = %.6f studs' % worst)
    return worst

# ---------------------------------------------------------------- vitrine (timeline de demo)
IDLE0, RUN0, ATK0, ULT0, END = 1, 115, 190, 259, 412
def AT(f): return ATK0 + f - 1     # frame d'action -> frame de la demo
def UT(f): return ULT0 + f - 1

def build_showcase(arm, acts, C):
    idle, run, atk, ult = acts
    ad = arm.animation_data; ad.action = None
    def strip(act, start, repeat=1, blend_in=0, extra='NOTHING'):
        tr = ad.nla_tracks.new(); tr.name = act.name
        s = tr.strips.new(act.name, int(start), act)
        s.repeat = repeat; s.use_auto_blend = False; s.blend_in = blend_in; s.extrapolation = extra
        return s
    strip(idle, IDLE0, 2, 0, 'HOLD'); strip(run, RUN0, 4, 6); strip(atk, ATK0, 1, 5); strip(ult, ULT0, 1, 0, 'HOLD_FORWARD')
    mover = bpy.data.objects.new('Showcase_Mover', None); C.objects.link(mover); mover.empty_display_size = 2
    arm.parent = mover
    for f, y in ((114, 0), (122, -1.4), (187, -22.9), (195, -24.3)):
        mover.location = (0, y, 0); mover.keyframe_insert('location', frame=f)
    sc = bpy.context.scene
    for nme, f in (('IDLE', IDLE0), ('RUN', RUN0), ('ATTACK', ATK0), ('ULTIMATE', ULT0)):
        sc.timeline_markers.new(nme, frame=f)
    for k, v in ATTACK_EVENTS.items(): sc.timeline_markers.new(k, frame=AT(v))
    for k, v in ULT_EVENTS.items(): sc.timeline_markers.new(k, frame=UT(v))
    return mover

# ---------------------------------------------------------------- echantillonnage (positions monde)
def sample(f):
    sc = bpy.context.scene; fi = int(math.floor(f)); sc.frame_set(fi, subframe=f - fi)

def wpos(o): return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.translation.copy()
def wmat(o): return o.evaluated_get(bpy.context.evaluated_depsgraph_get()).matrix_world.copy()

def build_trail(R, C, mats):
    pts = []; t = 1.0
    while t <= END:
        sample(t); pts.append((t, wpos(R['base']), wpos(R['tip']))); t += 0.25
    spd = [0.0]
    for i in range(1, len(pts)):
        v = (pts[i][2] - pts[i - 1][2]).length / 0.25
        spd.append(max(0.0, min(1.0, (v - 0.5) / 0.9)))
    sm = [sum(spd[max(0, i - 3):i + 4]) / len(spd[max(0, i - 3):i + 4]) for i in range(len(spd))]
    sm = [min(1.0, s * 1.4) for s in sm]
    bm = bmesh.new(); vt = []
    for (tt, b, tp) in pts: vt.append((bm.verts.new(b), bm.verts.new(tp)))
    keep = 0
    for i in range(len(pts) - 1):
        if max(sm[i], sm[i + 1]) < 0.02: continue
        if (pts[i + 1][2] - pts[i][2]).length > 4.0: continue   # coupe NLA
        bm.faces.new((vt[i][0], vt[i][1], vt[i + 1][1], vt[i + 1][0])); keep += 1
    me = mesh_from_bm('SwordTrail', bm, [mats['trail']])
    n = len(me.vertices)
    tv, wv, sv = [0.0] * n, [0.0] * n, [0.0] * n
    for i, (tt, b, tp) in enumerate(pts):
        for k, w in ((2 * i, 0.0), (2 * i + 1, 1.0)): tv[k] = tt; wv[k] = w; sv[k] = sm[i]
    for nme, arr in (('t', tv), ('w', wv), ('spd', sv)):
        a = me.attributes.new(nme, 'FLOAT', 'POINT'); a.data.foreach_set('value', arr)
    o = obj('SwordTrail', me, C); o.color = (1, 1, 1, 1)
    o2 = obj('SwordTrailCore', me, C); o2.color = (1, 1, 1, 1)
    o2.material_slots[0].link = 'OBJECT'; o2.material_slots[0].material = mats['trail_core']
    for x in (o, o2): x.visible_shadow = False
    print('[trail] %d quads' % keep)

# ---------------------------------------------------------------- helpers de cles VFX
def kf(o, f, loc=None, scl=None, rot=None, a=None, col=None, ease=None):
    if loc is not None: o.location = loc; o.keyframe_insert('location', frame=f)
    if scl is not None:
        o.scale = scl if hasattr(scl, '__len__') else (scl, scl, scl); o.keyframe_insert('scale', frame=f)
    if rot is not None: o.rotation_euler = rot; o.keyframe_insert('rotation_euler', frame=f)
    if a is not None or col is not None:
        c = list(o.color)
        if col is not None: c[0:3] = col
        if a is not None: c[3] = a
        o.color = c; o.keyframe_insert('color', frame=f)
    if ease:
        for fc in fcurves_of(o):
            for kp in fc.keyframe_points:
                if abs(kp.co[0] - f) < 1e-3:
                    kp.interpolation = ease[0]
                    if len(ease) > 1: kp.easing = ease[1]

def all_linear(o):
    for fc in fcurves_of(o):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'

FIRE = (1.0, 0.42, 0.08); GOLD = (1.0, 0.75, 0.25); HOT = (1.0, 0.9, 0.7); RED = (1.0, 0.12, 0.03)

def fx(name, me, C, col=FIRE):
    o = obj(name, me, C); o.color = (*col, 0.0); o.visible_shadow = False
    return o

def ring(C, me, f, pos, r0, r1, dur, col=FIRE, a0=1.0, rotx=0.0):
    o = fx('Shockwave', me, C, col)
    kf(o, f - 1, loc=pos, scl=r0, a=0.0, rot=(rotx, 0, random.uniform(0, 6.3)))
    kf(o, f, scl=r0, a=a0, ease=SNAP_Q); kf(o, f + dur, scl=r1, a=0.0)
    return o

def burst(C, me, f, pos, size=1.5, col=HOT, dur=6):
    o = fx('HitSpark', me, C, col)
    kf(o, f - 1, loc=pos, scl=0.01, a=0.0, rot=(random.uniform(0, 6.3), random.uniform(0, 6.3), random.uniform(0, 6.3)))
    kf(o, f, scl=size * 0.7, a=1.0, ease=SNAP_Q); kf(o, f + dur, scl=size * 1.4, a=0.0)

def flash(C, me, f, pos, size=2.0, col=HOT, dur=8, a0=1.0):
    o = fx('Flash', me, C, col)
    kf(o, f - 1, loc=pos, scl=0.01, a=0.0); kf(o, f, scl=size * 0.6, a=a0, ease=SNAP_Q); kf(o, f + dur, scl=size, a=0.0)

def debris(C, rocks, f, pos, n, spread=1.2, power=1.0):
    for i in range(n):
        me = random.choice(rocks); o = obj('Debris', me, C)
        ang = random.uniform(0, 2 * math.pi); r = random.uniform(0.2, spread)
        p = Vector((pos[0] + math.cos(ang) * r, pos[1] + math.sin(ang) * r, 0.15))
        v = Vector((math.cos(ang), math.sin(ang), 0)) * random.uniform(0.08, 0.32) * power
        v.z = random.uniform(0.25, 0.6) * power; s = random.uniform(0.12, 0.38)
        rv = Vector((random.uniform(-.5, .5), random.uniform(-.5, .5), random.uniform(-.5, .5)))
        kf(o, f - 1, loc=p, scl=0.0, rot=(0, 0, 0)); kf(o, f, scl=s)
        t = 0; rot = Vector((0, 0, 0))
        while True:
            t += 2; p = p + v * 2; v.z -= 0.035 * 2; rot += rv * 2
            if p.z <= s * 0.5:
                p.z = s * 0.5; kf(o, f + t, loc=p, rot=rot); break
            kf(o, f + t, loc=p, rot=rot)
        kf(o, f + t + 30, scl=s); kf(o, f + t + 45, scl=0.0)
        for fc in fcurves_of(o):
            if fc.data_path in ('location', 'rotation_euler'):
                for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'

def puffs(C, me, f, pos, n=3, size=0.8, col=(0.55, 0.5, 0.45), spread=0.5, a0=0.55, dur=16, drift=(0, 0.4, 0.25)):
    for i in range(n):
        o = fx('Dust', me, C, col)
        p = Vector(pos) + Vector((random.uniform(-spread, spread), random.uniform(-spread, spread), 0.1))
        d = Vector(drift) + Vector((random.uniform(-.2, .2), random.uniform(-.2, .2), random.uniform(0, .2)))
        kf(o, f - 1, loc=p, scl=0.01, a=0.0); kf(o, f, scl=size * 0.35, a=a0, ease=SNAP_Q)
        kf(o, f + dur, loc=p + d * 2, scl=size * random.uniform(0.9, 1.3), a=0.0)

def embers(C, me, f0, f1, center, n, radius=3.0, rise=(0.03, 0.09), col=FIRE, size=0.06, life=(25, 45)):
    for i in range(n):
        o = fx('Ember', me, C, col)
        st = random.randint(f0, max(f0, f1)); life_ = random.randint(*life)
        ang = random.uniform(0, 2 * math.pi); r = random.uniform(0.3, radius)
        p = Vector((center[0] + math.cos(ang) * r, center[1] + math.sin(ang) * r, center[2] + random.uniform(0, 1.5)))
        sp = random.uniform(*rise); ph = random.uniform(0, 6.3)
        kf(o, st - 1, loc=p, scl=size, a=0.0)
        for k in range(0, life_ + 1, 3):
            q = p + Vector((math.sin(ph + k * 0.15) * 0.4, math.cos(ph + k * 0.11) * 0.4, sp * k))
            a = min(1.0, k / 6.0) * (1 - k / life_)
            kf(o, st + k, loc=q, a=a * 1.0)

# ---------------------------------------------------------------- tous les VFX
def build_vfx(arm, P, R, mover, C):
    mats = {
        'trail': fx_mat('FX_SwordTrail', lambda X: mk_trail(X), 14.0),
        'trail_core': fx_mat('FX_SwordTrailCore', lambda X: mk_trail(X, 3.0, True), 30.0),
        'ring': fx_mat('FX_Ring', mk_ring, 10.0), 'soft': fx_mat('FX_Soft', mk_soft, 7.0),
        'shell': fx_mat('FX_Shell', mk_shell, 8.0), 'pillar': fx_mat('FX_Pillar', mk_pillar, 12.0),
        'aura': fx_mat('FX_Aura', mk_aura, 5.0), 'tornado': fx_mat('FX_Tornado', mk_tornado, 7.0),
        'crack': fx_mat('FX_Crack', mk_crack, 14.0), 'magic': fx_mat('FX_MagicCircle', mk_magic, 9.0),
        'spark': fx_mat('FX_Spark', None, 18.0), 'ember': fx_mat('FX_Ember', None, 20.0),
        'ghost': fx_mat('FX_Afterimage', mk_shell, 4.0),
        'smoke': fx_mat('FX_Dust', mk_soft, 0.9, mode='MIX'), 'speed': fx_mat('FX_SpeedLine', None, 4.0),
        'blade': fx_mat('FX_BladeGlow', mk_shell, 10.0),
    }
    ME = {
        'ring': mesh_from_bm('fx_ring', bm_plane(), [mats['ring']]),
        'soft': mesh_from_bm('fx_soft', bm_sphere(1.0), [mats['soft']], True),
        'shell': mesh_from_bm('fx_shell', bm_sphere(1.0), [mats['shell']], True),
        'pillar': mesh_from_bm('fx_pillar', bm_cyl(1, 1, 1, 48, False, 0), [mats['pillar']], True),
        'aura': mesh_from_bm('fx_aura', bm_cyl(1, 0.75, 1, 48, False, 0), [mats['aura']], True),
        'tornado': mesh_from_bm('fx_tornado', bm_cyl(0.7, 1.35, 1, 64, False, 0), [mats['tornado']], True),
        'crack': mesh_from_bm('fx_crack', bm_plane(), [mats['crack']]),
        'magic': mesh_from_bm('fx_magic', bm_plane(), [mats['magic']]),
        'ember': mesh_from_bm('fx_ember', bm_sphere(1.0, 1), [mats['ember']], True),
        'dust': mesh_from_bm('fx_dust', bm_sphere(1.0, 2), [mats['smoke']], True),
        'speed': mesh_from_bm('fx_speed', bm_box(0.035, 3.2, 0.035), [mats['speed']]),
    }
    # eclat d'impact : epines dans toutes les directions
    bm = bmesh.new(); rs = random.Random(9)
    for i in range(16):
        d = Vector((rs.gauss(0, 1), rs.gauss(0, 1), rs.gauss(0, 1))).normalized(); Ln = rs.uniform(0.6, 1.0)
        u = d.orthogonal().normalized(); w = d.cross(u)
        tipv = bm.verts.new(d * Ln); bv = [bm.verts.new(d * 0.12 + (u * math.cos(a) + w * math.sin(a)) * 0.05)
                                           for a in (0, 2.09, 4.19)]
        o = bm.verts.new((0, 0, 0))
        for k in range(3):
            bm.faces.new((bv[k], bv[(k + 1) % 3], tipv)); bm.faces.new((bv[(k + 1) % 3], bv[k], o))
    ME['spark'] = mesh_from_bm('fx_spark', bm, [mats['spark']])
    rockmat = plastic('Rock', '#4A4038', 0.9)
    rocks = []
    for i in range(5):
        bm = bm_sphere(1.0, 1)
        for v in bm.verts: v.co *= random.uniform(0.7, 1.25)
        rocks.append(mesh_from_bm('rock%d' % i, bm, [rockmat]))

    build_trail(R, C, mats)

    # ---- lueur de la lame (enveloppe) + lumiere de l'epee
    blade = R['blade']
    glow = obj('BladeGlow', blade.data.copy(), C)
    glow.data.materials.clear(); glow.data.materials.append(mats['blade'])
    upd(); glow.matrix_world = blade.matrix_world.copy(); parent_keep(glow, blade)
    glow.scale = (3.2, 1.03, 1.35); glow.color = (*FIRE, 0.0); glow.visible_shadow = False
    slight = bpy.data.lights.new('SwordLight', 'POINT'); slight.color = FIRE; slight.shadow_soft_size = 0.5
    sl = obj('SwordLight', slight, C); upd(); sl.matrix_world = R['mid'].matrix_world.copy(); parent_keep(sl, R['mid'])
    for f, a, e in ((1, 0.18, 0), (ATK0, 0.25, 0), (AT(5), 0.7, 400), (AT(50), 0.7, 400), (AT(65), 0.25, 50),
                    (UT(8), 0.35, 100), (UT(30), 1.0, 1500), (UT(100), 1.0, 2500), (UT(104), 0.6, 600), (END, 0.3, 120)):
        kf(glow, f, a=a); slight.energy = e; slight.keyframe_insert('energy', frame=f)

    # ---- aura (2 couches) attachee au torse
    auras = []
    for nme, col, rr, hh in (('AuraOuter', RED, 1.9, 7.0), ('AuraInner', GOLD, 1.45, 5.6)):
        o = fx(nme, ME['aura'], C, col); o.location = (0, 0, -0.4); o.scale = (rr, rr, hh)
        o.rotation_euler = (0, 0, random.uniform(0, 6))
        cst = o.constraints.new('COPY_LOCATION'); cst.target = arm; cst.subtarget = 'Torso'; cst.use_offset = True
        o.location = (0, 0, -3.4)
        auras.append(o)
    for i, o in enumerate(auras):
        base_s = Vector(o.scale)
        for f, a, s in ((1, 0.12, 1.0), (RUN0, 0.2, 1.0), (ATK0, 0.3, 1.0), (UT(1), 0.3, 1.0), (UT(10), 0.55, 0.85),
                        (UT(19), 0.75, 0.8), (UT(30), 1.0, 1.4), (UT(36), 0.95, 1.15), (UT(44), 1.0, 1.2),
                        (UT(48), 0.45, 1.0), (UT(92), 0.8, 1.1), (UT(101), 1.0, 1.5), (UT(112), 0.65, 1.2),
                        (UT(130), 0.35, 1.0), (END, 0.22, 1.0)):
            kf(o, f, a=a * (1.8 if i == 0 else 1.4), scl=Vector((base_s.x * s, base_s.y * s, base_s.z * (0.8 + 0.2 * s))))

    def charpos(f):
        sample(f); return wpos(P['Torso'])
    def bladetip(f):
        sample(f); return wpos(R['tip'])

    # ---- braises d'ambiance (idle)
    embers(C, ME['ember'], 1, 100, (0, 0, 0.3), 14, 3.0, (0.02, 0.05), FIRE, 0.05, (40, 70))

    # ---- course : poussiere a chaque appui + lignes de vitesse
    for k in range(4):
        for f, foot in ((RUN0 + 20 * k, 'Left Leg'), (RUN0 + 10 + 20 * k, 'Right Leg')):
            if f < RUN0 + 4: continue
            sample(f); p = wpos(R['feet'][foot]); p.z = 0.05
            puffs(C, ME['dust'], f, p, 3, 1.0, drift=(0, 0.8, 0.2))
    rs = random.Random(3)
    for i in range(22):
        o = fx('SpeedLine', ME['speed'], C, (1, 0.95, 0.85))
        x = rs.choice((-1, 1)) * rs.uniform(1.4, 4.5); z = rs.uniform(0.3, 6.5)
        o.parent = mover; f = RUN0 + 6 + rs.randint(0, 6)
        kf(o, RUN0, loc=(x, -7, z), a=0.0)
        while f < ATK0 - 4:
            d = rs.randint(4, 7); a = rs.uniform(0.25, 0.7)
            kf(o, f, loc=(x, -7, z), a=0.0); kf(o, f + 1, a=a); kf(o, f + d - 1, a=a); kf(o, f + d, loc=(x, 9, z), a=0.0)
            f += d + rs.randint(0, 4)
        all_linear(o)

    # ---- combo
    sample(AT(8)); p = wpos(R['mid']); burst(C, ME['spark'], AT(8), p, 1.8); flash(C, ME['soft'], AT(8), p, 1.5, HOT, 5)
    burst(C, ME['spark'], AT(10), bladetip(AT(10)), 1.2, GOLD)
    cp = charpos(AT(24)); ring(C, ME['ring'], AT(24), (cp.x, cp.y, cp.z - 0.3), 1.2, 7.5, 10, HOT, 0.8)
    burst(C, ME['spark'], AT(25), bladetip(AT(25)), 1.4, GOLD)
    tp = bladetip(AT(47)); imp = (tp.x, tp.y, 0.06); atk_imp = Vector(imp)
    ring(C, ME['ring'], AT(47), imp, 0.6, 11, 14, FIRE); ring(C, ME['ring'], AT(49), imp, 0.4, 7, 12, HOT, 0.7)
    o = fx('GroundCrack', ME['crack'], C, FIRE)
    kf(o, AT(47) - 1, loc=(imp[0], imp[1], 0.03), scl=0.01, a=0.0, rot=(0, 0, 1.0))
    kf(o, AT(47), scl=1.0, a=1.0, ease=SNAP_Q); kf(o, AT(50), scl=3.6); kf(o, AT(62), a=0.7); kf(o, AT(85), a=0.0)
    burst(C, ME['spark'], AT(47), (imp[0], imp[1], 0.5), 2.4); flash(C, ME['soft'], AT(47), (imp[0], imp[1], 0.4), 1.8, HOT, 6, 0.7)
    o = fx('ImpactDome', ME['shell'], C, FIRE)
    kf(o, AT(47) - 1, loc=imp, scl=0.01, a=0.0); kf(o, AT(47), scl=1.0, a=0.6, ease=SNAP_Q); kf(o, AT(55), scl=5.0, a=0.0)
    debris(C, rocks, AT(47), imp, 14, 1.5, 1.0); puffs(C, ME['dust'], AT(48), imp, 7, 2.2, spread=1.5, a0=0.5, dur=28)

    # ---- ultime : cercle magique + particules qui convergent
    cp = charpos(UT(6)); g0 = (cp.x, cp.y, 0.04)
    o = fx('MagicCircle', ME['magic'], C, GOLD)
    kf(o, UT(5), loc=g0, scl=0.5, a=0.0, rot=(0, 0, 0)); kf(o, UT(20), scl=4.8, a=1.0, rot=(0, 0, 2.0))
    kf(o, UT(46), scl=5.2, a=1.0, rot=(0, 0, 5.0)); kf(o, UT(58), scl=7.5, a=0.0, rot=(0, 0, 6.5))
    o2 = fx('MagicCircleInner', ME['magic'], C, RED)
    kf(o2, UT(9), loc=(g0[0], g0[1], 0.05), scl=0.3, a=0.0, rot=(0, 0, 0)); kf(o2, UT(24), scl=2.6, a=0.9, rot=(0, 0, -3.0))
    kf(o2, UT(46), scl=2.8, a=0.9, rot=(0, 0, -7.0)); kf(o2, UT(56), scl=0.5, a=0.0, rot=(0, 0, -8.0))
    rs = random.Random(11)
    for i in range(44):
        o = fx('ChargeOrb', ME['ember'], C, rs.choice((GOLD, FIRE, HOT)))
        arrive = rs.randint(UT(14), UT(44)); start = arrive - rs.randint(9, 14)
        sample(arrive); dst = wpos(R['mid'])
        cpos = charpos(start)
        d = Vector((rs.gauss(0, 1), rs.gauss(0, 1), abs(rs.gauss(0, 0.7)))).normalized() * rs.uniform(4.5, 7.5)
        src = cpos + d
        kf(o, start - 1, loc=src, scl=0.0, a=0.0); kf(o, start, scl=0.09, a=1.0, ease=('QUAD', 'EASE_IN'))
        kf(o, arrive, loc=dst, scl=0.05, a=1.0); kf(o, arrive + 1, a=0.0)
    cp = charpos(UT(30)); charge_cp = Vector((cp.x, cp.y, 0.0))
    ring(C, ME['ring'], UT(30), (cp.x, cp.y, 0.06), 1.0, 9.0, 12, GOLD)
    flash(C, ME['soft'], UT(30), (cp.x, cp.y, 3.2), 1.6, HOT, 6, 0.4)
    o = fx('PowerDome', ME['shell'], C, GOLD)
    kf(o, UT(30) - 1, loc=(cp.x, cp.y, 2.5), scl=0.5, a=0.0); kf(o, UT(30), scl=1.2, a=0.35, ease=SNAP_Q)
    kf(o, UT(40), scl=5.0, a=0.0)
    debris(C, rocks, UT(30), (cp.x, cp.y, 0), 8, 2.5, 0.6)
    embers(C, ME['ember'], UT(10), UT(44), (cp.x, cp.y, 0.2), 30, 3.5, (0.06, 0.14), GOLD, 0.06, (18, 32))

    # ---- faisceau qui part de l'epee vers le ciel
    beam = fx('SwordBeam', ME['pillar'], C, HOT)
    upd(); beam.matrix_world = R['tip'].matrix_world.copy(); parent_keep(beam, R['tip'])
    beam.rotation_euler = (rad(90), 0, 0)   # axe Z local du cylindre -> -Y (direction de la lame)
    for f, r, h, a in ((UT(43), 0.05, 0.1, 0.0), (UT(45), 0.4, 34, 1.0), (UT(50), 0.6, 36, 1.0), (UT(56), 0.05, 38, 0.0)):
        kf(beam, f, scl=(r, r, h), a=a)
    beam.keyframe_insert('rotation_euler', frame=UT(43))

    # ---- tornade ascendante (2 couches) + anneaux de vent
    cp = charpos(UT(60))
    for i, (col, rr, hh, spin) in enumerate(((FIRE, 2.6, 10.5, -2), (GOLD, 2.0, 12.5, -3))):
        o = fx('Tornado', ME['tornado'], C, col)
        kf(o, UT(45), loc=(cp.x, cp.y, -0.2), scl=(rr * 0.4, rr * 0.4, hh * 0.3), a=0.0, rot=(0, 0, 0))
        kf(o, UT(52), scl=(rr, rr, hh), a=0.75 - 0.15 * i)
        kf(o, UT(86), scl=(rr * 1.15, rr * 1.15, hh * 1.1), a=0.75 - 0.15 * i)
        kf(o, UT(95), scl=(rr * 1.8, rr * 1.8, hh * 0.9), a=0.0, rot=(0, 0, spin * 2 * math.pi * 4))
        for fc in fcurves_of(o):
            if fc.data_path == 'rotation_euler':
                for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
    for f in (UT(52), UT(60), UT(68), UT(76), UT(84)):
        cp = charpos(f); ring(C, ME['ring'], f, (cp.x, cp.y, cp.z - 0.6), 1.5, 6.5, 9, HOT, 0.7)
    puffs(C, ME['dust'], UT(50), (cp.x, cp.y, 0.1), 8, 2.0, spread=2.5, a0=0.4, dur=30, drift=(0, 0, 0.6))
    burst(C, ME['spark'], UT(93), bladetip(UT(93)), 1.6, GOLD); burst(C, ME['spark'], UT(97), bladetip(UT(97)), 2.0, HOT)

    # ---- IMPACT final
    tp = bladetip(UT(101)); imp = Vector((tp.x, tp.y, 0.06))
    for f, r1, d, col, a0 in ((UT(101), 17, 16, FIRE, 1.0), (UT(103), 12, 14, HOT, 0.8),
                             (UT(107), 22, 24, RED, 0.7), (UT(112), 26, 28, GOLD, 0.5)):
        ring(C, ME['ring'], f, imp, 0.8, r1, d, col, a0)
    ring(C, ME['ring'], UT(101), imp + Vector((0, 0, 1.5)), 0.6, 10, 10, HOT, 0.8, rotx=rad(90))
    o = fx('ImpactDome', ME['shell'], C, FIRE)
    kf(o, UT(100), loc=imp, scl=0.01, a=0.0); kf(o, UT(101), scl=1.5, a=0.45, ease=SNAP_Q); kf(o, UT(110), scl=9.5, a=0.0)
    flash(C, ME['soft'], UT(101), imp + Vector((0, 0, 1.0)), 2.6, HOT, 8, 0.6)
    o = fx('LightPillar', ME['pillar'], C, FIRE)
    for f, r, a in ((UT(100), 0.1, 0.0), (UT(102), 1.5, 1.0), (UT(105), 1.9, 0.9), (UT(117), 1.6, 0.8), (UT(128), 0.2, 0.0)):
        kf(o, f, loc=imp, scl=(r, r, 45), a=a)
    o = fx('LightPillarCore', ME['pillar'], C, HOT)
    for f, r, a in ((UT(100), 0.05, 0.0), (UT(102), 0.55, 1.0), (UT(114), 0.6, 0.9), (UT(124), 0.05, 0.0)):
        kf(o, f, loc=imp, scl=(r, r, 50), a=a)
    o = fx('GroundCrack', ME['crack'], C, FIRE)
    kf(o, UT(100), loc=(imp.x, imp.y, 0.03), scl=0.01, a=0.0, rot=(0, 0, 2.3))
    kf(o, UT(101), scl=2.5, a=1.0, ease=SNAP_Q); kf(o, UT(106), scl=7.0); kf(o, UT(130), a=0.75); kf(o, END, a=0.25)
    for k in range(3):
        burst(C, ME['spark'], UT(101) + 2 * k, imp + Vector((random.uniform(-1, 1), random.uniform(-1, 1), 0.8)), 3.0 - 0.5 * k)
    debris(C, rocks, UT(101), imp, 40, 2.2, 1.35)
    puffs(C, ME['dust'], UT(102), imp, 12, 3.0, spread=2.5, a0=0.45, dur=40, drift=(0, 0, 0.35))
    embers(C, ME['ember'], UT(101), UT(140), (imp.x, imp.y, 0.2), 60, 6.0, (0.05, 0.15), FIRE, 0.07, (25, 45))
    il = bpy.data.lights.new('ImpactLight', 'POINT'); il.color = (1, 0.55, 0.2); il.shadow_soft_size = 2
    lo = obj('ImpactLight', il, C, imp + Vector((0, 0, 2)))
    for f, e in ((AT(46), 0), (AT(47), 20000), (AT(56), 0), (UT(29), 0), (UT(30), 12000), (UT(38), 0),
                 (UT(100), 0), (UT(101), 90000), (UT(108), 25000), (UT(125), 4000), (END, 1500)):
        il.energy = e; il.keyframe_insert('energy', frame=f)
        at_ = imp if f >= UT(90) else (charge_cp if f >= UT(20) else atk_imp)
        lo.location = at_ + Vector((0, 0, 2.5)); lo.keyframe_insert('location', frame=f)
    for fc in fcurves_of(lo):
        for kp in fc.keyframe_points: kp.interpolation = 'CONSTANT'
    return mats

def build_afterimages(P, R, C, mats):
    parts = [P[n] for n in ('Torso', 'Head', 'Right Arm', 'Left Arm', 'Right Leg', 'Left Leg')] + [R['blade'], R['guard']]
    frames = list(range(AT(6), AT(10))) + [AT(22), AT(24), AT(26), AT(28)] + list(range(AT(44), AT(48))) + \
             list(range(UT(50), UT(88), 4)) + list(range(UT(96), UT(101)))
    for f in frames:
        sample(f); ms = [wmat(p) for p in parts]
        for p, m in zip(parts, ms):
            o = obj('Afterimage', p.data, C); o.matrix_world = m
            o.material_slots[0].link = 'OBJECT'; o.material_slots[0].material = mats['ghost']
            o.color = (*FIRE, 0.0); o.visible_shadow = False
            kf(o, f, a=0.0); kf(o, f + 1, a=0.6); kf(o, f + 8, a=0.0)

def visibility_windows(C):
    """un VFX n'existe au rendu que pendant sa vie (sinon les couches transparentes
       invisibles s'empilent et Cycles/Eevee rendent du noir)"""
    n = 0
    for o in C.objects:
        fa = [fc for fc in fcurves_of(o) if fc.data_path == 'color' and fc.array_index == 3]
        if not fa: continue
        ks = sorted((kp.co[0], kp.co[1]) for kp in fa[0].keyframe_points)
        pos = [i for i, (f, v) in enumerate(ks) if v > 1e-3]
        if not pos: o.hide_render = True; o.hide_viewport = True; continue
        a = ks[max(0, pos[0] - 1)][0]; b = ks[min(len(ks) - 1, pos[-1] + 1)][0]
        if pos[0] == 0: a = 1 if a <= 1 else a
        for prop in ('hide_render', 'hide_viewport'):
            if a > 1:
                setattr(o, prop, True); o.keyframe_insert(prop, frame=int(a) - 1)
            setattr(o, prop, False); o.keyframe_insert(prop, frame=int(a))
            if pos[-1] < len(ks) - 1:
                setattr(o, prop, False); o.keyframe_insert(prop, frame=int(b))
                setattr(o, prop, True); o.keyframe_insert(prop, frame=int(b) + 1)
        n += 1
    print('[vfx] fenetres de visibilite sur %d objets' % n)

# ---------------------------------------------------------------- decor, lumieres, camera, rendu
def build_env(C, mover):
    m, nt = new_mat('Baseplate'); X = NT(nt)
    o = X.sep()
    def lines(v):
        return X.ramp(X.m('PINGPONG', X.m('DIVIDE', v, 2.0), 0.5), [(0, g(1)), (0.025, g(0)), (1, g(0))])
    gl = X.m('MAXIMUM', lines(o['X']), lines(o['Y']))
    nz = X.noise(X.coords(), 0.35, 4)
    base = X.n('ShaderNodeMix'); base.data_type = 'RGBA'
    X.L(nz, base.inputs['Factor']); base.inputs['A'].default_value = (*srgb('#5A5D66'), 1); base.inputs['B'].default_value = (*srgb('#474A52'), 1)
    mix = X.n('ShaderNodeMix'); mix.data_type = 'RGBA'
    X.L(X.m('MULTIPLY', gl, 0.6), mix.inputs['Factor']); X.L(base.outputs['Result'], mix.inputs['A'])
    mix.inputs['B'].default_value = (*srgb('#1A1B1F'), 1)
    b = X.n('ShaderNodeBsdfPrincipled'); X.L(mix.outputs['Result'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = 0.6
    out = X.n('ShaderNodeOutputMaterial'); X.L(b.outputs[0], out.inputs[0])
    bm = bm_plane(); bmesh.ops.scale(bm, vec=(120, 120, 1), verts=bm.verts)
    obj('Baseplate', mesh_from_bm('Baseplate', bm, [m]), C)
    rs = random.Random(21)
    for i in range(26):   # quelques rochers / piliers de decor (cote oppose aux cameras)
        while True:
            a = rs.uniform(math.radians(20), math.radians(160)); r = rs.uniform(14, 40)
            px, py = math.cos(a) * r * 1.4, math.sin(a) * r - 18
            if abs(px) > 11 or py > 9: break
        h = rs.uniform(2, 9); w = rs.uniform(1.2, 3)
        p = obj('Pillar', mesh_from_bm('pil', bm_box(w, w, h, (0, 0, h / 2)), [plastic('Stone', '#3A3634', 0.85)]), C,
                (px, py, 0))
        p.rotation_euler = (rs.uniform(-.08, .08), rs.uniform(-.08, .08), rs.uniform(0, 3))
    sc = bpy.context.scene
    w = bpy.data.worlds.new('World'); sc.world = w
    try: w.use_nodes = True
    except Exception: pass
    bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground')
    if not bg.outputs[0].is_linked:
        wo = w.node_tree.nodes.get('World Output') or w.node_tree.nodes.new('ShaderNodeOutputWorld')
        w.node_tree.links.new(bg.outputs[0], wo.inputs[0])
    for f, c in ((1, (0.03, 0.04, 0.08)), (UT(1), (0.03, 0.04, 0.08)), (UT(12), (0.05, 0.012, 0.008)),
                 (UT(100), (0.06, 0.014, 0.008)), (UT(101), (0.45, 0.16, 0.05)), (UT(108), (0.07, 0.016, 0.01)),
                 (END, (0.03, 0.014, 0.02))):
        bg.inputs[0].default_value = (*c, 1); bg.inputs[0].keyframe_insert('default_value', frame=f)
    bg.inputs[1].default_value = 1.0
    sun = bpy.data.lights.new('Key', 'SUN'); sun.energy = 4.0; sun.color = (1, 0.88, 0.75); sun.angle = rad(4)
    obj('KeyLight', sun, C).rotation_euler = (rad(50), rad(6), rad(-25))
    rim = bpy.data.lights.new('Rim', 'SUN'); rim.energy = 3.0; rim.color = (0.45, 0.65, 1.0)
    obj('RimLight', rim, C).rotation_euler = (rad(-60), 0, rad(160))
    fill = bpy.data.lights.new('Fill', 'AREA'); fill.energy = 2500; fill.size = 12; fill.color = (0.6, 0.5, 1.0)
    fo = obj('FillLight', fill, C, (-10, -10, 6)); fo.parent = mover
    tc = fo.constraints.new('TRACK_TO'); tc.target = mover; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'

def build_camera(C, mover):
    sc = bpy.context.scene
    rig = bpy.data.objects.new('CamRig', None); C.objects.link(rig)
    c = rig.constraints.new('COPY_LOCATION'); c.target = mover
    cd = bpy.data.cameras.new('Cam'); cd.lens = 30; cd.sensor_width = 36; cd.clip_end = 400
    cam = obj('Camera', cd, C); cam.parent = rig
    tgt = bpy.data.objects.new('CamTarget', None); C.objects.link(tgt); tgt.parent = rig
    tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
    sc.camera = cam
    shots = [
        [(1, (-4.6, -8.0, 3.6), (0, 0, 3.0), 32), (IDLE0 + 113, (-6.5, -11.0, 3.2), (0, 0, 2.8), 32)],
        [(RUN0, (9.5, -6.5, 2.2), (0, -2.0, 2.6), 28), (ATK0 - 1, (8.5, -8.0, 2.4), (0, -2.0, 2.6), 28)],
        [(ATK0, (-8.5, -10.5, 3.6), (0, -1.8, 2.6), 30), (AT(37), (-7.6, -11.5, 2.8), (0, -2.0, 2.8), 30)],
        [(AT(38), (-11.5, -5.0, 2.0), (0, -2.6, 2.8), 28), (AT(70), (-12.5, -6.5, 2.6), (0, -2.2, 2.6), 28)],
        [(ULT0, (2.8, -8.0, 1.6), (0, 0, 3.4), 30), (UT(42), (3.6, -9.5, 1.0), (0, 0, 4.2), 28),
         (UT(70), (7.0, -15.0, 1.2), (0, 0, 6.0), 24)],
        [(UT(71), (-7.5, -16.0, 1.4), (0, -0.5, 6.4), 24), (UT(100), (-8.5, -17.0, 2.4), (0, -0.8, 4.4), 24)],
        [(UT(101), (11.0, -19.0, 5.5), (0, -1.5, 2.2), 22), (UT(126), (7.5, -13.5, 3.4), (0, -1.3, 2.6), 26),
         (END, (4.8, -9.5, 2.8), (0, -1.2, 3.0), 30)],
    ]
    cuts = []
    for shot in shots:
        for f, cl, tl, lens in shot:
            cam.location = cl; cam.keyframe_insert('location', frame=f)
            tgt.location = tl; tgt.keyframe_insert('location', frame=f)
            cd.lens = lens; cd.keyframe_insert('lens', frame=f)
        cuts.append(shot[-1][0])
    for ob in (cam, tgt, cd):
        for fc in fcurves_of(ob):
            for kp in fc.keyframe_points:
                kp.interpolation = 'CONSTANT' if int(kp.co[0]) in cuts[:-1] else 'BEZIER'
                kp.handle_left_type = kp.handle_right_type = 'AUTO_CLAMPED'
    for ob, k in ((cam, 1.0), (tgt, 0.6)):   # tremblements camera sur les impacts
        for fc in fcurves_of(ob):
            if fc.data_path != 'location': continue
            for f0, f1, st in ((AT(47), AT(47) + 12, 0.35), (UT(30), UT(30) + 10, 0.2), (UT(101), UT(101) + 26, 0.9)):
                md = fc.modifiers.new('NOISE'); md.scale = 1.6; md.strength = st * k; md.phase = random.uniform(0, 50)
                md.use_restricted_range = True; md.frame_start = f0; md.frame_end = f1; md.blend_out = (f1 - f0) * 0.7
    return cam

def setup_render():
    sc = bpy.context.scene
    sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = END
    sc.render.resolution_x = 1920; sc.render.resolution_y = 1080; sc.render.resolution_percentage = 50
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5
    try: sc.render.motion_blur_position = 'START'
    except Exception: pass
    sc.render.engine = 'CYCLES'
    sc.cycles.device = 'CPU'; sc.cycles.samples = 24; sc.cycles.use_denoising = True
    sc.render.use_persistent_data = True
    sc.cycles.max_bounces = 4; sc.cycles.diffuse_bounces = 2; sc.cycles.glossy_bounces = 2
    sc.cycles.transmission_bounces = 2; sc.cycles.transparent_max_bounces = 64
    sc.view_settings.view_transform = 'AgX'
    try: sc.view_settings.look = 'AgX - Medium High Contrast'
    except Exception:
        try: sc.view_settings.look = 'Medium High Contrast'
        except Exception: pass
    gtree = bpy.data.node_groups.new('Bloom', 'CompositorNodeTree')
    gtree.interface.new_socket('Image', in_out='OUTPUT', socket_type='NodeSocketColor')
    rl = gtree.nodes.new('CompositorNodeRLayers'); gl = gtree.nodes.new('CompositorNodeGlare')
    out = gtree.nodes.new('NodeGroupOutput')
    try: gl.inputs['Type'].default_value = 'Fog Glow'
    except Exception: pass
    for k, v in (('Threshold', 0.9), ('Size', 0.85), ('Strength', 0.9), ('Saturation', 1.15)):
        try: gl.inputs[k].default_value = v
        except Exception: pass
    try: gl.inputs['Quality'].default_value = 'Medium'
    except Exception: pass
    gtree.links.new(rl.outputs['Image'], gl.inputs['Image']); gtree.links.new(gl.outputs['Image'], out.inputs[0])
    sc.compositing_node_group = gtree; sc.render.use_compositing = True
    try:  # reglages Eevee (pour le viewport / rendu rapide chez toi)
        sc.eevee.taa_render_samples = 32; sc.eevee.use_shadows = True
    except Exception: pass

# ---------------------------------------------------------------- main
def main():
    reset()
    sc = bpy.context.scene; sc.render.fps = FPS
    C = coll('Character'); FX = coll('VFX'); ENV = coll('Environment'); CAM = coll('Camera')
    arm, P, R, M = build_character(C)
    A = Animator(arm)
    acts = [anim_idle(A), anim_run(A), anim_attack(A), anim_ult(A)]
    err = export_roblox(arm, P, acts)
    mover = build_showcase(arm, acts, C)
    setup_render()
    mats = build_vfx(arm, P, R, mover, FX)
    build_afterimages(P, R, FX, mats)
    visibility_windows(FX)
    build_env(ENV, mover); build_camera(CAM, mover)
    sc.frame_set(1)
    path = os.path.join(HERE, 'musou_r6.blend')
    bpy.ops.wm.save_as_mainfile(filepath=path, compress=True)
    print('[ok] sauvegarde', path, '| erreur Roblox', err)

if __name__ == '__main__':
    main()
