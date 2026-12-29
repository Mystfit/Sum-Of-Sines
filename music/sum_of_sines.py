"""Sum of Sines, a piece for a Mega Drive played through a GenMDM. Original music and sounds.

    python3 sum_of_sines.py [nodac]

Writes sum_of_sines.mid (FM on channels 1-5, PSG on 7-10), sum_of_sines_dac.wav (channel 6, the DAC) and the sounds as TFI
files in sum_of_sines_voices/. sum_of_sines_console.flac is a recording of it from a Mega Drive. The file runs at 60 BPM, so a beat is a second. The music itself has no metre.

A machine that has only sine waves looks for a voice.
    0:00  sines       bells with partials 3, 5, 8, 13: nearly golden ratios, so they sound foreign - and all harmonics of one low D
    0:46  breath      the DAC breathes; held notes whose four operators loop at their own speeds slide into tune
    1:32  fusion      every channel is on one harmonic series, still five things. Then the chip's only LFO moves them together: one voice
    2:04  singing     a song over harmonies in just intonation; each bass note gives the held notes a new meaning
    2:58  fault       the golden section. The vibrato speeds up until it is no longer vibrato but timbre
    3:21  voice       what is left sings the first interval again: 1.618 has become a major sixth, 5/3
"""
import math
import os
import random
import sys

from sum_of_sines_kit import FM, Cloud, Noise, Op, Sound, Square, curve, hold, throat, write

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "sum_of_sines")
END = 288
PHI = 12 * math.log2((1 + 5 ** 0.5) / 2)              # the golden ratio as an interval, 8.33 semitones
rnd = random.Random(1618)

def H(n, root): return root + 12 * math.log2(n)       # the n-th harmonic of a root
def hz(p): return 440 * 2 ** ((p - 69) / 12)

# ---- sounds --------------------------------------------------------------------------------------------------------------
MUTE = Op(127)
SINE = Sound("sine", 7, 0, [Op(5, 1, 17, 3, 0, 15, 4), MUTE, MUTE, MUTE])
FIB = Sound("fib_bell", 7, 0, [Op(12, 3, 31, 5, 0, 15, 4), Op(14, 5, 31, 6, 0, 15, 4), Op(17, 8, 31, 7, 0, 15, 4), Op(21, 13, 31, 8, 0, 15, 5)])
LOOM = Sound("loom", 7, 0, [Op(16, 1, 31, 5, 0, 15, 5, ssg=14), Op(18, 2, 31, 7, 0, 15, 5, ssg=10, dt=1), Op(20, 3, 31, 6, 0, 15, 5, ssg=14, dt=-1),
                            Op(24, 5, 31, 8, 0, 15, 5, ssg=10)])
STARS = LOOM.but("stars", op1=dict(tl=24, mul=5, d1=8), op2=dict(tl=24, mul=7, d1=10, dt=0), op3=dict(tl=25, mul=9, d1=9, dt=0), op4=dict(tl=26, mul=11, d1=11))
SUB = Sound("sub", 4, 0, [Op(38, 1, 15, 4, 0, 3, 5), Op(8, 1, 15, 3, 0, 2, 5), Op(46, 1, 14, 6, 0, 4, 5), Op(16, 2, 13, 4, 0, 3, 5)])
STILL = Sound("still", 7, 0, [Op(16, 1, 14, 0, 0, 0, 5), Op(20, 2, 13, 0, 0, 0, 5), Op(24, 3, 13, 0, 0, 0, 5), Op(28, 4, 12, 0, 0, 0, 5)])
OVERTONE = Sound("overtone", 5, 0, [Op(52, 1, 15, 0, 0, 0, 5), Op(14, 1, 14, 0, 0, 0, 5), Op(18, 6, 14, 0, 0, 0, 5), Op(24, 2, 14, 0, 0, 0, 5)])
USED = {}

def vox(vowel, pitch, soft=0, attack=17, name="vox"):
    """A singer. One modulator at the pitch, three carriers on the harmonics nearest to the formants of a vowel (Chowning's idea)."""
    f0 = hz(pitch); muls = []
    for f in {"a": (700, 1150, 2600), "o": (430, 820, 2400), "u": (310, 680, 2300), "e": (420, 1850, 2500), "i": (280, 2150, 2700), "m": (230, 900, 2200)}[vowel]:
        muls.append(min(15, max(muls[-1] + 1 if muls else 1, round(f / f0))))
    ops = [Op(38 + soft, 1, 20, 3, 0, 2, 6, am=1)]
    for k, m in enumerate(muls): ops.append(Op(formant_tl(vowel, m * f0) + (0, 1, 4)[k], m, attack - k, 0, 0, 0, 6))
    return Sound(f"{name}_{vowel}", 5, 1, ops, ams=0, fms=0)

