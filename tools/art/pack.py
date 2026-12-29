"""Collects everything the ROM needs in gen/assets.bin.s and gen/assets.h."""
import hashlib, pickle, time
from pathlib import Path
import numpy as np
ROOT = Path(__file__).resolve().parents[2]; GEN = ROOT / "gen"; CACHE = ROOT / "build/cache"

def cached(name, make, *deps):
    """The result of make(), kept until the named source files change."""
    h = hashlib.sha1(b"".join((ROOT / "tools/art" / d).read_bytes() for d in deps)).hexdigest()[:12]; CACHE.mkdir(parents=True, exist_ok=True); f = CACHE / f"{name}.{h}.pkl"
    if f.exists(): return pickle.loads(f.read_bytes())
    t = time.time(); r = make(); [g.unlink() for g in CACHE.glob(f"{name}.*.pkl")]; f.write_bytes(pickle.dumps(r)); print(f"  {name}: {time.time() - t:.0f} s"); return r

class Pack:
    def __init__(self, name): self.name, self.items, self.defs = name, [], []
    def data(self, name, x, ctype=None):
        """bytes, or an array that is written in the order of the 68000."""
        if isinstance(x, np.ndarray): ctype = ctype or {"u2": "u16", "i2": "s16", "u1": "u8", "i1": "s8", "u4": "u32"}[x.dtype.str[1:]]; x = x.astype(x.dtype.newbyteorder(">")).tobytes()
        self.items.append((name, x, ctype or "u32"))
    def define(self, name, v): self.defs.append((name, v))
    def write(self):
        GEN.mkdir(exist_ok=True); blob = bytearray(); s = [f"/* made by tools/art, do not edit */", f"        .section .rodata.{self.name},\"a\"", "        .balign 2"]; h = [f"/* made by tools/art, do not edit */", "#pragma once", "#include <genesis.h>"]
        for n, x, t in self.items:
            if len(blob) & 1: blob += b"\0"
            s += [f"        .globl {n}", f"{n}:", f"        .incbin \"gen/{self.name}.bin\",{len(blob)},{len(x)}", "        .balign 2"]; h.append(f"extern const {t} {n}[];"); blob += x
        h += [f"#define {n} {v}" for n, v in self.defs]
        (GEN / f"{self.name}.bin").write_bytes(blob); (GEN / f"{self.name}.s").write_text("\n".join(s) + "\n"); (GEN / f"{self.name}.h").write_text("\n".join(h) + "\n"); print(f"{self.name}: {len(blob) / 1024:.0f} KB")
