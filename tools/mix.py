"""mix.py DIR: ym.wav + psg.wav of a recording -> mix.wav, 48 kHz stereo."""
import sys, wave
from math import gcd
import numpy as np
from scipy.signal import resample_poly
d = sys.argv[1]
def load(n):
    with wave.open(f"{d}/{n}.wav") as w: r, c = w.getframerate(), w.getnchannels(); return r, np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, c).astype(np.float32) / 32768
TRUE = dict(ym=53267, psg=223722)                       # what the chips really run at; Exodus writes 0.11 % less into its files
def to48(r, x): g = gcd(48000, r); return resample_poly(x, 48000 // g, r // g, axis=0)
y = to48(TRUE["ym"], load("ym")[1]); p = to48(TRUE["psg"], load("psg")[1][:, :1])
n = min(len(y), len(p)); m = y[:n] + p[:n]; m -= m.mean(0); m *= .9 / np.abs(m).max()
with wave.open(f"{d}/mix.wav", "wb") as w: w.setnchannels(2); w.setsampwidth(2); w.setframerate(48000); w.writeframes((m * 32767).astype("<i2").tobytes())
print("%.1f s" % (n / 48000))
