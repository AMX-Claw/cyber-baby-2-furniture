"""描线。从拍好的数据里找出边和缝，连成一笔一笔，再用有轻重、微微手抖的笔画出来。"""
import numpy as np
from scipy import ndimage as ndi

INK = np.array([0x8f, 0x61, 0x48]) / 255.


def ramp(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)


def edges(sh):
    """每个点像不像一条线，0 到 1：换了一块、前后断开、往里凹的缝。"""
    E = np.zeros((sh.H, sh.W), 'f'); g = max(1, int(round(sh.S * .012)))
    for dy, dx in ((0, 1), (1, 0), (1, 1), (1, -1)):
        dy, dx = dy * g, dx * g; a = (slice(0, sh.H - dy), slice(max(0, -dx), sh.W - max(0, dx))); b = (slice(dy, sh.H), slice(max(0, dx), sh.W - max(0, -dx)))
        oa, ob, Na, Nb = sh.on[a], sh.on[b], sh.N[a], sh.N[b]; d = sh.P[b] - sh.P[a]
        gap = np.minimum(np.abs((d * Na).sum(-1)), np.abs((d * Nb).sum(-1))); e = ramp(gap, .05, .13)
        e = np.maximum(e, np.where(((Nb - Na) * d).sum(-1) < 0, ramp(1 - (Na * Nb).sum(-1), .07, .42), 0))
        e = np.where(sh.part[a] != sh.part[b], 1., e); e = np.where(oa & ob, e, (oa != ob) * 1.)
        E[a] = np.maximum(E[a], e); E[b] = np.maximum(E[b], e)
    return E


def thin(M):
    """把粗粗的一道抽成一个点宽的细骨头。"""
    M = np.pad(M, 1).astype('u1')
    while True:
        gone = 0
        for step in (0, 1):
            y, x = np.nonzero(M); p = [M[y + a, x + b] for a, b in ((-1, 0), (-1, 1), (0, 1), (1, 1), (1, 0), (1, -1), (0, -1), (-1, -1))]
            n = sum(q.astype(int) for q in p); turns = sum(((p[i] == 0) & (p[(i + 1) % 8] == 1)).astype(int) for i in range(8)); u, r, d, l = p[0], p[2], p[4], p[6]
            k = (n >= 2) & (n <= 6) & (turns == 1) & ((u * r * d == 0) & (r * d * l == 0) if step == 0 else (u * r * l == 0) & (u * d * l == 0)); M[y[k], x[k]] = 0; gone += k.sum()
        if not gone: return M[1:-1, 1:-1] > 0


