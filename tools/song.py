"""Turns the GenMDM song into one stream of bytes that the Z80 plays from the cartridge.

    song.py            writes gen/song.bin (the stream) and gen/song.json (what the pictures need to know)

The MIDI file holds everything the GenMDM was told: notes, pitch bends and the controllers that set each FM operator. This
script plays the part of the GenMDM and works out the chip registers that follow from them. The map is the one measured on the
synth, in GenMDM-VST/docs/hardware-notes.md.

Time is counted in ticks of the YM2612's timer A. A tick is 6 x 144 chip clocks, or 5040 x 6 / 5 = 6048 clocks of the console's
crystal, and an NTSC frame is 896040 of them. Both come from the same crystal, so sound and picture can never drift apart.

The stream, for every tick:   s           a sample for the DAC, 1-255
                              0 1 r v s   a write to YM2612 part 1, then the sample
                              0 2 r v s   the same for part 2
                              0 3 v s     a write to the PSG
                              0 4 n       n ticks in which nothing happens and the DAC rests
                              0 5         the end
"""
import json
import struct
import wave
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly, firwin

ROOT = Path(__file__).resolve().parent.parent
MCLK = 53693175
TIMER = 6                                              # timer A steps per tick
TICK = 144 * 7 * TIMER / MCLK                          # seconds: 8878 a second
YM_CLOCK, PSG_CLOCK = MCLK / 7, MCLK / 15
END = 288.0


def read_midi(path):
    """[(seconds, order, channel 0-15, status, a, b)], at the file's 60 BPM: 960 ticks are a second."""
    d = path.read_bytes(); assert d[:4] == b"MThd"
    n, ppq = struct.unpack(">HH", d[10:14]); p, out = 14, []
    for track in range(n):
        size = struct.unpack(">I", d[p + 4:p + 8])[0]; q, end, now, status = p + 8, p + 8 + size, 0, 0
        def vlq():
            nonlocal q
            v = 0
            while True:
                b = d[q]; q += 1; v = v << 7 | b & 127
                if b < 128: return v
        while q < end:
            now += vlq()
            if d[q] & 0x80: status = d[q]; q += 1
            if status == 0xFF: kind = d[q]; q += 1; size_ = vlq(); assert kind != 0x51 or d[q:q + 3] == b"\x0f\x42\x40"; q += size_; continue
            a = d[q]; two = status >> 4 not in (12, 13); b = d[q + 1] if two else 0; q += 1 + two
            out.append((now / ppq, len(out), status & 15, status >> 4, a, b))
        p = end
    return sorted(out)


class Chip:
    """The registers, and the writes that change them."""
    def __init__(self): self.reg, self.writes, self.order = {}, [], 0
    def put(self, t, part, r, v, always=False):
        if always or self.reg.get((part, r)) != v:
            self.reg[(part, r)] = v; self.order += 1; self.writes.append((t, self.order, part, r, v))
    def psg(self, t, v): self.order += 1; self.writes.append((t, self.order, 3, 0, v))


def fnum(pitch):
    f = 440 * 2 ** ((pitch - 69) / 12)
    block = int(np.clip(np.floor((pitch - 12 + 1e-6) / 12), 0, 7))
    return block, int(round(144 * f * 2 ** 20 / YM_CLOCK / 2 ** (block - 1)))