def formant_tl(vowel, f): return min(70, max(5, 8 - round(20 * math.log10(throat(vowel, f) + 1e-4) / 0.75)))

def play(ch, t, dur, pitch, sound, **more):
    USED.setdefault(sound.name, sound)
    return ch.play(t, dur, pitch, sound, **more)

def sing(ch, t, dur, pitch, vowels, level=-3.0, pan=3, scoop=0.35, bend=None, shape=None, vib=(0.9, 3), soft=0, attack=17, name="vox"):
    """One sung note. vowels "ao" goes from a to o. Louder is also brighter; the vibrato comes late, as singers do it."""
    s = vox(vowels[0], pitch, soft, attack, name); f0 = hz(pitch)
    shape = shape or [(0, -5), (0.35 * dur, 0), (0.7 * dur, -1), (dur, -9)]
    tl = {1: [(t_, s.ops[0].tl - 1.1 * v) for t_, v in shape]}; mul = {}
    if len(vowels) > 1:
        to = vox(vowels[1], pitch, soft, attack, name); a, b = 0.4 * dur, 0.4 * dur + min(1.6, 0.4 * dur)
        for op in (2, 3, 4):
            x, y = s.ops[op - 1], to.ops[op - 1]
            if x.mul == y.mul: tl[op] = [(a, x.tl), (b, y.tl)]
            else:                                                     # another harmonic: hand over while it is quiet
                tl[op] = [(a, x.tl), ((a + b) / 2, max(x.tl, y.tl) + 9), (b, y.tl)]; mul[op] = [((a + b) / 2, y.mul)]
    start, most = vib
    deep = {0: (), 1: (1, 2, 3), 2: (2, 3, 4, 5), 3: (2, 4, 5), 4: (2, 4, 5, 6)}[most]
    fms = [(start + 0.28 * k, v) for k, v in enumerate(deep) if start + 0.28 * k < dur - 0.2]
    ams = [(start + 0.3, 1), (start + 0.8, 2)] if most > 1 and dur > start + 1.2 else None
    b = [(0, -scoop), (0.22, 0)] if scoop else []
    if bend: b = (b if bend[0][0] > 0.22 else []) + bend
    return play(ch, t, dur, pitch, s, level=level, pan=pan, swell=shape, tl=tl, mul=mul, fms=fms, ams=ams, bend=b or None)


F1, F2, F3, F4, F5 = FM(1, "FM1 the voice"), FM(2, "FM2 left"), FM(3, "FM3 right"), FM(4, "FM4 light"), FM(5, "FM5 ground")
P1, P2 = Square(7, "PSG1 glint"), Square(8, "PSG2 glint"); HISS = Noise("PSG noise")
L, R, C = 2, 1, 3
D2 = 38
LFO = [(0.05, 1)]                                     # (time, rate 0-7), one for the whole chip

# ---- 1. sines, 0:00-0:46 ---------------------------------------------------------------------------------------------------
# The first interval, alone. Then bells that fall together: the gaps shrink by the golden ratio, and grow by it again.
play(F1, 1.5, 4.6, 62, SINE, level=-2)
play(F2, 6.5, 5.4, 62 + PHI, SINE, level=-3, pan=L)
play(F3, 9.59, 6.0, 62 + PHI - 12 + 2 * PHI - 12, SINE, level=-5, pan=R)

def bells(t, gaps, pitches, channels, level):
    free = {c: 0 for c in channels}; last = []
    for i, p in enumerate(pitches):
        c = channels[i % len(channels)]
        last.append((c, t, p, level - 1.2 * (i % 3) - (i * 0.4)))
        t += gaps[i] if i < len(gaps) else 0
    for i, (c, at, p, lv) in enumerate(last):
        later = [x[1] for x in last[i + 1:] if x[0] is c]
        yield c, at, min(7.5, later[0] - at - 0.03 if later else 7.5), p, lv

G = [5 / 1.618 ** k for k in range(9)]
where = {id(F1): C, id(F2): L, id(F3): R, id(F4): C}
for c, at, dur, p, lv in bells(16.0, [G[2], G[3], G[4], G[5], G[6]], [38, 38 + PHI, 38 + 2 * PHI - 12, 50 + PHI - 12 + 0.99, 50, 50 + PHI], [F1, F2, F3, F4], -2):
    play(c, at, min(dur, 26.1 - at) if c is F4 else dur, p, FIB, level=lv, pan=where[id(c)])
