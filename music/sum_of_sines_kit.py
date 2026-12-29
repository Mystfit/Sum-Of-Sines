"""Writing for the GenMDM in free time: notes with exact pitches, and sounds that change while they are held.

Used by sum_of_sines.py. Standard library only. It writes the MIDI file itself; the controller map is Source/Devices.h.
"""
import array
import cmath
import math
import operator
import random
import struct
import wave

SLOT = (0, 2, 1, 3)                                   # the GenMDM lists operators as 1, 3, 2, 4
CARRIERS = {0: (3,), 1: (3,), 2: (3,), 3: (3,), 4: (1, 3), 5: (1, 2, 3), 6: (1, 2, 3), 7: (0, 1, 2, 3)}
BEND_RANGE = 2                                        # semitones, shared by all FM channels: 3.1 cents a step
SHARP = 11                                            # cents the GenMDM's FM sounds too high
STEP = 0.75                                           # dB of one level step


class Op:
    """One operator, in the chip's own numbers. tl: 0 loudest. dt: -3..3. ssg: 0 or 8..15.
    d2 only works on operator 1: all four decay 2 controllers of the GenMDM (CC 51-54) set that one, and the last one sent wins.
    So the others hold at sl, or fall all the way with sl=15."""
    def __init__(self, tl=127, mul=1, ar=31, d1=0, d2=0, sl=0, rr=7, dt=0, rs=0, am=0, ssg=0):
        assert d2 <= 15, "the GenMDM only takes decay 2 up to 15"
        self.__dict__.update(tl=tl, mul=mul, ar=ar, d1=d1, d2=d2, sl=sl, rr=rr, dt=dt, rs=rs, am=am, ssg=ssg)

    def but(self, **changes): return Op(**{**self.__dict__, **changes})


class Sound:
    def __init__(self, name, alg, fb, ops, ams=0, fms=0):
        assert all(o.d2 == 0 for o in ops[1:]), f"{name}: decay 2 only exists on operator 1"
        self.name, self.alg, self.fb, self.ops, self.ams, self.fms = name, alg, fb, ops, ams, fms

    def but(self, name=None, alg=None, fb=None, ams=None, fms=None, **ops):
        """A variant: but(fb=3, op1=dict(tl=30))"""
        new = [o.but(**ops.get(f"op{i + 1}", {})) for i, o in enumerate(self.ops)]
        pick = lambda a, b: b if a is None else a
        return Sound(name or self.name, pick(alg, self.alg), pick(fb, self.fb), new, pick(ams, self.ams), pick(fms, self.fms))

    @property
    def carriers(self): return CARRIERS[self.alg]

    def controls(self, level=0.0, pan=3):
        """`level` in dB, negative is quieter. The lowest bit is set because Live never sends a 0 that is there from the start."""
        out = {14: self.alg << 4 | 9, 15: self.fb << 4 | 9, 75: self.fms << 4 | 9, 76: self.ams << 5 | 17, 77: pan << 5 | 17}
        for i, o in enumerate(self.ops):
            s = SLOT[i]
            out.update({16 + s: 127 - self.tl(i, level), 20 + s: o.mul << 3 | 5, 24 + s: (o.dt if o.dt >= 0 else 4 - o.dt) << 4 | 9, 39 + s: o.rs << 5 | 17,
                        43 + s: o.ar << 2 | 3, 47 + s: o.d1 << 2 | 3, 51 + s: self.ops[0].d2 << 3 | 5, 55 + s: o.sl << 3 | 5, 59 + s: o.rr << 3 | 5,
                        70 + s: 127 if o.am else 1, 90 + s: o.ssg << 2 | 3 if o.ssg else 1})
        return out

    def tl(self, i, level=0.0):
        t = self.ops[i].tl - (level / STEP if i in self.carriers else 0)
        return min(126, max(0, round(t)))

    def tfi(self):
        """The same sound as a TFI file, for LOAD TFI in the plug-in. TFI has no LFO sensitivity."""
        d = [self.alg, self.fb]
        for i in (0, 2, 1, 3):
            o = self.ops[i]
            d += [o.mul, o.dt + 3, o.tl, o.rs, o.ar, o.d1, o.d2, o.rr, o.sl, o.ssg]
        return bytes(d)


