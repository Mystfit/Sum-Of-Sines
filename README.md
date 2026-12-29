# Sum of Sines: the music video, for Mega Drive

`sum_of_sines.bin` is a 4 MB cartridge without mapper or save memory. It starts by itself, plays for 4:51, stays dark for a moment and
then shows the credits. START in the credits plays it again. NTSC and PAL consoles both work; the song keeps its tempo on both (a PAL crystal is 0.9 % slower).

`sum_of_sines_preview.mp4` is the same ROM recorded in Exodus. What the pictures mean is in [TREATMENT.md](TREATMENT.md).

## Build

You need CMake 3.22 or later, `m68k-elf-gcc` with `m68k-elf-binutils`, a C and C++ compiler for your own computer, Python 3.8 or later, and Java 8
or later (for SGDK's resource compiler). How to get them is described below for each system.

### 1. Get the source

SGDK is a submodule in `third_party/SGDK`, so clone with

    git clone --recurse-submodules <address of this repository>

or, in a clone that was made without it:

    git submodule update --init

### 2. Install the tools

**macOS**, with [Homebrew](https://brew.sh):

    xcode-select --install      # Apple's compiler, if it isn't there yet
    brew bundle                 # everything in the Brewfile

If `JAVA_HOME` already names a Java, `HOMEBREW_BUNDLE_CASK_SKIP=temurin brew bundle` doesn't install another one.

**Linux and other Unix systems.** Homebrew has the cross compiler ready-made for Linux too (x86-64 and ARM), and then `brew bundle` is all you need
besides your distribution's own C++ compiler. Without Homebrew, install the other tools from your distribution and build the cross compiler once:

    # Debian, Ubuntu
    sudo apt install build-essential curl git cmake python3 python3-venv default-jre-headless libgmp-dev libmpfr-dev libmpc-dev zlib1g-dev
    # Fedora
    sudo dnf install gcc gcc-c++ make curl git cmake python3 java-latest-openjdk-headless gmp-devel mpfr-devel libmpc-devel zlib-devel
    # Arch
    sudo pacman -S --needed base-devel curl git cmake python jre-openjdk-headless gmp mpfr libmpc zlib

    tools/toolchain.sh ~/m68k-elf                 # binutils and GCC from source
    export PATH="$HOME/m68k-elf/bin:$PATH"        # also put this line into ~/.profile

On Arch the AUR packages `m68k-elf-binutils` and `m68k-elf-gcc` do as well. A `m68k-linux-gnu-gcc` is a different compiler and won't work.

**Windows**, with [MSYS2](https://www.msys2.org). MSYS2 has no package of `m68k-elf-gcc`, so here too it is built once from source. Install MSYS2,
and Java from a normal Windows terminal:

    winget install EclipseAdoptium.Temurin.25.JRE

Everything else happens in the shell called **MSYS2 UCRT64** (not "MSYS2 MSYS"), in a folder without spaces in its name:

    pacman -Syu                                   # if it closes the window, open it again and repeat
    pacman -S --needed base-devel git curl mingw-w64-ucrt-x86_64-{gcc,cmake,ninja,python,gmp,mpfr,mpc,zlib}

    tools/toolchain.sh ~/m68k-elf                 # binutils and GCC from source; slow on Windows
    echo 'export PATH="$HOME/m68k-elf/bin:$PATH"' >> ~/.bashrc
    source ~/.bashrc

### 3. Build the ROM

    cmake -B build
    cmake --build build --parallel

The result is `sum_of_sines.bin`, in `build/` and copied to the project folder. If the cross compiler isn't on the PATH, add
`-DM68K_PREFIX=/path/to/bin/m68k-elf-` to the first command.

SGDK's library is compiled from the submodule into `build/`; the `libmd.a` that comes with SGDK is not used. GCC 16 needs
`-fno-late-combine-instructions`, because it otherwise turns `*d++ = *s++` copies into writes to the wrong address. CMake adds the flag where the compiler
knows it, and `tools/checkcode.py` stops the build if such an instruction ever comes back.

### Changing the music or the pictures

`gen/` holds the converted song and the rendered pictures, so the ROM builds without this part. To make them again you need Python 3.12 or later and
the packages in `requirements.txt`:

    python3 -m venv .venv
    .venv/bin/pip install -r requirements.txt     # MSYS2: pacman -S mingw-w64-ucrt-x86_64-python-{numpy,scipy,pillow} instead, without the venv
    cmake -B build --fresh                        # finds .venv

    cmake --build build --target song             # after changing music/ or tools/song.py, tools/score.py
    cmake --build build --target art              # after changing tools/art
    cmake --build build                           # and then the ROM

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

These tools drive [Exodus](https://www.exodusemulator.com) in its Mac version, built in `../Exodus` (or `$EXODUS_SOURCE`). They need the `.venv` from above.

    .venv/bin/python tools/exodus.py sum_of_sines.bin build/t --frames 0-17400/60 --stop 17600 --wav 1      # pictures and sound
    .venv/bin/python tools/listen.py build/t 1                                                              # against the console recording

Test versions of the ROM are built in folders of their own and don't touch `sum_of_sines.bin`:

    cmake -B build/part -DROM_DEFS=BEGIN=190 && cmake --build build/part        # begins at 3:10, without sound
    cmake -B build/song -DROM_DEFS=SONG_ONLY && cmake --build build/song        # the music without pictures
    .venv/bin/python tools/drift.py build/t build/s                             # does the music slip? (recordings of the whole film and of SONG_ONLY)

A preview film: record with `--frames 0-20400/2 --wav 1 --scale 1`, then `tools/mix.py DIR` and `swift tools/video.swift DIR out.mp4 2`.