def strokes(E, S, least=.22):
    """细骨头连成一笔一笔。回 [(点, 每点多重, 头是不是断的, 尾是不是断的)]。"""
    sk = thin(ndi.binary_closing(np.pad(E > .28, 3), iterations=1))[3:-3, 3:-3]; pts = set(zip(*(v.tolist() for v in np.nonzero(sk))))
    around = [(-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (-1, 1), (1, -1), (1, 1)]
    def nb(p):
        out = [(p[0] + a, p[1] + b) for a, b in around if (p[0] + a, p[1] + b) in pts]; four = [q for q in out if q[0] == p[0] or q[1] == p[1]]
        return four + [q for q in out if q not in four and not any(abs(q[0] - f[0]) + abs(q[1] - f[1]) == 1 for f in four)]
    N = {p: nb(p) for p in pts}; knot = {p for p in pts if len(N[p]) != 2}; seen, segs = set(), []; ends = lambda p: len(N[p]) == 1
    def walk(p, q):
        line = [p, q]; seen.add((p, q))
        while q not in knot:
            n = [r for r in N[q] if r != line[-2]]
            if not n: break
            q = n[0]; line.append(q)
            if q == line[0]: break
        seen.add((line[-1], line[-2])); return line
    for p in knot:
        for q in N[p]:
            if (p, q) not in seen: segs.append(walk(p, q))
    used = {p for s in segs for p in s}
    for p in pts:                                        # 一整圈没有头尾的
        if p not in used and N[p]: l = walk(p, N[p][0]); used.update(l); segs.append(l)
    segs = [s for s in segs if len(s) > least * S or not (ends(s[0]) or ends(s[-1]))]      # 一头断着又很短的毛刺不要
    G = [np.array(s, float) for s in segs]; near = max(3, int(.12 * S)); where, link = {}, {}
    for i, s in enumerate(G):
        for e in (0, -1): where.setdefault(tuple(s[e]), []).append((i, e))
    for l in where.values():                            # 路口上最顺的两笔接成一笔
        if len(l) < 2: continue
        v = []
        for i, e in l: s = G[i] if e == 0 else G[i][::-1]; d = s[min(near, len(s) - 1)] - s[0]; v.append(d / max(1e-6, np.linalg.norm(d)))
        done = set()
        for q, a, b in sorted((v[a] @ v[b], a, b) for a in range(len(l)) for b in range(a) if l[a][0] != l[b][0]):
            if q > -.55 and len(l) > 2 or a in done or b in done: continue
            link[l[a]] = l[b]; link[l[b]] = l[a]; done |= {a, b}
    left, out, heavy = set(range(len(G))), [], ndi.maximum_filter(E, 3)
    while left:
        i = first = next(iter(left)); e = 0
        for _ in range(len(G)):                         # 先走到头
            if (i, e) not in link: break
            j, f = link[(i, e)]; i, e = j, -1 if f == 0 else 0
            if i == first: break
        line, back = [], -1 if e == 0 else 0
        while i in left:
            left.discard(i); s = G[i] if back == -1 else G[i][::-1]; line.append(s if not line else s[1:])
            if (i, back) not in link: break
            j, f = link[(i, back)]; i = j; back = -1 if f == 0 else 0
        L = np.concatenate(line); ij = L.astype(int); w = ndi.gaussian_filter1d(heavy[ij[:, 0], ij[:, 1]], S * .08, mode='nearest'); a, b = tuple(ij[0]), tuple(ij[-1])
        out.append((L[:, ::-1], w, a in knot and ends(a), b in knot and ends(b)))
    return out


def smooth(L, s):
    if len(L) < 4: return L
    if np.abs(L[0] - L[-1]).max() < 1.5: return ndi.gaussian_filter1d(L, s, axis=0, mode='wrap')
    n = int(4 * s) + 1                                  # 两头钉住再磨
    if len(L) <= n + 1: return ndi.gaussian_filter1d(L, min(s, len(L) / 6), axis=0, mode='nearest')
    return ndi.gaussian_filter1d(np.concatenate([2 * L[0] - L[1:n + 1][::-1], L, 2 * L[-1] - L[-n - 1:-1][::-1]]), s, axis=0, mode='nearest')[n:-n]


def lay(C, P, r, a):
    """一段一段地把线铺到 C 上。"""
    H, W = C.shape
    for i in range(len(P) - 1):
        (x0, y0), (x1, y1) = P[i], P[i + 1]; m = max(r[i], r[i + 1]) + 1; l, t, R, b = max(0, int(min(x0, x1) - m)), max(0, int(min(y0, y1) - m)), min(W, int(max(x0, x1) + m) + 2), min(H, int(max(y0, y1) + m) + 2)
        if l >= R or t >= b: continue
        dx, dy = x1 - x0, y1 - y0; X, Y = np.arange(l, R) - x0, (np.arange(t, b) - y0)[:, None]; k = np.clip((X * dx + Y * dy) / (dx * dx + dy * dy + 1e-9), 0, 1); d = np.hypot(X - k * dx, Y - k * dy)
        q = C[t:b, l:R]; np.maximum(q, np.clip(r[i] + k * (r[i + 1] - r[i]) - d + .5, 0, 1) * (a[i] + k * (a[i + 1] - a[i])), out=q)


class Pen:
    """每一笔：粗细慢慢变，断头收尖，手有一点点抖。"""

    def __init__(self, sh, seed=1): self.sh, self.rng = sh, np.random.default_rng(seed)

    def blank(self): return np.zeros((self.sh.H, self.sh.W), 'f')

    def shake(self, n, long, amount): k = max(4, int(n / long) + 3); return np.interp(np.linspace(0, k - 1, n), np.arange(k), self.rng.normal(0, 1, k)) * amount

    def line(self, C, L, w, thick, head=False, tail=False, taper=.5, alpha=1., wobble=.010):
        """L 图上的点，w 每点 0 到 1 多重，thick 占一格几成。"""
        S = self.sh.S; L = np.asarray(L, float)
        if len(L) < 2: return
        s = np.r_[0, np.cumsum(np.linalg.norm(np.diff(L, axis=0), axis=1))]
        if s[-1] < 1: return
        n = max(3, int(s[-1] / (S * .02))); q = np.linspace(0, s[-1], n); P = np.stack([np.interp(q, s, L[:, i]) for i in (0, 1)], 1); w = np.interp(q, s, np.broadcast_to(w, len(L)))
        ring = np.abs(L[0] - L[-1]).max() < 2; hold = np.clip(np.minimum(q, s[-1] - q) / (.3 * S), 0, 1) if ring else 1      # 一整圈的，接头那儿不抖
        for i in (0, 1): P[:, i] += ndi.gaussian_filter1d(self.shake(n, 34, wobble * S), 8, mode='nearest') * hold
        r = thick * S / 2 * (.45 + .55 * w) * (1 + ndi.gaussian_filter1d(self.shake(n, 26, .22), 6, mode='nearest') * hold); T = min(taper * S, s[-1] * .48) + 1e-6; a = alpha * (.35 + .65 * w)
        for cut, z in ((head, q), (tail, s[-1] - q)):
            if cut: k = np.clip(z / T, 0, 1) ** .7; r = r * (.12 + .88 * k); a = a * (.35 + .65 * k)
        lay(C, P, np.maximum(r, .25), a)

    def on(self, C, pts, thick, only=None, give=.12, **o):
        """沿着家具表面画一笔：pts 是三维的点，被挡住的那段不画。"""
        uv, far = self.sh.put(np.asarray(pts, float)); ij = np.floor(uv).astype(int); ok = (ij >= 0).all(1) & (ij[:, 0] < self.sh.W) & (ij[:, 1] < self.sh.H); see = np.zeros(len(ij), bool); y, x = ij[ok, 1], ij[ok, 0]
        see[ok] = self.sh.on[y, x] & (far[ok] < self.sh.depth[y, x] + give) & (only[y, x] if only is not None else True); run, k = ndi.label(see)
        for i in range(1, k + 1):
            q = np.flatnonzero(run == i)
            if len(q) > 2: self.line(C, uv[q], 1., thick, head=o.get('head', True), tail=o.get('tail', True), **{a: b for a, b in o.items() if a not in ('head', 'tail')})


def outline(sh, pen, thick):
    C = pen.blank()
    for L, w, h, t in strokes(edges(sh), sh.S): pen.line(C, smooth(L, .05 * sh.S), np.clip(w, 0, 1), thick, h, t)
    return C
