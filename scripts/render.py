# 把 .blend 里的家具照游戏的规矩拍成图：角度、位置、大小跟 make.py 出的空框一样。
#   blender -b 柜子.blend -P scripts/render.py -- 柜子 5 3 4        名字 宽 深 高（几格）
# 后面能加：
#   --back        再拍一张背面
#   --layers      分层拍，每个名字以「层1」「层2」……开头的 collection 出一张，1 在最后头
#   --no-line     不描边
#   --out 文件夹   图放哪儿，不写放 work/
# 模型：正面朝 -Y，上面是 +Z。摆在哪、多大都行，会自己对准、等比放大缩小。只改内存里的，不存你的 .blend。
import argparse, math, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy
from mathutils import Vector
from spec import DEG, INK, RISE, SIZE, edge, scale

SIDE, TOP = .84, 1.0      # 侧面、顶面各多亮（1 就是材质本来的颜色）
CREASE = 140              # 两个面夹角小于这个度数才画线，更平的当圆面
SOLID = {'MESH', 'CURVE', 'SURFACE', 'FONT', 'META'}

def die(s): print('⛔ ' + s); sys.stdout.flush(); os._exit(1)

def options():
    p = argparse.ArgumentParser(prog='render.py')
    p.add_argument('name'); [p.add_argument(k, type=float) for k in ('w', 'd', 'h')]
    p.add_argument('--back', action='store_true'); p.add_argument('--layers', action='store_true')
    p.add_argument('--no-line', action='store_true'); p.add_argument('--out', default='work')
    return p.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])

def tidy(scene):
    """渲染里藏起来的就当没有；自带的灯不算，光由这里统一打。"""
    for o in scene.objects:
        if o.type == 'LIGHT': o.hide_render = True
        o.hide_viewport = o.hide_render
        if not o.hide_render: o.hide_set(False)
    for c in scene.collection.children_recursive: c.hide_viewport = c.hide_render

def bounds():
    dg = bpy.context.evaluated_depsgraph_get(); lo, hi = Vector([math.inf] * 3), Vector([-math.inf] * 3)
    for i in dg.object_instances:
        if not i.show_self or i.object.type not in SOLID: continue
        m = i.object.to_mesh()
        for v in (m.vertices if m else ()):
            p = i.matrix_world @ v.co
            for k in range(3): lo[k] = min(lo[k], p[k]); hi[k] = max(hi[k], p[k])
        i.object.to_mesh_clear()
    if lo.x > hi.x: die('这个 .blend 里没有看得见的模型')
    return lo, hi

def light(scene):
    """四面八方一样亮的柔光，加正上方一盏不投影的平行光：竖着的面照不到那盏，左右才一样亮。"""
    w = bpy.data.worlds.new('柔光'); scene.world = w
    if not w.node_tree: w.use_nodes = True
    n = w.node_tree.nodes; n.clear()
    b, o = n.new('ShaderNodeBackground'), n.new('ShaderNodeOutputWorld')
    b.inputs['Color'].default_value = (1, 1, 1, 1); b.inputs['Strength'].default_value = SIDE
    w.node_tree.links.new(b.outputs[0], o.inputs['Surface'])
    l = bpy.data.lights.new('正上方', 'SUN'); l.energy = (TOP - SIDE) * math.pi; l.use_shadow = False; l.specular_factor = 0
    scene.collection.objects.link(bpy.data.objects.new('正上方', l))     # 平行光默认就是朝正下方

def camera(scene, mid, reach, across):
    c = bpy.data.cameras.new('相机'); c.type = 'ORTHO'; c.ortho_scale = across; c.clip_start = reach * .01; c.clip_end = reach * 10
    o = bpy.data.objects.new('相机', c); scene.collection.objects.link(o); scene.camera = o
    def aim(back=False):
        s = -1 if back else 1; a = math.radians(DEG)
        away = Vector((s * math.cos(a) / math.sqrt(2), -s * math.cos(a) / math.sqrt(2), math.sin(a)))
        o.location = mid + away * reach * 4; o.rotation_euler = (-away).to_track_quat('-Z', 'Y').to_euler()
    return aim

def outline(scene, layer, px):
    scene.render.use_freestyle = True; scene.render.line_thickness_mode = 'ABSOLUTE'
    f = layer.freestyle_settings; layer.use_freestyle = True; f.mode = 'EDITOR'; f.as_render_pass = False; f.crease_angle = math.radians(CREASE)
    for s in list(f.linesets): f.linesets.remove(s)
    s = f.linesets.new('描边'); s.linestyle = s.linestyle or bpy.data.linestyles.new('描边')
    s.select_silhouette = s.select_border = s.select_crease = s.select_external_contour = s.select_edge_mark = s.select_material_boundary = True
    t = s.linestyle; t.thickness = px; t.thickness_position = 'CENTER'; t.caps = 'ROUND'
    t.color = [((c + .055) / 1.055) ** 2.4 if c > .04045 else c / 12.92 for c in (int(INK[i:i + 2], 16) / 255 for i in (1, 3, 5))]
    return s