def play(events):
    """What the GenMDM does with each message."""
    c = Chip(); C = (0, 1, 2, 4, 5, 6)                 # the key register counts the channels like this
    where = lambda ch: (1 + ch // 3, ch % 3)
    for ch in range(6):
        c.put(0, 1, 0x28, C[ch], True)
        part, k = where(ch)
        for s in range(4):
            for r, v in ((0x40, 127), (0x80, 0x0F), (0x90, 0)): c.put(0, part, r + 4 * s + k, v)
    for r, v in ((0x22, 0), (0x27, 0x15), (0x2B, 0x80)):
        if r != 0x27: c.put(0, 1, r, v)
    c.put(0, 2, 0xB6, 0xC0)
    for v in (0x9F, 0xBF, 0xDF, 0xFF): c.psg(0, v)
    cc = [dict() for _ in range(16)]; bend = [0.0] * 16; raw = [8192] * 16; key = [None] * 16; bend_range = 2; lfo_on = lfo = 0
    level = [None] * 4; period = [None] * 4
    seen = []                                          # (t, what, channel, ...) for the pictures

    def pitch_write(t, ch):
        part, k = where(ch)
        p = key[ch] + 12 + bend[ch] + 0.11            # it sounds an octave and 11 cents above what it is sent
        block, f = fnum(p)
        hi, lo = block << 3 | f >> 8, f & 255
        if c.reg.get((part, 0xA4 + k)) != hi or c.reg.get((part, 0xA0 + k)) != lo:
            c.put(t, part, 0xA4 + k, hi, True); c.put(t, part, 0xA0 + k, lo, True)
        seen.append((t, "pitch", ch, round(p, 3)))

    for t, _, ch, kind, a, b in events:
        if ch < 6:
            part, k = where(ch); s = None
            if kind == 0xB:
                cc[ch][a] = b; g = lambda n, d=0: cc[ch].get(n, d)
                if 16 <= a < 20: c.put(t, part, 0x40 + 4 * (a - 16) + k, 127 - b); seen.append((t, "tl", ch, a - 16, 127 - b))
                elif a in (14, 15): c.put(t, part, 0xB0 + k, g(15) >> 4 << 3 | g(14) >> 4)
                elif a in (75, 76, 77): c.put(t, part, 0xB4 + k, (g(77, 127) >> 5 & 3) << 6 | (g(76) >> 5 & 3) << 4 | g(75) >> 4 & 7); seen.append((t, "fms", ch, g(75) >> 4 & 7))
                elif 20 <= a < 28: s = (a - 20) % 4; c.put(t, part, 0x30 + 4 * s + k, (g(24 + s) >> 4 & 7) << 4 | g(20 + s) >> 3)
                elif 39 <= a < 47: s = (a - 39) % 4; c.put(t, part, 0x50 + 4 * s + k, (g(39 + s) >> 5) << 6 | g(43 + s) >> 2)
                elif 47 <= a < 51 or 70 <= a < 74: s = (a - 47) if a < 51 else a - 70; c.put(t, part, 0x60 + 4 * s + k, (0x80 if g(70 + s) >= 64 else 0) | g(47 + s) >> 2)
                elif 51 <= a < 55: c.put(t, part, 0x70 + k, b >> 3)
                elif 55 <= a < 63: s = (a - 55) % 4; c.put(t, part, 0x80 + 4 * s + k, (g(55 + s) >> 3) << 4 | g(59 + s) >> 3)
                elif 90 <= a < 94: c.put(t, part, 0x90 + 4 * (a - 90) + k, b >> 2 & 15 if b >= 32 else 0)
                elif a in (1, 74):
                    if a == 1: lfo = b >> 4
                    else: lfo_on = b >= 64
                    c.put(t, 1, 0x22, (8 if lfo_on else 0) | lfo); seen.append((t, "lfo", 0, lfo))
                elif a == 81: bend_range = min(7, b // 18)
                elif a != 83: raise ValueError(f"controller {a}")
            elif kind == 0xE:
                bend[ch] = ((b << 7 | a) - 8192) / 128 / 64 * bend_range
                if key[ch] is not None: pitch_write(t, ch)
            elif kind == 9 and b:
                key[ch] = a
                c.put(t, 1, 0x28, C[ch], True); pitch_write(t, ch); c.put(t, 1, 0x28, 0xF0 | C[ch], True)
                seen.append((t, "on", ch, a + 12))
            else:
                if c.reg.get((1, 0x28)) is not None: c.put(t, 1, 0x28, C[ch], True)
                seen.append((t, "off", ch))
        else:                                          # the PSG: MIDI channels 7-10
            v = ch - 6
            if kind == 0xE:
                raw[ch] = b << 7 | a
                if key[ch] is None: continue
            elif kind == 0xB: continue
            elif kind == 9 and b: key[ch] = a
            if v < 3 and key[ch] is not None and kind in (9, 0xE):
                n = round(3546893 / 32 / (440 * 2 ** ((key[ch] - 69) / 12))) - (raw[ch] - 8192) // 128
                if period[v] != n: period[v] = n; c.psg(t, 0x80 | v << 5 | n & 15); c.psg(t, n >> 4 & 63)
            if v == 3 and kind == 9 and b:
                n = {65: 4, 66: 5, 67: 6}[a]
                if period[3] != n or level[3] in (None, 0): period[3] = n; c.psg(t, 0xE0 | n)
            if kind in (8, 9):
                l = b // 8 if kind == 9 else 0
                if level[v] != l: level[v] = l; c.psg(t, 0x90 | v << 5 | 15 - l); seen.append((t, "psg", v, l, period[v]))
    return c.writes, seen


def samples():
    """The DAC part at the driver's rate, 8 bits. The part has nothing above 2.7 kHz, so 8.9 kHz holds all of it."""
    with wave.open(str(ROOT / "music/sum_of_sines_dac.wav")) as w: x = np.frombuffer(w.readframes(w.getnframes()), "<i2") / 32768; rate = w.getframerate()
    n = int(END / TICK)
    t = np.arange(n) * TICK * rate                     # positions in the source; windowed sinc in between
    i = np.floor(t).astype(int); f = t - i; half = 16; cut = 0.36
    y = np.zeros(n); x = np.concatenate([np.zeros(half), x, np.zeros(half + 2)])
    for k in range(1 - half, half + 1):
        u = k - f; y += x[i + k + half] * cut * np.sinc(cut * u) * (0.5 + 0.5 * np.cos(np.pi * u / half))
    out = np.empty(n, np.uint8); e = 0.0
    loud = np.abs(y) > 0.4 / 128
    near = np.convolve(loud, np.ones(400), "same") > 0  # where it rests, it is really still
    z = y * 128 + 128
    for j in range(n):                                 # rounding errors are passed on to the next sample, which moves them up, out of the way
        if not near[j]: out[j] = 128; e = 0.0; continue
        v = z[j] - 0.6 * e; q = min(255, max(1, round(v))); e = q - v; out[j] = q
    return y, out


def stream(writes, pcm):
    ticks = {}; free = late = run = 0
    for t, _, part, r, v in sorted(writes):
        k = max(free, int(round(t / TICK))); late = max(late, k - t / TICK); ticks[k] = (part, r, v); run = run + 1 if k == free else 1; free = k + 1 + (run % 2 == 0)     # every third tick stays free, so the Z80 keeps up
    n = len(pcm); out = bytearray(); k = 0
    while k < n:
        if k in ticks:
            part, r, v = ticks[k]
            out += bytes((0, part, r, v) if part < 3 else (0, 3, v)); out.append(int(pcm[k])); k += 1
            continue
        j = k
        while j < n and pcm[j] == 128 and j not in ticks and j - k < 255: j += 1
        if j - k >= 4: out += bytes((0, 4, j - k)); k = j
        else: out.append(int(pcm[k])); k += 1
    return bytes(out + b"\0\5"), late, ticks


def main():
    events = read_midi(ROOT / "music/sum_of_sines.mid")
    writes, seen = play(events)
    y, pcm = samples()
    data, late, ticks = stream(writes, pcm)
    (ROOT / "gen").mkdir(exist_ok=True)
    (ROOT / "gen/song.bin").write_bytes(data)
    (ROOT / "gen/song.json").write_text(json.dumps(seen))
    np.save(ROOT / "gen/dac.npy", y.astype(np.float32))
    per = np.bincount([int(k * TICK * 60) for k in ticks])
    print(f"song.bin: {len(data) / 1024:.0f} KB, {len(writes)} register writes, at most {per.max()} in a 60th of a second, "
          f"{late * TICK * 1000:.1f} ms late at worst; DAC peak {np.abs(y).max():.2f}")

if __name__ == "__main__": main()
