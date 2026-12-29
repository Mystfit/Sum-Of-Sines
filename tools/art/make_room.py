"""The room at night, the way into the glass, the visitor at the door and the listener at dawn."""
import sys; sys.path.insert(0, "tools/art")
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image
from pack import *; from room import *; from tiles import *
W, H, N = 320, 176, 17; ZOOMS = 14                      # the last ones are only black

def camera(k):
    u = k / (N - 1); u = u * u * (3 - 2 * u) * 0.75 + 0.25 * u; z = 2.6 * (0.52 / 2.6) ** u; g = (1 - (z - .52) / 2.08)
    return dict(eye=(0.0, 1.22 - 0.17 * g, z), pixel=0.00655 * z / 2.6, centre=(150 + 10 * g, 88))
SHOTS = {**{f"zoom{k}": dict(camera(k), layers=("tv", "moon")) for k in range(N)},
         "door": dict(camera(0), door=True, pose="stand", layers=("tv", "moon", "door")),
         "sit": dict(eye=(0.10, 1.30, 2.2), pixel=0.0046, centre=(120, 86), pose="sit", layers=("tv", "moon", "dawn"))}
def one(n): return n, render(W, H, ss=3, **SHOTS[n])
def everything():
    with ProcessPoolExecutor(9) as e: return dict(e.map(one, SHOTS))

GRADE = dict(moon=v(.45, .95, 1.75) * 2.6, tv=v(.8, 1.05, 1.15) * 5, dawn=v(1.42, .92, .60) * 3.6, door=v(1.0, .95, .9) * 1.6)
def glass(k, shot): c = shot["centre"]; p = shot["pixel"]; return [round(c[0] - .24 / p), round(c[1] - .18 / p), round(.48 / p), round(.36 / p)]

def main():
    R = cached("rooms", everything, "room.py", "sdf.py", "head.py", "make_room.py"); P = Pack("rooms"); sheets = []
    for n, (L, g) in R.items():
        for k in L: L[k] = L[k] * GRADE[k]
    def shots(name, names, lamps, states, weights, fit_on, seed=1):
        use = lambda n: R[n][1] < 0.5
        def work():
            a = Light(lamps, states, 2.2, weights).fit([(R[n][0], use(n)) for n in fit_on], 3, seed); return a, {n: a.convert(R[n][0], use(n)) for n in names}
        a, out = cached("conv_" + name, work, "room.py", "sdf.py", "head.py", "make_room.py", "tiles.py"); most = 0
        for n in names:
            idx, own = out[n]; c = idx.reshape(22, 8, 40, 8).transpose(0, 2, 1, 3).reshape(-1, 8, 8); m = (np.arange(1, 881).reshape(22, 40) | own << 13 | 0x8000).astype(np.uint16); P.data(f"{n}_tiles", (c[..., 0::2] << 4 | c[..., 1::2]).astype(np.uint8).tobytes()); P.data(f"{n}_map", m); most = 880; sheets.append(a.preview(idx, own, states[-1]))
        print(name, "at most", most, "tiles"); return a
    a = shots("night", [f"zoom{k}" for k in range(ZOOMS)], ("tv", "moon"), [dict(tv=.08, moon=1), dict(tv=.45, moon=1), dict(tv=1, moon=1)], (0.7, .8, .8), [f"zoom{k}" for k in (0, 2, 4, 6, 8, 11)])
    P.data("night_pal", np.stack([np.stack([a.words(dict(tv=t / 15, moon=m / 4)) for t in range(16)]) for m in range(5)]))      # [moon 0-4][tv 0-15][3][16]
    d = shots("door", ["door"], ("tv", "moon", "door"), [dict(tv=.15, moon=.9), dict(tv=.1, moon=.9, door=1), dict(tv=.4, moon=.9, door=1)], (.6, 1, .8), ["door"])
    P.data("door_pal", np.stack([np.stack([d.words(dict(tv=t / 15, moon=.9, door=q / 15)) for t in (0, 2, 4, 6)]) for q in range(16)]))      # [door 0-15][tv 0-3][3][16]
    s = shots("sit", ["sit"], ("tv", "moon", "dawn"), [dict(tv=.7, moon=.9), dict(tv=.4, moon=.6, dawn=.35), dict(tv=.25, dawn=1)], (1, .8, 1), ["sit"])
    day = lambda u: dict(moon=.9 * (1 - u ** 1.7), dawn=u ** 1.5)
    P.data("sit_pal", np.stack([np.stack([s.words(dict(tv=t / 15 * (1 - .4 * u / 31), **day(u / 31))) for t in range(0, 16)]) for u in range(32)]))      # [day 0-31][tv 0-15][3][16]
    P.data("zoom_glass", np.array([glass(k, SHOTS[f"zoom{k}"]) for k in range(ZOOMS)], np.int16)); P.define("ZOOMS", ZOOMS); P.define("SIT_GLASS", "{%d,%d,%d,%d}" % tuple(glass(0, SHOTS["sit"])))
    def spot(shot, x, y, z): e = shot["eye"]; f = e[2] / (e[2] - z); c, p = shot["centre"], shot["pixel"]; return [round(c[0] + (e[0] + (x - e[0]) * f) / p), round(c[1] - (e[1] + (y - e[1]) * f - 1.05) / p)]
    P.data("zoom_led", np.array([spot(SHOTS[f"zoom{k}"], .185, .797, .350) for k in range(ZOOMS)], np.int16)); P.define("SIT_LED", "{%d,%d}" % tuple(spot(SHOTS["sit"], .185, .797, .350)))
    w = lambda sh: spot(sh, WIN[0] - WIN[2], WIN[1] + WIN[3], WALLZ) + spot(sh, WIN[0] + WIN[2], WIN[1] - WIN[3], WALLZ); print("window", w(SHOTS["zoom0"]), w(SHOTS["sit"]))
    P.define("ZOOM_TABLE", "{" + ",".join(f"{{zoom{k}_tiles,zoom{k}_map}}" for k in range(ZOOMS)) + "}"); P.write()
    sheets.append(s.preview(*cached("conv_sit", None, "room.py", "sdf.py", "head.py", "make_room.py", "tiles.py")[1]["sit"], dict(tv=.9, moon=.9)))
    J, Q = cached("conv_night", None, "room.py", "sdf.py", "head.py", "make_room.py", "tiles.py")[1]["zoom0"]; Image.fromarray(np.vstack([np.hstack([a.preview(J, Q, dict(tv=t / 15, moon=1)) for t in q]) for q in ((1, 3, 5), (7, 9, 11))])).save("build/night.png")
    I, O = cached("conv_sit", None, "room.py", "sdf.py", "head.py", "make_room.py", "tiles.py")[1]["sit"]; Image.fromarray(np.vstack([np.hstack([s.preview(I, O, dict(tv=t, **day(u / 31))) for u in q]) for t, q in ((.6, (3, 11, 16)), (.3, (21, 26, 31)))])).save("build/dawn.png")
    while len(sheets) % 4: sheets.append(np.zeros_like(sheets[0]))
    Image.fromarray(np.vstack([np.hstack(sheets[i:i + 4]) for i in range(0, len(sheets), 4)])).save("build/rooms.png")
if __name__ == "__main__": main()
