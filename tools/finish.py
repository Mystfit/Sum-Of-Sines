"""Pads the ROM to a size cartridges come in and writes its checksum and end address into the header."""
import sys
p = sys.argv[1]; d = bytearray(open(p, "rb").read()); used = len(d)
size = 1 << 17
while size < used: size *= 2
assert size <= 1 << 22, f"{used} bytes: more than the 4 MB a cartridge can show without bank switching"
if used > 3 << 20 or size <= 1 << 21: pass
d += b"\xff" * (size - used)
d[0x1A4:0x1A8] = (size - 1).to_bytes(4, "big")
s = sum(int.from_bytes(d[i:i + 2], "big") for i in range(0x200, size, 2)) & 0xFFFF
d[0x18E:0x190] = s.to_bytes(2, "big")
open(p, "wb").write(d)
print(f"{p}: {used / 1024:.0f} KB used of {size // 1024}")
