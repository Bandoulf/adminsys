"""
video2r6 : video d'une personne -> animation Roblox R6
=====================================================
  1. detection du squelette 3D image par image (MediaPipe Pose Landmarker "heavy")
  2. nettoyage : axe vertical de la camera recale, trous combles, lissage temporel
  3. conversion vers les 6 articulations R6 (torse, tete, 2 bras, 2 jambes)
  4. sorties : .blend (rig R6 + action), .rbxmx (KeyframeSequence Roblox),
     video de comparaison (video + squelette detecte | perso R6)

Usage :
  python video2r6.py ma_video.mp4 [--start 2.5 --end 12] [--exaggerate 1.3] [--smooth 1.5]
                     [--mirror] [--loop] [--sword] [--name R6_Emote] [--out dossier] [--no-preview]

Dependances : pip install bpy mediapipe opencv-python numpy  (+ ffmpeg dans le PATH)
Conseils video : camera fixe, corps entier visible, une seule personne, bonne lumiere.
"""
import argparse, os, sys, json, math, shutil, subprocess, urllib.request
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))          # pour reutiliser build_musou_r6 (rig + export Roblox)
MODEL_URL = ('https://storage.googleapis.com/mediapipe-models/pose_landmarker/'
             'pose_landmarker_heavy/float16/latest/pose_landmarker_heavy.task')
FPS = 30

# indices MediaPipe
NOSE, LEAR, REAR = 0, 7, 8
LSH, RSH, LEL, REL, LWR, RWR = 11, 12, 13, 14, 15, 16
LHIP, RHIP, LKN, RKN, LANK, RANK = 23, 24, 25, 26, 27, 28
MIRROR_SWAP = [0, 4, 5, 6, 1, 2, 3, 8, 7, 10, 9, 12, 11, 14, 13, 16, 15, 18, 17, 20, 19, 22, 21,
               24, 23, 26, 25, 28, 27, 30, 29, 32, 31]
BONES_DRAW = [(LSH, RSH), (LHIP, RHIP), (LSH, LHIP), (RSH, RHIP), (LSH, LEL), (LEL, LWR), (RSH, REL),
              (REL, RWR), (LHIP, LKN), (LKN, LANK), (RHIP, RKN), (RKN, RANK), (LEAR, NOSE), (REAR, NOSE)]

# ------------------------------------------------------------------ 1. detection
def extract(video, work, model):
    import cv2, mediapipe as mp
    from mediapipe.tasks import python as mpt
    from mediapipe.tasks.python import vision
    fdir = os.path.join(work, 'frames'); odir = os.path.join(work, 'overlay')
    for d in (fdir, odir):
        shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
    subprocess.run(['ffmpeg', '-loglevel', 'error', '-i', video, '-vf', 'fps=%d' % FPS, '-q:v', '3',
                    os.path.join(fdir, 'f%05d.jpg')], check=True)
    files = sorted(os.listdir(fdir))
    opts = vision.PoseLandmarkerOptions(base_options=mpt.BaseOptions(model_asset_path=model),
                                        running_mode=vision.RunningMode.VIDEO, num_poses=1,
                                        min_pose_detection_confidence=0.5, min_tracking_confidence=0.5)
    n = len(files)
    world = np.zeros((n, 33, 3)); norm = np.zeros((n, 33, 3)); vis = np.zeros((n, 33)); ok = np.zeros(n, bool)
    with vision.PoseLandmarker.create_from_options(opts) as det:
        for i, fn in enumerate(files):
            img = cv2.imread(os.path.join(fdir, fn))
            rgb = cv2.cvtColor(img, cv2.COLOR_BGR2RGB)
            r = det.detect_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=rgb), int(i * 1000 / FPS))
            if r.pose_world_landmarks:
                ok[i] = True
                for j, (w, p) in enumerate(zip(r.pose_world_landmarks[0], r.pose_landmarks[0])):
                    world[i, j] = (w.x, w.y, w.z); norm[i, j] = (p.x, p.y, p.z)
                    vis[i, j] = min(w.visibility or 0, p.presence or 1)
                h, wd = img.shape[:2]
                for a, b in BONES_DRAW:   # squelette dessine sur la video (controle visuel)
                    if vis[i, a] > 0.4 and vis[i, b] > 0.4:
                        cv2.line(img, (int(norm[i, a, 0] * wd), int(norm[i, a, 1] * h)),
                                 (int(norm[i, b, 0] * wd), int(norm[i, b, 1] * h)), (40, 200, 255), 6, cv2.LINE_AA)
                for j in (NOSE, LSH, RSH, LEL, REL, LWR, RWR, LHIP, RHIP, LKN, RKN, LANK, RANK):
                    if vis[i, j] > 0.4:
                        cv2.circle(img, (int(norm[i, j, 0] * wd), int(norm[i, j, 1] * h)), 8, (255, 255, 255), -1, cv2.LINE_AA)
            cv2.imwrite(os.path.join(odir, fn), img, [cv2.IMWRITE_JPEG_QUALITY, 85])
            if i % 50 == 0: print('[detect] %d/%d' % (i, n), flush=True)
    np.savez(os.path.join(work, 'landmarks.npz'), world=world, norm=norm, vis=vis, ok=ok)
    print('[detect] pose trouvee sur %d/%d images' % (ok.sum(), n))
    return world, norm, vis, ok

