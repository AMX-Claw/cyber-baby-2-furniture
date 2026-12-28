"""从两张对齐的图里剥出一层：python3 scripts/peel.py 完整.png 去掉后.png 出来的层.png [容差，默认 60]
完整.png 带被子，去掉后.png 是同一张里去掉被子的样子。两张不一样的地方就是被子，从完整那张上原样取下来。
两张要一样大、都抠过底、都还没裁边。"""
import sys
from PIL import Image, ImageChops, ImageFilter

if len(sys.argv) < 4: sys.exit(__doc__)
a, b = (Image.open(p).convert('RGBA') for p in sys.argv[1:3]); tol = int(sys.argv[4]) if len(sys.argv) > 4 else 60
if a.size != b.size: sys.exit('两张图不一样大，对不上')
d = ImageChops.difference(a, b); r, g, bl, al = d.split()
m = ImageChops.add(ImageChops.add(r, g), ImageChops.add(bl, al)).point(lambda v: 255 * (v > tol))
m = m.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(9)).filter(ImageFilter.GaussianBlur(1))      # 零星的小点不要，边上放宽一圈
out = a.copy(); out.putalpha(ImageChops.multiply(a.getchannel('A'), m)); out.save(sys.argv[3])
print(f'{sys.argv[3]} 剥出 {sum(m.histogram()[128:]) * 100 // (a.width * a.height)}% 。叠回「去掉后」那张上看一眼：边齐不齐，有没有带下来别处的碎块')
