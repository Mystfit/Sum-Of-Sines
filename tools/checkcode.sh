#!/bin/sh
# GCC 16.2 can write "move.b (a0)+,(a0,d0.l)", where the second a0 is already one further. The flag -fno-late-combine-instructions
# avoids it; this makes sure that no such instruction is left in any object file or in SGDK's library.
bad=$(for f in "$@"; do m68k-elf-objdump -d "$f" 2>/dev/null; done | perl -ne 'print if /%a([0-7])\@\+,%a\1\@\(/ || /%a([0-7])\@\+,%a\1\@(\s|$)/ || /%a([0-7])\@\([^)]*\),%a\1\@-/ && 0')
[ -z "$bad" ] || { echo "wrong code from the compiler:"; echo "$bad"; exit 1; }