# ------------------------------------------------------------------ 2. nettoyage
def to_blender(p):
    """MediaPipe (x droite image, y bas, z vers la camera = plus petit) -> Blender (perso face a -Y)"""
    return np.stack([p[..., 0], p[..., 2], -p[..., 1]], -1)

def auto_trim(vis, norm, ok, thr=0.6, gap=5):
    """plus longue plage ou tout le haut du corps est DANS l'image (trous <= gap images toleres)"""
    inside = (norm[:, [LHIP, RHIP], 1].max(1) < 0.97) & (norm[:, NOSE, 1] > 0.03) & \
             (norm[:, [LSH, RSH, LHIP, RHIP], 0].min(1) > 0.0) & (norm[:, [LSH, RSH, LHIP, RHIP], 0].max(1) < 1.0)
    good = np.where(ok & inside & (vis[:, [LSH, RSH, LHIP, RHIP]].min(1) > thr))[0]
    if len(good) == 0: return 0, len(ok)
    runs = []; s0 = p = good[0]
    for i in good[1:]:
        if i - p > gap + 1: runs.append((s0, p + 1)); s0 = i
        p = i
    runs.append((s0, p + 1))
    return max(runs, key=lambda r: r[1] - r[0])

def smooth_series(x, w, sigma):
    """convolution normalisee : lisse ET comble les trous (poids = visibilite)"""
    n = len(x); r = max(1, int(3 * sigma)); k = np.exp(-0.5 * (np.arange(-r, r + 1) / sigma) ** 2)
    num = np.stack([np.convolve(x[:, c] * w, k, 'same') for c in range(x.shape[1])], 1)
    den = np.convolve(w, k, 'same')
    out = num / np.maximum(den, 1e-6)[:, None]
    bad = den < 0.05
    if bad.all(): return x
    idx = np.arange(n)
    for c in range(x.shape[1]):
        out[bad, c] = np.interp(idx[bad], idx[~bad], out[~bad, c])
    return out

