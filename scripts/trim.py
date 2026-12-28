"""交图前裁掉四周透明的空边：python3 scripts/trim.py 图.png [另一层.png ...]
几张一起给（分层的几层），按合起来的范围一起裁，裁完还是一样大、位置一样。正面和背面分开裁。"""
import sys
from PIL import Image

pics = [Image.open(p).convert('RGBA') for p in sys.argv[1:]]
if not pics: sys.exit(__doc__)
if len({p.size for p in pics}) > 1: sys.exit('几张图不一样大，不是同一件的几层')
boxes = [b for b in (p.getchannel('A').point(lambda a: 255 * (a > 8)).getbbox() for p in pics) if b]
if not boxes: sys.exit('图是全透明的')
box = (min(b[0] for b in boxes), min(b[1] for b in boxes), max(b[2] for b in boxes), max(b[3] for b in boxes))
for path, p in zip(sys.argv[1:], pics): p.crop(box).save(path); print(path, p.size, '→', (box[2] - box[0], box[3] - box[1]))