def curve(points, t):
    """Value at t of [(time, value), ...], eased between the points."""
    if t <= points[0][0]: return points[0][1]
    for (a, x), (b, y) in zip(points, points[1:]):
        if t < b:
            u = (t - a) / (b - a)
            return x + (y - x) * (0.5 - 0.5 * math.cos(math.pi * u))
    return points[-1][1]


class Note:
    def __init__(self, t, dur, pitch, sound, level=0.0, pan=3, swell=None, bend=None, tl=None, mul=None, fms=None, ams=None, fb=None, every=0.03):
        """pitch: MIDI number, may be a fraction. Times inside a note count from its start.
        swell [(t, dB)]: all carriers.  bend [(t, semitones)].  tl {op: [(t, tl)]}: one operator, on top of level and swell.
        mul {op: [(t, n)]}, fms / ams / fb [(t, n)]: steps, not ramps."""
        self.__dict__.update(t=t, dur=dur, pitch=pitch, sound=sound, level=level, pan=pan, swell=swell, bend=bend, tl=tl or {}, mul=mul or {},
                             fms=fms, ams=ams, fb=fb, every=every)
    @property
    def end(self): return self.t + self.dur


class FM:
    """One FM channel. It has one voice: a note ends when the next begins."""
    def __init__(self, channel, name):
        self.track, self.notes, self.channel = Track(channel, name), [], channel

    def play(self, t, dur, pitch, sound, **more):
        n = Note(t, dur, pitch, sound, **more); self.notes.append(n); return n

    def write(self):
        tr, notes = self.track, sorted(self.notes, key=lambda n: n.t)
        tr.off(0, 60); tr.cc(0.01, 83, 1); tr.cc(0.01, 81, 18 * BEND_RANGE + 9)
        for a, b in zip(notes, notes[1:]):
            assert a.end <= b.t + 1e-6, f"channel {self.channel}: {a.sound.name} at {a.t:.2f} runs to {a.end:.2f}, over {b.sound.name} at {b.t:.2f}"
        for i, n in enumerate(notes):
            ready = n.t - 0.014 if i else min(n.t - 0.014, 0.1 * self.channel)
            swell = curve(n.swell, 0) if n.swell else 0
            for number, value in n.sound.controls(n.level + swell, n.pan).items():
                for op, points in n.tl.items():
                    if number == 16 + SLOT[op - 1]: value = 127 - self._tl(n, op - 1, 0)
                tr.cc(ready, number, value)
            key = round(n.pitch)
            if n.bend:                                     # keep every bend of the note within reach
                mid = [n.pitch + v for _, v in n.bend]; key = round((min(mid) + max(mid)) / 2)
            assert 12 <= key <= 119, (n.t, key)
            self._bend(n.t - 0.004, n.pitch + (curve(n.bend, 0) if n.bend else 0) - key, n)
            tr.on(n.t, key - 12)
            last = {}
            steps = int(n.dur / n.every)
            for k in range(1, steps):
                t = k * n.every
                if n.bend and n.bend[0][0] <= t + n.every and t <= n.bend[-1][0] + n.every: self._bend(n.t + t, n.pitch + curve(n.bend, t) - key, n)
                for op in range(4):
                    if (n.swell and op in n.sound.carriers) or op + 1 in n.tl: tr.cc(n.t + t + 0.007 * op, 16 + SLOT[op], 127 - self._tl(n, op, t))      # apart, or the DAC stands still for all of them
            for op, points in n.mul.items():
                for t, v in points: tr.cc(n.t + t, 20 + SLOT[op - 1], v << 3 | 5)
            for what, number, shift, low in ((n.fms, 75, 4, 9), (n.ams, 76, 5, 17), (n.fb, 15, 4, 9)):
                for t, v in what or (): tr.cc(n.t + t, number, v << shift | low)
            tr.off(n.end - (0.018 if i + 1 < len(notes) and notes[i + 1].t - n.end < 0.018 else 0), key - 12)
        return tr

    def _tl(self, n, op, t):
        level = (n.level + (curve(n.swell, t) if n.swell else 0)) if op in n.sound.carriers else 0
        base = curve(n.tl[op + 1], t) if op + 1 in n.tl else n.sound.ops[op].tl
        return min(126, max(0, round(base - level / STEP)))

    def _bend(self, t, semitones, n):
        s = round((semitones * 100 - SHARP) * 64 / (100 * BEND_RANGE))
        assert -64 <= s <= 63, f"channel {self.channel}, {n.sound.name} at {n.t:.2f}: bend of {semitones:.2f} semitones"
        self.track.bend(t, 8192 + 128 * s)


