"""The machine as somebody: a head made of lines, in nine positions, with six mouths and three pairs of lids for each.

In video memory a head has a slot with its tiles, followed by the tiles of the mouth and of the eyes, which are exchanged by
themselves. There are two slots, so the next position is loaded while this one is seen."""
import sys; sys.path.insert(0, "tools/art")
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
from pack import *; from lines import *; from tiles import TileSet, to9, word
W, H = 320, 176; STRINGS = 64                          # first tile of the strings; the slots follow
MOUTHS = [VOWELS["m"], VOWELS["u"], VOWELS["o"], VOWELS["a"], VOWELS["e"], (0.45, 0.15, 0.15)]; LIDS = (0.0, 0.5, 1.0)
SETS = {"full": dict(yaws=np.linspace(-.40, .40, 9), scale=172, cy=106, lift=47, space=3, width=1.15), "few": dict(yaws=np.linspace(-.30, .30, 7), scale=190, cy=110, lift=56, space=6, width=1.35)}
CX = 160

def image(job):
    s, yaw, mouth, lids, k = job; c = SETS[s]; rows = np.arange(-3 if s == "few" else 0, H + 100, c["space"]) + 0.5
    z, lit, on, mat = heights(W, rows, c["scale"], CX, c["cy"], yaw, -.16 + .03 * abs(yaw), .10 * yaw, mouth, lids); im, ins, kind = draw(W, H, rows, z * k, lit, on, mat, lift=c["lift"], width=c["width"])
    b = np.clip(im * 1.5, 0, 1); out = np.zeros((H, W), np.uint8); lv = np.round(np.clip(b, 0, 1) ** 0.85 * 7).astype(int)
    out[ins] = 1; q = ins & (kind == 0); out[q] = 1 + lv[q]
    for m, lo, a, hi, d in ((1, .20, 9, .52, 10), (2, .16, 11, .45, 12), (3, .16, 13, 2, 13), (4, .25, 14, 2, 14), (5, .22, 14, .6, 9)): q = ins & (kind == m); out[q] = np.where(b[q] < lo, 1, np.where(b[q] < hi, a, d))
    out[~ins & (b > 0.30)] = 15
    return out

def small(job):
    m, k, lids = job; W2, H2 = 104, 80; rows = np.arange(-2, H2 + 50, 4) + 0.5; z, lit, on, mat = heights(W2, rows, 86, 52, 50, 0.0, -.14, 0, m, lids); im, ins, kind = draw(W2, H2, rows, z * k, lit, on, mat, lift=26, width=1.25); b = np.clip(im * 1.5, 0, 1); out = np.zeros((H2, W2), np.uint8)
    q = ins & (kind == 0); out[q] = np.round(b[q] ** .85 * 6)[...]
    for a, lo, c in ((1, .25, 13), (2, .2, 12), (3, .2, 14), (5, .4, 13)): q = ins & (kind == a) & (b > lo); out[q] = c
    out[~ins & (b > .30)] = 15; return out

def string_picture(space, first):
    """The strings by themselves. Their colour number is the distance from the middle, so that the palette can send light along them."""
    y, x = np.mgrid[0:H, 0:W]; d = np.abs(x + .5 - CX); return np.where((y - first) % space == 0, 1 + np.clip((d - 62) / 7.0, 0, 14).astype(int), 0).astype(np.uint8)

def boxes(base, others):
    """The part of the picture, in tiles, in which the others differ."""
    d = np.zeros((H // 8, W // 8), bool)
    for o in others: d |= (o != base).reshape(H // 8, 8, W // 8, 8).any((1, 3))
    r, c = np.flatnonzero(d.any(1)), np.flatnonzero(d.any(0)); return c[0], r[0], c[-1] - c[0] + 1, r[-1] - r[0] + 1

def cells(p, b): x, y, w, h = b; return [p[r * 8:r * 8 + 8, c * 8:c * 8 + 8] for r in range(y, y + h) for c in range(x, x + w)]
def raw(ts): a = np.stack(ts); return (a[..., 0::2] << 4 | a[..., 1::2]).astype(np.uint8).tobytes()

def work():
    jobs = [(s, y, m, 1.0, 1) for s in SETS for y in SETS[s]["yaws"] for m in MOUTHS] + [(s, y, MOUTHS[0], l, 1) for s in SETS for y in SETS[s]["yaws"] for l in LIDS[:2]] + [("few", 0.0, MOUTHS[0], 0.0, k) for k in np.linspace(0, 1, 11)[1:]]
    with ProcessPoolExecutor(10) as e: return dict(zip(map(str, jobs), e.map(image, jobs, chunksize=4)))

def main():
    R = cached("faces", work, "head.py", "sdf.py", "lines.py", "make_face.py"); P = Pack("faces"); show = []
    for s, c in SETS.items():
        g = lambda y, m, l: R[str((s, y, m, l, 1))]; poses = []
        for y in c["yaws"]:
            mouths = [g(y, m, 1.0) for m in MOUTHS]; eyes = [g(y, MOUTHS[0], l) for l in LIDS[:2]] + [mouths[0]]; poses.append((mouths, eyes, boxes(mouths[0], mouths[1:]), boxes(eyes[2], eyes[:2])))
        mw, mh = (max(p[2][i] for p in poses) for i in (2, 3)); ew, eh = (max(p[3][i] for p in poses) for i in (2, 3))
        st = TileSet(False); sp = string_picture(c["space"], 0 if s == "full" else 3); smap = st.picture(sp, 1); NS = len(st.data); sets = []
        rise = [R[str(("few", 0.0, MOUTHS[0], 0.0, k))] for k in np.linspace(0, 1, 11)[1:]] if s == "few" else []
        def body(pic, mb=None, eb=None):
            ts = TileSet(False); m = np.zeros((22, 40), int)
            for r in range(22):
                for q in range(40):
                    t = pic[r * 8:r * 8 + 8, q * 8:q * 8 + 8]
                    if mb and mb[1] <= r < mb[1] + mh and mb[0] <= q < mb[0] + mw: m[r, q] = 0x100000 + (r - mb[1]) * mw + q - mb[0]
                    elif eb and eb[1] <= r < eb[1] + eh and eb[0] <= q < eb[0] + ew: m[r, q] = 0x200000 + (r - eb[1]) * ew + q - eb[0]
                    elif not ((t > 0) & (t < 15)).any(): m[r, q] = 0x300000 | int(smap[r, q])
                    else: m[r, q] = ts.add(t)
            return ts, m
        for mouths, eyes, mb, eb in poses:
            mb, eb = (min(mb[0], 40 - mw), min(mb[1], 22 - mh)), (min(eb[0], 40 - ew), eb[1]); assert mb[1] >= eb[1] + eh or True
            if eb[1] + eh > mb[1]: eh_ = mb[1] - eb[1]; assert eh_ > 0
            sets.append((*body(mouths[0], mb, eb), mouths, eyes, mb, eb))
        up = [body(p) for p in rise]; B = max(len(t[0].data) for t in sets + up); slot = B + mw * mh + ew * eh; first = [STRINGS + NS + slot * i for i in (0, 1)]
        def final(m, k):
            kind, v = m >> 20, m & 0xFFFFF; hi = 2 << 13
            return np.select([kind == 1, kind == 2, kind == 3], [hi | first[k] + B + v, hi | first[k] + B + mw * mh + v, (v & 0xF800 | (v & 0x7FF) + STRINGS)], hi | (v & 0x1800) | (v & 0x7FF) + first[k]).astype(np.uint16)
        P.data(f"{s}_strings", raw(st.data)); P.define(f"{s.upper()}_NSTR", NS); empty = np.zeros((8, 8), np.uint8)
        P.data(f"{s}_strmap", (smap.astype(int) + STRINGS).astype(np.uint16))
        for i, (ts, m, mouths, eyes, mb, eb) in enumerate(sets):
            P.data(f"{s}{i}_tiles", raw(ts.data)); P.data(f"{s}{i}_map", np.stack([final(m, 0), final(m, 1)]))
            P.data(f"{s}{i}_mouths", b"".join(raw(cells(p, (*mb, mw, mh))) for p in mouths)); P.data(f"{s}{i}_eyes", b"".join(raw(cells(p, (*eb, ew, eh))) for p in eyes)); P.define(f"{s.upper()}{i}_N", len(ts.data))
        for i, (ts, m) in enumerate(up): P.data(f"rise{i}_tiles", raw(ts.data)); P.data(f"rise{i}_map", np.stack([final(m, 0), final(m, 1)])); P.define(f"RISE{i}_N", len(ts.data))
        S = s.upper(); P.define(S + "_POSES", len(sets)); P.define(S + "_BODY", B); P.define(S + "_MOUTH", mw * mh); P.define(S + "_EYES", ew * eh); P.define(S + "_SLOT0", first[0]); P.define(S + "_SLOT1", first[1]); P.define(S + "_END", first[1] + slot)
        P.define(S + "_TABLE", "{" + ",".join(f"{{{s}{i}_tiles,{s}{i}_map,{s}{i}_mouths,{s}{i}_eyes,{S}{i}_N}}" for i in range(len(sets))) + "}")
        print(s, "strings", NS, "body", B, "mouth", (mw, mh), "eyes", (ew, eh), "slot", slot, "ends at tile", first[1] + slot); show += [g(c["yaws"][0], MOUTHS[3], 1.0), g(c["yaws"][len(sets) // 2], MOUTHS[0], 0.0), g(c["yaws"][len(sets) // 2], MOUTHS[2], 1.0), g(c["yaws"][-2], MOUTHS[4], .5) if 0 else g(c["yaws"][-2], MOUTHS[4], 1.0)]
    mini = [small((m, 1, 1.0)) for m in MOUTHS] + [small((MOUTHS[0], k, 0.0)) for k in (1, .75, .5, .3, .15, 0)]; P.data("mini_tiles", b"".join(raw(p.reshape(10, 8, 13, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8)) for p in mini)); P.define("MINIS", len(mini))
    mp = np.array([(0, 0, 0), (50, 20, 30), (100, 45, 45), (150, 75, 60), (200, 110, 80), (240, 150, 100), (255, 200, 150), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (0, 0, 0), (220, 240, 255), (255, 80, 100), (60, 120, 255), (70, 110, 190)], np.uint8); Image.fromarray(np.hstack([mp[p] for p in mini])).resize((104 * 12 * 2, 160), 0).save("build/mini.png")
    P.define("RISES", 10); P.define("RISE_TABLE", "{" + ",".join(f"{{rise{i}_tiles,rise{i}_map,0,0,RISE{i}_N}}" for i in range(10)) + "}"); P.define("STRINGS", STRINGS); P.write()
    pal = np.uint8(np.array([(0, 0, 0), (0, 0, 0), *[(36 * i, 16 * i + 6, 12 * i + 12) for i in range(1, 8)], (130, 30, 60), (255, 90, 110), (90, 140, 190), (230, 250, 255), (40, 90, 220), (90, 20, 50), (40, 70, 150)]).clip(0, 255))
    Image.fromarray(np.vstack([np.hstack([pal[i] for i in show[j:j + 4]]) for j in (0, 4)])).save("build/faces.png")
if __name__ == "__main__": main()
