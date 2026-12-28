"""上颜料。⛔ 三维的光：每块先平涂，叠两层很浅的影子，边上积一点颜色，最后是纸纹。"""
import numpy as np
from scipy import ndimage as ndi
from ink import ramp

rgb = lambda h: np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)])


def tube(h):
    """从一个本色配出四档：最深、影子、本色、亮的。影子往暖里走，⛔ 发灰发黑。"""
    c = rgb(h); return np.stack([c ** 2.2 * c * .92 * [1, .97, .93] + (1 - c) * c * .35, c ** 1.5 * c ** .35 * [.985, .965, .94], c, 1 - (1 - c) * .42]).clip(0, 1)


def pick(t, v): return np.stack([np.interp(v, [0, .30, .58, 1.], t[:, i]) for i in range(3)], -1)


class Paper:
    def __init__(self, sh, seed=5): self.sh, self.rng = sh, np.random.default_rng(seed)

    def wash(self, size, deep=4):
        """一片水痕，-1 到 1。size：最大那团有几格宽。"""
        H, W, out, a = self.sh.H, self.sh.W, 0, 1.
        for i in range(deep):
            s = size * self.sh.S * .4 / 2 ** i; k = max(1, int(s / 3)); h, w = H // k + 8, W // k + 8; n = ndi.gaussian_filter(self.rng.normal(0, 1, (h, w)), s / k); n = ndi.zoom((n / n.std()).astype('f'), k, order=1)[k * 2:k * 2 + H, k * 2:k * 2 + W]; out = out + n * a; a *= .5
        return np.clip(out / 2.2, -1.6, 1.6)

    def tooth(self):
        f = lambda s: (lambda a: a / a.std())(ndi.gaussian_filter(self.rng.normal(0, 1, (self.sh.H, self.sh.W)).astype('f'), self.sh.S * s)); return f(.012) * .6 + f(.035) * .4


def layers(v, n0, n1):
    """把连着变的明暗压成一层一层叠上去的颜料：边有的地方清楚，有的地方化开。"""
    e = .022 * (1.4 + 1.2 * n1); lev = (.06, .30, .56, .74, .95); out = lev[0]
    for c, a, b in zip((.20, .40, .66, .86), lev, lev[1:]): out = out + (b - a) * ramp(v + .05 * n0, c - e, c + e)
    return out


def tone(sh, kinds):
    """只有正上方来的柔光：朝上的亮，两边侧面一样亮，缝里和底下深一点。木头整体压平提亮，不然闷；布也压平一点，不然鼓包下面像脏了一块。"""
    y = sh.N[..., 2]; v = .56 + np.where(y > 0, y * .40, y * .42) - .50 * ramp(1 - sh.dark[..., 1], .12, 1.) - .30 * ramp(1 - sh.dark[..., 0], .15, .8)
    v = np.where(sh.is_in([p for p, k in kinds.items() if k == 'cloth']), v * .74 + .165, v); return np.where(sh.is_in([p for p, k in kinds.items() if k == 'wood']), v * .82 + .13, v)


def paint(sh, parts, paper):
    """parts：拍的时候记下的每一件。回上好色的图，还没描线。"""
    kinds = {p['id']: p['kind'] for p in parts}; n = [paper.wash(1.6), np.clip(paper.wash(2.4) * .5 + .5, 0, 1), paper.wash(3.2), paper.wash(.5)]
    v = tone(sh, kinds); v = .72 * layers(v, n[0], n[1]) + .28 * v + .030 * n[2] + .008 * n[3]; im = np.ones((sh.H, sh.W, 3))
    for p in parts:
        m = sh.who == p['id']
        if m.any(): im[m] = pick(tube(p['color']), v[m])
        if m.any() and p['kind'] == 'wood': im[m] = wood(sh, p, m, im[m])
    d = ndi.distance_transform_edt(~sh.rim()) / sh.S; im *= 1 - (.10 * np.exp(-(d / .07) ** 2) * np.clip(.55 + .6 * n[0], 0, 1.2))[..., None] * [.55, 1., 1.25]      # 颜色积在边上
    soft = np.exp(-((sh.N[..., 2] - .78) / .09) ** 2) * np.clip(.45 + .8 * paper.wash(1.2), 0, 1) * ramp(sh.dark[..., 1], .6, .9) * sh.is_in([p for p, k in kinds.items() if k == 'cloth']); im += (1 - im) * (.5 * soft)[..., None]                                                         # 布的棱上留一条白
    return im * (1 + .010 * n[2][..., None] * [1., .1, -1.1])


