"""Pictures into Mega Drive tiles: 8 x 8 pixels of 4 bits, and palettes of 15 colours in which every channel has 8 steps."""
import numpy as np

def to9(c): return np.clip(np.round(np.asarray(c) * 7), 0, 7)            # 0..1 as it should look -> steps
def word(c): r, g, b = (to9(c)[..., i].astype(int) for i in range(3)); return b << 9 | g << 5 | r << 1
ALL = np.stack(np.meshgrid(*[np.arange(8)] * 3, indexing="ij"), -1).reshape(-1, 3) / 7
def near9(c, hue=np.array([[.30, .59, .11], [1.0, -.84, -.16], [-.30, -.60, .90]]).T):
    """The console's colour that looks most alike. A wrong hue is worse than a wrong brightness, above all in the dark."""
    c = np.clip(np.asarray(c, np.float64), 0, 1).reshape(-1, 3); d = ((c[:, None] @ hue - (ALL @ hue)[None]) ** 2).sum(-1)
    for i, j in ((2, 1), (1, 0), (2, 0)):               # what is bluer than green stays so: in the dark one step too many of the wrong channel turns a blue wall green
        for p, q in ((i, j), (j, i)): d += .08 * (c[:, p] > c[:, q] * 1.12 + .01)[:, None] * (ALL[:, p] < ALL[:, q] + (.01 if q == 1 else 0))[None]
    return ALL[d.argmin(1)]
def look(linear, gamma=2.0): return np.clip(linear, 0, 1) ** (1 / gamma)

def kmeans(x, w, k, seed=0, rounds=18):
    rng = np.random.default_rng(seed); x = x.astype(np.float32)
    if len(x) <= k: return np.concatenate([x, np.zeros((k - len(x), x.shape[1]), np.float32)])
    c = x[[rng.choice(len(x), p=w / w.sum())]]
    for _ in range(k - 1):
        d = ((x[:, None] - c[None]) ** 2).sum(-1).min(1) * w; c = np.concatenate([c, x[[rng.choice(len(x), p=d / d.sum())]]]) if d.sum() > 0 else np.concatenate([c, c[:1]])
    for _ in range(rounds):
        a = ((x[:, None] - c[None]) ** 2).sum(-1).argmin(1)
        for j in range(k):
            m = a == j
            if m.any(): c[j] = np.average(x[m], axis=0, weights=w[m])
    return c