for c, at, dur, p, lv in bells(28.2, [G[6], G[5], G[4], G[3], G[2], G[1]], [50 + PHI, 38 + 2 * PHI, 50, 38 + PHI, 38 + 2 * PHI - 12, 38, 38 + PHI - 12], [F2, F3, F1], -3):
    play(c, at, dur if at < 38 else min(dur, 46 - at - .1), p, FIB, level=lv, pan=where[id(c)])
play(F5, 16.0, 9.5, 26, SUB, level=-6, swell=[(0, -14), (3, 0), (9, -10)])
play(F4, 26.2, 19.8, 50, LOOM, level=-4, swell=[(0, -16), (6, 0), (15, 0), (19.7, -20)])
play(F5, 30.5, 13, 26 + PHI, SUB, level=-7, swell=[(0, -14), (4, 0), (13, -14)], bend=[(5, 0), (12, -0.33)])
for t, p, lv in ((12.7, 62 + PHI + 12, 4), (15.2, 74 + 2 * PHI, 3), (23.9, 86 + PHI, 4), (25.1, 86, 3), (33.6, 74 + PHI, 4), (36.9, 86 + 2 * PHI - 12, 3), (41.3, 86 + PHI, 3)):
    P1.play(t, 1.9, p, [(0, lv + 5), (0.3, lv + 3), (1.8, 0)]); P2.play(t + 0.31, 1.9, p + 0.12, [(0, lv + 3), (1.8, 0)])

# ---- 2. breath, 0:46-1:32 ---------------------------------------------------------------------------------------------------
# Four held notes start where the golden ratio left them and slide to partials 2, 3, 5 and 7 of D. Only the bend knows the way.
for c, t, target, off, pan, d in ((F1, 47.0, H(2, D2), 1.4, C, (4, 6, 5, 8)), (F2, 50.1, H(3, D2), -1.35, L, (5, 7, 4, 7)), (F3, 53.2, H(5, D2), 1.75, R, (4, 7, 6, 8)), (F4, 58.2, H(7, D2), -1.6, C, (5, 6, 7, 9))):
    s = LOOM.but("loom" if c is F1 else f"loom_{c.channel}", **{f"op{i + 1}": dict(d1=v) for i, v in enumerate(d)})
    n = 91.2 - t
    play(c, t, n, target, s, level=-2 if c is F1 else -3.5, pan=pan, swell=[(0, -14), (6, -2), (n - 12, 0), (n - 0.4, -4)], bend=[(0, off), (8, off * 0.9), (n - 9, off * 0.12), (n - 3, 0)])
play(F5, 56, 14, 26, SUB, level=-5, swell=[(0, -14), (5, 0), (13.5, -14)])
play(F5, 72.5, 18.5, 26, SUB, level=-4, swell=[(0, -14), (6, 0), (12, 0), (18.3, -16)])
for t, n, lv in ((61.8, 14, 3), (66.7, 11, 4), (69.8, 9, 3), (77.8, 15, 3), (82.7, 12, 4), (85.8, 18, 3), (87.7, 10, 3)):
    p = H(n, 50) + (91 - t) / 30 * 0.5
    P1.play(t, 1.9, p, [(0, lv + 5), (0.3, lv + 3), (1.8, 0)]); P2.play(t + 0.5, 1.9, p - 0.1, [(0, lv + 3), (1.8, 0)])

# ---- 3. fusion, 1:32-2:04 ---------------------------------------------------------------------------------------------------
# Five channels, 18 partials of one D, without life. At 96.5 they start to tremble together, and there is somebody.
T, ON = 92.0, 4.6
def still(ch, root_n, muls, pan, dur, level=0):
    """Partials with the loudness a vowel gives them: first even and dull (u), then open (a), then o."""
    f = [hz(H(root_n * m, D2)) for m in muls]
    tl = {i + 1: [(0, formant_tl("u", x) + 9), (ON, formant_tl("u", x) + 8), (ON + 2.6, formant_tl("a", x) + 4), (ON + 5, formant_tl("a", x) + 4), (dur - 1.5, formant_tl("o", x) + 9)] for i, x in enumerate(f)}
    s = STILL.but("still" if ch is F1 else f"still_{ch.channel}", **{f"op{i + 1}": dict(mul=m) for i, m in enumerate(muls)})
    play(ch, T, dur, H(root_n, D2), s, level=level, pan=pan, tl=tl, fms=[(ON + 0.3 * k, v) for k, v in enumerate((1, 2, 3, 4, 5, 6))] + [(ON + 5.2, 5)])
