"""Stops the build if the compiler wrote wrong code.

GCC 16.2 can write "move.b (a0)+,(a0,d0.l)", where the second a0 is already one further. The flag -fno-late-combine-instructions
avoids it; this makes sure that no such instruction is left in the finished program. Only functions are looked at, because
pictures and music lie in the same section and look like any instruction.    checkcode.py OBJDUMP PROGRAM
"""
import re, subprocess, sys

WRONG = re.compile(r"%a([0-7])@\+,%a\1@(\(|\s|$)")

def objdump(option):
    return subprocess.run([sys.argv[1], option, sys.argv[2]], stdout=subprocess.PIPE, universal_newlines=True, check=True).stdout.splitlines()

functions = {line.split()[-1] for line in objdump("-t") if re.match(r"[0-9a-f]+ .{6}F ", line)}
name, seen, bad = "", set(), []
for line in objdump("-d"):
    if start := re.match(r"[0-9a-f]+ <(.+)>:", line):
        name = start[1]
        if name in functions: seen.add(name)
    elif name in functions and WRONG.search(line): bad.append(f"{name}: {line}")
if "main" not in seen: sys.exit("checkcode.py: the program's functions were not found")
if bad: sys.exit("wrong code from the compiler:\n" + "\n".join(bad))
print(f"{len(seen)} functions checked")