def setup(scene):
    r = scene.render; kinds = [e.identifier for e in r.bl_rna.properties['engine'].enum_items]
    r.engine = 'BLENDER_EEVEE_NEXT' if 'BLENDER_EEVEE_NEXT' in kinds else 'BLENDER_EEVEE'
    scene.eevee.use_raytracing = False; scene.eevee.taa_render_samples = 64
    r.resolution_x = r.resolution_y = SIZE; r.resolution_percentage = 100; r.pixel_aspect_x = r.pixel_aspect_y = 1
    r.film_transparent = True; r.use_border = r.use_compositing = r.use_sequencer = r.use_multiview = False
    r.image_settings.file_format = 'PNG'; r.image_settings.color_mode = 'RGBA'; r.image_settings.color_depth = '8'
    for p in r.bl_rna.properties:                                        # 图里别带文件路径、时间这些
        if p.identifier.startswith('use_stamp'): setattr(r, p.identifier, False)
    v = scene.view_settings; scene.display_settings.display_device = 'sRGB'; v.view_transform = 'Standard'; v.look = 'None'; v.exposure = 0; v.gamma = 1

def plies(scene, layer):
    """「层N」开头的 collection，从最后头排到最前头。每样东西都要归进一层。"""
    found = []
    def walk(lc):
        for c in lc.children:
            m = re.match(r'层\s*(\d+)', c.name)
            if m: found.append((int(m[1]), c))
            else: walk(c)
    walk(layer.layer_collection); found.sort(key=lambda x: x[0])
    if len(found) < 2: die('--layers 要两个以上名字以「层1」「层2」……开头的 collection')
    if len({n for n, _ in found}) < len(found): die('有两个 collection 是同一层，号码别重')
    inside = {o.name for _, c in found for o in c.collection.all_objects}
    loose = [o.name for o in scene.objects if o.type in SOLID and not o.hide_render and o.name not in inside]
    if loose: die('这几样没归进哪一层：' + '、'.join(loose))
    return found

def hollow(col):
    """换成挖空的材质。⛔ 用 collection、物体自带的 holdout：描边会当它不在，被挡住的线也画出来。"""
    m = bpy.data.materials.get('挖空') or bpy.data.materials.new('挖空')
    if not m.node_tree: m.use_nodes = True
    n = m.node_tree.nodes; n.clear(); m.node_tree.links.new(n.new('ShaderNodeHoldout').outputs[0], n.new('ShaderNodeOutputMaterial').inputs['Surface'])
    for o in col.all_objects:
        if o.type not in SOLID: continue
        if not o.material_slots: o.data.materials.append(None)
        for s in o.material_slots: s.link = 'OBJECT'; s.material = m      # 只换这一个物体的，跟别层共用网格也不连累

def main():
    a = options(); scene = bpy.context.scene; layer = scene.view_layers[0]; bpy.context.window.view_layer = layer
    if min(a.w, a.d) <= 0 or a.h < 0: die('宽、深要大于 0，高不能是负的')
    setup(scene); tidy(scene); found = plies(scene, layer) if a.layers else []
    lo, hi = bounds(); size = hi - lo; want = (a.w, a.d, a.h)
    cell = max(size[k] / want[k] for k in range(3) if want[k])            # 一格在模型里多长：按最顶着框的那边算
    if not cell: die('模型没有大小')
    print('装进框里，宽 %.2f/%g 深 %.2f/%g 高 %.2f/%g 格' % tuple(x for k in range(3) for x in (size[k] / cell, want[k])))
    if any(want[k] and size[k] / cell < want[k] * .93 for k in range(3)): print('⚠️ 有一边没碰到框：模型的宽深高比例跟报的格数不一样，改模型或者改格数')
    S = scale(*want); mid = (lo + hi) / 2; mid.z = lo.z + a.h * cell / 2      # 底贴着框底
    aim = camera(scene, mid, max(size.length, cell), SIZE / (S * math.sqrt(2)) * cell); light(scene)
    px = edge(*want); lines = None if a.no_line else outline(scene, layer, px)
    if a.no_line: scene.render.use_freestyle = False
    else: print(f'描边 {px:g} 像素')
    os.makedirs(a.out, exist_ok=True)
    def shoot(tag, back=False):
        aim(back); f = os.path.abspath(os.path.join(a.out, a.name + tag + '.png')); scene.render.filepath = f
        bpy.ops.render.render(write_still=True); print('好了：' + f)
    shoot('')
    if a.back: shoot('_背面', True)
    for i, (n, c) in enumerate(found):       # 前头的层拿走，后头的层挖空只用来挡：叠起来才跟整张一样
        for j, (_, x) in enumerate(found): x.exclude = j > i
        if i: hollow(found[i - 1][1].collection)
        if lines: lines.select_by_collection = True; lines.collection = c.collection
        shoot(f'_层{n}')

try: main()
except SystemExit as e: sys.stdout.flush(); os._exit(e.code if isinstance(e.code, int) else 1)
except Exception: import traceback; traceback.print_exc(); sys.stdout.flush(); os._exit(1)      # 不这样 Blender 出错也回 0
