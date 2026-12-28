"""把拍好的画成手绘的图，算好格数和点，印出能照抄的参数。
python3 scripts/draw.py 拍的目录 出图目录
出：透明底的 PNG（分层的几张、背面）、参数.md、看一眼.jpg。"""
import json, math, os, sys
import numpy as np
from PIL import Image, ImageDraw
from scipy import ndimage as ndi
from color import Paper, finish, grain, paint, rgb
from ink import INK, Pen, outline

LONG = 1600                                             # 成品最长边多少像素
WIDTH = {'floor': 58, 'rug': 58, 'ceiling': 58, 'wall': 33}      # 描边：1024 宽的图，这个数 ÷ 占几格 = 几像素


class Shot:
    """拍好的一张。put 把三维的点放到图上，flat 把三维的方向变成图上的方向。"""

    def __init__(self, src, name, all):
        j = all['shots'][name]; z = np.load(f'{src}/{name}.npz'); self.on, self.who, self.P, self.N, k = (z[n] for n in ('on', 'who', 'P', 'N', 'dark')); self.H, self.W = self.on.shape; self.S, self.j = j['S'], j
        self.R, self.U, self.F = (np.array(j[k]) for k in 'ruf'); self.k = self.S * 2 ** .5; self.depth = np.where(self.on, self.P @ self.F, 1e9); on = np.array(Image.fromarray(self.on).resize(k.shape[1::-1])); w = ndi.gaussian_filter(on.astype('f'), 1.5) + 1e-4
        self.dark = np.stack([np.array(Image.fromarray(ndi.gaussian_filter(np.where(on, k[..., i], 0), 1.5) / w).resize((self.W, self.H), Image.BILINEAR)) for i in (0, 1)], -1); names = {}; look = np.zeros(1000, 'i4')
        for p in all['parts']: look[p['id']] = names.setdefault(p['piece'], len(names) + 1)
        look[900:] = 500; self.part = look[self.who]

    def put(self, P): P = np.asarray(P, float); return np.stack([(P @ self.R - self.j['a0']) * self.k, (self.j['b1'] - P @ self.U) * self.k], -1), P @ self.F
    def flat(self, t): return np.array([t @ self.R, -(t @ self.U)]) * self.k
    def is_in(self, ids): return np.isin(self.who, ids)
    def rim(self): p = self.part; r = np.zeros(p.shape, bool); r[:, 1:] |= p[:, 1:] != p[:, :-1]; r[1:] |= p[1:] != p[:-1]; return r

    def hide(self, m):
        """这些地方当没拍到。"""
        self.on = self.on & ~m; self.who = np.where(m, 0, self.who); self.part = np.where(m, 0, self.part); self.depth = np.where(m, 1e9, self.depth)


def fill(shape, runs, sh, only):
    im = Image.new('L', shape[::-1]); d = ImageDraw.Draw(im)
    for r in runs:
        uv, far = sh.put(r); m = np.clip(np.floor(uv.mean(0)).astype(int), 0, [sh.W - 1, sh.H - 1])
        if far.mean() < sh.depth[m[1], m[0]] + .25: d.polygon([tuple(p) for p in uv], fill=255)
    return ndi.gaussian_filter(np.array(im, 'f') / 255, 1.2) * only


def draw(sh, a, fat, seed=4):
    """画一张。fat：图摆进屋会缩放，线先画粗画细这么多倍，摆进去才一个粗细。"""
    paper, pen = Paper(sh, seed + 1), Pen(sh, seed); parts = [p for p in a['parts'] if (sh.who == p['id']).any()]; parts += [{'id': int(i), 'kind': 'plain', 'color': '#f7ead6', 'piece': 'doll'} for i in np.unique(sh.who) if i >= 900]; im = paint(sh, parts, paper); L, bare = [], 1.; ids = {p['name']: p['id'] for p in a['parts']}
    for s in a['strokes']:
        only = sh.who == ids[s['on']] if s['on'] in ids else sh.on
        if s['on'] in ids and not only.any(): continue
        if s['fill']: k = (fill(only.shape, s['runs'], sh, only) * np.clip(.85 + .12 * paper.wash(.8), .6, 1))[..., None]; im = im * (1 - k) + k * rgb(s['color']); bare = bare * (1 - k[..., 0]); continue
        C = pen.blank(); [pen.on(C, r, s['thick'] * fat, only) for r in s['runs']]; L.append((C, rgb(s['color']), .8))
    G = pen.blank(); [grain(sh, pen, G, p, sh.who == p['id'], .030 * fat) for p in parts if p['kind'] == 'wood']; line = outline(sh, pen, .0566 * fat)
    return np.dstack([finish(sh, im, paper, [(G * bare, rgb('#a06a3e'), .5), *L, (line, INK, .95)]), np.maximum(sh.on, line)])