def fit(frames, npal, colours=15, seed=0, rounds=5):
    """Palettes for a set of pictures. frames: list of (features (H, W, F), used (H, W)). Every 8 x 8 tile gets the palette that suits it best."""
    T, M = [], []
    for f, use in frames:
        H, W, F = f.shape; T.append(f.reshape(H // 8, 8, W // 8, 8, F).transpose(0, 2, 1, 3, 4).reshape(-1, 64, F)); M.append(use.reshape(H // 8, 8, W // 8, 8).transpose(0, 2, 1, 3).reshape(-1, 64))
    T, M = np.concatenate(T), np.concatenate(M); keep = M.any(1); T, M = T[keep], M[keep]; rng = np.random.default_rng(seed)
    if len(T) > 2500: i = rng.choice(len(T), 2500, False); T, M = T[i], M[i]
    mean = (T * M[..., None]).sum(1) / np.maximum(M.sum(1), 1)[:, None]; cent = kmeans(mean, np.ones(len(mean)), npal, seed); own = ((mean[:, None] - cent[None]) ** 2).sum(-1).argmin(1); P = None
    for r in range(rounds):
        P = np.stack([kmeans(*sample(T[own == j], M[own == j], rng), colours, seed + j) if (own == j).any() else np.zeros((colours, T.shape[2]), np.float32) for j in range(npal)])
        e = np.stack([(((T[:, :, None] - P[j][None, None]) ** 2).sum(-1).min(2) * M).sum(1) for j in range(npal)], 1); new = e.argmin(1)
        if (new == own).all(): break
        own = new
    return P

def sample(t, m, rng, n=5000):
    x = t[m]; x = x[rng.choice(len(x), min(n, len(x)), False)]; q, count = np.unique(np.round(x, 3), axis=0, return_counts=True); return q, count.astype(np.float64) ** 0.75

def dither(f, use, P, strength=0.85, snap=None):
    """Index picture (0 where not used) and the palette of every tile. The error of a pixel is handed to its neighbours."""
    H, W, F = f.shape; S = P if snap is None else snap(P); tile = lambda a: a.reshape(H // 8, 8, W // 8, 8, -1).transpose(0, 2, 1, 3, 4).reshape(H // 8, W // 8, 64, -1)
    t = tile(f); u = tile(use[..., None])[..., 0]
    e = np.stack([(((t[:, :, :, None] - S[j][None, None, None]) ** 2).sum(-1).min(3) * u).sum(2) for j in range(len(P))], -1); own = e.argmin(-1)
    x = f.astype(np.float32).copy(); out = np.zeros((H, W), np.uint8); k = np.array([7, 3, 5, 1], np.float32) / 16 * strength
    for y in range(H):
        order = range(W) if y % 2 == 0 else range(W - 1, -1, -1); s = 1 if y % 2 == 0 else -1
        for c in order:
            if not use[y, c]: continue
            pal = S[own[y >> 3, c >> 3]]; want = x[y, c]; i = ((pal - want) ** 2).sum(1).argmin(); out[y, c] = i + 1; err = np.clip(want - pal[i], -0.12, 0.12)
            if 0 <= c + s < W: x[y, c + s] += err * k[0]
            if y + 1 < H:
                if 0 <= c - s < W: x[y + 1, c - s] += err * k[1]
                x[y + 1, c] += err * k[2]
                if 0 <= c + s < W: x[y + 1, c + s] += err * k[3]
    return out, own

ROUGH = 0.22
BAYER = np.array([[0, 32, 8, 40, 2, 34, 10, 42], [48, 16, 56, 24, 50, 18, 58, 26], [12, 44, 4, 36, 14, 46, 6, 38], [60, 28, 52, 20, 62, 30, 54, 22], [3, 35, 11, 43, 1, 33, 9, 41], [51, 19, 59, 27, 49, 17, 57, 25], [15, 47, 7, 39, 13, 45, 5, 37], [63, 31, 55, 23, 61, 29, 53, 21]]) / 64 + 1 / 128
def ordered(f, use, P, snap=None):
    """Like dither, but with a fixed pattern, so that the tiles of an even area are the same tile."""
    H, W, F = f.shape; S = P if snap is None else snap(P); tile = lambda a: a.reshape(H // 8, 8, W // 8, 8, -1).transpose(0, 2, 1, 3, 4).reshape(H // 8, W // 8, 64, -1); t, u = tile(f), tile(use[..., None])[..., 0]
    e = np.stack([(((t[:, :, :, None] - S[j][None, None, None]) ** 2).sum(-1).min(3) * u).sum(2) for j in range(len(P))], -1); own = e.argmin(-1); big = np.kron(own, np.ones((8, 8), int)); out = np.zeros((H, W), np.uint8); th = np.tile(BAYER, (H // 8, W // 8))
    for j in range(len(P)):
        m = (big == j) & use; x = f[m]; A = S[j]
        if not len(x): continue
        best = np.full(len(x), 1e9); pick = np.zeros(len(x), int); q = th[m]
        for a in range(len(A)):
            for b in range(a, len(A)):                 # the pair of colours whose mixture comes closest, and which are not far apart
                d = A[b] - A[a]; l = d @ d; k = np.clip((x - A[a]) @ d / l, 0, 1) if l > 0 else np.zeros(len(x)); k = np.round(k * 8) / 8; err = ((x - A[a] - k[:, None] * d) ** 2).sum(1) + ROUGH * l * k * (1 - k); g = err < best - 1e-9; best[g] = err[g]; pick[g] = np.where(k[g] > q[g], b, a)
        out[m] = pick + 1
    return out, own

class TileSet:
    """Collects tiles; the same tile, also when mirrored, is kept once."""
    def __init__(self, blank=True): self.data, self.known = [], {}; self.add(np.zeros((8, 8), np.uint8)) if blank else None
    def add(self, t):
        for flip, x in ((0, t), (0x800, t[:, ::-1]), (0x1000, t[::-1]), (0x1800, t[::-1, ::-1])):
            i = self.known.get(x.tobytes())
            if i is not None: return i | flip
        self.known[t.tobytes()] = len(self.data); self.data.append(t.copy()); return len(self.data) - 1
    def bytes(self):
        a = np.stack(self.data); return (a[..., 0::2] << 4 | a[..., 1::2]).astype(np.uint8).tobytes()
    def picture(self, idx, pal=0, prio=0):
        R, C = idx.shape[0] // 8, idx.shape[1] // 8; pal = np.broadcast_to(np.asarray(pal), (R, C)); prio = np.broadcast_to(np.asarray(prio), (R, C)); m = np.zeros((R, C), np.uint16)
        for r in range(R):
            for c in range(C): m[r, c] = self.add(idx[r * 8:r * 8 + 8, c * 8:c * 8 + 8]) | int(pal[r, c]) << 13 | int(prio[r, c]) << 15
        return m

class Light:
    """A picture that was rendered once per lamp. States are mixtures of lamps for which it has to look good."""
    def __init__(self, layers, states, gamma=2.0, weights=None):
        self.names, self.states, self.gamma = layers, states, gamma; self.weights = weights or [1] * len(states)
    def mix(self, L, s): return look(sum(L[k] * s.get(k, 0) for k in self.names), self.gamma)
    HUE = np.array([[.30, .59, .11], [.75, -.63, -.12], [-.25, -.50, .75]], np.float32).T       # brightness and two colour differences: a wrong hue is worse than a wrong brightness
    def features(self, L): return np.concatenate([self.mix(L, s) @ self.HUE * w for s, w in zip(self.states, self.weights)], -1).astype(np.float32)
    def fit(self, frames, npal, seed=0):
        """frames: [(layers, used)]. Chooses the palettes, then finds out how much of every lamp each colour holds."""
        F = [(self.features(L), u) for L, u in frames]; self.P = fit(F, npal, seed=seed); n = len(self.names); A = np.zeros((npal, 15, n, 3)); N = np.full((npal, 15), 1e-9); own = []
        for (f, u), (L, _) in zip(F, frames):
            idx, tp = dither(f, u, self.P, 0); big = np.kron(tp, np.ones((8, 8), int))
            for j in range(npal):
                for i in range(15):
                    m = (idx == i + 1) & (big == j)
                    if m.any(): N[j, i] += m.sum(); A[j, i] += np.stack([L[k][m].sum(0) for k in self.names])
        self.A = A / N[..., None, None]; return self
    def colours(self, s): return look(sum(self.A[:, :, i] * s.get(k, 0) for i, k in enumerate(self.names)), self.gamma)      # (npal, 15, 3)
    def snap(self, P): return np.concatenate([near9(self.colours(s)).reshape(-1, 15, 3) @ self.HUE * w for s, w in zip(self.states, self.weights)], -1).astype(np.float32)
    def convert(self, L, used, strength=0.85): return dither(self.features(L), used, self.P, strength, self.snap)
    def words(self, s): w = np.zeros((len(self.P), 16), np.uint16); w[:, 1:] = word(near9(self.colours(s))).reshape(-1, 15); return w
    def preview(self, idx, own, s):
        c = np.zeros((len(self.P), 16, 3)); c[:, 1:] = near9(self.colours(s)).reshape(-1, 15, 3); return np.uint8(c[np.kron(own, np.ones((8, 8), int)), idx] * 255)