still(F1, 2, (1, 2, 3, 4), C, 12.5); still(F2, 3, (1, 3, 5, 7), L, 11.6); still(F3, 5, (1, 2, 3, 5), R, 11.0); still(F4, 7, (1, 2, 3, 4), C, 10.2, level=-3)
play(F5, T, 13, 26, SUB, level=-4, swell=[(0, -10), (5, -2), (7, 0), (12.8, -14)], fms=[(ON + 1, 2), (ON + 1.5, 4)])
# One channel goes on by itself: a drone that finds a tune among its own harmonics.
steps = [(0, 6), (1.7, 8), (2.6, 9), (4.4, 8), (5.2, 10), (7.5, 9), (8.3, 12), (10.9, 11), (12.0, 10), (13.1, 9), (14.4, 8), (15.8, 9)]
play(F1, 105.6, 18.4, 50, OVERTONE, level=-3, swell=[(0, -14), (2, 0), (15, -1), (18.3, -14)], mul={3: steps}, fms=[(2, 2), (3, 3), (8.8, 4), (9.4, 5), (12.5, 4), (16, 2)],
     tl={3: [(0, 26), (1.7, 20), (8.3, 15), (11, 17), (18, 24)], 1: [(0, 56), (8.3, 44), (18, 56)]})
play(F4, 111.0, 12.6, 62, STARS.but("stars_slow", op1=dict(d1=6), op2=dict(d1=8), op3=dict(d1=7), op4=dict(d1=9)), level=-12, swell=[(0, -10), (4, 0), (9, 0), (12.5, -14)])
play(F5, 109.5, 13.5, 38, SUB, level=-9, swell=[(0, -14), (4, 0), (13.3, -12)])
for t, c, p in ((108.4, F2, 50), (112.9, F3, 57.02), (116.0, F2, 45.02), (119.9, F3, 50)): play(c, t, 3.8 if t < 119 else 3.6, p, FIB, level=-9, pan=where[id(c)])

# ---- 4. singing, 2:04-2:58 ---------------------------------------------------------------------------------------------------
ROOTS = [(124.0, 26), (134.0, 34), (143.0, 31), (151.0, 27), (158.0, 24), (166.0, 33)]          # D  Bb  G  Eb  C  A
BASS = [  # start, length, pitch, level, swell at the end, slide before the next: the ground comes late, after the harmony has moved
    (124.0, 7.8, 38, -5, -12, 0), (135.1, 7.6, 34, -3.5, -5, -1.2), (143.5, 6.4, 31, -3, -10, 0), (150.9, 4.2, 39, -3.5, -3, 0), (155.15, 2.0, 38, -4, -6, -1.2), (157.9, 7.6, 36, -2.5, -6, 1.4), (167.2, 10.75, 33, -1.5, 0, 0)]
for t, n, r, lv, out, slide in BASS:
    play(F5, t, n, r, SUB, level=lv, swell=[(0, -8), (1.4, 0), (0.75 * n, -1), (n, out)], bend=[(0, 0), (n - 0.9, 0), (n, slide)] if slide else None)
def line(ch, pan, notes, level, name="choir"):
    """Inner voices: they keep their note while the root below changes, and only correct it by the few cents its new meaning asks for."""
    for k, (t, d, p, to, change, vowels) in enumerate(notes):
        at = change - t if change else d / 2
        sing(ch, t, d, p, vowels, level=level(k), pan=pan, scoop=0, vib=(1.8, 2 if d < 9 else 3), soft=5, attack=13, name=name,
             bend=[(0, 0), (at - 0.2, 0), (at + 0.9, to - p)] if to is not None else None, shape=[(0, -13), (0.3 * d, -1), (0.65 * d, 0), (d, -13 if t + d < 177 or t > 200 else 1)])
