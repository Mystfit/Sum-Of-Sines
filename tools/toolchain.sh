#!/bin/sh
# Builds m68k-elf-binutils and m68k-elf-gcc from source, for systems that have no package of them (Windows with MSYS2, Debian, Fedora...).
#
#   tools/toolchain.sh [FOLDER]         installs into FOLDER, normally ~/m68k-elf; its bin folder then has to be on the PATH
#
# Only what a Mega Drive needs: C for the 68000. What has to be installed before is in README.md.
# Further options for GCC's configure can be given in GCC_OPTIONS, the number of parallel jobs in JOBS.
set -e
BINUTILS=2.47 BINUTILS_SHA=154ab23b60070e8f27013c22977f1129425d67d1e8acd6e13010e617811e4cff
GCC=16.2.0    GCC_SHA=e6738e29597f733270731aa90600f37ffdc045079dfc27ec7e8192cc81085c3e
GNU=${GNU_MIRROR:-https://ftp.gnu.org/gnu}

mkdir -p "${1:-$HOME/m68k-elf}"
prefix=$(cd "${1:-$HOME/m68k-elf}" && pwd)
work=$(cd "$(dirname "$0")/.." && pwd)/build/toolchain
jobs=${JOBS:-$(nproc 2>/dev/null || sysctl -n hw.ncpu)}
host=${MINGW_CHOST:+--build=$MINGW_CHOST}       # MSYS2 says here which Windows compiler it uses
if [ -n "$MSYSTEM" ] && [ -z "$MINGW_CHOST" ]; then
    echo "This is MSYS2's \"MSYS\" shell. Please open the \"UCRT64\" one and start again."; exit 1
fi
mkdir -p "$work"; cd "$work"

fetch() {   # address, checksum
    file=$(basename "$1")
    [ -f "$file" ] || { echo "Downloading $file"; curl -fL --retry 3 -o "$file.part" "$1"; mv "$file.part" "$file"; }
    if command -v sha256sum >/dev/null; then sum=$(sha256sum "$file"); else sum=$(shasum -a 256 "$file"); fi
    [ "${sum%% *}" = "$2" ] || { echo "$file is damaged: delete $work/$file and start again"; exit 1; }
    [ -d "${file%.tar.xz}" ] || { echo "Unpacking $file"; mkdir -p unpack; tar -xf "$file" -C unpack; mv "unpack/${file%.tar.xz}" .; }
}
step() {    # log file, command...
    log=$1; shift
    "$@" > "$log" 2>&1 || { tail -30 "$log"; echo "That failed. All of it is in $work/$log"; exit 1; }
}

fetch "$GNU/binutils/binutils-$BINUTILS.tar.xz" $BINUTILS_SHA
fetch "$GNU/gcc/gcc-$GCC/gcc-$GCC.tar.xz" $GCC_SHA
# No manuals. This has to be given to make: configure replaces a MAKEINFO that isn't the real one by a script that fails.
make="make MAKEINFO=true"
PATH="$prefix/bin:$PATH"

echo "Building binutils $BINUTILS"
rm -rf build-binutils; mkdir build-binutils
step binutils.log sh -c "cd build-binutils && ../binutils-$BINUTILS/configure $host --target=m68k-elf --prefix='$prefix' \
    --with-cpu=m68000 --disable-multilib --disable-nls --disable-werror --disable-gdb --enable-plugins && $make -j$jobs && $make install"

echo "Building gcc $GCC, this takes a while"
rm -rf build-gcc; mkdir build-gcc
step gcc.log sh -c "cd build-gcc && ../gcc-$GCC/configure $host --target=m68k-elf --prefix='$prefix' \
    --with-cpu=m68000 --disable-multilib --enable-languages=c,lto --enable-lto --without-headers --with-newlib --with-gnu-as --with-gnu-ld \
    --disable-nls --disable-shared --disable-threads --disable-libssp --disable-libquadmath --disable-libgomp --disable-libatomic \
    --disable-libcc1 --without-isl --without-zstd --with-system-zlib $GCC_OPTIONS \
    && $make -j$jobs all-gcc all-target-libgcc && $make install-strip-gcc install-target-libgcc"

rm -rf build-binutils build-gcc
"$prefix/bin/m68k-elf-gcc" --version | head -1
echo "Done. Put this folder on the PATH: $prefix/bin"
