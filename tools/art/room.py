"""The room: a desk, a television, a console, a window, a door, a chair, and later somebody.

It is rendered once for every light. The palettes are then chosen for all lights together, so on the console the colours can be mixed anew in
every frame: colour = tv * TV light + dawn * daylight + ... That way the tone on the television really lights the room."""
import numpy as np
from sdf import *
from head import head

SCREEN = (0.24, 0.18)                                   # half the size of the glass, around (0, 1.05, 0)
WALL, FLOOR, WOOD, PLASTIC, BLACK, GLASS, SKY, FRAME, HALL, DOOR, CHAIR, CLOTH, HAIR, SKIN, LED, WHITE, RUG, PAPER, METAL = range(19)
ALBEDO = np.array([(.50, .50, .56), (.30, .22, .17), (.42, .25, .14), (.17, .165, .18), (.045, .045, .055), (0, 0, 0), (0, 0, 0), (.62, .60, .58), (0, 0, 0), (.45, .33, .24),
                   (.20, .10, .11), (.20, .24, .36), (.085, .055, .045), (.62, .40, .31), (0, 0, 0), (.75, .74, .70), (.34, .12, .13), (.55, .45, .30), (.35, .35, .38)], np.float32)
WIN = (0.92, 1.62, 0.27, 0.36)                          # window: centre x, y, half width, half height, in the back wall
DOORWAY = (-0.98, 0.98, 0.27, 1.0)
WALLZ = -0.55

def person(p, pose):
    """[(distance, material)] of the listener, seated with the back to us, or standing in the door."""
    if pose == "sit":
        c = v(0.36, 1.02, 0.86); q = (p - c) / 0.215; q = rot(q * v(-1, 1, -1), 0.34, 0.10, 0.05)
        h = head(q, ears=True) * 0.215
        hair = np.minimum(ellipsoid(q, (0, 0.17, -0.15), (0.45, 0.49, 0.50)), smin(ellipsoid(q, (0, -0.22, -0.30), (0.33, 0.36, 0.23)), ellipsoid(q, (0.10, 0.60, -0.28), (0.20, 0.12, 0.2)), 0.1)); hair = smin(hair, ellipsoid(q, (0, -0.1, -0.27), (0.40, 0.35, 0.28)), 0.15)
        hair = smax(hair, q[..., 2] - 0.18 - 0.35 * np.clip(q[..., 1] - 0.25, 0, 1), 0.05); hair = hair + 0.010 * np.sin(38 * q[..., 0] + 7 * np.sin(5 * q[..., 1])) * np.sin(9 * q[..., 1])
        b = capsule(p, (0.36, 0.42, 0.93), (0.37, 0.70, 0.92), 0.155, 0.150); b = smin(b, capsule(p, (0.19, 0.765, 0.92), (0.55, 0.745, 0.92), 0.075), 0.09)
        b = smin(b, capsule(p, (0.18, 0.76, 0.92), (0.07, 0.52, 0.80), 0.062, 0.05), 0.04); b = smin(b, capsule(p, (0.56, 0.74, 0.92), (0.66, 0.50, 0.80), 0.062, 0.05), 0.04)
        b = smin(b, capsule(p, (0.36, 0.82, 0.92), (0.36, 0.88, 0.90), 0.062, 0.058), 0.05)
        return [(h, SKIN), (hair * 0.215 * 0.9, HAIR), (b + 0.002 * np.sin(60 * p[..., 1] + 9 * p[..., 0]), CLOTH)]
    x, z = -0.96, -0.50                                 # in the door, a hand on the frame
    h = ellipsoid(p, (x, 1.56, z), (0.075, 0.105, 0.095)); hair = smin(ellipsoid(p, (x, 1.60, z - 0.015), (0.09, 0.095, 0.105)), ellipsoid(p, (x, 1.50, z - 0.05), (0.075, 0.09, 0.05)), 0.03)
    b = capsule(p, (x, 0.95, z), (x, 1.28, z), 0.115, 0.125); b = smin(b, capsule(p, (x - 0.14, 1.33, z), (x + 0.14, 1.33, z), 0.055), 0.07); b = smin(b, capsule(p, (x, 1.35, z), (x, 1.46, z), 0.045), 0.03)
    b = smin(b, capsule(p, (x + 0.15, 1.32, z), (x + 0.235, 1.10, z + 0.04), 0.042, 0.034), 0.03); b = smin(b, capsule(p, (x + 0.235, 1.10, z + 0.04), (x + 0.245, 1.30, z + 0.10), 0.034, 0.028), 0.02)
    b = smin(b, capsule(p, (x - 0.15, 1.32, z), (x - 0.18, 0.98, z + 0.02), 0.042, 0.03), 0.03)
    legs = np.minimum(capsule(p, (x - 0.06, 0.92, z), (x - 0.075, 0.08, z), 0.075, 0.05), capsule(p, (x + 0.06, 0.92, z), (x + 0.08, 0.08, z + 0.03), 0.075, 0.05))
    return [(h, SKIN), (hair, HAIR), (smin(b, legs, 0.04), CLOTH)]