def clean(world, vis, ok, a, b, sigma, mirror):
    P = world[a:b].copy(); V = vis[a:b].copy() * ok[a:b, None]
    if mirror:
        P = P[:, MIRROR_SWAP]; P[..., 0] *= -1; V = V[:, MIRROR_SWAP]
    P = to_blender(P)
    W = np.clip((V - 0.3) / 0.5, 0, 1)
    for j in range(33): P[:, j] = smooth_series(P[:, j], W[:, j] + 1e-4, sigma)
    Vs = np.stack([np.convolve(W[:, j], np.ones(5) / 5, 'same') for j in range(33)], 1)
    # recale l'axe vertical et l'orientation : en moyenne la personne est debout et face camera
    up = (P[:, LSH] + P[:, RSH] - P[:, LHIP] - P[:, RHIP]) / 2
    upm = np.median(up / np.linalg.norm(up, axis=1, keepdims=True), 0); upm /= np.linalg.norm(upm)
    R1 = rot_between(upm, np.array([0, 0, 1.0]))
    P = P @ R1.T
    lat = (P[:, LSH] - P[:, RSH]) + (P[:, LHIP] - P[:, RHIP]); lat[:, 2] = 0
    ang = np.median(np.arctan2(lat[:, 1], lat[:, 0]))
    c, s = math.cos(-ang), math.sin(-ang); Rz = np.array([[c, -s, 0], [s, c, 0], [0, 0, 1]])
    return P @ Rz.T, Vs

def rot_between(u, v):
    u = u / np.linalg.norm(u); v = v / np.linalg.norm(v); ax = np.cross(u, v); s = np.linalg.norm(ax); c = u @ v
    if s < 1e-8: return np.eye(3)
    ax /= s; K = np.array([[0, -ax[2], ax[1]], [ax[2], 0, -ax[0]], [-ax[1], ax[0], 0]])
    return np.eye(3) + s * K + (1 - c) * K @ K

# ------------------------------------------------------------------ 3. conversion R6
def retarget(P, Vs, k_ex, calib=True):
    import bpy  # noqa: F401  (rend mathutils disponible)
    from mathutils import Matrix, Vector, Quaternion
    def V(a): return Vector(a.tolist())
    def exag(q):
        if k_ex == 1.0: return q
        ax, an = q.to_axis_angle(); return Quaternion(ax, min(math.radians(175), an * k_ex))
    def clampq(q, lim):
        ax, an = q.to_axis_angle(); return Quaternion(ax, min(an, math.radians(lim)))
    frames = []
    for i in range(len(P)):
        p = P[i]
        up = V((p[LSH] + p[RSH] - p[LHIP] - p[RHIP]) / 2).normalized()
        lat = V((p[LSH] - p[RSH]) + (p[LHIP] - p[RHIP]))
        lat = (lat - up * lat.dot(up)).normalized()
        Rt = Matrix((lat, up.cross(lat), up)).transposed()        # colonnes : gauche, arriere, haut
        qt = exag(Rt.to_quaternion()); Rt = qt.to_matrix()
        out = {'T': Rt}
        rest = Vector((0, 0, -1))
        for key, sh, el, wr in (('RA', RSH, REL, RWR), ('LA', LSH, LEL, LWR)):
            d = 0.3 * V(p[el] - p[sh]).normalized() + 0.7 * V(p[wr] - p[sh]).normalized()
            out['d' + key] = (Rt.transposed() @ d).normalized(); out['v' + key] = 1.0
        for key, hp, kn, an in (('RL', RHIP, RKN, RANK), ('LL', LHIP, LKN, LANK)):
            out['d' + key] = (Rt.transposed() @ V(p[an] - p[hp]).normalized())
            out['v' + key] = float(min(Vs[i, kn], Vs[i, an]))
        hx = V(p[LEAR] - p[REAR]).normalized(); f = V(p[NOSE] - (p[LEAR] + p[REAR]) / 2)
        hy = -(f - hx * f.dot(hx)).normalized(); Rh = Matrix((hx, hy, hx.cross(hy))).transposed()
        out['Hraw'] = Rt.transposed() @ Rh
        frames.append(out)
    # calibrage : la position mediane de chaque membre (bras le long du corps la plupart du temps)
    # devient le repos du R6 -> on n'anime que les ecarts (corrige morphologie + biais de profondeur)
    for key in ('RA', 'LA', 'RL', 'LL'):
        ds = [f['d' + key] for f in frames if f['v' + key] > 0.5]
        Rn = Matrix.Identity(3)
        if calib and len(ds) > 10:
            med = Vector(np.median(np.array([tuple(d) for d in ds]), 0).tolist()).normalized()
            Rn = rest.rotation_difference(med).to_matrix()
            print('[calib] %s : repos mesure a %.0f deg de la verticale' % (key, math.degrees(rest.angle(med))))
        for f in frames:
            dl = (Rn.transposed() @ f.pop('d' + key)).normalized(); v = f.pop('v' + key)
            dl = (rest * (1 - v) + dl * v).normalized()
            f[key] = exag(rest.rotation_difference(dl)).to_matrix()
    # neutre de la tete : le nez est sous la ligne des oreilles -> on retire le tangage median
    pitch = [math.atan2((f['Hraw'] @ Vector((0, -1, 0))).z, -(f['Hraw'] @ Vector((0, -1, 0))).y) for f in frames]
    corr = Matrix.Rotation(float(np.median(pitch)), 3, 'X')
    for f in frames:
        f['H'] = exag(clampq((f.pop('Hraw') @ corr).to_quaternion(), 65)).to_matrix()
    p2 = [math.atan2((f['H'] @ Vector((0, -1, 0))).z, -(f['H'] @ Vector((0, -1, 0))).y) for f in frames]
    print('[tete] tangage median corrige : %.1f deg -> %.1f deg' % (math.degrees(np.median(pitch)), math.degrees(np.median(p2))))
    return frames

