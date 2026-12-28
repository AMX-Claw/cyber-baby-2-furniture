# 用代码搭一个小边柜，宽 5 深 3 高 4 格，存成 work/边柜.blend。只为了试 render.py 拍得对不对。
#   blender -b --factory-startup -P example/边柜.py
import bpy, os
C = .1      # 一格 10 厘米
bpy.ops.wm.read_factory_settings(use_empty=True)
def paint(name, hexa):
    m = bpy.data.materials.new(name)
    if not m.node_tree: m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = [(int(hexa[i:i + 2], 16) / 255) ** 2.2 for i in (0, 2, 4)] + [1]; b.inputs['Roughness'].default_value = 1
    b.inputs['Specular IOR Level'].default_value = 0
    return m
cream, pink, honey = paint('奶白', 'fff3e2'), paint('樱花粉', 'f7c9d0'), paint('蜂蜜木', 'e3b982')
def put(m): bpy.context.object.data.materials.append(m); return bpy.context.object
def block(x0, x1, y0, y1, z0, z1, m):      # 几格到几格。正面是 y 小的那边
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2 * C, (y0 + y1) / 2 * C, (z0 + z1) / 2 * C))
    bpy.context.object.scale = ((x1 - x0) * C, (y1 - y0) * C, (z1 - z0) * C); put(m)
block(0, 5, 0, 3, 3.7, 4, honey)                                                   # 台面，正好顶满 5 × 3
block(.15, 4.85, .4, 3, .8, 3.7, cream)                                             # 柜身
for x in (0, 4.5):
    for y in (0, 2.5): block(x, x + .5, y, y + .5, 0, .8, honey)                    # 四只脚，踩在框的四个角上
for z in (1, 2.35):
    block(.45, 4.55, .3, .4, z, z + 1.15, pink)                                     # 两个抽屉
    bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=.15 * C, location=(2.5 * C, .16 * C, (z + .58) * C)); put(honey); bpy.ops.object.shade_smooth()
work = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'work'); os.makedirs(work, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(work, '边柜.blend'))
