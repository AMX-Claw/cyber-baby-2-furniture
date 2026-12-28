# 把画好的图叠在空框上，看边对不对得齐。空框要先有（make.py 出）。要装 pillow
#   python3 scripts/overlay.py work/柜子.png 5 3 4 [存到哪.png]
import glob, os, sys
from PIL import Image
root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
pic, (w, d, h) = sys.argv[1], sys.argv[2:5]
hit = glob.glob(os.path.join(glob.escape(root), 'boxes', f'*_宽{w}深{d}高{h}.png'))
if not hit: sys.exit(f'没有这么大的空框，先跑 python3 make.py 名字 {w} {d} {h}')
box, im = Image.open(hit[0]).convert('RGBA'), Image.open(pic).convert('RGBA')
if im.size != box.size: im = im.resize(box.size, Image.LANCZOS)
edges = lambda i: i.getchannel('A').point(lambda a: 255 * (a > 127)).getbbox()
a, b = edges(im), edges(box)
if not a: sys.exit('这张图是空的')
print('比空框多出去几像素（负的是没碰到）：左 %d 上 %d 右 %d 下 %d' % (b[0] - a[0], b[1] - a[1], a[2] - b[2], a[3] - b[3]))
im.putalpha(im.getchannel('A').point(lambda v: v * 6 // 10))
out = Image.new('RGBA', box.size, 'white'); out.alpha_composite(box); out.alpha_composite(im)
to = sys.argv[5] if len(sys.argv) > 5 else os.path.splitext(pic)[0] + '_叠图.png'
out.convert('RGB').save(to); print(to)
