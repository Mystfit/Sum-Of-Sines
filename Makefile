# Sum of Sines for the Mega Drive.
#   make                  builds sum_of_sines.bin
#   tools/build_art.sh    renders the pictures again (the results are kept in gen/)
SGDK := third_party/SGDK
PY   := .venv/bin/python
CC   := m68k-elf-gcc
FLAGS := -DSGDK_GCC -m68000 -Wall -Wextra -Wno-unterminated-string-initialization -Wno-shift-negative-value -Wno-main -Wno-unused-parameter -fno-builtin -fms-extensions \
         -ffunction-sections -fdata-sections -fomit-frame-pointer -O2 -fno-late-combine-instructions -Isrc -Igen -Ibuild -isystem $(SGDK)/inc -isystem $(SGDK)/res $(DEFS)
SRC  := $(filter-out src/rom_header.c,$(wildcard src/*.c))
OBJ  := $(SRC:src/%.c=build/%.o)
ROM  := build/sum_of_sines.bin

all: $(ROM)

third_party/SGDK/lib/libmd.a:
	$(MAKE) -C $(SGDK) -f makelib.gen release EXTRA_FLAGS=-fno-late-combine-instructions PATH=$(CURDIR)/tools/bin:$(PATH)

gen/song.bin: tools/song.py music/sum_of_sines.mid music/sum_of_sines_dac.wav
	$(PY) tools/song.py
gen/player.bin: src/player.s80
	tools/bin/sjasm $< $@ gen/player.lst | grep -v "^Pass\|SjASM"; test -s $@

build/%.o: src/%.c $(wildcard src/*.h src/*.inc gen/*.h)
	@mkdir -p build
	$(CC) $(FLAGS) -c $< -o $@
build/art_%.o: gen/%.s gen/%.bin
	$(CC) -x assembler-with-cpp $(FLAGS) -c $< -o $@
build/data.o: src/data.s gen/song.bin gen/player.bin 
	$(CC) -x assembler-with-cpp $(FLAGS) -c $< -o $@
build/asm.o: src/asm.s
	$(CC) -x assembler-with-cpp -Wa,--register-prefix-optional,--bitwise-or $(FLAGS) -c $< -o $@
build/sega.o: src/rom_header.c
	@mkdir -p build/out
	$(CC) $(FLAGS) -c $< -o build/rom_header.o
	m68k-elf-objcopy -O binary build/rom_header.o build/out/rom_header.bin
	$(CC) -x assembler-with-cpp -Wa,--register-prefix-optional,--bitwise-or,-Ibuild $(FLAGS) -c $(SGDK)/src/boot/sega.s -o $@

ART := rooms faces world score tables
$(ROM): build/sega.o build/data.o $(ART:%=build/art_%.o) third_party/SGDK/lib/libmd.a $(patsubst src/%.s,build/%.o,$(wildcard src/asm.s)) $(OBJ)
	$(CC) -m68000 -n -T $(SGDK)/md.ld -nostdlib $(filter-out %.a,$^) $(SGDK)/lib/libmd.a -lgcc -o build/rom.elf -Wl,--gc-sections -Wl,-Map=build/rom.map
	@tools/checkcode.sh $(OBJ) $(SGDK)/lib/libmd.a
	m68k-elf-objcopy -O binary build/rom.elf $@
	$(PY) tools/finish.py $@
	@test -n "$(DEFS)" || cp $@ sum_of_sines.bin

clean:
	rm -rf build
.PHONY: all clean
.SECONDARY:
