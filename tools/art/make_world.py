"""Halos, the four landscapes of the flight, static, sprites, the title and the credits."""
import sys; sys.path.insert(0, "tools/art")
import numpy as np
from PIL import Image
from scipy.ndimage import gaussian_filter, gaussian_filter1d
from pack import *; from tiles import *; from letters import strokes, draw as ink
H, W = 176, 512; rng = np.random.default_rng(1618); show = []
def raw(a): return (a[..., 0::2] << 4 | a[..., 1::2]).astype(np.uint8).tobytes()
def cut(p): h, w = p.shape; return p.reshape(h // 8, 8, w // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)
def wavesum(x, parts, period=512): return sum(a * np.sin(2 * np.pi * k * x / period + f) for a, k, f in parts)
def noise(h, w, beta, seed):
    """Looks natural and repeats at its edges."""
    r = np.random.default_rng(seed); f = np.fft.fft2(r.standard_normal((h, w))); fy, fx = np.fft.fftfreq(h)[:, None] * 2.2, np.fft.fftfreq(w)[None]; k = np.hypot(fy, fx); k[0, 0] = 1; f = f / k ** beta; f[0, 0] = 0; n = np.fft.ifft2(f).real; return n / np.abs(n).max()
mixc = lambda a, b, u: np.asarray(a) * (1 - u[..., None]) + np.asarray(b) * u[..., None]

# ---- halos ---------------------------------------------------------------------------------------------------------------------
def halo(n):
    """The left half. Colour numbers 1-15 count the phase of a wave that leaves the head; the palette lets it travel."""
    y, x = np.mgrid[0:176, 0:160]; dx, dy = x + .5 - 160, y + .5 - 82; r = np.hypot(dx, dy * 1.06); th = np.arctan2(dx, -dy); a = 0.17 * r
    ph = (r - a * np.cos(n * th)) / 62; i = 1 + np.floor((ph % 1) * 15).astype(int); d = (x + y) % 2 == 0; i2 = 1 + np.floor(((ph + 0.5 / 15 * d) % 1) * 15).astype(int); out = np.where(r > 40, i2, 0); return out.astype(np.uint8)

# ---- landscapes: (far plane, near plane), as light that is seen, and a mask for the near one ----------------------------------------------
X = np.arange(W)
def ridge(base, amp, seed, beta=1.6, lo=1, hi=60): r = np.random.default_rng(seed); k = np.arange(lo, hi); return base + amp * wavesum(X, [(1 / q ** beta, q, r.uniform(0, 6.28)) for q in k])
def sky(top, mid, low, horizon): y = np.arange(H)[:, None] / horizon; u = np.clip(y, 0, 1); c = np.where((u < .55)[..., None], mixc(top, mid, np.clip(u / .55, 0, 1)), mixc(mid, low, np.clip((u - .55) / .45, 0, 1))); return np.broadcast_to(c, (H, W, 3)).copy()
def stars(c, n, below, seed, level=.75):
    r = np.random.default_rng(seed)
    for _ in range(n): y, x = r.integers(2, below), r.integers(0, W); c[y, x] = np.maximum(c[y, x], np.array((.8, .9, 1)) * r.uniform(.35, 1) * level)
def sea():
    Hz = 92; c = sky((.02, .03, .12), (.03, .07, .24), (.08, .20, .42), Hz); stars(c, 70, 52, 2); yy, xx = np.mgrid[0:H, 0:W]
    r = np.hypot(xx - 236, yy - 40); m = np.clip(23 - r, 0, 1)[..., None]; cr = noise(H, W, 1.3, 4); c = c * (1 - m) + np.stack([.93 + .25 * cr, .95 + .22 * cr, .86 + .2 * cr], -1) * m; c += (np.exp(-np.clip(r - 22, 0, 200) / 9) * .10 * (r > 22))[..., None] * np.array((.5, .7, 1.0))
    q = np.random.default_rng(7); near = np.zeros((H, W, 3)); mask = np.zeros((H, W), bool)
    for y in range(Hz, H):
        d = y - Hz + 2.5; u = (y - Hz) / (H - Hz); k = max(2, int(900 / d)); v = wavesum(X, [(1, max(1, int(k * a)), q.uniform(0, 6.28) + d * b) for a, b in ((.31, .9), (.53, 1.7), (.83, 2.6), (1.0, 3.1), (1.37, .4))]) / 3.2
        c[y] = np.array((.02, .06, .17)) * (1 - u) + np.array((.01, .03, .10)) * u + np.clip(v - .18, 0, 1)[:, None] * np.array((.22, .55, .85)) * (1.15 - .4 * u)
        g = np.exp(-((X - 236) / (13 + 62 * u)) ** 2) * np.clip(v + .25 + .15 * np.sin(X * .9 + y), 0, 1); on = g > .38; near[y][on] = np.array((.95, .95, .80)) * (.6 + .4 * g[on, None]); mask[y] = on
    return c, near, mask
def shade(hgt, y, tex, lit, dark, depth):
    """Light from the left on slopes whose folds run down and spread out."""
    u = np.clip((y - hgt) / depth, 0, 1); xx = (X[None] + 14 * tex + (y - hgt) * .55) % W; s = np.interp(xx.ravel(), X, gaussian_filter1d(np.gradient(hgt), 1.5, mode="wrap")).reshape(xx.shape); l = np.clip(.55 - s * .8 * (1 - .6 * u) + tex * .8, 0, 1) * (1 - .55 * u); return mixc(dark, lit, l)
def hills():
    c = sky((.03, .02, .13), (.12, .07, .30), (.52, .22, .42), 104); stars(c, 48, 48, 3); y = np.arange(H)[:, None]; t = noise(H, W, .9, 8)
    for base, amp, seed, lit, dark, beta in ((74, 20, 11, (.40, .22, .48), (.17, .09, .33), 1.25), (92, 13, 12, (.30, .18, .44), (.10, .07, .26), 1.3), (108, 9, 13, (.18, .15, .36), (.05, .05, .18), 1.5)):
        h = ridge(base, amp, seed, beta, 2); k = y > h; col = shade(h, y, t, lit, dark, 46); c = np.where(k[..., None], col, c)
    near = np.zeros((H, W, 3)); mask = np.zeros((H, W), bool); r = np.random.default_rng(5)
    for base, amp, seed, lit, dark, trees, size in ((138, 9, 21, (.10, .20, .24), (.02, .06, .13), 46, 15), (160, 8, 22, (.05, .12, .13), (.01, .02, .06), 26, 26)):
        h = ridge(base, amp, seed, 1.7, 1)
        for x0 in r.choice(W, trees, False):
            s = size * r.uniform(.6, 1.15); foot = h[x0] + 2
            for dy in range(int(s)):
                w = (dy / s) * s * .27 * (0.62 + .38 * ((dy % 5) / 4)) + .4; xs = np.arange(int(np.floor(x0 - w)), int(np.ceil(x0 + w)) + 1); yy = int(foot - s + dy)
                if 0 <= yy < H: near[yy, xs % W] = np.where((xs < x0)[:, None], np.array(lit) * .95, np.array(dark) * 1.1); mask[yy, xs % W] = True
        k = y > h; near = np.where(k[..., None], shade(h, y, t, lit, dark, 40), near); mask |= k
    return c, near, mask
TVBLUE = (.35, .75, 1.0)
def houses():
    c = sky((.02, .02, .09), (.04, .05, .20), (.17, .15, .34), 112); stars(c, 70, 60, 9); y = np.arange(H)[:, None]; r = np.random.default_rng(31); t = noise(H, W, 1.0, 9)
    h = ridge(98, 9, 14, 1.5, 2); c = np.where((y > h)[..., None], shade(h, y, t, (.12, .12, .28), (.05, .05, .15), 50), c)
    for _ in range(190):                                # the far town: only lights
        x, d = r.integers(0, W), r.uniform(0, 1); yy = int(h[x] + 5 + 34 * d)
        if yy < H: c[yy, x:x + 1 + int(d > .6)] = (np.array((1, .72, .36)), np.array((1, .86, .60)), np.array(TVBLUE))[r.choice(3, p=(.55, .3, .15))] * r.uniform(.45, .95)
    near = np.zeros((H, W, 3)); mask = np.zeros((H, W), bool); tv = np.zeros((H, W), np.uint8)
    def rect(x0, y0, w, hh, col):
        for x in range(int(x0), int(x0 + w)): near[max(0, int(y0)):int(y0 + hh), x % W] = col; mask[max(0, int(y0)):int(y0 + hh), x % W] = True
    for row, (ground, scale, tone) in enumerate(((148, .62, .85), (176, 1.0, 1.0))):
        x = r.integers(0, 20)
        while x < W + (0 if row else -10):
            w, hh, roof = int(r.integers(50, 72) * scale), int(r.integers(30, 40) * scale), int(r.integers(17, 25) * scale)
            if x + w > W + 6: break
            top = ground - hh; wall = np.array(((.13, .11, .24), (.10, .12, .25), (.16, .11, .20))[r.integers(3)]) * tone; rect(x, top, w, hh, wall); rect(x, top, 2, hh, wall * 1.5)
            if r.random() < .8: cx = x + int(w * r.uniform(.6, .8)); rect(cx, top - roof - 3 * scale, 6 * scale, roof, wall * .8); rect(cx - 1, top - roof - 4 * scale, 6 * scale + 2, 2, wall * 1.6)
            ov = int(4 * scale)
            for dy in range(roof):
                u = dy / roof; a, b = x - ov + (w / 2 + ov) * (1 - u) ** 1.0 * .78, x + w + ov - (w / 2 + ov) * (1 - u) * .78; col = np.array((.09, .07, .19)) * tone * (1.35 if dy % 4 == 0 else 1); rect(a, top - roof + dy, b - a, 1, col); rect(a, top - roof + dy, 2, 1, np.array((.30, .30, .52)) * tone)
            if r.random() < .75:                         # an aerial: this is 1988
                ax = x + int(w * .3); rect(ax, top - roof - 13 * scale, 1, 14 * scale, (.24, .25, .42)); [rect(ax - k, top - roof - 13 * scale + 2 * j, 2 * k + 1, 1, (.24, .25, .42)) for j, k in enumerate((5, 4, 3))]
            nw = 2 + (w > 52 * scale and r.random() < .6); which = r.integers(nw); seen = r.random() < .72
            for i in range(nw):
                ww, wh = int(10 * scale), int(12 * scale); wx, wy = x + int((i + .5) * w / nw - ww / 2), top + int(8 * scale); kind = "tv" if i == which and seen else ("warm" if r.random() < .30 else "dark")
                rect(wx - 1, wy - 1, ww + 2, wh + 2, np.array((.27, .26, .42)) * tone); rect(wx, wy, ww, wh, {"tv": TVBLUE, "warm": (1, .70, .34), "dark": (.03, .03, .09)}[kind])
                if kind == "tv":
                    for q in range(wx, wx + ww): tv[wy:wy + wh, q % W] = 1 + (row * 3 + i + x) % 3
                rect(wx + ww // 2, wy, 1, wh, np.array((.16, .15, .28)) * tone)
                for q in (wx + ww // 2,): tv[wy:wy + wh, q % W] = 0
            x += w + int(r.integers(3, 22) * scale) + ov
        if row == 0:
            hh_ = ridge(151, 3, 41, 1.4, 3); k = (y > hh_) & (y < 176); col = shade(hh_, y, t, (.05, .08, .16), (.02, .03, .09), 30); keep = ~mask | (y > 150); near = np.where((k & keep)[..., None], col, near); tv[k & keep] = 0; mask |= k
    return c, near, mask, tv
def half(a, m): return np.concatenate([a[:, :256], a[:, :256]], 1), np.concatenate([m[:, :256], m[:, :256]], 1)
def clouds():
    c = sky((.05, .10, .36), (.30, .30, .62), (1.0, .60, .48), 118); stars(c, 40, 40, 6, .6); y = np.arange(H)[:, None]; t = noise(H, W, 1.35, 15); t2 = noise(H, W, 1.0, 16)
    def bank(base, amp, seed, size, lit, mid, dark, tex, twice=False):
        r = np.random.default_rng(seed); h = np.full((H, W), -1.0); yy, xx = np.mgrid[0:H, 0:W]; best = np.full((H, W), 0.0); on = np.zeros((H, W), bool)
        line = ridge(base, amp, seed, 1.5, 1, 12)
        if twice: line = np.tile(line[::2], 2)
        for x0, rad in [(a + 256 * i, b) for a, b in [(r.integers(0, W // (1 + twice)), size * r.uniform(.5, 1.2)) for _ in range(int(900 / size / (1 + twice)))] for i in range(1 + twice)]:
            q = np.random.default_rng(int(x0 % 256 if twice else x0) + seed); rad = rad; y0 = line[x0] + q.uniform(0, 1.0) * size; dx = (xx - x0 + W // 2) % W - W // 2; d = np.hypot(dx, (yy - y0) * 1.15) / rad; k = d < 1; z = np.sqrt(np.clip(1 - d * d, 0, 1)); l = .5 + .5 * (-dx / rad * .45 - (yy - y0) / rad * .85) * .9 + .15 * (z - .5); upd = k & (~on | (y0 + z * rad * .6 > h)); h[upd] = (y0 + z * rad * .6)[upd]; best[upd] = l[upd]; on |= k
        on |= yy > line[None] + size * .9; best = np.where(on, best, 0); l = np.clip(gaussian_filter(best, (1.6, 1.6), mode="wrap") + tex * .38 - np.clip((yy - base) / 90, 0, 1) * .25, 0, 1); col = np.where((l < .5)[..., None], mixc(dark, mid, np.clip(l * 2, 0, 1)), mixc(mid, lit, np.clip(l * 2 - 1, 0, 1))); return on, col
    on, col = bank(104, 9, 51, 16, (1.0, .80, .62), (.72, .44, .56), (.34, .26, .54), t2); c = np.where(on[..., None], col, c); on, col = bank(122, 8, 52, 22, (1.0, .74, .62), (.60, .38, .58), (.27, .22, .50), t); c = np.where(on[..., None], col, c)
    on, col = bank(150, 9, 53, 30, (1.0, .86, .76), (.62, .42, .64), (.20, .18, .46), t[:, np.arange(W) % 256] * .6, True); return c, *half(np.where(on[..., None], col, 0), on)

def lands(P):
    def make():
        out = {}
        for name, f in (("sea", sea), ("hills", hills), ("houses", houses), ("clouds", clouds)):
            far, near, mask, *tv = f(); hue = Light.HUE; ft, nt = (np.clip(a, 0, 1).astype(np.float32) @ hue for a in (far, near)); snap = lambda P_: (near9(P_ @ np.linalg.inv(hue)).reshape(P_.shape) @ hue).astype(np.float32)
            pf = fit([(ft, np.ones((H, W), bool))], 2, seed=3); ft[152:] = ft[151:152] * 0 if name != 'sea' else ft[152:]; fi, fo = ordered(ft, np.ones((H, W), bool), pf, snap); n = 12 if tv else 15
            use = mask & (tv[0] == 0) if tv else mask; pn = fit([(nt, use)], 1, n, seed=4); ni, _ = ordered(nt, use, pn, snap)
            if tv: ni = np.where(tv[0] > 0, 12 + tv[0], ni).astype(np.uint8); pn = np.concatenate([pn, np.tile(np.array(TVBLUE, np.float32) @ hue, (1, 3, 1))], 1)
            out[name] = fi, fo, ni, pf @ np.linalg.inv(hue), pn @ np.linalg.inv(hue)
        return out
    L = cached("lands", make, "make_world.py", "tiles.py")
    for name, (fi, fo, ni, pf, pn) in L.items():
        rows = 9; ts = TileSet(); fm = ts.picture(fi, fo * 3, 0); near = ni[H - rows * 8:]; lost = (ni[:H - rows * 8] > 0).sum(); fn = len(ts.data); nm = ts.picture(near, 1, 1); n = len(ts.data); pal = np.zeros((4, 16), np.uint16)
        pal[0, 1:], pal[3, 1:], pal[1, 1:] = word(near9(pf[0])), word(near9(pf[1])), word(near9(pn[0])); P.data(f"{name}_tiles", ts.bytes()); P.data(f"{name}_far", fm + 385); P.data(f"{name}_near", nm + 385); P.data(f"{name}_pal", pal); P.define(f"{name.upper()}_N", n); print(name, n, "tiles,", fn, "of them far;", lost, "near pixels cut off")
        c = np.zeros((2, 16, 3)); c[0, 1:], c[1, 1:] = near9(pf).reshape(2, 15, 3); im = c[np.kron(fo, np.ones((8, 8), int)), fi]; cn = np.zeros((16, 3)); cn[1:] = near9(pn[0]); im = np.where((ni > 0)[..., None], cn[ni], im); show.append(np.uint8(im * 255))

# ---- sprites: 1-3 grey to white glow, 4-6 the pen, 7-8 red light, 9-12 stars ----------------------------------------------------------------
def sprites(P):
    out = []
    def blob(n, r, levels, soft=1.0):
        y, x = np.mgrid[0:n, 0:n] + .5 - n / 2; b = np.exp(-(np.hypot(x, y) / r) ** 2 * soft); o = np.zeros((n, n), np.uint8)
        for i, (lo, c) in enumerate(levels): o[b > lo] = c
        return o
    def add(name, p):                                   # sprites count their tiles column by column
        P.define("SPR_" + name, len(out)); h, w = p.shape
        for c in range(w // 8):
            for r in range(h // 8): out.append(p[r * 8:r * 8 + 8, c * 8:c * 8 + 8])
    add("DOT", blob(8, 1.6, ((.10, 1), (.35, 2), (.75, 3)))); add("DUST", blob(8, .75, ((.12, 1), (.5, 2)))); add("PEN", blob(16, 4.0, ((.06, 4), (.25, 5), (.62, 6), (.90, 3)))); add("LED", blob(8, 1.9, ((.12, 7), (.55, 8))))
    for i, s in enumerate((1.5, 3.2, 5.4, 7.4)):
        y, x = np.mgrid[0:16, 0:16] + .5 - 8; y, x = np.abs(y), np.abs(x); b = np.maximum(np.clip(1.25 - x, 0, 1) * np.clip(1 - y / s, 0, 1), np.clip(1.25 - y, 0, 1) * np.clip(1 - x / s, 0, 1)); b = np.maximum(b, np.exp(-(np.hypot(x, y) / (.8 + s * .13)) ** 2)); o = np.zeros((16, 16), np.uint8)
        for lo, c in ((.10, 9), (.30, 10), (.55, 11), (.80, 12)): o[b > lo] = c
        add(f"STAR{i}", o)
    y, x = np.mgrid[0:32, 0:32]; r = np.hypot(31.5 - x + .5, 31.5 - y + .5); add("ARC", np.where(np.abs(r - 26.5) < .6, 1, 0).astype(np.uint8)); P.data("sprite_tiles", raw(np.stack(out))); P.define("SPRITE_N", len(out)); print("sprites", len(out))
    n = np.zeros((16, 8, 8), np.uint8)                  # snow on an empty channel: 1-3, few dots
    for i in range(16): k = rng.random((8, 8)); n[i] = np.where(k < .05, 3, np.where(k < .13, 2, np.where(k < .24, 1, 0)))
    n = np.concatenate([n, np.zeros((3, 8, 8), np.uint8)]); n[16, :, 3:5] = 2; n[16, :, 2] = n[16, :, 5] = 1; n[17] = 1; n[18, 3:5] = 3      # and a post for the strings, an even tile, a bright line
    P.data("snow_tiles", raw(n))

# ---- title and credits: five groups of three levels, so that the palette can bring them in one after the other --------------------------------
CARDS = [[("SUM OF SINES", 20, 78, 0, 1.5), ("A MUSIC VIDEO FOR MEGA DRIVE", 7, 112, 1, 1.0)],
         [("MUSIC, SOUNDS, SCORE", 7, 52, 0, 1), ("PICTURES AND PROGRAM", 7, 64, 0, 1), ("CLAUDE", 14, 80, 1, 1.3)],
         [("THE SUBJECT, THE MACHINE", 7, 52, 0, 1), ("AND THE EARS", 7, 64, 0, 1), ("BYRON", 14, 80, 1, 1.3)],
         [("ON THE SHOULDERS OF", 7, 24, 0, 1), ("JOHN CHOWNING", 9, 44, 1, 1.1), ("BRIAN ENO    GÉRARD GRISEY", 9, 62, 2, 1.1), ("JOHN KELLY    CAROL LOCHBAUM    MAX MATHEWS", 7.5, 80, 3, 1.05), ("YUZO KOSHIRO    SEBASTIAN TOMCZAK", 9, 96, 4, 1.1), ("AND EVERYBODY I CAN'T TRACE", 7, 122, 4, 1)],
         [("MADE WITH", 7, 36, 0, 1), ("SGDK BY STÉPHANE DALLONGEVILLE", 8, 56, 1, 1.05), ("EXODUS BY ROGER SANDERS", 8, 74, 2, 1.05), ("FIVE FM VOICES, THREE PSG VOICES,", 7, 104, 3, 1), ("ONE DAC AND ONE LFO", 7, 116, 4, 1)],
         [("1.618 > 1.667", 18, 58, 0, 1.4), ("ABOUT A QUARTER OF A TONE.", 7.5, 98, 1, 1.05), ("THE WHOLE STORY IS THAT WIDE.", 7.5, 112, 2, 1.05)],
         [("FOR WHOEVER IS LISTENING", 9, 74, 0, 1.15), ("DECEMBER 2026", 7, 100, 1, 1), ("START PLAYS IT AGAIN", 7, 150, 4, 1)]]
def text(P):
    pics = []; ts = TileSet(); maps = []
    def card(lines):
        o = np.zeros((176, 320), np.uint8)
        for s, size, y, group, width in lines:
            st, w = strokes(s, size); x0 = (320 - w) / 2; im = ink((176, 320), [p + (x0, y) for p, _ in st], width, .16 if size > 12 else .0); lv = np.where(im > .72, 3, np.where(im > .38, 2, np.where(im > .10, 1, 0))); o = np.where(lv > 0, group * 3 + lv, o)
        return o.astype(np.uint8)
    for c in CARDS: p = card(c); ts2 = TileSet(); m = ts2.picture(p, 1); i = len(maps); maps.append(m); P.data(f"card{i}_tiles", ts2.bytes()); P.data(f"card{i}_map", m); P.define(f"CARD{i}_N", len(ts2.data)); pics.append(p)
    P.define("CARDS", len(CARDS)); P.define("CARD_TABLE", "{" + ",".join(f"{{card{i}_tiles,card{i}_map,CARD{i}_N}}" for i in range(len(CARDS))) + "}")
    # the title in the film writes itself: the group is the place from left to right
    o = np.zeros((176, 320), np.uint8); st, w = strokes("SUM OF SINES", 22, 1.9); x0 = (320 - w) / 2
    for p, lx in st: im = ink((176, 320), [p + (x0, 77)], 1.7, .18); g = int(min(4, 5 * lx / w)); lv = np.where(im > .72, 3, np.where(im > .38, 2, np.where(im > .10, 1, 0))); k = (lv > 0) & (lv > (o - 1) % 3 + 1 - 3 * (o == 0)); o = np.where(k, g * 3 + lv, o)
    ts = TileSet(); m = ts.picture(o.astype(np.uint8), 1); P.data("title_tiles", ts.bytes()); P.data("title_map", m); P.define("TITLE_N", len(ts.data)); pics.insert(0, o); g = np.array([0] + [90, 170, 255] * 5, np.uint8)
    while len(pics) % 4: pics.append(np.zeros_like(pics[0]))
    Image.fromarray(np.vstack([np.hstack([g[p] for p in pics[i:i + 4]]) for i in range(0, len(pics), 4)])).save("build/cards.png"); print("cards", [len(TileSet().data)] and len(CARDS))

def main():
    P = Pack("world")
    for n in (6, 8, 9, 10, 11, 12): P.data(f"halo{n}", raw(cut(halo(n))))
    P.define("HALO_TABLE", "{" + ",".join(f"halo{n}" for n in (6, 8, 9, 10, 11, 12)) + "}"); lands(P); sprites(P); text(P); P.write()
    Q = Pack("tables"); a = np.arange(320) * 2 * np.pi / 256; Q.data("sine", np.round(127 * np.sin(a)).astype(np.int8)); t = np.arange(256) * 2 * np.pi / 256
    Q.data("wave_tab", np.round(np.arange(40)[:, None] * np.sin(t)).astype(np.int8)); Q.data("polar", np.round(np.arange(128)[:, None] * np.sin(t)).astype(np.int8)); Q.write()
    Image.fromarray(np.vstack(show)).resize((1024, 1408), 0).save("build/lands.png")
if __name__ == "__main__": main()