def ground_offset(Rt, legs):
    import bpy  # noqa: F401
    from mathutils import Vector
    c = Vector((0, 0, 3)); minz = 1e9
    for k, sx in (('RL', -1), ('LL', 1)):
        h = Vector((sx, 0, 2))
        for cx in (sx * 0.5 - 0.5, sx * 0.5 + 0.5):
            for cy in (-0.5, 0.5):
                w = c + Rt @ (h + legs[k] @ (Vector((cx, cy, 0)) - h) - c); minz = min(minz, w.z)
    return -minz

def make_loop(frames, n):
    """fond enchaine la fin vers le debut (emote en boucle)"""
    if n <= 0 or len(frames) < 2 * n: return frames
    for i in range(n):
        t = (i + 1) / (n + 1); a = frames[len(frames) - n + i]; b = frames[i]
        for k in ('T', 'H', 'RA', 'LA', 'RL', 'LL'):
            a[k] = a[k].to_quaternion().slerp(b[k].to_quaternion(), t * t * (3 - 2 * t)).to_matrix()
    frames.append({k: v.copy() for k, v in frames[0].items()})
    return frames

# ------------------------------------------------------------------ 4. Blender + Roblox
def build(frames, name, out, sword, loop):
    import bpy
    import build_musou_r6 as M
    from mathutils import Vector
    M.reset(); sc = bpy.context.scene; sc.render.fps = FPS
    C = M.coll('Character')
    arm, parts, R, mats = M.build_character(C)
    if not sword:
        for o in [R['sword']] + list(R['sword'].children_recursive):
            o.hide_render = True; o.hide_viewport = True
    maps = M.bone_maps(arm)
    for k, (mp, mode) in maps.items(): arm.pose.bones[M.BONES[k]].rotation_mode = mode
    act = bpy.data.actions.new(name); act.use_fake_user = True
    arm.animation_data_create(); arm.animation_data.action = act
    prev = {}; offs = []
    for f in frames: offs.append(ground_offset(f['T'], f))
    offs = np.convolve(np.pad(offs, 2, mode='edge'), np.ones(5) / 5, 'valid')
    for i, f in enumerate(frames):
        fr = i + 1
        for k in ('T', 'H', 'RA', 'LA', 'RL', 'LL'):
            e = f[k].to_euler('XYZ', prev[k]) if k in prev else f[k].to_euler('XYZ'); prev[k] = e
            mp, mode = maps[k]; pb = arm.pose.bones[M.BONES[k]]; ch = [0.0, 0.0, 0.0]
            for a in range(3): j, sg = mp[a]; ch[j] = sg * e[a]
            pb.rotation_euler = ch; pb.keyframe_insert('rotation_euler', frame=fr, group=M.BONES[k])
            if k == 'T':
                loc = [0.0, 0.0, 0.0]; d = (0.0, 0.0, float(offs[i]))
                for a in range(3): j, sg = mp[a]; loc[j] = sg * d[a]
                pb.location = loc; pb.keyframe_insert('location', frame=fr, group=M.BONES[k])
    for fc in M.fcurves_of(arm):
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
        if loop: fc.modifiers.new('CYCLES')
    act.use_frame_range = True; act.frame_start = 1; act.frame_end = len(frames); act.use_cyclic = loop
    # export Roblox (+ verification)
    trs = []; worst = 0.0
    for fr in range(1, len(frames) + 1):
        sc.frame_set(fr); tr = M.joint_transforms(arm); trs.append((fr, tr))
        worst = max(worst, M.verify_roblox(arm, parts, tr))
    M.write_rbxmx(os.path.join(out, name + '.rbxmx'), name, trs, loop, 2, {})
    print('[roblox] %s.rbxmx : %d keyframes, ecart CFrame max %.6f' % (name, len(trs), worst))
    # scene de rendu simple
    sc.frame_start = 1; sc.frame_end = len(frames)
    bm = M.bm_plane(); import bmesh; bmesh.ops.scale(bm, vec=(60, 60, 1), verts=bm.verts)
    M.obj('Ground', M.mesh_from_bm('Ground', bm, [M.plastic('Ground', '#4A4E57', 0.7)]), C)
    sun = bpy.data.lights.new('Sun', 'SUN'); sun.energy = 3.5; sun.angle = math.radians(5)
    M.obj('Sun', sun, C).rotation_euler = (math.radians(45), 0, math.radians(-30))
    fill = bpy.data.lights.new('Fill', 'SUN'); fill.energy = 1.2; fill.color = (0.6, 0.7, 1)
    M.obj('Fill', fill, C).rotation_euler = (math.radians(70), 0, math.radians(150))
    w = bpy.data.worlds.new('W'); sc.world = w
    bg = w.node_tree.nodes.get('Background') or w.node_tree.nodes.new('ShaderNodeBackground')
    bg.inputs[0].default_value = (0.08, 0.09, 0.12, 1)
    cd = bpy.data.cameras.new('Cam'); cd.lens = 38
    cam = M.obj('Camera', cd, C, (2.2, -15.5, 3.4)); sc.camera = cam
    tgt = bpy.data.objects.new('CamTarget', None); C.objects.link(tgt); tgt.location = (0, 0, 2.7)
    tc = cam.constraints.new('TRACK_TO'); tc.target = tgt; tc.track_axis = 'TRACK_NEGATIVE_Z'; tc.up_axis = 'UP_Y'
    sc.render.engine = 'CYCLES'; sc.cycles.device = 'CPU'; sc.cycles.samples = 8; sc.cycles.use_denoising = True
    sc.render.resolution_x = 540; sc.render.resolution_y = 960; sc.render.resolution_percentage = 100
    sc.render.use_persistent_data = True; sc.view_settings.view_transform = 'AgX'
    sc.frame_set(1)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(out, name + '.blend'), compress=True)
    return len(frames)