def own(p, P):
    """世界里的点换成这件自己的坐标，和它最长的是哪个方向。"""
    M = np.array(p['M']); k = np.linalg.norm(M[:3, :3], axis=0); q = (P - M[:3, 3]) @ np.linalg.inv(M[:3, :3]).T * k; size = (np.array(p['hi']) - p['lo']) * k; return q, int(np.argmax(size)), size


def wood(sh, p, m, c):
    """木纹底色：顺着最长的方向拉得长长的深浅，像刷子带出来的。"""
    q, i, size = own(p, sh.P[m]); a, b = [k for k in range(3) if k != i]; g = np.random.default_rng(p['id']); f = lambda s, k: k * ndi.gaussian_filter(g.normal(0, 1, (600, 600)), s, mode='wrap'); N = f((1.6, 16), 1) + f((5, 40), 2.1); N /= N.std()
    along, across = q[:, i], q[:, a] + .8 * q[:, b]; n = ndi.map_coordinates(N, [np.mod(across * 34 + 1.2 * np.sin(along * 1.1), 599), np.mod(along * 16, 599)], order=1); t = tube(p['color'])
    for k, w in ((ramp(n, .1, 1.5) * .45, t[0] * .45 + t[1] * .55), (ramp(-n, .4, 1.6) * .42, t[3])): c = c * (1 - k[:, None]) + k[:, None] * w
    return c


def grain(sh, pen, C, p, m, thick, seed=1):
    """木纹的细线：在画面上挑些地方落笔，顺着木头长的方向、贴着表面走。"""
    y, x = np.nonzero(m); g = np.random.default_rng(seed + p['id']); M = np.array(p['M'])
    if not len(y): return
    q, i, size = own(p, sh.P[m]); way = M[:3, i] / np.linalg.norm(M[:3, i]); step = .06 * sh.S; most = max(.8, size[i] * .45)
    for k in g.integers(0, len(y), int(len(y) / sh.S ** 2 * 1.1) + 1):
        pt = np.array([x[k], y[k]], float); run = [pt.copy()]
        for _ in range(int(g.uniform(.4, 1.) * min(most, 2.2) / .06)):
            j, h = int(pt[1]), int(pt[0]); n = sh.N[j, h]; t = way - n * (n @ way)
            if np.linalg.norm(t) < .5: break
            d = sh.flat(t / np.linalg.norm(t)); pt = pt + d * .06 + g.normal(0, .06, 2) * step * .5
            if not (0 <= pt[0] < sh.W and 0 <= pt[1] < sh.H) or not m[int(pt[1]), int(pt[0])]: break
            run.append(pt.copy())
        if len(run) > 5: L = np.array(run); L = ndi.gaussian_filter1d(L, 2, axis=0, mode='nearest'); pen.line(C, L, 1., thick, True, True, taper=.5, alpha=.8)


def finish(sh, im, paper, lines):
    """lines：[(线的那层, 颜色, 多浓)]，从下往上。"""
    im = im * (1 + .009 * np.clip(paper.tooth(), -2, 2))[..., None]
    for C, c, a in lines: k = (C * a)[..., None]; im = im * (1 - k) + k * c * (.86 + .14 * im)
    return np.clip(im, 0, 1)
