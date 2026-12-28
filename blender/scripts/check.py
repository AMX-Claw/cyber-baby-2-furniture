"""交之前自查：python3 scripts/check.py 拍的目录 出图目录
✗ 一定要改，! 看一眼再定。好不好看它不管。"""
import json, os, sys
import numpy as np
from PIL import Image
from scipy import ndimage as ndi


def main(src, out):
    c = json.load(open(f'{out}/检查.json')); a = json.load(open(f'{src}/shots.json')); bad, look = [], []; T = c['card'].get('title', '家具'); ims = {f: np.array(Image.open(f'{out}/{f}').convert('RGBA'), 'f') / 255 for f in c['files']}; front = [ims[f'{T}{t}.png'] for t in c['tags']]; A = front[0][..., 3]
    if c['quick']: bad.append('这是 --quick 拍的小样，交之前去掉它重拍一遍')
    if 'title' not in c['card']: bad.append('名片上没写 title，图没有名字')
    if len({i.shape for i in front}) > 1: bad.append('几层的画布不一样大')
    for f, i in ims.items():
        al = i[..., 3]; h, w = al.shape
        if max(al[0, 0], al[0, -1], al[-1, 0], al[-1, -1]) > .1 and '背面' not in f and i.shape == front[0].shape: look.append(f'{f}：图的角上不透明，看看是不是带了底')
        half = ndi.binary_opening((al > .04) & (al < .9), iterations=3).mean() / max(1e-6, (al > .5).mean())                  # 描边两旁那一丝不算
        if half > .01: look.append(f'{f}：半透明的地方偏多，看看是不是画了影子或光晕')
        n, k = ndi.label(al > .5); big = np.sort(np.bincount(n.ravel())[1:])[::-1] if k else [0]
        if '前面' not in f and (np.array(big) > .0004 * al.size).sum() > 1: look.append(f'{f}：画面上断成了几块，看看有没有零件飘着')
    if c['loose']: bad.append('这几件没挨着别的，飘在空中：' + '、'.join(c['loose']))
    if a['wrong']: bad.append('这几件挂了 front，可它在宝宝后头：' + '、'.join(a['wrong']))
    if c['kind'] in ('floor', 'rug') and abs(c['low']) > .1: bad.append(f'最低处在 z = {c["low"]:.2f}，要落在 0 上，不然不是陷进地里就是悬着')
    W = sum(v for k, v in c['cells'].items() if k != 'cells_high'); U = c['size'][0] if c['kind'] == 'wall' else c['wide']
    if not .88 < U / W < 1.14: look.append(f'模型的图宽是 {U:.1f} 格，写的格数加起来是 {W}，摆进屋会比你做的{"大" if U < W else "小"} {abs(W / U - 1) * 100:.0f}%')
    at = lambda i, p: i[min(i.shape[0] - 1, max(0, int(p[1] / 100 * i.shape[0]))), min(i.shape[1] - 1, max(0, int(p[0] / 100 * i.shape[1]))), 3]
    for side, pts, im in (('正面', c['front'], front[0]), ('背面', c['back'], ims.get(f'{T}_背面.png'))):
        for n, p in pts.items():
            if n == 'facing' or im is None: continue
            P = p if isinstance(p[0], list) else [p]
            if n == 'holds_area' and not 3 <= len(P) <= 8: bad.append(f'holds_area 有 {len(P)} 个角，只能 3 到 8 个')
            mid = np.mean(P, 0) if len(P) > 2 else P[0]
            if at(im, mid) < .5: bad.append(f'{side}的 {n} 落在图外头或者透明的地方了')
    g = c['card'].get('gets_on', []); p = c['card'].get('place', [])
    if {'sit', 'lie'} & set(g) and 'seat_at' not in c['front']: bad.append('能坐能躺的，要放一个 seat_at')
    if c['card'].get('holds') and 'holds_area' not in c['front']: look.append('写了 holds，没圈 holds_area，游戏会按整个顶面算')
    if 'lie' in g and not any('被子' in t for t in c['tags']): look.append('能躺的没有被子那一层')
    if 'lie' in g and not any('前面' in t for t in c['tags']): look.append('床没有挡在前面的那一层，前栏杆、床沿该挂 layer=front')
    if len(p) > 1 and {'ceiling', 'rug'} & set(p): bad.append('ceiling 和 rug 只能单写')
    if any('被子' in t for t in c['tags']):
        q = front[1]; n, k = ndi.label(q[..., 3] > .5); s = np.bincount(n.ravel())[1:]
        if (s > .02 * s.sum()).sum() > 1: bad.append('被子断成了几块，要连成一整张')
        if c.get('cover_hidden', 0) > .2: look.append(f'被子有 {c["cover_hidden"] * 100:.0f}% 埋在床垫或枕头里，抬高一点')
        z = np.load(f'{src}/all.npz'); who = z['who']; name = {p['id']: p['layer'] for p in a['parts']}; m = {k: np.isin(who, [i for i, l in name.items() if l == k]) for k in ('', 'front', 'cover')}
        order = np.where(m['front'], 3, np.where(m['cover'], 2, np.where(m[''], 1, 0))); S, k = a['shots']['all']['S'], np.array(Image.fromarray(np.where(front[-1][..., 3] > .5, 3, np.where(front[1][..., 3] > .5, 2, np.where(A > .5, 1, 0))).astype('u1')))
        y, x = np.nonzero(order); o = order[y.min():y.max() + 1, x.min():x.max() + 1]; k = np.array(Image.fromarray(k).resize(o.shape[::-1], Image.NEAREST)) if len(c['tags']) > 2 else o; wrong = ndi.binary_opening((k != o) & (k > 0) & (o > 0), iterations=2).mean()
        if wrong > .01: look.append(f'叠起来有 {wrong * 100:.0f}% 跟真的前后不一样：有的零件层挂错了')
    if c['kind'] == 'wall' and c['size'][1] > 1.5: look.append(f'挂墙的有 {c["size"][1]:.1f} 格厚，会戳出来')
    print(f'{T}：占 {c["cells"]}，图 {front[0].shape[1]}×{front[0].shape[0]}，图宽合 {U:.1f} 格，描边合 1024 宽的图 {c["px"]:.1f} 像素'); [print('✗', b) for b in bad]; [print('!', l) for l in look]
    if not bad: print('✓ 能交了' if not look else '✓ 没有非改不可的，上面几条看一眼')
    return bool(bad)


if __name__ == '__main__': sys.exit(main(sys.argv[1], sys.argv[2]))