def preview(out, work, name, a, b, video):
    import bpy
    bpy.ops.wm.open_mainfile(filepath=os.path.join(out, name + '.blend'))
    sc = bpy.context.scene; rdir = os.path.join(work, 'r6'); shutil.rmtree(rdir, ignore_errors=True); os.makedirs(rdir)
    sc.render.filepath = os.path.join(rdir, 'f'); bpy.ops.render.render(animation=True)
    ov = os.path.join(work, 'overlay'); seg = os.path.join(work, 'seg'); shutil.rmtree(seg, ignore_errors=True); os.makedirs(seg)
    files = sorted(os.listdir(ov))[a:b]
    for i, fn in enumerate(files): shutil.copy(os.path.join(ov, fn), os.path.join(seg, 'f%05d.jpg' % (i + 1)))
    r6_only = os.path.join(out, name + '_r6.mp4'); cmp_ = os.path.join(out, name + '_comparaison.mp4')
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', os.path.join(rdir, 'f%04d.png'),
                    '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '20', r6_only], check=True)
    subprocess.run(['ffmpeg', '-y', '-loglevel', 'error', '-framerate', str(FPS), '-i', os.path.join(seg, 'f%05d.jpg'),
                    '-framerate', str(FPS), '-i', os.path.join(rdir, 'f%04d.png'),
                    '-ss', '%.3f' % (a / FPS), '-t', '%.3f' % ((b - a) / FPS), '-i', video,
                    '-filter_complex', '[0:v]scale=540:960:force_original_aspect_ratio=decrease,pad=540:960:(ow-iw)/2:(oh-ih)/2[l];'
                                       '[1:v]scale=540:960[r];[l][r]hstack=inputs=2[v]',
                    '-map', '[v]', '-map', '2:a?', '-shortest', '-c:v', 'libx264', '-pix_fmt', 'yuv420p', '-crf', '21',
                    cmp_], check=True)
    print('[preview]', r6_only, cmp_)