line(F2, L, [(126.5, 13.2, 57.02, 56.88, 134, "uo"), (140.3, 9.4, 61.86, 62.02, 143, "oa"), (150.3, 10.6, 58.02, 57.69, 158, "ae"), (161.6, 8.0, 67.02, 66.69, 166, "oa"), (170.2, 7.75, 60.86, None, 0, "oa")], lambda k: -9 + 0.6 * k)
line(F3, R, [(129.2, 7.4, 64.04, 63.51, 134, "uo"), (137.3, 9.6, 65.02, 64.69, 143, "oa"), (147.6, 7.1, 55.0, 54.86, 151, "ao"), (155.4, 8.6, 61.88, 62.04, 158, "oa"), (164.6, 13.35, 63.86, 64.02, 166, "ea")], lambda k: -9 + 0.6 * k)
SONG = [  # start, length, pitch, vowels, level, bend
    (126.4, 2.2, 57, "u", -6, None), (128.8, 1.9, 64, "o", -5, None), (130.8, 2.9, 62, "ou", -5, [(1.0, 0), (1.35, -0.18)]),
    (135.4, 1.2, 62, "u", -5, None), (136.7, 3.6, 69.99 + .14, "oa", -3, [(2.2, 0), (2.6, -1.25)]), (140.5, 2.2, 65.02, "o", -5, None),
    (144.7, 0.9, 67, "o", -5, None), (145.7, 1.1, 69.04, "a", -4, None), (146.9, 1.6, 70.16, "a", -3.5, None), (148.6, 2.3, 74.02, "ao", -3, None),
    (151.8, 0.9, 72.06, "a", -4, None), (152.8, 1.2, 70.02, "o", -4.5, None), (154.1, 1.0, 66.86, "o", -5, None), (155.2, 2.8, 68.9, "oe", -3.5, None),
    (158.7, 0.8, 67.02, "u", -5, None), (159.6, 1.3, 69.69, "e", -4, None), (161.0, 1.2, 74.04, "a", -3.5, None), (162.3, 3.5, 75.86, "a", -2.5, [(1.3, 0), (2.0, 1.65)]),
    (166.5, 1.9, 76.02, "a", -2.5, None), (168.5, 2.7, 78.69, "a", -2, None), (171.3, 1.6, 78.06, "a", -2.5, None), (173.0, 4.98, 81, "a", -1, None)]
for t, d, p, v, lv, b in SONG:
    long = t == 173.0
    sing(F1, t, d - 0.03, p, v, level=lv, bend=b, vib=(0.7 if d < 3 else 1.0, 3 if d < 5 else 4), soft=0,
         shape=[(0, -5), (2.0, 0), (4.9, 0)] if long else None)
def light(t, root, picks, level, gap):
    """Bells of the chord's own partials, thrown in uneven time."""
    for k, n in enumerate(picks):
        play(F4, t, gap[k] - 0.03, H(n, root), FIB.but("spark", op1=dict(mul=1, tl=14, d1=6), op2=dict(mul=3, tl=26, d1=8), op3=dict(mul=5, tl=34, d1=9), op4=dict(mul=8, tl=40, d1=11)), level=level - (k % 3) * 1.5, pan=(L, C, R, C)[k % 4])
        t += gap[k]
