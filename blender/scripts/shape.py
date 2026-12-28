"""捏形状的小工具，在 Blender 里用。1 个单位 = 1 格，z 朝上，正面朝 -Y，站在地上的最低处 z = 0。
不用它，自己在 Blender 里建也行，只要照 SKILL.md 给零件挂上料子和层。"""
import json, math, os, sys
import bpy, bmesh
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

TAU = 2 * math.pi


def start():
    """清空，建好三个文件夹：furniture 放零件，strokes 放表面上的线和印花，points 放要指的点。"""
    bpy.ops.wm.read_factory_settings(use_empty=True)
    for n in ('furniture', 'strokes', 'points'):
        c = bpy.data.collections.new(n); bpy.context.scene.collection.children.link(c); c.hide_render = n != 'furniture'


def card(**o):
    """这件家具的名片：title、blurb、place、gets_on、feel……跟 make 的写法一样，最后照抄出来。"""
    bpy.context.scene['card'] = json.dumps(o, ensure_ascii=False)


def finish(path):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True); bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path)); print('存好了', path)


def out_path(default):
    """命令行 -- 后面那个路径。"""
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else sys.argv[1:]
    return next((x for x in a if x.endswith('.blend')), default)


# ---- 零件 ----
def stuff(kind, hexa):
    """料子。kind：wood 会自己长木纹，cloth 棱上留白，plain 什么都不加。hexa 是本色，深浅由上色那步自己配。"""
    n = f'{kind} {hexa}'
    if n in bpy.data.materials: return bpy.data.materials[n]
    m = bpy.data.materials.new(n); c = [int(hexa[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    m.diffuse_color = [*((v / 12.92 if v <= .04045 else ((v + .055) / 1.055) ** 2.4) for v in c), 1]; return m


def add(name, mesh, mat, at=(0, 0, 0), R=None, layer=None, piece=None, backrest=False):
    """layer：front 挡在宝宝前面，cover 是被子，不写在后头。piece：同名的几件算一块，中间不描线。backrest：从背后看会挡住人的椅背。"""
    o = bpy.data.objects.new(name, mesh); bpy.data.collections['furniture'].objects.link(o); mesh.materials.clear(); mesh.materials.append(mat)
    o.matrix_world = Matrix.Translation(Vector(at)) @ (R.to_4x4() if R is not None else Matrix())
    for p in mesh.polygons: p.use_smooth = True
    for k, v in (('layer', layer), ('piece', piece), ('backrest', backrest)):
        if v: o[k] = v
    return o


def rot(x=0, y=0, z=0):
    r = math.radians; return Matrix.Rotation(r(z), 3, 'Z') @ Matrix.Rotation(r(y), 3, 'Y') @ Matrix.Rotation(r(x), 3, 'X')


def _mesh(name, V, F):
    m = bpy.data.meshes.new(name); m.from_pydata([tuple(map(float, v)) for v in V], [], F)
    b = bmesh.new(); b.from_mesh(m); bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-5); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(m); b.free(); return m


def _tubes(rings, caps=True):
    """一圈圈的点连成皮。"""
    n, k = len(rings), len(rings[0]); F = [[i * k + j, i * k + (j + 1) % k, (i + 1) * k + (j + 1) % k, (i + 1) * k + j] for i in range(n - 1) for j in range(k)]
    if caps: F += [list(range(k))[::-1], [(n - 1) * k + j for j in range(k)]]
    return np.concatenate(rings), F


def box(name, size, mat, at=(0, 0, 0), soft=.2, **o):
    """圆角方块。at 是正中，soft 是圆角多大。"""
    b = bmesh.new(); bmesh.ops.create_cube(b, size=1); bmesh.ops.scale(b, vec=size, verts=b.verts); s = min(soft, min(size) * .49)
    bmesh.ops.bevel(b, geom=b.edges[:], offset=s, segments=8, profile=.5, affect='EDGES'); m = bpy.data.meshes.new(name); b.to_mesh(m); b.free(); return add(name, m, mat, at, **o)


def ball(name, r, mat, at=(0, 0, 0), **o):
    r = np.broadcast_to(r, 3); return cushion(name, 2 * r, mat, at, square=2, puff=1, **o)


def cushion(name, size, mat, at=(0, 0, 0), square=4., puff=.8, **o):
    """鼓鼓的垫子、枕头、平铺的被子。square 越大四角越方，2 就是圆的；puff 1 圆鼓鼓，.4 顶上平平的。"""
    f = lambda c, p: np.sign(c) * np.abs(c) ** p; a = np.linspace(0, TAU, 96, endpoint=False); e = 2 / square; R = []
    for t in np.linspace(-math.pi / 2, math.pi / 2, 49):
        c = max(1e-4, f(math.cos(t), puff)); R.append(np.stack([size[0] / 2 * c * f(np.cos(a), e), size[1] / 2 * c * f(np.sin(a), e), np.full(96, size[2] / 2 * f(math.sin(t), puff))], 1))
    return add(name, _mesh(name, *_tubes(R)), mat, at, **o)


def drum(name, r, h, mat, at=(0, 0, 0), soft=.12, **o):
    """圆片、圆桌面、圆筒。at 是正中。"""
    a = np.linspace(0, TAU, 96, endpoint=False); s = min(soft, h * .49, r * .49); q = np.linspace(0, math.pi / 2, 8)
    P = [(r - s + s * math.sin(t), -h / 2 + s - s * math.cos(t)) for t in q] + [(r - s + s * math.cos(t), h / 2 - s + s * math.sin(t)) for t in q]
    return add(name, _mesh(name, *_tubes([np.stack([c * np.cos(a), c * np.sin(a), np.full(96, z)], 1) for c, z in P])), mat, at, **o)


def rod(name, a, b, ra, rb, mat, **o):
    """圆头的棍子、桌脚，从 a 到 b，两头粗细可以不一样。"""
    a, b = Vector(a), Vector(b); L = (b - a).length; t = np.linspace(0, math.pi / 2, 9); w = np.linspace(0, TAU, 40, endpoint=False)
    P = [(ra * math.sin(q), -ra * math.cos(q)) for q in t] + [(rb * math.cos(q), L + rb * math.sin(q)) for q in t]
    return add(name, _mesh(name, *_tubes([np.stack([max(c, 1e-4) * np.cos(w), max(c, 1e-4) * np.sin(w), np.full(40, z)], 1) for c, z in P])), mat, a, (b - a).to_track_quat('Z', 'Y').to_matrix(), **o)


def tube(name, pts, r, mat, **o):
    """弯弯的管子，顺着 pts 走。r 可以是一个数，也可以每个点一个。"""
    P = [Vector(p) for p in pts]; r = np.broadcast_to(r, len(P)); w = np.linspace(0, TAU, 28, endpoint=False); R = []; T = [(P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized() for i in range(len(P))]
    u = T[0].orthogonal().normalized(); C = []
    for p, t in zip(P, T): u = (u - t * u.dot(t)).normalized(); C.append((p, u.copy(), t.cross(u), t))
    ring = lambda c, k, d: np.array([c[0] + c[3] * d + (c[1] * math.cos(q) + c[2] * math.sin(q)) * k for q in w])
    for q in np.linspace(0, math.pi / 2, 6)[:-1]: R.append(ring(C[0], max(1e-4, r[0] * math.sin(q)), -r[0] * math.cos(q)))
    R += [ring(c, k, 0) for c, k in zip(C, r)]
    for q in np.linspace(math.pi / 2, 0, 6)[1:]: R.append(ring(C[-1], max(1e-4, r[-1] * math.sin(q)), r[-1] * math.cos(q)))
    return add(name, _mesh(name, *_tubes(R)), mat, **o)


def plank(name, outline, thick, mat, at=(0, 0, 0), face='front', soft=.12, ease=.12, **o):
    """照轮廓锯一块板。outline 是一圈 (横, 竖)；face：front 立着朝前，side 立着朝旁边，up 平放。ease：尖角磨多圆。"""
    P = np.array(outline, float); P = np.concatenate([P, P[:1]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]; n = max(24, int(d[-1] / .05)); P = np.stack([np.interp(np.linspace(0, d[-1], n, endpoint=False), d, P[:, i]) for i in (0, 1)], 1)
    k = np.exp(-.5 * (np.fft.fftfreq(n) * n * d[-1] / n / max(ease, .03)) ** 2); outline = np.stack([np.fft.ifft(np.fft.fft(P[:, i]) * np.fft.fft(k / k.sum())).real for i in (0, 1)], 1)
    c = bpy.data.curves.new(name, 'CURVE'); c.dimensions, c.fill_mode = '2D', 'BOTH'; s = c.splines.new('POLY'); s.points.add(len(outline) - 1); s.use_cyclic_u = True
    for p, (x, y) in zip(s.points, outline): p.co = (x, y, 0, 1)
    soft = min(soft, thick * .49); c.extrude, c.bevel_depth, c.bevel_resolution, c.offset = thick / 2 - soft, soft, 5, -soft
    t = bpy.data.objects.new(name, c); bpy.context.scene.collection.objects.link(t); bpy.context.view_layer.update()
    m = bpy.data.meshes.new_from_object(t.evaluated_get(bpy.context.evaluated_depsgraph_get())); bpy.data.objects.remove(t)
    b = bmesh.new(); b.from_mesh(m); bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-4); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(m); b.free()
    ob = add(name, m, mat, at, {'front': rot(90), 'side': rot(90, 0, 90), 'up': rot()}[face], **o); e = ob.modifiers.new('flat', 'WEIGHTED_NORMAL'); e.keep_sharp = False; return ob


def rounded(w, h, r=.5, top=None):
    """给 plank 用的轮廓：圆角长方形，底边正中在 (0, 0)。top：顶上拱起来多高，不写是平的。"""
    r = min(r, w * .499, h * .499); q = np.linspace(0, math.pi / 2, 10); P = [(-w / 2 + r - r * math.sin(t), r - r * math.cos(t)) for t in q][::1]
    P += [(-w / 2 + r - r * math.cos(t), h - r + r * math.sin(t)) for t in q] + [(w / 2 - r + r * math.sin(t), h - r + r * math.cos(t)) for t in q] + [(w / 2 - r + r * math.cos(t), r - r * math.sin(t)) for t in q]
    P = np.array(P)
    if top:                                             # 顶上那段多取些点，拱得圆
        P = np.concatenate([P[:20], np.stack([np.linspace(P[19, 0], P[20, 0], 32)[1:-1], np.full(30, float(h))], 1), P[20:]]); k = np.clip((P[:, 1] - h * .4) / (h * .6), 0, 1); P[:, 1] += top * k * np.sqrt(np.maximum(0, 1 - (P[:, 0] / (w / 2)) ** 2))
    return P[np.r_[True, np.linalg.norm(np.diff(P, axis=0), axis=1) > 1e-5]]


def melt(name, parts, voxel=.07, soft=12):
    """几块揉成一块，接缝像面团一样化开。用头一块的料子和层。"""
    p = parts[0]; apply(*parts)
    with bpy.context.temp_override(active_object=p, object=p, selected_objects=parts, selected_editable_objects=parts): bpy.ops.object.join()
    a = p.modifiers.new('melt', 'REMESH'); a.mode, a.voxel_size, a.use_smooth_shade = 'VOXEL', voxel, True
    b = p.modifiers.new('soft', 'SMOOTH'); b.factor, b.iterations = .5, soft; apply(p); p.name = name; return p


def cut(o, tool, soft=0):
    """从 o 上挖掉 tool 那块。soft 大于 0 会把切口磨圆，数越大越圆。"""
    m = o.modifiers.new('cut', 'BOOLEAN'); m.operation, m.object, m.solver = 'DIFFERENCE', tool, 'EXACT'; apply(o); bpy.data.objects.remove(tool)
    if soft: a = o.modifiers.new('melt', 'REMESH'); a.mode, a.voxel_size, a.use_smooth_shade = 'VOXEL', .06, True; b = o.modifiers.new('soft', 'SMOOTH'); b.factor, b.iterations = .5, soft; apply(o)
    return o


def apply(*obs):
    """把修改器都落实成真的形状。"""
    bpy.context.view_layer.update(); g = bpy.context.evaluated_depsgraph_get(); new = [(o, bpy.data.meshes.new_from_object(o.evaluated_get(g))) for o in obs if o.modifiers]
    for o, m in new:
        o.modifiers.clear(); o.data = m
        for p in m.polygons: p.use_smooth = True
        m.set_sharp_from_angle(angle=math.radians(40))
    bpy.context.view_layer.update()


def tag(obs, **o):
    """给好几件一起挂 layer、piece、backrest。"""
    for x in obs:
        for k, v in o.items(): x[k] = v


# ---- 表面上的线和印花 ----
def _tree(o):
    bpy.context.view_layer.update(); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); m = e.to_mesh(); V = [o.matrix_world @ v.co for v in m.vertices]; F = [tuple(p.vertices) for p in m.polygons]; e.to_mesh_clear(); return BVHTree.FromPolygons(V, F), V


def _drop(tree, P, way):
    """落到表面上。way：往哪边落；不写就找最近的。没落着的是 None。"""
    out = []
    for p in P:
        p = Vector(p)
        if way is None: q, n, _, _ = tree.find_nearest(p)
        else: w = Vector(way).normalized(); q, n, _, _ = tree.ray_cast(p - w * 40, w)
        out.append(None if q is None else (q, n))
    return out


def _draw(o, name, runs, color, thick, fill, closed=False):
    if not runs: return
    c = bpy.data.curves.new(name, 'CURVE'); c.dimensions = '3D'
    for r in runs:
        s = c.splines.new('POLY'); s.points.add(len(r) - 1); s.use_cyclic_u = bool(closed or fill)
        for p, q in zip(s.points, r): p.co = (*q, 1)
    k = bpy.data.objects.new(f'{o.name} {name}', c); bpy.data.collections['strokes'].objects.link(k); c.materials.append(stuff('plain', color)); k['on'] = o.name; k['thick'] = float(thick); k['fill'] = bool(fill); return k


def line(o, pts, way=None, color='#b98a68', thick=.036, dash=None, closed=False):
    """顺着表面画一笔。pts 大概在哪就行，会自己落到表面上。dash=(.17, .13)：缝线，画多长空多长。"""
    P = np.array(pts, float); P = np.concatenate([P, P[:1]]) if closed else P; s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(P, axis=0), axis=1))]
    at = lambda q: np.stack([np.interp(q, s, P[:, i]) for i in range(3)], 1); t, _ = _tree(o); runs = []
    for a, b in ([(0, s[-1])] if not dash else [(k, k + dash[0]) for k in np.arange(0, s[-1] - dash[0] * .8, sum(dash))]):
        run = []
        for h in _drop(t, at(np.linspace(a, b, max(4, int((b - a) / .05)))), way) + [None]:
            if h is not None and (not run or (h[0] - run[-1]).length < .4): run.append(h[0]); continue
            if len(run) > 2: runs.append(run)
            run = [h[0]] if h is not None else []
    return _draw(o, 'line', runs, color, thick, False)


def seam(o, axis, where, **k):
    """拿一个平面横着切过去，沿切口描一圈：垫子的包边、桌面的边线。axis 是 'x' 'y' 'z'，where 是切在哪。"""
    i = 'xyz'.index(axis); bpy.context.view_layer.update(); e = o.evaluated_get(bpy.context.evaluated_depsgraph_get()); b = bmesh.new(); b.from_mesh(e.to_mesh()); e.to_mesh_clear(); b.transform(o.matrix_world); n = [0, 0, 0]; n[i] = 1; c = [0, 0, 0]; c[i] = where
    g = bmesh.ops.bisect_plane(b, geom=b.verts[:] + b.edges[:] + b.faces[:], plane_co=c, plane_no=n)['geom_cut']; E = {x for x in g if isinstance(x, bmesh.types.BMEdge)}; made = None
    while E:                                            # 一段段接成圈
        x = E.pop(); run = [x.verts[0], x.verts[1]]
        while True:
            y = next((y for y in run[-1].link_edges if y in E), None)
            if y is None: break
            E.discard(y); run.append(y.other_vert(run[-1]))
        if len(run) > 3: made = line(o, [v.co[:] for v in run], **k)
    b.free(); return made


def _motif(kind):
    a = np.linspace(0, TAU, 40, endpoint=False)
    if kind == 'dot': return np.stack([np.cos(a), np.sin(a)], 1)
    if kind == 'heart': return np.stack([16 * np.sin(a) ** 3, 13 * np.cos(a) - 5 * np.cos(2 * a) - 2 * np.cos(3 * a) - np.cos(4 * a)], 1) / 16
    if kind == 'leaf': t = np.linspace(-1, 1, 20); w = .42 * (1 - t ** 2); return np.concatenate([np.stack([t, w], 1), np.stack([t, -w], 1)[::-1]])
    if kind == 'star': r = np.interp(np.arange(40) % 8, [0, 4, 8], [1, .5, 1]); b = a + TAU / 4; return np.stack([r * np.cos(b), r * np.sin(b)], 1)
    raise ValueError('印花只有 dot heart leaf star；别的自己给一圈 (横, 竖)')


