# Sum of Sines: the music video, for Mega Drive

`sum_of_sines.bin` is a 4 MB cartridge without mapper or save memory. It starts by itself, plays for 4:51, stays dark for a moment and
then shows the credits. START in the credits plays it again. NTSC and PAL consoles both work; the song keeps its tempo on both (a PAL crystal is 0.9 % slower).

`sum_of_sines_preview.mp4` is the same ROM recorded in Exodus. What the pictures mean is in [TREATMENT.md](TREATMENT.md).

## Build

    make                    # needs m68k-elf-gcc and m68k-elf-binutils (Homebrew)
    tools/build_art.sh      # only after changing tools/art: renders the pictures again into gen/

`.venv` holds numpy, scipy and pillow. SGDK is in `third_party/SGDK`; its `libmd.a` must be built with `-fno-late-combine-instructions`,
because GCC 16.2 otherwise turns `*d++ = *s++` copies into writes to the wrong address. `tools/checkcode.sh` stops the build if that
instruction ever comes back.

## How it works

**Music.** `tools/song.py` reads the GenMDM MIDI file (notes, bends and the controllers that hold the FM patches) and the DAC recording, and writes
one stream in which every tick is a DAC sample, a register write with its sample, or a rest. `src/player.s80` plays it on the Z80 alone. One tick is six
steps of the YM2612's timer A, 8878 Hz. The 68000 starts it once and never talks to it again: both count the same crystal.

**The bus.** DMA stops the Z80 whenever it wants the cartridge. So the picture is 176 lines high, the 68000 only uses DMA from line 200 to line 20,
and the Z80 only reads the cartridge (into a 4 KB ring) and writes to the PSG between lines 26 and 196. This is all in `src/video.c`: `frame()` asks the
VDP where the beam is before every transfer.

**Pictures.** All made by the Python programs in `tools/art`:

| | |
|---|---|
| the room | a small ray marcher renders it once per lamp (television, moon, hallway, dawn). The tiles never change; light is only palettes |
| the face | horizontal lines displaced by a height map of a head. Wobble is the LFO of the YM2612, line by line, at the chip's own rate |
| waves, rings, circles | drawn by the 68000 while you watch |
| the flight | two scrolling planes, line scroll for the sea; the voice's real pitch is the line that is drawn |

`tools/score.py` measures how loud every voice is and which notes sound. `src/film.c`, `face.inc` and `world.inc` are the scenes, in order at the end of `film.c`.

## Test

    .venv/bin/python tools/exodus.py sum_of_sines.bin build/t --frames 0-17400/60 --stop 17600 --wav 1      # pictures and sound out of ../Exodus
    .venv/bin/python tools/listen.py build/t 1                                                              # against the console recording
    .venv/bin/python tools/drift.py build/t build/song                                                      # against `make DEFS=-DSONG_ONLY ROM=build/song.bin`
    make DEFS=-DBEGIN=190 ROM=build/part.bin                                                                # begins at 3:10, without sound

After building with `DEFS`, `touch src/*.c` before the next plain `make`.

A preview film: record with `--frames 0-20400/2 --wav 1 --scale 1`, then `tools/mix.py DIR` and `swift tools/video.swift DIR out.mp4 2`.
