"""把纯色底抠成真透明：python3 scripts/cutout.py 图.png [容差，默认 40]
从四个角的颜色认底色，只抠跟四边连着的那一片（家具里头同色的地方不动），边缘顺手收一圈色边。原图会被盖掉。"""
import sys
from collections import deque
from PIL import Image, ImageFilter

if len(sys.argv) < 2: sys.exit(__doc__)
path, tol = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 40
im = Image.open(path).convert('RGBA'); w, h = im.size; px = im.load()
corners = [px[0, 0], px[w - 1, 0], px[0, h - 1], px[w - 1, h - 1]]
bg = tuple(sorted(c[i] for c in corners)[1] for i in range(3))
if max(sum(abs(c[i] - bg[i]) for i in range(3)) for c in corners) > tol * 2: sys.exit('四个角颜色不一样，不像纯色底，没动它')
near = lambda p: abs(p[0] - bg[0]) + abs(p[1] - bg[1]) + abs(p[2] - bg[2]) <= tol
mask = Image.new('L', (w, h), 255); m = mask.load(); todo = deque()
for x in range(w): todo += [(x, 0), (x, h - 1)]
for y in range(h): todo += [(0, y), (w - 1, y)]
while todo:
    x, y = todo.popleft()
    if not (0 <= x < w and 0 <= y < h) or m[x, y] == 0 or not near(px[x, y]): continue
    m[x, y] = 0; todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
mask = mask.filter(ImageFilter.MinFilter(3)).filter(ImageFilter.GaussianBlur(.7))
im.putalpha(mask); im.save(path)
gone = mask.histogram()[0] * 100 // (w * h)
print(f'{path} 底色 {bg}，抠掉 {gone}% 。铺深色底看一眼：边上有没有一圈底色、有没有抠进家具里')