def stamp(o, shape, spots, way=(0, 0, -1), size=.2, turn=None, color='#fffdf4', most=70):
    """印花。shape 是名字，或者自己给一圈 (横, 竖)。spots 是几个三维的点，way 是往哪边按下去，turn 是转多少度（或者每个一个），不写就自己摆正，对着看的人。面太斜（超过 most 度）的不印。"""
    S = _motif(shape) if isinstance(shape, str) else np.array(shape, float); C = np.concatenate([S, S[:1]]); d = np.r_[0, np.cumsum(np.linalg.norm(np.diff(C, axis=0), axis=1))]; q = np.unique(np.r_[d[:-1], np.linspace(0, d[-1], 48, endpoint=False)]); S = np.stack([np.interp(q, d, C[:, i]) for i in (0, 1)], 1)
    w = Vector(way).normalized(); turn = (45 if w.z < -.9 else 0) if turn is None else turn; up = Vector((0, 1, 0)) if abs(w.z) > .9 else Vector((0, 0, 1)); x = w.cross(up).normalized(); y = x.cross(w); t, _ = _tree(o); runs = []
    for p, a in zip(spots, np.broadcast_to(turn, len(spots))):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a)); h = _drop(t, [Vector(p) + x * float(u * c - v * s) * size + y * float(u * s + v * c) * size for u, v in S], way)
        if any(q is None or q[1].dot(-w) < math.cos(math.radians(most)) for q in h): continue
        r = [q[0] for q in h]
        if max((r[i] - r[i - 1]).length for i in range(len(r))) < size * 1.2: runs.append(r)
    return _draw(o, 'stamp', runs, color, 0, True)


