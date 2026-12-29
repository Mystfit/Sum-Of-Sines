"""Compares the sound of the ROM in Exodus with the recording of the song from a real Mega Drive: pictures and numbers."""
import sys, wave
from pathlib import Path
import numpy as np
from scipy.signal import resample_poly, spectrogram, correlate
from PIL import Image, ImageDraw
ROOT = Path(__file__).resolve().parent.parent; R = 22050
def load(p):
    with wave.open(str(p)) as w: n, c, b, r = w.getnframes(), w.getnchannels(), w.getsampwidth(), w.getframerate(); d = w.readframes(n)
    r = {53208: 53267, 223475: 223722}.get(r, r)           # Exodus writes 0.11 % less into its files than the chips run at
    if b == 2: x = np.frombuffer(d, "<i2").astype(np.float32) / 32768
    elif b == 3: a = np.frombuffer(d, np.uint8).reshape(-1, 3); x = ((a[:, 0].astype(np.int32) << 8 | a[:, 1].astype(np.int32) << 16 | a[:, 2].astype(np.int32) << 24) >> 8) / 2.0 ** 23
    x = x.reshape(-1, c).mean(1)
    t = np.arange(int(len(x) / r * R)) / R
    k = max(1, r // R)
    if k > 1: x = np.convolve(x, np.ones(k) / k, "same")
    return np.interp(t, np.arange(len(x)) / r, x).astype(np.float32)
def spec(x): f, t, s = spectrogram(x, R, nperseg=2048, noverlap=2048 - 1024); return f, t, 10 * np.log10(s + 1e-12)
def picture(s, top): return Image.fromarray(np.uint8(np.clip((s[:420][::-1] - top + 70) / 70, 0, 1) * 255))
if __name__ == "__main__":
    d = Path(sys.argv[1]); y, p = load(d / "ym.wav"), load(d / "psg.wav"); n = min(len(y), len(p))
    print("levels rms: ym", y.std(), "psg", p.std())
    m = y[:n] + p[:n] * float(sys.argv[2] if len(sys.argv) > 2 else 0.5)
    c = load(ROOT.parent / "GenMDM-VST/Demo/sum_of_sines_console.wav")
    print("console", len(c) / R, "s; rom", len(m) / R, "s")
    e = lambda x: np.abs(x[:len(x) // 441 * 441].reshape(-1, 441)).mean(1)
    a, b = e(c), e(m); a, b = a - a.mean(), b - b.mean(); k = correlate(a, b, "full"); lag = k.argmax() - len(b) + 1
    print("the recording starts", lag * 0.02, "s after the rom; likeness of loudness", np.max(k) / np.sqrt((a ** 2).sum() * (b ** 2).sum()))
    l = int(lag * 441); c2 = c[l:] if l >= 0 else np.concatenate([np.zeros(-l, np.float32), c])
    n = min(len(c2), len(m)); f, t, A = spec(c2[:n]); f, t, B = spec(m[:n])
    top = [np.percentile(x, 99.8) for x in (A, B)]
    W = 1500
    im = Image.new("L", (W, 850))
    for i, s in enumerate((A, B)): im.paste(picture(s, top[i]).resize((W, 420)), (0, i * 425))
    im.save(d / "compare.png")
    # level per band over time
    for lo, hi in ((40, 150), (150, 500), (500, 1500), (1500, 3000), (3000, 8000)):
        q = (f >= lo) & (f < hi); g = [10 * np.log10((10 ** (s[q] / 10)).sum(0) + 1e-12) - 0 for s in (A, B)]
        q2 = g[0] > np.percentile(g[0], 30); dd = (g[0] - g[1])[q2]; print(f"{lo}-{hi} Hz: console minus rom {np.median(dd):+.1f} dB, spread {np.percentile(dd, 75) - np.percentile(dd, 25):.1f}")
    np.save(d / "mix.npy", m); np.save(d / "console.npy", c2)
