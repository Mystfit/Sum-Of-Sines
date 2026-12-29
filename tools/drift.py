"""Does the music keep its time while pictures are drawn?   drift.py DIR_WITH_PICTURES DIR_SONG_ONLY
Both are recordings of tools/exodus.py --wav 1. Prints, for every few seconds, how much later the first one is."""
import sys, wave
import numpy as np
def load(d):
    with wave.open(d + "/ym.wav") as w: r = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32).reshape(-1, w.getnchannels()).mean(1)
    return r, x
r, a = load(sys.argv[1]); r, b = load(sys.argv[2]); step = float(sys.argv[3]) if len(sys.argv) > 3 else 5; n = int(r * 2.0); last = 0; out = []
on = lambda x: np.argmax(np.abs(x - x[0]) > 300); a, b = a[on(a):], b[on(b):]
for t in np.arange(1, 286, step):
    i = int(t * r); y = b[i:i + n]; pad = int(r * .8); x = a[max(0, i - pad):i + n + pad]
    if y.std() < 30 or len(x) < len(y): continue
    N = 1 << int(np.ceil(np.log2(len(x) + len(y)))); c = np.fft.irfft(np.fft.rfft(x - x.mean(), N) * np.conj(np.fft.rfft(y - y.mean(), N)), N)[:len(x) - len(y)]; e = np.cumsum(np.r_[0, (x - x.mean()) ** 2]); c = c / np.sqrt((e[n:n + len(c)] - e[:len(c)]) * ((y - y.mean()) ** 2).sum() + 1); k = c.argmax()
    out.append(f"{t:.0f}s {1000 * (k - min(pad, i)) / r:+.1f} ms ({c[k]:.3f})")
print("\n".join("   ".join(out[i:i + 6]) for i in range(0, len(out), 6)))