def pattern(o, shape, way=(0, 0, -1), gap=1., size=.2, turn=None, color='#fffdf4', seed=1, keep=lambda x, y, z: True):
    """整面错开着印一片。keep 是哪儿要印，收一个点的 x y z。"""
    _, V = _tree(o); V = np.array(V); lo, hi = V.min(0), V.max(0); i = int(np.argmax(np.abs(way))); a, b = [k for k in range(3) if k != i]; g = np.random.default_rng(seed); P = []
    for m, u in enumerate(np.arange(lo[a] + gap * .3, hi[a], gap * .86)):
        for v in np.arange(lo[b] + gap * (.3 + .5 * (m % 2)), hi[b], gap): p = [0, 0, 0]; p[a], p[b], p[i] = u + g.uniform(-.06, .06) * gap, v + g.uniform(-.06, .06) * gap, (lo[i] + hi[i]) / 2; P.append(p)
    P = [p for p in P if keep(*p)]; return stamp(o, shape, P, way, size, g.uniform(0, 360, len(P)) if turn is None else turn, color) if P else None


# ---- 要指的点 ----
def spot(name, at):
    """seat_at、dish_at、glow_at：在三维里放一个点，图上的百分之几由脚本算。"""
    e = bpy.data.objects.new(name, None); e.location = at; bpy.data.collections['points'].objects.link(e)


def area(name, pts):
    """holds_area：绕着边 3 到 8 个角。"""
    m = bpy.data.meshes.new(name); m.from_pydata([tuple(map(float, p)) for p in pts], [], []); bpy.data.collections['points'].objects.link(bpy.data.objects.new(name, m))