class Square:
    """One PSG square (channels 7-9). The chip has no envelope, so notes are struck again at each new level."""
    def __init__(self, channel, name): self.track, self.notes, self.channel = Track(channel, name), [], channel

    def play(self, t, dur, pitch, levels, bend=None):
        """levels [(t, 0..15)], bend [(t, semitones)]"""
        self.notes.append((t, dur, pitch, levels, bend))

    def write(self):
        notes = sorted(self.notes, key=lambda n: n[0])
        notes = [(t, min(d, after[0] - t), *rest) for (t, d, *rest), after in zip(notes, notes[1:] + [(1e9,)])]      # the next one cuts it off
        for t, dur, pitch, levels, bend in notes:
            key, was = round(pitch), None
            for k in range(int(dur / 0.02)):
                dt = k * 0.02
                p = pitch + (curve(bend, dt) if bend else 0)
                period = 3579545 / 32 / (440 * 2 ** ((p - 69) / 12))
                self.track.bend(t + dt - (0.001 if k == 0 else 0), psg_bend(key, round(period)))
                level = max(1, round(curve(levels, dt)))
                if level != was: self.track.on(t + dt, key, psg_velocity(level)); was = level
            self.track.off(t + dur - 0.004, key)
        return self.track


class Noise:
    """PSG noise (channel 10). Every new level restarts the pattern, so the steps stay far apart."""
    def __init__(self, name): self.track, self.notes = Track(10, name), []
    def play(self, t, dur, key, levels, every=0.06): self.notes.append((t, dur, key, levels, every))
    def write(self):
        for t, dur, key, levels, every in sorted(self.notes, key=lambda n: n[0]):
            was = None
            for k in range(int(dur / every)):
                level = max(1, round(curve(levels, k * every)))
                if level != was: self.track.on(t + k * every, key, psg_velocity(level)); was = level
            self.track.off(t + dur - 0.004, key)
        return self.track


def hold(track, bpm=60, ppq=960):
    """Live draws slopes between values that are close together. Repeating the old value one tick before the new one keeps
    them steps; the plug-in does not send repeats on. Slopes of the levels do no harm and stay."""
    tick, last = 60 / bpm / ppq, {}
    for t, _, _, d in sorted(track.events):
        kind = d[0] >> 4
        if kind not in (0xB, 0xE) or kind == 0xB and 16 <= d[1] < 20: continue
        k = d[1] if kind == 0xB else -1
        if k in last and 1.5 * tick < t - last[k][0] < 0.25 and last[k][1] != d: track._add(t - tick, 1, *last[k][1])
        last[k] = (t, d)
    return track


# ---- MIDI ----------------------------------------------------------------------------------------------------
class Track:
    """Events of one GenMDM channel (1-10). Times are seconds from the start of the file."""
    def __init__(self, channel, name):
        self.channel, self.name, self.events, self.sent, self._bend = channel, name, [], {}, None

    def _add(self, t, order, *data):
        self.events.append((max(0.0, t), order, len(self.events), bytes(data)))

    def cc(self, t, number, value, always=False):
        if always or self.sent.get(number) != value:
            self.sent[number] = value
            self._add(t, 1, 0xB0 | self.channel - 1, number, value)

    def bend(self, t, value):
        value = min(16383, max(0, round(value)))
        if value != self._bend:
            self._bend = value
            self._add(t, 2, 0xE0 | self.channel - 1, value & 127, value >> 7)

    def on(self, t, note, velocity=127):
        self._add(t, 3, 0x90 | self.channel - 1, note, velocity)

    def off(self, t, note):
        self._add(t, 0, 0x80 | self.channel - 1, note, 0)


