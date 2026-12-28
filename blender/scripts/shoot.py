"""架好镜头，把模型拍成一份份数据：每个点在哪、朝哪边、是哪一件、缝里多暗。画线上色是 draw.py 的事。
blender -b 我的.blend -P scripts/shoot.py -- 输出目录 [--quick] [--turn 度数]
（用 pip 装的 bpy：python3 scripts/shoot.py 我的.blend 输出目录）
镜头是死的：俯角 30 度，转 45 度，没有近大远小。⛔ 改它，⛔ 自己把模型摆斜。"""
import json, math, os, sys, tempfile, warnings
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

R2 = math.sqrt(2); warnings.filterwarnings('ignore', category=DeprecationWarning)


def lens(back):
    """镜头的右、上、前三个方向。背面就是绕到对角去拍。"""
    k = -1 if back else 1; f = Vector((-k * math.cos(math.pi / 6) / R2, k * math.cos(math.pi / 6) / R2, -.5)); r = Vector((k / R2, k / R2, 0)); return r, r.cross(f), f


def solids():
    """要拍的零件：furniture 文件夹里的；没有这个文件夹，就是所有看得见的网格。"""
    c = bpy.data.collections.get('furniture'); pool = c.all_objects if c else bpy.context.scene.objects
    return [o for o in pool if o.type in ('MESH', 'CURVE', 'SURFACE', 'FONT', 'META') and not o.hide_render and not any(k.name in ('strokes', 'points') for k in o.users_collection)]


def points(o):
    e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = e.to_mesh(); V = np.zeros(len(m.vertices) * 3, 'f'); m.vertices.foreach_get('co', V); V = V.reshape(-1, 3).astype(float); F = [tuple(p.vertices) for p in m.polygons]; E = [tuple(k.vertices) for k in m.edges]; e.to_mesh_clear()
    M = np.array(o.matrix_world); return V @ M[:3, :3].T + M[:3, 3], F, E