def half(im):
    h, w = (np.array(im.shape[:2]) // 2) * 2; im = im[:h, :w]; box = lambda q: q.reshape(h // 2, 2, w // 2, 2, -1).mean((1, 3)); c, a = box(im[..., :3] * im[..., 3:]), box(im[..., 3:]); return np.dstack([c / np.maximum(a, 1e-6), a])


def cells(a, U):
    """占几格：图宽正好等于宽加深，图才不会被放大缩小。名片上写了就听名片的。"""
    c = a['card']; w, d = a['size'][:2]
    if a['kind'] in ('wall', 'ceiling'): return {'cells_wide': c.get('cells_wide') or max(1, round(w if a['kind'] == 'wall' else U))}
    if c.get('cells_wide') and c.get('cells_deep'): return {'cells_wide': c['cells_wide'], 'cells_deep': c['cells_deep']}
    if abs(w - d) < .12 * max(w, d): n = max(1, math.ceil(U / 2 - .35)); return {'cells_wide': n, 'cells_deep': n}
    n = max(2, round(U)); k = min(n - 1, max(1, round(n * w / (w + d)))); return {'cells_wide': k, 'cells_deep': n - k}


def corners(m, n=7):
    """一块东西的外圈，收成 n 个角。"""
    from scipy.spatial import ConvexHull
    y, x = np.nonzero(m[::4, ::4]); P = np.stack([x, y], 1) * 4.; H = P[ConvexHull(P).vertices]
    while len(H) > n: a, b = np.roll(H, 1, 0), np.roll(H, -1, 0); H = np.delete(H, np.argmin(np.abs((H - a)[:, 0] * (b - a)[:, 1] - (H - a)[:, 1] * (b - a)[:, 0])), 0)
    return H


def main(src, out):
    os.makedirs(out, exist_ok=True); a = json.load(open(f'{src}/shots.json')); T = a['card'].get('title', '家具'); main = Shot(src, 'main', a); names = a['shots']; w = np.nonzero(main.on.any(0))[0]
    if 'cover' in names: cov = Shot(src, 'cover', a); w = np.r_[w, np.nonzero(cov.on.any(0))[0]]
    U = (w.max() - w.min()) / main.S + .06; C = cells(a, U); fat = U / sum(C.values()) * (WIDTH[a['kind']] / 58); im = draw(main, a, fat); front = [p['id'] for p in a['parts'] if p['layer'] == 'front']; L, tags = [im], ['']
    big = lambda sh, v: np.array(Image.fromarray(v).resize((sh.W, sh.H), Image.NEAREST)); notes = {}
    if 'cover' in names:
        rear = Shot(src, 'rear', a); hid = big(cov, rear.depth.astype('f')) < cov.depth - .02; notes['cover_hidden'] = float((hid & cov.on).sum() / max(1, cov.on.sum())); cov.hide(hid); L.append(draw(cov, a, fat)); tags = ['_1最后', '_2被子']
    if front:                                           # 挡在前面的：从头一张上原样剪下来，叠回去严丝合缝
        m = main.is_in(front); m = ndi.binary_dilation(m, iterations=max(1, int(.034 * main.S * fat))); f = im.copy(); f[..., 3] *= ndi.gaussian_filter(m.astype('f'), 1.); L.append(f); tags = (tags if len(tags) > 1 else ['_1最后']) + [f'_{len(L)}前面']
    L = [half(l) for l in L]; got = {}
    def crop(ims, sh, tags):
        on = np.max([i[..., 3] for i in ims], 0) > .02; y, x = np.nonzero(on); x0, x1, y0, y1 = x.min(), x.max() + 1, y.min(), y.max() + 1; k = min(1., LONG / max(x1 - x0, y1 - y0)); res = []
        for i, t in zip(ims, tags):
            p = Image.fromarray((i[y0:y1, x0:x1] * 255 + .5).clip(0, 255).astype('u1')); p = p.resize((round(p.width * k), round(p.height * k)), Image.LANCZOS); p.save(f'{out}/{T}{t}.png'); res.append(p)
        pc = lambda P: [[round(float((q[0] / 2 - x0) / (x1 - x0) * 100), 1), round(float((q[1] / 2 - y0) / (y1 - y0) * 100), 1)] for q in P]; one = lambda P: pc(sh.put(P)[0]); return res, {n: one([p])[0] if np.ndim(p) == 1 else one(p) for n, p in a['spots'].items()}, pc, (x0, y0, x1, y1, k)
    ims, pts, _, fr = crop(L, main, tags); shown = [('front', ims, pts)]; side = {}
    if 'back' in names:
        b = Shot(src, 'back', a); bi, bp, pc, _ = crop([half(draw(b, a, fat))], b, ['_背面']); rest = b.is_in([p['id'] for p in a['parts'] if p['backrest']]); side = dict(bp)
        if rest.any(): side['hides_area'] = pc(corners(rest))
        if 'seat_at' in side: side['facing'] = 'right'
        shown.append(('back', bi, side))
    layers = [{'pic': i + 1, **({'front': True} if i else {}), **({'moves': 'cover'} if '被子' in t else {})} for i, t in enumerate(tags)]; card = {k: v for k, v in a['card'].items() if k not in ('cells_wide', 'cells_deep')}; card.setdefault('place', ['floor'])
    if a['kind'] == 'wall': C['cells_high'] = max(1, round(a['size'][2]))
    make = {**card, **C, **pts}; setup = {'id': '……', **{k: v for k, v in card.items() if k not in ('title', 'blurb')}, **C, **pts}
    if len(layers) > 1: setup['layers'] = layers
    if side: setup['sides'] = {'back': side}
    if 'sit' in card.get('gets_on', []): setup['facing'] = 'left'
    js = lambda d: '```json\n' + json.dumps(d, ensure_ascii=False) + '\n```'; px = WIDTH[a['kind']] / sum(v for k, v in C.items() if k != 'cells_high'); files = [f'{T}{t}.png' for t in tags] + ([f'{T}_背面.png'] if 'back' in names else [])
    text = f'# {T}\n\n图：{"、".join(files)}\n\n先建\n{js(make)}\n\n妈妈传完图，再设\n{js(setup)}\n'; open(f'{out}/参数.md', 'w').write(text); print(text)
    json.dump({'files': files, 'tags': tags, 'front': pts, 'back': side, 'cells': C, 'px': px, 'wide': U, 'size': a['size'], 'kind': a['kind'], 'loose': a['loose'], 'low': a['low'], 'card': a['card'], 'quick': a['quick'], **notes, 'plain': [p['name'] for p in a['parts'] if not p['color']]}, open(f'{out}/检查.json', 'w'), ensure_ascii=False)
    look(src, a, out, shown, main, fr, fat)


def look(src, a, out, shown, main, fr, fat):
    """看一眼.jpg：深浅两种底、每一层、假人坐上去或者躺进去。红点是 seat_at，黄点 glow_at，绿点 dish_at，蓝框 holds_area，紫框 hides_area。"""
    tiles = []; hue = {'seat_at': '#e0483e', 'glow_at': '#f0b400', 'dish_at': '#3aa76d', 'holds_area': '#3a7be0', 'hides_area': '#9a5fd0'}
    def tile(im, bg, pts={}):
        k = 620 / max(im.size); im = im.resize((round(im.width * k), round(im.height * k)), Image.LANCZOS); t = Image.new('RGB', (680, 680), bg); at = (340 - im.width // 2, 340 - im.height // 2); t.paste(im, at, im); d = ImageDraw.Draw(t)
        for n, p in pts.items():
            if n not in hue: continue
            q = [(at[0] + x / 100 * im.width, at[1] + y / 100 * im.height) for x, y in (p if isinstance(p[0], list) else [p])]
            if len(q) > 1: d.polygon(q, outline=hue[n], width=3)
            else: d.ellipse([q[0][0] - 8, q[0][1] - 8, q[0][0] + 8, q[0][1] + 8], fill=hue[n], outline='white', width=2)
        tiles.append(t)
    for _, ims, pts in shown:
        w = Image.new('RGBA', ims[0].size); [w.alpha_composite(i) for i in ims]; tile(w, '#fbf3e4', pts); tile(w, '#4a4038')
        if len(ims) > 1: [tile(i, '#a9c4b4') for i in ims]
    if 'doll' in a['shots']:                            # 假人夹在最后那层和前面几层中间
        s = Shot(src, 'doll', a); x0, y0, x1, y1, k = fr; d = Image.fromarray((draw(s, {**a, 'strokes': []}, fat) * 255).clip(0, 255).astype('u1')); r = main.S / s.S / 2 * k; d = d.resize((round(d.width * r), round(d.height * r)), Image.LANCZOS); ims = shown[0][1]; big = Image.new('RGBA', (d.width, d.height)); o = (round(x0 * k), round(y0 * k)); big.alpha_composite(ims[0], o); big.alpha_composite(d); [big.alpha_composite(i, o) for i in ims[1:]]; tile(big.crop(big.getbbox()), '#fbf3e4')
    n = min(3, len(tiles)); m = -(-len(tiles) // n); sheet = Image.new('RGB', (680 * n, 680 * m), '#fbf3e4'); [sheet.paste(t, (680 * (i % n), 680 * (i // n))) for i, t in enumerate(tiles)]; sheet.save(f'{out}/看一眼.jpg', quality=92)


if __name__ == '__main__': main(sys.argv[1], sys.argv[2])