def psg_period(note):
    """The period the GenMDM uses for a note; it assumes a PAL console."""
    return round(3546893 / 32 / (440 * 2 ** ((note - 69) / 12)))


def psg_bend(note, period):
    return 8192 + 128 * (psg_period(note) - period)          # one chip step per 128


def psg_velocity(level):
    return 1 if level <= 0 else level * 8 + 7                # 1 keeps a channel silent but tuned


def write(path, tracks, bpm, end, ppq=960, title=""):
    def vlq(n):
        out = [n & 127]
        while n > 127:
            n >>= 7
            out.insert(0, n & 127 | 128)
        return bytes(out)

    def chunk(events, last):
        body, now = b"", 0
        for tick, data in events:
            body += vlq(tick - now) + data
            now = tick
        body += vlq(max(0, last - now)) + b"\xff\x2f\x00"
        return b"MTrk" + struct.pack(">I", len(body)) + body

    def text(kind, s):
        return b"\xff" + bytes([kind, len(s)]) + s.encode()

    per_second = ppq * bpm / 60
    last = round(end * per_second)
    out = [chunk([(0, text(3, title)), (0, b"\xff\x51\x03" + round(60e6 / bpm).to_bytes(3, "big")), (0, b"\xff\x58\x04\x04\x02\x18\x08")], last)]
    for t in tracks:
        ev = sorted(t.events)
        out.append(chunk([(0, text(3, t.name))] + [(round(e[0] * per_second), e[3]) for e in ev], last))
    with open(path, "wb") as f:
        f.write(b"MThd" + struct.pack(">IHHH", 6, 1, len(out), ppq) + b"".join(out))


# ---- the DAC part ------------------------------------------------------------------------------------------------------
VOWELS = {                                            # formants: Hz, dB, width in Hz
    "a": ((700, 0, 130), (1150, -5, 150), (2700, -15, 250)), "o": ((430, 0, 100), (820, -8, 120), (2600, -23, 250)),
    "u": ((310, 0, 80), (680, -17, 110), (2300, -34, 200)), "e": ((420, 0, 90), (1850, -11, 170), (2700, -13, 250)),
    "i": ((280, 0, 70), (2150, -15, 180), (2700, -20, 200)), "m": ((230, 0, 80), (900, -30, 200), (2200, -40, 200)),
    "h": ((900, -6, 700), (1700, 0, 900), (2500, -2, 700))}


def throat(vowel, hz):
    """How loud a vowel makes a frequency, 0..1 and a little more where formants meet."""
    return sum(10 ** (db / 20) / (1 + ((hz - f) / w) ** 2) for f, db, w in VOWELS[vowel])


def _fft(a, inverse=False):
    n = len(a); out = [0j] * n; bits = n.bit_length() - 1
    for i in range(n): out[int(format(i, f"0{bits}b")[::-1], 2)] = a[i]
    size = 2
    while size <= n:
        half = size // 2; sign = 2j if inverse else -2j
        tw = [cmath.exp(sign * math.pi * k / size) for k in range(half)]
        for i in range(0, n, size):
            left, right = out[i:i + half], out[i + half:i + size]
            right = [r * w for r, w in zip(right, tw)]
            out[i:i + half] = [x + y for x, y in zip(left, right)]
            out[i + half:i + size] = [x - y for x, y in zip(left, right)]
        size *= 2
    return out