def color_of(o):
    m = next((s.material for s in o.material_slots if s.material), None)
    if m is None: print('✗', o.name, '没挂料子，先当奶白布'); return 'cloth', '#fcf2e0'
    c = m.diffuse_color[:3]; p = next((n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None) if m.node_tree else None
    if p and not p.inputs['Base Color'].is_linked and tuple(round(v, 3) for v in p.inputs['Base Color'].default_value[:3]) != (.8, .8, .8): c = p.inputs['Base Color'].default_value[:3]
    s = [v * 12.92 if v <= .0031308 else 1.055 * v ** (1 / 2.4) - .055 for v in c]; k = m.name.split()[0].split('.')[0].lower()
    return k if k in ('wood', 'cloth') else 'plain', '#' + ''.join('%02x' % round(255 * min(1, max(0, v))) for v in s)


def chains(E):
    """把一段段的边接成一条条线。"""
    nb = {}
    for a, b in E: nb.setdefault(a, []).append(b); nb.setdefault(b, []).append(a)
    left, out = {frozenset(e) for e in E}, []
    for p in sorted(nb, key=lambda q: len(nb[q]) == 2):
        for q in nb[p]:
            if frozenset((p, q)) not in left: continue
            run = [p, q]; left.discard(frozenset((p, q)))
            while len(nb[run[-1]]) == 2:
                n = next((x for x in nb[run[-1]] if frozenset((run[-1], x)) in left), None)
                if n is None: break
                left.discard(frozenset((run[-1], n))); run.append(n)
            out.append(run)
    return out


def paper(what):
    """三种底片：点的位置、朝向和编号、缝里多暗。"""
    m = bpy.data.materials.new('film ' + what)
    try: m.use_nodes = True
    except Exception: pass
    t = m.node_tree; t.nodes.clear(); new = lambda k: t.nodes.new('ShaderNode' + k); out, em = new('OutputMaterial'), new('Emission'); t.links.new(em.outputs[0], out.inputs['Surface'])
    if what == 'dark':
        c = new('CombineXYZ'); t.links.new(c.outputs[0], em.inputs[0])
        for i, d in enumerate((.32, 2.2)): a = new('AmbientOcclusion'); a.samples = 16; a.inputs['Distance'].default_value = d; t.links.new(a.outputs['AO'], c.inputs[i])
        return m
    v = new('VectorMath'); v.operation = 'MULTIPLY_ADD'; k, b = {'where': (.01, .5), 'way': (.5, .5), 'who': (.001, 0)}[what]; v.inputs[1].default_value, v.inputs[2].default_value = (k,) * 3, (b,) * 3; t.links.new(v.outputs[0], em.inputs[0])
    if what == 'who': c = new('CombineXYZ'); t.links.new(new('ObjectInfo').outputs['Object Index'], c.inputs[0]); t.links.new(c.outputs[0], v.inputs[0])
    else: t.links.new(new('NewGeometry').outputs['Position' if what == 'where' else 'Normal'], v.inputs[0])
    return m


def hush():
    """拍，不刷屏。"""
    sys.stdout.flush(); keep, null = os.dup(1), os.open(os.devnull, os.O_WRONLY); os.dup2(null, 1)
    try: bpy.ops.render.render(write_still=True)
    finally: os.dup2(keep, 1); os.close(keep); os.close(null)


def snap(film, W, H, percent=100, samples=1):
    s = bpy.context.scene; s.view_layers[0].material_override = film; s.render.resolution_x, s.render.resolution_y, s.render.resolution_percentage = W, H, percent; s.cycles.samples = samples
    f = os.path.join(tempfile.mkdtemp(), 'a.exr'); s.render.filepath = f; hush(); im = bpy.data.images.load(f); w, h = im.size; a = np.zeros(w * h * 4, 'f'); im.pixels.foreach_get(a); bpy.data.images.remove(im); os.remove(f); return a.reshape(h, w, 4)[::-1]


def settings():
    s = bpy.context.scene; s.render.engine = 'CYCLES'; c = s.cycles; c.device = 'CPU'; c.use_adaptive_sampling = c.use_denoising = False; c.pixel_filter_type = 'BOX'; c.filter_width = .01; c.max_bounces = 0; c.sample_clamp_direct = c.sample_clamp_indirect = 0
    r = s.render; r.film_transparent = True; r.use_compositing = r.use_sequencer = False; r.use_border = False; r.use_file_extension = False; r.image_settings.file_format = 'OPEN_EXR'; r.image_settings.color_mode = 'RGBA'; r.image_settings.color_depth = '32'; r.use_persistent_data = True; r.pixel_aspect_x = r.pixel_aspect_y = 1


def shot(name, obs, back, box, S, out, films):
    """拍一份。box 是取景框（镜头右、上两个方向的范围），S 是一格几个像素。"""
    s = bpy.context.scene; r, u, f = lens(back); a0, a1, b0, b1 = box; k = S * R2; W, H = math.ceil((a1 - a0) * k), math.ceil((b1 - b0) * k); a1, b0 = a0 + W / k, b1 - H / k
    c = bpy.data.objects.get('lens') or bpy.data.objects.new('lens', bpy.data.cameras.new('lens'))
    if c.name not in s.collection.objects: s.collection.objects.link(c)
    d = 60.; c.data.type, c.data.ortho_scale, c.data.clip_start, c.data.clip_end, c.data.sensor_fit = 'ORTHO', max(W, H) / k, .1, 200, 'AUTO'; c.data.shift_x = c.data.shift_y = 0
    c.matrix_world = Matrix.Translation(r * ((a0 + a1) / 2) + u * ((b0 + b1) / 2) - f * d) @ Matrix((r, u, -f)).transposed().to_4x4(); s.camera = c; old = {o: o.hide_render for o in ALL}
    for o in ALL: o.hide_render = o not in obs
    P = snap(films['where'], W, H); on = P[..., 3] > .5; who = np.where(on, np.rint(snap(films['who'], W, H)[..., 0] * 1000), 0).astype('i2'); P = ((P[..., :3] - .5) * 100).astype('f'); N = (snap(films['way'], W, H)[..., :3] * 2 - 1).astype('f'); D = snap(films['dark'], W, H, 50, 4)[..., :2].astype('f')
    for o, h in old.items(): o.hide_render = h
    np.savez(f'{out}/{name}.npz', on=on, who=who, P=P, N=N, dark=D); return {'W': W, 'H': H, 'S': S, 'a0': a0, 'b1': b1, 'r': list(r), 'u': list(u), 'f': list(f), 'back': back}


def doll(at, lie, M0):
    """比大小的假人，公式捏的：站着宽 5 格、高 6 格上下。坐着屁股落在 at；躺着头朝 +Y，at 是被头正中。M0：整件转过的话，跟着转。"""
    B = [((0, 0, 2.5), (2.05, 1.75, 2.5)), ((-1.05, -1.5, .5), (.6, .95, .5)), ((1.05, -1.5, .5), (.6, .95, .5)), ((-2.0, -.25, 2.0), (.55, .5, .8)), ((2.0, -.25, 2.0), (.55, .5, .8)), ((-1.0, .1, 5.0), (.42, .3, .75)), ((1.0, .1, 5.0), (.42, .3, .75))]
    M = M0 @ Matrix.Translation(Vector(at)) @ (Matrix.Rotation(-math.pi / 2, 4, 'X') @ Matrix.Diagonal((.78, .42, .78, 1)) @ Matrix.Translation((0, -1.5, -2.6)) if lie else Matrix()); B = B[:1] + B[5:] if lie else B; out = []
    for i, (c, r) in enumerate(B):
        bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=32, radius=1, location=(0, 0, 0)); o = bpy.context.object; o.name = f'doll{i}'; o.matrix_world = M @ Matrix.Translation(c) @ Matrix.Diagonal((*r, 1)); o.pass_index = 900 + i
        for p in o.data.polygons: p.use_smooth = True
        out.append(o)
    bpy.context.view_layer.update(); return out


