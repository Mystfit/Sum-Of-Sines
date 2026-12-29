"""A small ray marcher in numpy, for the pictures that are rendered beforehand. Distances are in metres or head units."""
import numpy as np

def v(*a): return np.array(a, np.float32)
def norm(a): return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-9)
def length(a): return np.sqrt((a * a).sum(-1))
def smin(a, b, k): h = np.clip(0.5 + 0.5 * (b - a) / k, 0, 1); return b * (1 - h) + a * h - k * h * (1 - h)
def smax(a, b, k): return -smin(-a, -b, k)
def sphere(p, c, r): return length(p - v(*c)) - r
def ellipsoid(p, c, r):
    q = (p - v(*c)); r = v(*r); k0 = length(q / r); k1 = length(q / (r * r)); return k0 * (k0 - 1) / np.maximum(k1, 1e-6)
def box(p, c, b, r=0.0):
    q = np.abs(p - v(*c)) - (v(*b) - r); return length(np.maximum(q, 0)) + np.minimum(q.max(-1), 0) - r
def capsule(p, a, b, ra, rb=None):
    a, b = v(*a), v(*b); rb = ra if rb is None else rb; pa, ba = p - a, b - a
    h = np.clip((pa @ ba) / (ba @ ba), 0, 1); return length(pa - h[..., None] * ba) - (ra + (rb - ra) * h)
def cylinder_y(p, c, r, h):
    q = p - v(*c); d = np.stack([np.hypot(q[..., 0], q[..., 2]) - r, np.abs(q[..., 1]) - h], -1); return np.minimum(d.max(-1), 0) + length(np.maximum(d, 0))
def rot(p, yaw=0.0, pitch=0.0, roll=0.0):
    """Turns the space, so the object turns the other way."""
    cy, sy, cp, sp, cr, sr = np.cos(yaw), np.sin(yaw), np.cos(pitch), np.sin(pitch), np.cos(roll), np.sin(roll)
    Y = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]); P = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]]); R = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return p @ (Y @ P @ R).astype(np.float32)

def march(f, o, d, far=10.0, steps=110, eps=7e-4, slow=0.9):
    """Distance along each ray, inf where nothing is hit."""
    t = np.zeros(len(d), np.float32); live = np.arange(len(d)); hit = np.zeros(len(d), bool)
    for _ in range(steps):
        if not len(live): break
        dist = f((o if o.ndim == 1 else o[live]) + d[live] * t[live, None]); done = dist < eps * (1 + t[live]); hit[live[done]] = True
        t[live] += np.where(done, 0, dist * slow); live = live[~done & (t[live] < far)]
    return np.where(hit, t, np.inf)

def normal(f, p, e=1.2e-3):
    n = np.zeros_like(p)
    for k in ((1, -1, -1), (-1, -1, 1), (-1, 1, -1), (1, 1, 1)): n += v(*k) * f(p + v(*k) * e)[:, None]
    return norm(n)

def shadow(f, p, l, far, k=14.0, steps=36, start=0.012):
    """1 lit, 0 dark; k says how sharp. l: unit directions, far: distance to the light."""
    r = np.ones(len(p), np.float32); t = np.full(len(p), start, np.float32); far = np.broadcast_to(far, r.shape)
    for _ in range(steps):
        go = (r > 0.01) & (t < far)
        if not go.any(): break
        h = f(p[go] + l[go] * t[go, None]); r[go] = np.minimum(r[go], np.clip(k * h / t[go], 0, 1)); t[go] += np.clip(h, 0.012, 0.25)
    return r

def occlusion(f, p, n, step=0.05):
    o = np.zeros(len(p), np.float32)
    for i in range(1, 5): h = step * i; o += (h - f(p + n * h)) / 2 ** i
    return np.clip(1 - 1.6 * o / step / 1.6, 0, 1)