def scene(p, pose=None, door=False, chair=True, want=False):
    x, y, z = p[..., 0], p[..., 1], p[..., 2]; parts = []
    add = lambda d, m: parts.append((d, m))
    wall = z - WALLZ
    wall = np.maximum(wall, -box(p, (WIN[0], WIN[1], WALLZ), (WIN[2], WIN[3], 9)))
    if door: wall = np.maximum(wall, -box(p, (DOORWAY[0], DOORWAY[1], WALLZ), (DOORWAY[2], DOORWAY[3], 9)))
    wall = np.maximum(wall, -(z - WALLZ + 0.10))                 # the wall is 10 cm thick, behind it is outside
    add(np.minimum(wall, 1.65 - x), WALL); add(y, FLOOR); add(2.62 - y, WALL)
    add(cylinder_y(p, (0.1, 0.004, 1.0), 0.95, 0.010) - 0.004, RUG)
    # window: frame, bars, sill; the sky is a plane behind it
    fr = np.maximum(box(p, (WIN[0], WIN[1], WALLZ + 0.012), (WIN[2] + 0.045, WIN[3] + 0.045, 0.022), 0.008), -box(p, (WIN[0], WIN[1], WALLZ), (WIN[2], WIN[3], 0.2)))
    bars = np.minimum(box(p, (WIN[0], WIN[1], WALLZ), (0.010, WIN[3], 0.012)), box(p, (WIN[0], WIN[1] + 0.06, WALLZ), (WIN[2], 0.010, 0.012)))
    add(np.minimum(np.minimum(fr, bars), box(p, (WIN[0], WIN[1] - WIN[3] - 0.05, WALLZ + 0.05), (WIN[2] + 0.08, 0.014, 0.06), 0.006)), FRAME)
    add(np.maximum(z + 0.95, 0.25 - x), SKY)
    add(box(p, (WIN[0] - 0.05, WIN[1] - WIN[3] + 0.028, WALLZ + 0.05), (0.045, 0.045, 0.03), 0.015), RUG)      # a pot on the sill
    leaf = np.minimum(capsule(p, (0.87, 1.33, -0.50), (0.80, 1.47, -0.48), 0.012, 0.004), np.minimum(capsule(p, (0.87, 1.33, -0.50), (0.89, 1.50, -0.49), 0.014, 0.004), capsule(p, (0.87, 1.33, -0.50), (0.95, 1.43, -0.47), 0.012, 0.004))); add(leaf, PLASTIC)
    # door
    D = DOORWAY
    frame = np.maximum(box(p, (D[0], D[1], WALLZ + 0.01), (D[2] + 0.05, D[3] + 0.05, 0.022), 0.006), -box(p, (D[0], D[1] - 0.05, WALLZ), (D[2], D[3] + 0.05, 0.3))); add(frame, FRAME)
    if door:
        hinge = v(D[0] - D[2], 0, WALLZ); q = p - hinge; a = 1.25; q = np.stack([q[..., 0] * np.cos(a) + q[..., 2] * -np.sin(a), q[..., 1], q[..., 0] * np.sin(a) + q[..., 2] * np.cos(a)], -1)
        add(box(q, (D[2], D[1], 0), (D[2], D[3] - 0.01, 0.018), 0.004), DOOR)
    else:
        leafd = box(p, (D[0], D[1], WALLZ - 0.02), (D[2], D[3], 0.022)); pan = np.minimum(box(p, (D[0], 1.42, WALLZ), (0.17, 0.34, 0.012)), box(p, (D[0], 0.52, WALLZ), (0.17, 0.32, 0.012))); add(np.maximum(leafd, -pan), DOOR)
        add(sphere(p, (D[0] + 0.215, 0.98, WALLZ + 0.05), 0.026), METAL)
    # desk
    desk = box(p, (0.13, 0.72, 0.02), (0.80, 0.020, 0.40), 0.008)
    for sx in (-0.62, 0.88):
        for sz in (-0.33, 0.37): desk = np.minimum(desk, box(p, (sx, 0.35, sz), (0.028, 0.36, 0.028), 0.006))
    desk = np.minimum(desk, box(p, (0.62, 0.60, 0.02), (0.24, 0.10, 0.36), 0.006)); add(desk, WOOD)
    # television
    tv = box(p, (0, 1.045, -0.20), (0.325, 0.265, 0.215), 0.035); tv = smin(tv, box(p, (0, 1.045, -0.36), (0.24, 0.2, 0.16), 0.05), 0.05)
    face = box(p, (0, 1.05, 0.02), (SCREEN[0] + 0.006, SCREEN[1] + 0.006, 0.035), 0.028); tv = smax(tv, -face, 0.012)
    tv = np.maximum(tv, -np.maximum(box(p, (0.0, 0.812, 0.015), (0.27, 0.010, 0.006)), np.abs((x * 60) % 1 - 0.5) / 60 - 0.004)); add(tv, PLASTIC)
    add(box(p, (0, 1.05, -0.016), (SCREEN[0] + 0.004, SCREEN[1] + 0.004, 0.012), 0.012), GLASS)
    add(np.minimum(capsule(p, (0.06, 1.31, -0.25), (0.26, 1.60, -0.28), 0.0045), capsule(p, (0.02, 1.31, -0.25), (-0.15, 1.62, -0.28), 0.0045)), METAL)       # aerial
    # the console: a black slab with a round lid and a red light
    c = box(p, (0.10, 0.765, 0.27), (0.145, 0.022, 0.105), 0.012); c = np.minimum(c, box(p, (0.10, 0.782, 0.235), (0.125, 0.012, 0.060), 0.010))
    ring = np.abs(cylinder_y(p, (0.075, 0.795, 0.245), 0.050, 0.004)) - 0.004; c = np.minimum(c, ring); add(c, BLACK)
    add(box(p, (0.075, 0.835, 0.225), (0.052, 0.038, 0.010), 0.004), BLACK); add(box(p, (0.075, 0.842, 0.2362), (0.042, 0.022, 0.001)), PAPER)      # cartridge with its label
    add(sphere(p, (0.185, 0.792, 0.350), 0.0075), LED)
    pad = smin(ellipsoid(p, (-0.21, 0.752, 0.30), (0.055, 0.016, 0.038)), ellipsoid(p, (-0.13, 0.752, 0.29), (0.055, 0.016, 0.038)), 0.02); add(pad, BLACK)
    wire = np.minimum(capsule(p, (-0.17, 0.745, 0.255), (-0.10, 0.745, 0.16), 0.004), capsule(p, (-0.10, 0.745, 0.16), (0.0, 0.745, 0.20), 0.004)); add(wire, BLACK)
    # things
    add(np.minimum(box(p, (0.62, 0.757, 0.0), (0.10, 0.013, 0.14), 0.004), box(p, (0.61, 0.783, 0.01), (0.095, 0.011, 0.13), 0.004)), PAPER); add(box(p, (0.625, 0.806, 0.0), (0.085, 0.011, 0.12), 0.004), CLOTH)
    mug = np.maximum(cylinder_y(p, (-0.44, 0.79, 0.22), 0.040, 0.048) - 0.003, -cylinder_y(p, (-0.44, 0.82, 0.22), 0.034, 0.05)); add(mug, WHITE)
    q = p - v(-0.485, 0.79, 0.23); add(np.hypot(np.hypot(q[..., 0], q[..., 1]) - 0.026, q[..., 2]) - 0.006, WHITE)
    add(np.minimum(box(p, (0.42, 1.36, WALLZ), (0.115, 0.16, 0.006)), box(p, (-0.44, 1.52, WALLZ), (0.13, 0.095, 0.006))), PAPER)          # posters
    if chair:
        cx, cz = (0.36, 1.06) if pose == "sit" else (0.52, 0.86); t = 0.0 if pose == "sit" else 0.5
        q = p - v(cx, 0, cz); q = np.stack([q[..., 0] * np.cos(t) - q[..., 2] * np.sin(t), q[..., 1], q[..., 0] * np.sin(t) + q[..., 2] * np.cos(t)], -1)
        ch = box(q, (0, 0.44, -0.14), (0.20, 0.025, 0.20), 0.02); back = box(q, (0, 0.70, 0.08), (0.185, 0.115, 0.018), 0.018); ch = np.minimum(ch, back)
        for a, b in (((-.16, .44, .07), (-.16, .62, .085)), ((.16, .44, .07), (.16, .62, .085)), ((-.17, .42, .03), (-.19, 0, .06)), ((.17, .42, .03), (.19, 0, .06)), ((-.17, .42, -.3), (-.18, 0, -.32)), ((.17, .42, -.3), (.18, 0, -.32))): ch = np.minimum(ch, capsule(q, a, b, 0.013))
        add(ch, CHAIR)
    if pose: parts.extend(person(p, pose))
    if door: add(np.maximum(z + 1.35, x + 0.2), HALL)
    if want:
        d = np.stack([a for a, _ in parts]); k = d.argmin(0); return np.array([m for _, m in parts])[k]
    d = parts[0][0]
    for a, _ in parts[1:]: d = np.minimum(d, a)
    return d

