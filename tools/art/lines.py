"""Draws the head as a field of lines, each one a wave that runs over it. Lines in front hide the lines behind them."""
import numpy as np
from sdf import *; from head import head, material, VOWELS

def heights(W, rows, scale, cx, cy, yaw, pitch, roll, mouth, lids, sub=2, back=-0.30):
    """Height of the head over the back plane along each line: array (rows, W*sub), and brightness."""
    xs = (np.arange(W * sub) + .5) / sub; u = (xs - cx) / scale
    U, Y = np.meshgrid(u, -(np.asarray(rows, np.float32) - cy) / scale); R, C = U.shape
    o = np.stack([U, Y, np.full_like(U, 1.5)], -1).reshape(-1, 3).astype(np.float32); keep = np.abs(o[:, 0]) < 0.62
    f = lambda p: head(rot(p, yaw, pitch, roll), mouth, lids)
    z = np.full(len(o), back, np.float32); lit = np.zeros(len(o), np.float32); mat = np.zeros(len(o), np.uint8); ok = np.flatnonzero(keep); d = np.tile(v(0, 0, -1), (len(ok), 1))
    t = march(f, o[ok], d, 1.5 - back, steps=140); h = np.isfinite(t); p = o[ok][h] + d[h] * t[h][:, None]; n = normal(f, p, 3e-3)
    z[ok[h]] = p[:, 2]; key, fill = norm(v(-0.55, 0.55, 0.75)), norm(v(0.9, -0.1, 0.35))
    lit[ok[h]] = 0.16 + 0.80 * np.clip(n @ key, 0, 1) ** 1.2 + 0.32 * np.clip(n @ fill, 0, 1) ** 2
    mat[ok[h]] = material(rot(p, yaw, pitch, roll), mouth, lids)
    return (z - back).reshape(R, C), lit.reshape(R, C), (z > back + 1e-3).reshape(R, C), mat.reshape(R, C)

def draw(W, H, rows, z, lit, on, mat, lift=62, flat=0.30, sub=2, width=1.15, wave=None, ss=3):
    """Returns brightness 0..1 (H, W) and a mask of what the head covers."""
    hh, ww = H * ss, W * sub; im = np.zeros((hh, ww), np.float32); inside = np.zeros((hh, ww), bool); what = np.zeros((hh, ww), np.uint8)
    Y = np.arange(hh)[:, None] / ss
    for j, r in enumerate(rows):                      # from the back (top) to the front (bottom), each hides what is behind it
        y = r - lift * z[j]
        if wave is not None: y = y + wave[j]
        steep = np.abs(np.gradient(y) * sub); w = width * np.sqrt(1 + np.minimum(steep, 6) ** 2) / 2
        b = np.where(on[j], lit[j], flat)
        nxt = rows[j + 1] - lift * z[j + 1] if j + 1 < len(rows) else np.full(ww, 1e9)
        below = Y > y                                  # everything under this line belongs to it, until the next one is drawn
        im[below] = 0; inside = np.where(below, on[j][None], inside)
        a = np.clip(w + 0.5 - np.abs(Y - y), 0, 1); what = np.where(a * b > im, mat[j][None], what); im = np.maximum(im, a * b)
    cells = lambda a: a.reshape(H, ss, W, sub)
    kinds = np.stack([(cells(np.where(what == k, im, 0))).sum((1, 3)) for k in range(6)]).argmax(0)
    return cells(im).mean((1, 3)), cells(inside).mean((1, 3)) > 0.5, kinds