class Cloud:
    """A choir that is only spectrum: every partial is a narrow band of noise, shaped by a vowel. Wide bands are breath, narrow
    ones are voices, and anything between can be reached by moving `width`. This is what FM has no way to do."""
    RATE, N, HOP = 5512.5, 4096, 1024
    def __init__(self, seconds, seed): self.x = [0.0] * int(seconds * self.RATE); self.rnd = random.Random(seed)

    def add(self, t, dur, pitches, vowels, level, env, width=9.0, tilt=0.6):
        """pitches: [(MIDI number, dB)] or None for pure breath.  vowels, width (cents): one value or [(t, value)].  env [(t, 0..1)]; level in dB."""
        N, hop, rate = self.N, self.HOP, self.RATE
        length, bin_hz = int(dur * rate), rate / N
        window = [0.5 - 0.5 * math.cos(2 * math.pi * i / N) for i in range(N)]
        out = [0.0] * (length + 2 * N)
        vowels = vowels if isinstance(vowels, list) else [(0, vowels)]
        for start in range(0, length + N, hop):
            now = max(0.0, (start - N / 2) / rate)
            i = max([k for k, (a, _) in enumerate(vowels) if a <= now] or [0])
            v, w = vowels[i][1], vowels[min(i + 1, len(vowels) - 1)][1]
            mix = 0.0 if i + 1 >= len(vowels) else (now - vowels[i][0]) / (vowels[i + 1][0] - vowels[i][0])
            shape = lambda hz: (1 - mix) * throat(v, hz) + mix * throat(w, hz)
            mag = [0.0] * (N // 2)
            if pitches is None:
                for b in range(int(90 / bin_hz), int(2650 / bin_hz)): mag[b] = shape(b * bin_hz) * 0.12
            else:
                cents = curve(width, now) if isinstance(width, list) else width
                for pitch, db in pitches:
                    f0 = 440 * 2 ** ((pitch - 69) / 12); n = 1
                    while n * f0 < 2600:
                        f = n * f0; s = max(0.8, f * (2 ** (cents / 1200) - 1) / bin_hz); a = shape(f) * 10 ** (db / 20) / n ** tilt / math.sqrt(s)
                        c = f / bin_hz
                        for b in range(max(1, int(c - 3 * s)), min(N // 2 - 1, int(c + 3 * s) + 2)): mag[b] += a * math.exp(-0.5 * ((b - c) / s) ** 2)
                        n += 1
            power = math.sqrt(sum(m * m for m in mag)) or 1; mag = [m / power for m in mag]      # as loud wide as narrow
            spec = [0j] * N
            for b, m in enumerate(mag):
                if m > 1e-5: spec[b] = cmath.rect(m, self.rnd.uniform(0, 2 * math.pi)); spec[N - b] = spec[b].conjugate()
            y = _fft(spec, True)
            for k in range(N): out[start + k] += y[k].real * window[k]
        rms = math.sqrt(sum(v * v for v in out[N:N + length]) / max(1, length)) or 1
        gain, at = 10 ** (level / 20) / rms, int(t * rate)
        for k in range(length):
            if at + k < len(self.x): self.x[at + k] += out[N // 2 + k] * gain * curve(env, k / rate)

    def stutter(self, t, dur, grains):
        """Repeats short pieces, as a buffer that is not filled in time. grains [(t, piece s, repeats)]"""
        for a, piece, times in grains:
            i, n = int((t + a) * self.RATE), int(piece * self.RATE); src = self.x[i:i + n]
            for r in range(1, times):
                for k in range(n):
                    if i + r * n + k < len(self.x): self.x[i + r * n + k] = src[k] * 0.93 ** r

    def cut(self, t, dur):
        for k in range(int(t * self.RATE), min(len(self.x), int((t + dur) * self.RATE))): self.x[k] = 0.0

    def save(self, path):
        """At 22,050 Hz, four times the rate it was made at."""
        taps = 8; peak = max(abs(v) for v in self.x)
        table = [[(1 if x == 0 else math.sin(math.pi * x) / (math.pi * x)) * (0.5 + 0.5 * math.cos(math.pi * x / taps)) for x in (k - p / 4 for k in range(1 - taps, taps + 1))] for p in range(4)]
        pad = [0.0] * taps; x = pad + self.x + pad; out = array.array("h")
        for i in range(len(self.x)):
            part = x[i + 1:i + 1 + 2 * taps]
            if any(part):
                for row in table: out.append(max(-32767, min(32767, round(32767 * sum(map(operator.mul, part, row))))))
            else: out.extend((0, 0, 0, 0))
        with wave.open(path, "wb") as f: f.setnchannels(1); f.setsampwidth(2); f.setframerate(22050); f.writeframes(out.tobytes())
        return peak