LIGHTS = ("tv", "moon", "dawn", "door", "led")
def night_sky(x, y): u = np.clip((y - 1.1) / 1.0, 0, 1)[..., None]; return (1 - u) * v(.040, .050, .095) + u * v(.010, .014, .045)
def dawn_sky(x, y):
    u = np.clip((y - 1.22) / 0.85, 0, 1)[..., None]; c = (1 - u) ** 2 * v(1.0, .66, .30) + 2 * u * (1 - u) * v(.98, .56, .47) + u * u * v(.40, .52, .82); return c * 0.36

def render(W, H, eye, pixel, centre=(0, 1.05), ss=3, seed=1, layers=LIGHTS, **kw):
    """A camera that looks straight at the wall, so that the glass stays a rectangle. pixel: metres per pixel in the plane of the glass (z = 0).
    centre: the pixel at which the middle of the glass appears. Returns {light: (H, W, 3)}, and the share of glass in every pixel."""
    f = lambda p: scene(p, **kw); eye = v(*eye); w, h = W * ss, H * ss; rng = np.random.default_rng(seed)
    xs, ys = np.meshgrid((np.arange(w) + .5) / ss, (np.arange(h) + .5) / ss)
    tgt = np.stack([(xs - centre[0]) * pixel, 1.05 - (ys - centre[1]) * pixel, np.zeros_like(xs)], -1).reshape(-1, 3).astype(np.float32); d = norm(tgt - eye)
    t = march(f, eye, d, 7, 170, 4e-4, 0.85); t = np.where(np.isfinite(t), t, 6.0); p = eye + d * t[:, None]; m = scene(p, want=True, **kw); n = normal(f, p, 8e-4)
    a = ALBEDO[m].copy(); g = np.isin(m, (WOOD, DOOR)); a[g] *= (0.86 + 0.14 * np.sin(p[g, 2] * 90 + 5 * np.sin(p[g, 0] * 6) + p[g, 1] * 30))[:, None]
    g = m == PAPER; a[g] *= np.where((np.sin(p[g, 1] * 60) * np.sin(p[g, 0] * 45) > 0.1)[:, None], v(.5, .7, 1.1), v(1.1, .8, .6)); g = m == RUG; a[g] *= (0.8 + 0.3 * (np.sin(np.hypot(p[g, 0] - .1, p[g, 2] - 1) * 45) > 0))[:, None]
    ao = occlusion(f, p, n, 0.06)[:, None]; q = p + n * 0.004; out = {}; view = -d
    def lamp(points, colour, k, normal_=None, gloss=0.25, softness=14):
        s = np.zeros((len(p), 3), np.float32)
        for c in points:
            l = v(*c) - q; r = length(l); l = l / r[:, None]; cos = np.clip((n * l).sum(-1), 0, 1); e = cos / np.maximum(r, 0.12) ** 2
            if normal_ is not None: e = e * np.clip(-(l @ v(*normal_)), 0, 1) ** 1.2
            go = e > 1e-4; e[go] *= shadow(f, q[go], l[go], r[go] - 0.03, softness)
            sp = np.clip((n * norm(l + view)).sum(-1), 0, 1) ** 36 * gloss * (e > 1e-4) * np.isin(m, (PLASTIC, BLACK, WOOD, METAL, GLASS, HAIR, WHITE))
            s += (a * e[:, None] + (sp * e / np.maximum(cos, .15))[:, None] * 0.5) * v(*colour)
        return s * k / len(points)
    blank = lambda: np.zeros((len(p), 3), np.float32); sky, led, hall = m == SKY, m == LED, m == HALL
    if "tv" in layers:
        c = lamp([(x, y, 0.05) for x in (-.15, 0, .15) for y in (.96, 1.14)], (.62, .82, 1.0), 0.95, (0, 0, 1)) + a * ao * v(.62, .82, 1.0) * 0.045; out["tv"] = c
    if "moon" in layers:
        c = lamp([(1.7, 2.6, -1.6)], (.42, .55, 1.0), 1.7, softness=30) + a * (0.030 + 0.020 * np.clip(n[:, 1:2], 0, 1)) * ao * v(.45, .6, 1.0) * 1.5; c[sky] = night_sky(p[sky, 0], p[sky, 1]); c[hall] = 0; out["moon"] = c
    if "dawn" in layers:
        c = lamp([(2.35, 2.05, -2.6)], (1.0, .66, .34), 9.0, softness=50) + lamp([(.80, 1.8, -.45), (1.0, 1.45, -.45)], (1.0, .78, .66), 0.42, (0, 0, 1), softness=8) + a * ao * v(1.0, .82, .78) * 0.17; c[sky] = dawn_sky(p[sky, 0], p[sky, 1]); c[hall] = 0; out["dawn"] = c
    if "door" in layers:
        if kw.get("door"): c = lamp([(-.98, 1.9, -1.15), (-.98, 1.3, -1.2), (-.90, .7, -1.2)], (1.0, .72, .40), 1.25, softness=12) + a * ao * v(1, .75, .45) * 0.018; c[hall] = v(1.0, .80, .50); c[sky] = 0
        else: c = blank()
        out["door"] = c
    if "led" in layers: c = lamp([(.19, .80, .375)], (1.0, .10, .05), 0.0035); c[led] = v(1.0, .12, .08); c[sky | hall] = 0; out["led"] = c
    glass = (m == GLASS).astype(np.float32)
    small = lambda c: np.minimum(c, 1.6).reshape(h, w, -1).reshape(H, ss, W, ss, -1).mean((1, 3))
    return {k: small(c * (1 - glass)[:, None]) for k, c in out.items()}, small(glass[:, None])[..., 0]