# ------------------------------------------------------------------ main
def main():
    ap = argparse.ArgumentParser(description='video -> animation Roblox R6')
    ap.add_argument('video'); ap.add_argument('--out', default=None); ap.add_argument('--name', default='R6_FromVideo')
    ap.add_argument('--start', type=float); ap.add_argument('--end', type=float)
    ap.add_argument('--exaggerate', type=float, default=1.0, help='>1 = mouvements plus amples (1.3 = style musou)')
    ap.add_argument('--smooth', type=float, default=1.5, help='lissage en images (0.8 = nerveux, 3 = tres doux)')
    ap.add_argument('--mirror', action='store_true', help='video filmee en miroir (camera selfie)')
    ap.add_argument('--loop', action='store_true', help='raccorde la fin au debut (emote en boucle)')
    ap.add_argument('--sword', action='store_true', help="garde l'epee dans la main droite")
    ap.add_argument('--no-calib', action='store_true', help='pas de calibrage auto de la pose de repos')
    ap.add_argument('--no-preview', action='store_true'); ap.add_argument('--model', default=os.path.join(HERE, 'models', 'pose_landmarker_heavy.task'))
    ap.add_argument('--work', default=None, help='dossier de travail (images, cache)')
    args = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:])
    out = os.path.abspath(args.out or os.path.join(os.getcwd(), args.name)); os.makedirs(out, exist_ok=True)
    work = os.path.abspath(args.work or os.path.join(out, '_work')); os.makedirs(work, exist_ok=True)
    if not os.path.exists(args.model):
        os.makedirs(os.path.dirname(args.model), exist_ok=True); print('[model] telechargement...')
        urllib.request.urlretrieve(MODEL_URL, args.model)
    cache = os.path.join(work, 'landmarks.npz')
    if os.path.exists(cache) and os.path.exists(os.path.join(work, 'overlay')):
        d = np.load(cache); world, norm, vis, ok = d['world'], d['norm'], d['vis'], d['ok']
        print('[detect] cache reutilise')
    else:
        world, norm, vis, ok = extract(args.video, work, args.model)
    n = len(ok)
    a, b = map(int, auto_trim(vis, norm, ok))
    if args.start is not None: a = int(args.start * FPS)
    if args.end is not None: b = min(n, int(args.end * FPS))
    print('[trim] images %d -> %d (%.2fs -> %.2fs)' % (a, b, a / FPS, b / FPS))
    P, Vs = clean(world, vis, ok, a, b, args.smooth, args.mirror)
    frames = retarget(P, Vs, args.exaggerate, not args.no_calib)
    if args.loop: frames = make_loop(frames, min(10, len(frames) // 6))
    build(frames, args.name, out, args.sword, args.loop)
    json.dump({'start_frame': int(a), 'end_frame': int(b), 'fps': FPS, 'exaggerate': args.exaggerate, 'smooth': args.smooth},
              open(os.path.join(out, args.name + '_settings.json'), 'w'), indent=1)
    if not args.no_preview: preview(out, work, args.name, a, b, args.video)

if __name__ == '__main__':
    main()
