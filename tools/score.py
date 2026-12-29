"""What the pictures need to know about the music, 30 times a second: how loud every voice is, what the singer sings, where the
strings are. Loudness is measured on the chip's own channels, played by the ROM in Exodus (tools/exodus.py ... --wav 2 into build/chan);
the result is kept in music/levels.npz. Everything else is read from the score, music/sum_of_sines.py."""
import json, math, sys, wave
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parent.parent; sys.path[:0] = [str(ROOT / "music"), str(ROOT / "tools/art")]
from pack import Pack
import sum_of_sines as S
FPS = 53693175 / 896040; N = int(290 * FPS / 2); T = np.arange(N) * 2 / FPS
fr = lambda t: int(round(t * FPS))

def measure():
    out = []; off = None
    for n in ("ym1", "ym2", "ym3", "ym4", "ym5", "ym6", "psg"):
        with wave.open(str(ROOT / f"build/chan/{n}.wav")) as w: r = w.getframerate(); x = np.frombuffer(w.readframes(w.getnframes()), "<i2").reshape(-1, w.getnchannels()).astype(np.float32).mean(1)
        if off is None: off = np.argmax(np.abs(x) > 40) / r - 1.5
        x = x - np.median(x[: r]); e = np.sqrt(np.convolve(x * x, np.ones(r // 40) / (r // 40), "same") if len(x) < 2e7 else np.repeat((x[: len(x) // 64 * 64].reshape(-1, 64) ** 2).mean(1), 64)); i = np.clip(((T + off) * r).astype(int), 0, len(e) - 1); out.append(e[i])
    np.savez_compressed(ROOT / "music/levels.npz", levels=np.array(out)); return np.array(out)

def main():
    f = ROOT / "music/levels.npz"; L = np.load(f)["levels"] if f.exists() and "measure" not in sys.argv else measure(); L = L[:, :N]
    P = Pack("score"); P.define("FPS100", round(FPS * 100)); P.define("SCORE_N", N)
    lv = np.zeros((6, N), np.uint8)
    for i in range(6): p = np.percentile(L[i][L[i] > 5], 99.5); lv[i] = np.clip(np.round((np.clip(L[i] / p, 0, 1) ** .6) * 63), 0, 63); lv[i][L[i] < 4] = 0
    for i, n in enumerate(("voice", "left", "right", "light", "ground", "breath")): P.data("lv_" + n, lv[i])
    # pitch in eighths of a semitone above 36, for the three singing channels
    seen = json.loads((ROOT / "gen/song.json").read_text())
    for ch, n in ((0, "voice"), (1, "left"), (2, "right")):
        ev = [(e[0], e[3]) for e in seen if e[1] == "pitch" and e[2] == ch]; t = np.array([e[0] for e in ev]); p = np.array([e[1] for e in ev]); k = np.clip(np.searchsorted(t, T, "right") - 1, 0, None); P.data("pitch_" + n, np.clip(np.round((p[k] - 36) * 4), 0, 255).astype(np.uint8))
    # the strings: half waves = the partial of D2 that sounds, in 1/256
    a, b = fr(46) // 2, fr(92.2) // 2; q = []
    for ch in range(4):
        ev = [(e[0], e[3]) for e in seen if e[1] == "pitch" and e[2] == ch]; t = np.array([e[0] for e in ev]); p = np.array([e[1] for e in ev]); k = np.clip(np.searchsorted(t, T[a:b] + .02, "right") - 1, 0, None); q.append(np.round(2 ** ((p[k] - .11 - 38) / 12) * 256))
    P.data("string_n", np.array(q).astype(np.uint16)); P.define("STRING_FROM", 2 * a); P.define("STRING_N", b - a)
    # mouth: 0 m, 1 u, 2 o, 3 a, 4 e, 5 half open
    m = np.zeros(N, np.uint8); V = {"m": 0, "u": 1, "o": 2, "a": 3, "e": 4, "h": 5}
    def set_(a, b, v): m[fr(a) // 2:fr(b) // 2] = v
    sung = [(t, d, v) for t, d, p, v, lv_, b in S.SONG] + [(t, d, v) for t, d, p, v, lv_, b, vib in S.LAST]
    for t, d, v in sung:
        set_(t - .04, t + d, V[v[0]])
        if v[0] == "a": set_(t - .04, t + .10, 5)
        if len(v) > 1: h = .4 * d + min(.8, .2 * d); set_(t + h, t + d, V[v[1]]); set_(t + h - .1, t + h + .1, 5) if {v[0], v[1]} & {"a"} else None
        set_(t + d - .12, t + d, 5 if v[-1] in "ae" else V[v[-1]]); set_(t + d - .03, t + d + .02, 0 if d > .8 else 5)
    set_(94.7, 96.3, 5); set_(96.9, 98.4, 1); set_(98.4, 99.2, 2); set_(99.2, 101.8, 3); set_(101.8, 102.2, 5); set_(102.2, 104.6, 2); set_(125.2, 126.3, 5); set_(201.4, 202.9, 5)
    for (a, n), (b, _) in zip(S.steps, S.steps[1:] + [(18.0, 0)]): set_(105.6 + a, 105.6 + b, {6: 1, 8: 1, 9: 2, 10: 5, 11: 3, 12: 3}[n]); 
    P.data("lv_mouth", m); P.data("halo_steps", np.array([(fr(105.6 + a), (6, 8, 9, 10, 11, 12).index(n)) for a, n in S.steps], np.uint16)); P.define("HALO_STEPS", len(S.steps))
    # vibrato: how far the LFO bends the singer, in cents, and how fast it runs
    cents = (0, 3.4, 6.7, 10, 14, 20, 40, 80); ev = sorted((e[0], e[3]) for e in seen if e[1] == "fms" and e[2] == 0); t = np.array([e[0] for e in ev]); c = np.array([cents[e[1]] for e in ev]); k = np.clip(np.searchsorted(t, T, "right") - 1, 0, None); w = c[k] * (L[0] > 6)
    P.data("vibrato", np.clip(np.round(w), 0, 255).astype(np.uint8))
    hz = (3.98, 5.56, 6.02, 6.37, 6.88, 9.63, 48.1, 72.2); P.data("lfo", np.array([(fr(t), round(hz[r] / FPS * 65536) & 65535, round(hz[r] / FPS / 262 * 65536)) for t, r in S.LFO], np.uint16)); P.define("LFO_N", len(S.LFO))
    # bells: frame, pitch, side, kind (0 bell, 1 spark)
    chans = [S.F1, S.F2, S.F3, S.F4, S.F5]; B = sorted((fr(n.t), round((n.pitch - 24) * 4), {1: 2, 2: 0, 3: 1}[n.pan], int(n.sound.name != "fib_bell"), round(64 + n.level * 2)) for c in chans for n in c.notes if n.sound.name in ("fib_bell", "spark"))
    P.data("bells", np.array(B, np.int16)); P.define("BELLS", len(B)); G = sorted((fr(n[0]), int(np.clip(round((n[2] - 72) * 4), 0, 255)), int(max(v for _, v in n[3]))) for n in S.P1.notes); P.data("glints", np.array(G, np.int16)); P.define("GLINTS", len(G))
    # notes of the singer, for the flight: start, end
    P.write(); print("bells", len(B), "glints", len(G), "levels", [int(l.max()) for l in lv]); print([(b[0] / FPS, b[1], b[2], b[3]) for b in B][:14])
if __name__ == "__main__": main()