def loose(obs, info, floor):
    """有没有哪件是飘着的：从落地的（挂着的从最大那件）往外摸，摸不到的就是飘着。"""
    T = {o: BVHTree.FromPolygons([Vector(v) for v in info[o][0]], info[o][1]) for o in obs if info[o][1]}; low = {o: info[o][0][:, 2].min() for o in T}; seen = [o for o in T if low[o] < .12] if floor else []; seen = seen or [max(T, key=lambda o: np.prod(np.ptp(info[o][0], 0) + .05))]; left = [o for o in T if o not in seen]
    def near(a, b):
        if T[a].overlap(T[b]): return True
        for p, q in ((a, b), (b, a)):
            V = info[p][0]
            if any((T[q].find_nearest(Vector(v), .06)[0] is not None) for v in V[::max(1, len(V) // 400)]): return True
        return False
    grow = list(seen)
    while grow:
        a = grow.pop()
        for b in [b for b in left if near(a, b)]: left.remove(b); grow.append(b)
    return [o.name for o in left]


def main(out, quick, turn):
    global ALL
    os.makedirs(out, exist_ok=True); sc = bpy.context.scene; card = json.loads(sc.get('card', '{}')); obs = solids(); M = Matrix(); bed = 'lie' in card.get('gets_on', [])
    seat = bpy.data.objects.get('seat_at'); seat = Vector(seat.matrix_world.translation) if seat else None; quilt = [o for o in obs if o.get('layer') == 'cover']
    if seat and bed and quilt: seat.y = max(points(o)[0][:, 1].max() for o in quilt)                 # 躺下的人，被头盖到胸口
    if turn:                                            # 整件绕自己中间转
        V = np.concatenate([points(o)[0] for o in obs]); c = Vector((*(V.min(0) + V.max(0))[:2] / 2, 0)); M = Matrix.Translation(c) @ Matrix.Rotation(math.radians(turn), 4, 'Z') @ Matrix.Translation(-c)
        for o in sc.objects:
            if o.parent is None: o.matrix_world = M @ o.matrix_world
        bpy.context.view_layer.update()
    for i, o in enumerate(obs): o.pass_index = i + 1
    info = {o: points(o) for o in obs}; V = np.concatenate([v for v, _, _ in info.values()]); kind = 'rug' if 'rug' in card.get('place', []) else 'ceiling' if 'ceiling' in card.get('place', []) else 'wall' if card.get('place', ['floor'])[0] == 'wall' else 'floor'
    parts = []
    for o in obs:
        k, h = color_of(o); L = np.array(o.matrix_world); v = (info[o][0] - L[:3, 3]) @ np.linalg.inv(L[:3, :3]).T
        parts.append({'name': o.name, 'id': o.pass_index, 'piece': str(o.get('piece', o.name)), 'layer': o.get('layer', ''), 'backrest': bool(o.get('backrest', False)), 'kind': k, 'color': h, 'M': L.tolist(), 'lo': v.min(0).tolist(), 'hi': v.max(0).tolist()})
    strokes = []
    for o in (bpy.data.collections['strokes'].objects if 'strokes' in bpy.data.collections else []):
        v, _, E = points(o); runs = [v[c].round(4).tolist() for c in chains(E)]; strokes.append({'on': o.get('on', ''), 'thick': float(o.get('thick', .036)), 'fill': bool(o.get('fill', False)), 'color': color_of(o)[1], 'runs': runs})
    spots = {}
    for o in (bpy.data.collections['points'].objects if 'points' in bpy.data.collections else []):
        n = o.name.split('.')[0]; spots[n] = list(o.matrix_world.translation) if o.type == 'EMPTY' else [list(o.matrix_world @ v.co) for v in o.data.vertices]
    try: rest = loose(obs, info, kind == 'floor')
    except Exception as e: rest = []; print('没查成有没有飘着的：', e)
    dolls = doll(seat, bed, M) if seat else []; ALL = obs + dolls; settings(); films = {k: paper(k) for k in ('where', 'way', 'who', 'dark')}; VD = [points(o)[0] for o in dolls]
    def frame(V, back): r, u, _ = lens(back); a, b = V @ np.array(r), V @ np.array(u); p = .25; return a.min() - p, a.max() + p, b.min() - p, b.max() + p
    F = frame(V, False); S = (900 if quick else 3200) / (R2 * max(F[1] - F[0], F[3] - F[2])); F = frame(np.concatenate([V, *VD]), False) if dolls else F
    cover = [o for o in obs if o.get('layer') == 'cover']; front = [o for o in obs if o.get('layer') == 'front']; f = np.array(lens(False)[2]); wrong = [o.name for o in front if seat and (info[o][0] @ f).mean() > np.array(seat) @ f]; body = [o for o in obs if o not in cover]; shots = {'main': shot('main', body, False, F, S, out, films)}
    if cover: shots['cover'] = shot('cover', cover, False, F, S, out, films); shots['all'] = shot('all', obs, False, F, S / 4, out, films)
    if cover or front: shots['rear'] = shot('rear', [o for o in body if o not in front], False, F, S / 2, out, films)
    if dolls: shots['doll'] = shot('doll', dolls, False, F, S / 2, out, films)
    if kind == 'floor' and not bed: shots['back'] = shot('back', obs, True, frame(V, True), S, out, films)
    json.dump({'card': card, 'kind': kind, 'parts': parts, 'strokes': strokes, 'spots': spots, 'loose': rest, 'wrong': wrong, 'low': float(V[:, 2].min()), 'size': np.ptp(V, 0).tolist(), 'shots': shots, 'quick': quick}, open(f'{out}/shots.json', 'w'), ensure_ascii=False); print('拍好了', out, list(shots))


if __name__ == '__main__':
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]; q = '--quick' in a; t = float(a[a.index('--turn') + 1]) if '--turn' in a else 0
    a = [x for i, x in enumerate(a) if not x.startswith('--') and (i == 0 or a[i - 1] != '--turn')]
    if not a: sys.exit('✗ 没写拍到哪个目录')
    if a[0].endswith('.blend'): bpy.ops.wm.open_mainfile(filepath=os.path.abspath(a.pop(0)))
    if not a or not bpy.data.filepath: sys.exit('✗ 没读到 .blend，看看命令是不是写漏了，或者多了一个 --')
    if 'card' not in bpy.context.scene: sys.exit('✗ 场景上没有名片 card，先写好 title 和 place')
    main(os.path.abspath(a[0]), q, t)
