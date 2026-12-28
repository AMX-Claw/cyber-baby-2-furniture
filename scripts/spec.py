# 角度、大小、描边的数字只写在这儿：make.py（空框）和 render.py（Blender 拍照）都来这儿拿，两边才对得齐。
import math
DEG = 30            # 俯角，要跟娃屋 shell.js 的 PITCH 一样
LINE = .057         # 描边多粗：一格的几成。12/24 量的：屋里顺眼的家具都在这上下，兔兔懒人沙发粗了一倍多，一眼不是一家的
INK = '#8f6148'     # 描边的暖棕色
SIZE = 1024         # 画布
FILL = 760          # 家具在画布里最长占多少像素，剩下的是四周留的空
K = math.sin(math.radians(DEG))                       # 地上的深浅压扁成几成
RISE = math.sqrt(2) * math.cos(math.radians(DEG))     # 竖着一格是横着一格的几倍
def scale(w, dp, h): return FILL / max(w + dp, K * (w + dp) + RISE * h)          # 一格多少像素
def edge(w, dp, h): return max(2, round(scale(w, dp, h) * LINE * 2) / 2)         # 描边几像素
