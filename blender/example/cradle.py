"""小例子：云边小摇篮。分三层：摇篮身子在最后，被子一层，挡在前面的床尾和边板一层。
blender -b -P example/cradle.py -- work/cradle.blend"""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'scripts'))
import numpy as np
from shape import *

start()
card(title='云边小摇篮', blurb='轻轻一推，摇呀摇，被子上全是小星星。', place=['floor'], gets_on=['lie'], feel='soft', touch=True)
oak, milk, sky, snow = stuff('wood', '#f0c78c'), stuff('cloth', '#fcf2e0'), stuff('cloth', '#cfe3f3'), stuff('cloth', '#fffaf0')
W, L = 6.2, 8.0                                         # 宽、长。头在 +Y，脚在 -Y，脚那头朝着左下

# 两根弯弯的摇脚，和连着它们的横撑
for i, y in enumerate((-L / 2 + .9, L / 2 - .9)):
    x = np.linspace(-1, 1, 24); tube(f'rocker{i}', [(3.5 * t, y, .30 + .75 * t * t) for t in x], .28, oak)
    for s in (-1, 1): rod(f'post{i}{s}', (s * 1.9, y, .66), (s * 2.2, y, 1.6), .26, .26, oak)
rod('bar', (0, -L / 2 + .9, .55), (0, L / 2 - .9, .55), .2, .2, oak)

# 床身：底、左边板、床头是后头的；右边板和床尾挡在前面
box('floor', (W - .4, L - .4, .3), oak, (0, 0, 1.45), .12)
box('left', (.36, L - .3, 1.7), oak, (-W / 2, 0, 2.15), .17)
box('right', (.36, L - .3, 1.7), oak, (W / 2, 0, 2.15), .17, layer='front')
def cloud(h):
    """云朵轮廓：底下是直的，顶上几团圆弧。"""
    x = np.linspace(-1, 1, 240) * (W / 2 + .35); top = np.max([np.sqrt(np.maximum(0, r * r - (x - c) ** 2)) + b for c, r, b in ((0, 1.6, .15), (-1.75, 1.2, -.15), (1.75, 1.2, -.15), (-2.65, .8, -.5), (2.65, .8, -.5))], 0)
    return [(-W / 2 - .1, 0), *zip(x, h + np.maximum(top, -.6) - .9), (W / 2 + .1, 0)]
plank('head', cloud(4.1), .42, oak, (0, L / 2, 1.2)); foot = plank('foot', cloud(1.9), .42, oak, (0, -L / 2, 1.2), layer='front')

# 软的
mat = cushion('mattress', (W - .5, L - .5, 1.0), milk, (0, 0, 2.0), 7, .5)
pil = cushion('pillow', (4.0, 1.9, .8), snow, (0, L / 2 - 1.35, 2.75), 4, .8)
q = cushion('quilt', (W - .55, 5.3, .9), sky, (0, -1.15, 2.45), 9, .45, layer='cover')
hem = cushion('hem', (W - .5, .95, .75), snow, (0, 1.35, 2.62), 7, .6, layer='cover')

# 表面上的线和印花
pattern(q, 'star', gap=1.15, size=.2, color='#fffaf0', keep=lambda x, y, z: y < .7)
seam(q, 'x', -2.2, dash=(.17, .13), color='#8fb0c8'); seam(q, 'x', 2.2, dash=(.17, .13), color='#8fb0c8')
line(hem, [(-2.6, 1.05, 4), (2.6, 1.05, 4)], (0, 0, -1), dash=(.17, .13))
stamp(foot, 'star', [(0, -L / 2, 2.6)], (0, 1, 0), size=.42, color='#fff4dc')

spot('seat_at', (0, .1, 2.5))
finish(out_path('work/cradle.blend'))
