"""The head. The same one twice: in lines, as the machine; in light, as somebody who listens."""
import numpy as np
from sdf import *

def head(p, mouth=(0.0, 0.0, 0.0), lids=0.0, ears=True):
    """Head units: the skull is about 1 high, the face looks to +z, y is up.
    mouth: (open, wide, round) each about -1..1. lids: 0 closed, 1 open."""
    open_, wide, rnd = mouth
    x = np.abs(p[..., 0]); q = np.stack([x, p[..., 1], p[..., 2]], -1)             # both halves are the same
    jaw = 0.10 * open_
    d = ellipsoid(q, (0, 0.20, -0.10), (0.385, 0.44, 0.47))                        # skull
    d = smin(d, ellipsoid(q, (0, -0.10, 0.03), (0.30, 0.42, 0.335)), 0.14)          # middle of the face
    d = smin(d, ellipsoid(q, (0, -0.40 - jaw, 0.145), (0.135, 0.105, 0.135)), 0.17)      # chin
    d = smin(d, capsule(q, (0.265, -0.13, -0.06), (0.10, -0.40 - jaw, 0.14), 0.075, 0.07), 0.12)   # jaw
    d = smin(d, ellipsoid(q, (0.20, -0.07, 0.215), (0.125, 0.10, 0.08)), 0.14)    # cheekbone
    d = smin(d, capsule(q, (0.04, 0.115, 0.335), (0.215, 0.135, 0.265), 0.036, 0.022), 0.075)      # brow
    d = smax(d, -ellipsoid(q, (0.152, 0.036, 0.42), (0.098, 0.066, 0.110)), 0.060)   # eye socket
    d = smin(d, capsule(q, (0, 0.085, 0.335), (0, -0.105, 0.445), 0.024, 0.036), 0.05)      # bridge of the nose
    d = smin(d, ellipsoid(q, (0, -0.120, 0.432), (0.044, 0.038, 0.046)), 0.035)      # tip
    d = smin(d, ellipsoid(q, (0.048, -0.133, 0.378), (0.030, 0.026, 0.036)), 0.028)      # wings
    d = smax(d, -ellipsoid(q, (0.026, -0.162, 0.408), (0.013, 0.010, 0.020)), 0.012)
    # eyes: a ball behind two lids
    ball = sphere(q, (0.150, 0.034, 0.252), 0.086)
    gap = 0.046 * lids
    shell = sphere(q, (0.150, 0.034, 0.252), 0.095)
    lid = smax(shell, -(np.abs(q[..., 1] - 0.032 - 0.10 * (q[..., 0] - 0.150)) - gap * np.sqrt(np.clip(1 - ((q[..., 0] - 0.150) / 0.086) ** 2, 0, 1))), 0.006) if lids > 0 else shell
    d = smin(d, lid, 0.022); d = np.minimum(d, ball)
    # mouth
    w = 0.098 + 0.026 * wide - 0.040 * rnd; pout = 0.030 * rnd; y0 = -0.262 - 0.45 * jaw
    h = 0.004 + 0.088 * open_ + 0.018 * rnd
    m = smin(ellipsoid(q, (0, -0.255, 0.300), (0.135, 0.085, 0.085)), d, 0.05); d = m
    up = capsule(q, (0.0, y0 + 0.5 * h + 0.018, 0.372 + pout), (w, y0 + 0.10 * h, 0.318 + 0.5 * pout), 0.0215, 0.012)
    lo = capsule(q, (0.0, y0 - 0.5 * h - 0.030, 0.362 + pout), (w * 0.96, y0 - 0.10 * h, 0.314 + 0.5 * pout), 0.030, 0.012)
    d = smin(d, up, 0.018); d = smin(d, lo, 0.020)
    hole = ellipsoid(q, (0, y0, 0.36 + pout), (max(w * 0.92, 0.01), max(h * 0.50, 0.0045), 0.11))
    d = smax(d, -hole, 0.010)
    if ears:
        e = smax(ellipsoid(q, (0.385, 0.02, -0.07), (0.030, 0.105, 0.066)), -ellipsoid(q, (0.425, 0.02, -0.055), (0.030, 0.070, 0.040)), 0.015); d = smin(d, e, 0.03)
    neck = capsule(q, (0, -0.28, -0.10), (0, -0.95, -0.14), 0.185, 0.205)
    d = smin(d, neck, 0.07)
    return d

VOWELS = {"m": (0.0, 0.0, 0.0), "u": (0.16, -0.5, 0.95), "o": (0.52, -0.3, 0.70), "a": (1.0, 0.35, 0.0), "e": (0.42, 0.9, 0.0), "h": (0.20, 0.1, 0.2)}

def material(p, mouth, lids):
    """0 skin, 1 lips, 2 white of the eye, 3 iris, 4 crease of the lids, 5 inside the mouth"""
    open_, wide, rnd = mouth; jaw = 0.10 * open_; x = np.abs(p[:, 0]); y, z = p[:, 1], p[:, 2]; m = np.zeros(len(p), np.uint8)
    w = 0.098 + 0.026 * wide - 0.040 * rnd; y0 = -0.262 - 0.45 * jaw; h = 0.004 + 0.088 * open_ + 0.018 * rnd
    e = np.clip(1 - (x / (w * 1.12)) ** 2, 0, 1)
    m[(np.abs(y - y0) < (0.5 * h + 0.040) * np.sqrt(e)) & (z > 0.27)] = 1
    m[(((x / (w * 0.90)) ** 2 + ((y - y0) / (h * 0.62)) ** 2) < 1) & (z < 0.345 + 0.03 * rnd) & (z > 0) & (h > 0.02)] = 5
    q = np.stack([x, y, z], -1); eye = np.abs(sphere(q, (0.150, 0.034, 0.252), 0.086)) < 0.006
    r = np.hypot(p[:, 0] - np.sign(p[:, 0]) * 0.148, y - 0.034)
    m[eye & (lids > 0)] = 2; m[eye & (lids > 0) & (r < 0.042)] = 3; m[eye & (lids > 0) & (r < 0.017)] = 4
    ly = 0.032 + 0.10 * (x - 0.150) - 0.040 * np.sqrt(np.clip(1 - ((x - 0.150) / 0.092) ** 2, 0, 1)) * (1 if lids == 0 else 0)
    if lids == 0: m[(np.abs(y - ly) < 0.013) & (np.abs(x - 0.150) < 0.090) & (z > 0.2)] = 4
    return m