light(124.3, 26, (16, 24, 36), -7, (3.6, 2.2, 3.6)); light(134.4, 34, (20, 30, 24, 36), -8, (2.3, 1.4, 0.9, 3.7))
light(143.3, 31, (24, 28, 36, 42), -8, (1.5, 0.9, 2.4, 2.6)); light(151.6, 27, (36, 30, 45, 40), -8, (1.0, 1.6, 0.6, 2.9))
play(F4, 158.2, 7.6, H(8, 24), STARS, level=-8, swell=[(0, -12), (4, 0), (7.4, -4)])
play(F4, 166.2, 11.7, H(8, 33), STARS.but("stars_2", op1=dict(d1=10), op2=dict(d1=11), op3=dict(d1=12), op4=dict(d1=13)), level=-6, swell=[(0, -12), (6, 0), (11.6, 2)])
def dust(a, b, count, roots, loud, picks):
    """Glints of the PSG on high harmonics of the root that is there. Their places are multiples of the golden ratio with the whole
    part thrown away: the most even spread that never falls into a rhythm."""
    times = sorted(a + (b - a) * ((0.5 + k * 0.6180339887) % 1) ** 0.8 for k in range(count))
    for k, t in enumerate(times):
        root = [r for at, r in roots if at <= t][-1]; p = H(picks[(k * 5 + k // 3) % len(picks)], root)
        while p > 95.5: p -= 12
        while p < 83: p += 12
        lv = curve(loud, t) + (0, -1.5, -0.5)[k % 3]; n = min(1.6, 0.5 + 0.4 * (k * 7 % 4))
        P1.play(t, n, p, [(0, lv), (n, 0)]); P2.play(t + 0.13 + 0.07 * (k % 4), n + 0.3, p + 0.09, [(0, lv - 2), (n + 0.3, 0)])
dust(106.5, 123, 9, [(0, 38)], [(106, 6), (114, 8), (123, 6)], (9, 10, 11, 12, 14, 15))
dust(127, 177, 38, ROOTS, [(127, 7), (150, 8), (176, 10)], (9, 11, 12, 14, 15, 18, 20))

# ---- 5. fault, 2:58-3:21 -----------------------------------------------------------------------------------------------------
X = 178.0
LFO += [(X + 2.6, 5), (X + 6.1, 6), (X + 9.2, 7), (X + 20, 1)]
def fail(ch, p, muls, pan, drift, level, start):
    s = Sound(f"fault_{ch.channel}", 5, 2, [Op(38, 1, 20, 0, 0, 0, 8)] + [Op(t, m, 18, 0, 0, 0, 8) for t, m in zip((8, 14, 20), muls)])
    n = X + 15.4 - X - start
    play(ch, X + start, n, p, s, level=level, pan=pan, swell=[(0, 0), (6, -1), (11, 0), (n, -1)], fms=[(0.05, 3), (2.6 - start, 5), (4.4 - start, 6), (9.2 - start, 7)],
         tl={1: [(0, 38), (3, 34), (8, 22), (n, 9)]}, fb=[(5, 4), (8, 5), (11, 6), (13, 7)], bend=[(0, 0), (2.5, 0), (9, drift * 0.5), (n, drift)], mul={3: [(7.5, muls[1] + 1), (10.1, muls[1] + 3), (12.2, muls[1] + 4)], 4: [(8.7, 11), (11.3, 13), (12.9, 7)]})
fail(F1, 81 - 12, (2, 3, 5), C, -1.9, -4, 0.0); fail(F2, H(5, 33), (1, 3, 7), L, 1.3, -6, 0.05); fail(F3, H(9, 33) - 12, (2, 5, 9), R, -0.9, -6, 0.1); fail(F4, H(11, 33) - 12, (1, 4, 9), C, 1.8, -8, 0.15)
play(F5, X + 0.2, 15.2, 33, SUB.but("sub_fault", fb=3), level=-2, swell=[(0, -4), (3, 0), (15.1, 0)], bend=[(3, 0), (15, -1.9)], tl={1: [(0, 44), (6, 36), (15, 14)], 3: [(0, 50), (15, 18)]})
for t, d, key, lv in ((X + 8.2, 0.3, 65, 5), (X + 9.6, 0.18, 66, 6), (X + 10.7, 0.24, 65, 6), (X + 11.5, 0.12, 67, 7), (X + 12.1, 0.3, 66, 7), (X + 12.8, 0.12, 65, 7), (X + 13.2, 2.2, 67, 7)):
    HISS.play(t, d, key, [(0, lv), (d, lv + 1)])
play(F4, X + 17.0, 6.5, 38, FIB, level=-8)              # what still works: the first bell

# ---- 6. voice, 3:21-4:48 ------------------------------------------------------------------------------------------------------
V = 203.0
LAST = [  # start, length, pitch, vowels, level, bend, vibrato
    (V, 2.7, 57, "u", -5, None, (9, 0)), (V + 2.75, 4.5, H(5 / 3, 57), "ua", -3, None, (1.6, 3)), (V + 7.4, 1.6, 64.02, "o", -4.5, None, (0.8, 2)), (V + 9.1, 4.2, 62, "ou", -4.5, None, (1.2, 3)),
    (218.0, 1.4, 58.86, "u", -5, None, (0.8, 1)), (219.5, 1.2, 62, "o", -4.5, None, (0.8, 2)), (220.8, 3.2, 67, "oa", -3, None, (0.9, 3)), (224.1, 1.3, 65.86, "o", -4, None, (0.7, 2)), (225.5, 3.1, 64.02, "eo", -4, None, (0.9, 3)),
    (230.4, 1.3, 66, "o", -4, None, (0.7, 2)), (231.8, 3.6, 69, "a", -2.5, [(2.3, 0), (2.7, -1.96)], (0.9, 3)), (235.5, 1.7, 65.98, "o", -4, None, (0.8, 2)),
    (238.6, 1.1, 67, "o", -4, None, (0.7, 2)), (239.8, 1.2, 69.04, "a", -3.5, None, (0.7, 2)), (241.1, 2.9, 70.86, "ao", -2.5, None, (0.8, 3)),
    (244.9, 1.7, 69, "o", -3.5, None, (0.8, 2)), (246.7, 1.3, 71.04, "a", -3, None, (0.8, 2)), (248.1, 2.8, 72.86, "a", -2.5, None, (0.8, 3)), (251.0, 7.6, 74, "ao", -2, None, (1.4, 4)),
    (263.2, 2.6, 57, "u", -6, None, (9, 0)), (265.85, 5.6, H(5 / 3, 57), "um", -5.5, None, (1.6, 3))]
for t, d, p, v, lv, b, vib in LAST: sing(F1, t, d - 0.03, p, v, level=lv, bend=b, vib=vib, scoop=0.35 if t not in (V, 263.2) else 0)
for t, d, r, lv in ((V + 2.7, 11.4, 26, -4), (218.9, 9.4, 31, -5), (230.9, 6.0, 35, -5), (239.2, 4.6, 31, -5), (245.6, 5.2, 33, -4), (251.0, 13.0, 26, -2.5), (266.0, 11, 26, -7)):
    play(F5, t, d, r, SUB, level=lv, swell=[(0, -9), (2, 0), (d - 3, -2), (d - 0.05, -12)])
line(F2, L, [(210.9, 1.85, 57, None, 0, "u"), (212.8, 5.0, 57 + 8.84, None, 0, "uo"), (218.6, 10.8, 55, 54.02, 228.6, "uo"), (230.2, 7.7, 54.02, None, 0, "uo"), (240.8, 9.6, 63.84, 64.02, 244.4, "oa"), (251.3, 11.5, 69.02, None, 0, "au")], lambda k: -8)
line(F3, R, [(214.2, 1.75, 50, None, 0, "u"), (216.0, 5.4, 58.84, 58.86, 217.4, "uo"), (222.0, 11.0, 62.02, 62.16, 229.7, "ou"), (233.8, 9.8, 56.69, 57.04, 238, "uo"), (244.3, 6.3, 61.98, 60.86, 248.3, "oa"), (252.2, 10.6, 65.86, None, 0, "au")], lambda k: -8)
light(209.8, 26, (13, 24, 16), -9, (1.1, 1.8, 4)); light(222.4, 31, (30, 36), -9, (1.6, 4.5)); light(233.9, 35, (24, 28.8), -9, (1.2, 3.0)); light(242.3, 31, (18, 24), -9, (1.0, 2.0))
play(F4, 251.6, 13, 62, STARS, level=-9, swell=[(0, -12), (4, 0), (9, -2), (12.9, -18)])
play(F4, 268.6, 7, 38, FIB, level=-8); play(F2, 270.2, 6.5, 38 + 19.02, FIB, level=-12, pan=L); play(F3, 271.2, 6.5, 50, FIB, level=-12, pan=R)
dust(208, 264, 26, [(0, 26), (217.4, 31), (229.7, 35), (238, 31), (244.4, 33), (251, 26)], [(208, 6), (250, 8), (256, 9), (264, 6)], (9, 12, 14, 15, 18))
# The first sound again. It trembles, and then it lets go.
play(F1, 277.2, 9.2, 62, SINE.but("last", op1=dict(d1=0, sl=0, ar=14)), level=-4, swell=[(0, -8), (1.5, 0), (4.5, -3), (9.1, -34)], fms=[(1.2, 2), (1.6, 4), (2.0, 5), (4.6, 4), (5.2, 3), (5.8, 1), (6.4, 0)])


# ---- the DAC ---------------------------------------------------------------------------------------------------------------------
def dac(path):
    c = Cloud(END, 5)
    def breath(t, dur, level, vowel="h", rise=0.6): c.add(t, dur, None, vowel, level, [(0, 0), (rise * dur, 1), (dur, 0)])
    breath(46.0, 2.6, -27); breath(52.9, 3.2, -25, [(0, "h"), (3, "u")]); breath(59.6, 4.0, -23, [(0, "h"), (4, "o")])
    # breath that narrows into notes
    c.add(66.5, 25, [(50, 0), (57.02, -2), (H(5, 38), -6)], [(0, "h"), (8, "u"), (22, "o")], -21, [(0, 0), (6, 0.7), (12, 0.5), (19, 1), (24.8, 0)], width=[(0, 420), (9, 160), (18, 30), (22, 9)])
    breath(94.6, 1.9, -24, [(0, "h"), (1.9, "a")], rise=0.8)          # she breathes in, and
    c.add(96.4, 9.5, [(50, 0), (57.02, -3), (H(5, 38), -4), (H(9, 38), -9)], [(0, "u"), (2.6, "a"), (9, "o")], -18, [(0, 0), (2.8, 1), (5, 0.9), (9.4, 0)], width=14)
    c.add(105.0, 19, [(50, 0), (57.02, -2), (64.04, -8)], [(0, "o"), (19, "u")], -24, [(0, 0), (5, 1), (13, 1), (19, 0)])
    breath(124.7, 1.6, -25, rise=0.8)
    chords = [(124.5, 10.6, (50, 57, 64.04), "uo"), (133.8, 10.2, (46, 53.02, 57 - .12, 62 - .14), "oa"), (142.8, 9.2, (43, 50.02, 58.16, 57.04), "ao"), (150.8, 8.2, (51, 58.02, 61.98 - .1, 67 - .14), "oa"),
              (157.8, 9.2, (48, 57.69, 62.04, 63.86), "oe"), (165.8, 12.4, (45, 52.02, 59.04, 60.86, 67 - .31), "oa")]
    for i, (t, d, ps, v) in enumerate(chords):
        if i: t, d = t - 1.3, d + 1.3
        if i < 5: d += 1.3
        env = [(0, 0), (2.8, 1), (d - 2.8, 1), (d, 0)] if i < 5 else [(0, 0), (3, 0.7), (8, 0.9), (d - 0.02, 1.3)]
        c.add(t, d, [(p, -2 * k) for k, p in enumerate(ps)], [(0, v[0]), (d * 0.8, v[1])], (-24, -23, -22, -21, -20, -18)[i], env)
    c.add(X, 15.3, [(45, 0), (52.02, -2), (59.04, -4), (60.86, -5), (66.69, -6)], [(0, "a"), (5, "e"), (9, "i"), (15, "h")], -17.5, [(0, 1), (8, 0.9), (15.2, 1.2)], width=[(0, 12), (6, 40), (11, 200), (15, 900)])
    c.stutter(X, 15, [(3.1, 0.18, 3), (5.2, 0.11, 5), (6.7, 0.25, 3), (8.0, 0.07, 9), (9.4, 0.05, 14), (10.6, 0.13, 6), (11.7, 0.035, 24), (12.9, 0.022, 50), (14.1, 0.012, 100)])
    for a, n in ((7.75, 0.14), (9.15, 0.2), (10.3, 0.24), (12.65, 0.2)): c.cut(X + a, n)
    c.cut(X + 15.4, 1.0)
    breath(201.4, 1.5, -24, rise=0.8)
    soft = [(229.4, 8.8, (47, 54.02, 57.06, 62.16), "ou"), (237.8, 6.9, (43, 50.02, 57.04, 59 - .14), "uo"), (244.3, 7.0, (45, 52.02, 57, 59.04), "oa"), (250.9, 14.5, (50, 57.02, 61.86 + 4, 64.04), "au")]
    for i, (t, d, ps, v) in enumerate(soft):
        c.add(t, d, [(p, -2 * k) for k, p in enumerate(ps)], [(0, v[0]), (d * 0.7, v[1])], (-26, -24, -22, -19)[i], [(0, 0), (2.4, 1), (d - (3 if i < 3 else 8), 1), (d, 0)])
    breath(261.8, 1.3, -26, rise=0.8)
    c.add(271.0, 5.2, None, [(0, "a"), (2, "h"), (5, "u")], -24, [(0, 0), (0.5, 1), (5.1, 0)])                    # and out
    print(f"DAC: loudest sample {20 * math.log10(c.save(path)):.1f} dB of full")


def main():
    F1.track.cc(0.02, 74, 127)
    for t, rate in LFO: F1.track.cc(t, 1, rate << 4 | 8)
    tracks = [hold(c.write()) for c in (F1, F2, F3, F4, F5, P1, P2, HISS)]
    assert all(b < 128 for t in tracks for e in t.events for b in e[3][1:]), "not a MIDI value"
    write(OUT + ".mid", tracks, 60, END, title="Sum of Sines")
    os.makedirs(OUT + "_voices", exist_ok=True)
    for name, s in USED.items():
        with open(os.path.join(OUT + "_voices", name + ".tfi"), "wb") as f: f.write(s.tfi())
    print(f"sum_of_sines.mid: {END} s, {sum(len(t.events) for t in tracks)} events, {len(USED)} sounds")
    if "nodac" not in sys.argv: dac(OUT + "_dac.wav")


if __name__ == "__main__":
    main()
