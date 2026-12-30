# Sum of Sines for the Mega Drive.
#
#   cmake -B build                        looks for the compilers (on Windows: cmake -G Ninja -B build)
#   cmake --build build                   builds build/sum_of_sines.bin and copies it to sum_of_sines.bin
#   cmake --build build --target song     converts the music again    (needs the packages in requirements.txt;
#   cmake --build build --target art      renders the pictures again   the results of both are kept in gen/)
cmake_minimum_required(VERSION 3.22)
if(CMAKE_GENERATOR MATCHES "Visual Studio|NMake")      # what CMake takes on Windows when it isn't told
    message(FATAL_ERROR "${CMAKE_GENERATOR} can't build for the Mega Drive. Delete ${CMAKE_BINARY_DIR} and use Ninja: cmake -G Ninja -B build")
endif()
if(NOT CMAKE_TOOLCHAIN_FILE)
    set(CMAKE_TOOLCHAIN_FILE ${CMAKE_CURRENT_SOURCE_DIR}/cmake/m68k-elf.cmake)
endif()
project(sum_of_sines C ASM)

set(ROM_DEFS "" CACHE STRING "Test switches, separated by semicolons: BEGIN=<second>, SONG_ONLY, TEST_RESTART")

# GCC 16.2 turns "*d++ = *s++" into writes to the wrong address, unless this is given. GCC before 15 doesn't know the flag.
include(CheckCCompilerFlag)
check_c_compiler_flag(-fno-late-combine-instructions HAVE_LATE_COMBINE)
set(NO_LATE_COMBINE $<$<BOOL:${HAVE_LATE_COMBINE}>:-fno-late-combine-instructions>)

# A .venv in this folder is used if there is one. The ROM itself only needs a plain Python.
if(NOT Python3_ROOT_DIR AND EXISTS ${PROJECT_SOURCE_DIR}/.venv)
    set(Python3_ROOT_DIR ${PROJECT_SOURCE_DIR}/.venv)
    set(Python3_FIND_STRATEGY LOCATION)
endif()
find_package(Python3 REQUIRED COMPONENTS Interpreter)

include(cmake/sgdk.cmake)

# ---- the ROM ----

add_library(rom_flags INTERFACE)
target_include_directories(rom_flags INTERFACE src gen)
target_include_directories(rom_flags SYSTEM INTERFACE ${SGDK}/inc ${SGDK}/res)
target_compile_definitions(rom_flags INTERFACE SGDK_GCC ${ROM_DEFS})
target_compile_options(rom_flags INTERFACE -m68000 -Wall -Wextra -Wno-unterminated-string-initialization -Wno-shift-negative-value
    -Wno-main -Wno-unused-parameter -fno-builtin -fms-extensions -ffunction-sections -fdata-sections -fomit-frame-pointer -O2 ${NO_LATE_COMBINE}
    $<$<COMPILE_LANGUAGE:ASM>:-xassembler-with-cpp>
    "$<$<COMPILE_LANGUAGE:ASM>:-Wa,-I${PROJECT_SOURCE_DIR},-I${PROJECT_BINARY_DIR}>")

# The cartridge header, as the 256 bytes that SGDK's sega.s includes
add_library(rom_header OBJECT src/rom_header.c)
target_link_libraries(rom_header PRIVATE rom_flags)
file(MAKE_DIRECTORY ${PROJECT_BINARY_DIR}/out)
add_custom_command(OUTPUT ${PROJECT_BINARY_DIR}/out/rom_header.bin
    COMMAND ${M68K_OBJCOPY} -O binary $<TARGET_OBJECTS:rom_header> ${PROJECT_BINARY_DIR}/out/rom_header.bin
    DEPENDS rom_header $<TARGET_OBJECTS:rom_header> VERBATIM)
set_source_files_properties(${SGDK}/src/boot/sega.s PROPERTIES
    COMPILE_OPTIONS "-Wa,--register-prefix-optional,--bitwise-or" OBJECT_DEPENDS ${PROJECT_BINARY_DIR}/out/rom_header.bin)

# The Z80 program that plays the song
add_custom_command(OUTPUT ${PROJECT_BINARY_DIR}/player.bin
    COMMAND ${SJASM} -q src/player.s80 ${PROJECT_BINARY_DIR}/player.bin ${PROJECT_BINARY_DIR}/player.lst
    DEPENDS src/player.s80 host_tools ${SJASM}
    WORKING_DIRECTORY ${PROJECT_SOURCE_DIR} COMMENT "Assembling player.s80" VERBATIM)
set_source_files_properties(src/data.s PROPERTIES OBJECT_DEPENDS "${PROJECT_SOURCE_DIR}/gen/song.bin;${PROJECT_BINARY_DIR}/player.bin")

set(art)
foreach(name rooms faces world score tables)
    set_source_files_properties(gen/${name}.s PROPERTIES OBJECT_DEPENDS ${PROJECT_SOURCE_DIR}/gen/${name}.bin)
    list(APPEND art gen/${name}.s)
endforeach()

set(code src/canvas.c src/film.c src/main.c src/video.c)
add_executable(rom ${SGDK}/src/boot/sega.s src/data.s ${art} ${code})     # sega.s first: it holds the vectors at address 0
set_target_properties(rom PROPERTIES OUTPUT_NAME rom SUFFIX .elf LINK_DEPENDS ${SGDK}/md.ld)
target_link_libraries(rom PRIVATE rom_flags md gcc)
target_link_options(rom PRIVATE -m68000 -n -T ${SGDK}/md.ld -nostdlib -Wl,--gc-sections -Wl,-Map=${PROJECT_BINARY_DIR}/rom.map)

set(ROM ${PROJECT_BINARY_DIR}/sum_of_sines.bin)
set(copy)
if(NOT ROM_DEFS)
    set(copy COMMAND ${CMAKE_COMMAND} -E copy ${ROM} ${PROJECT_SOURCE_DIR}/sum_of_sines.bin)
endif()
add_custom_command(OUTPUT ${ROM}
    COMMAND ${Python3_EXECUTABLE} tools/checkcode.py ${M68K_OBJDUMP} $<TARGET_FILE:rom>
    COMMAND ${M68K_OBJCOPY} -O binary $<TARGET_FILE:rom> ${ROM}
    COMMAND ${Python3_EXECUTABLE} tools/finish.py ${ROM}
    ${copy}
    DEPENDS rom tools/checkcode.py tools/finish.py
    WORKING_DIRECTORY ${PROJECT_SOURCE_DIR} COMMENT "Finishing sum_of_sines.bin" VERBATIM)
add_custom_target(cartridge ALL DEPENDS ${ROM})

# ---- music and pictures, only when asked for ----

add_custom_target(song
    COMMAND ${Python3_EXECUTABLE} tools/song.py
    COMMAND ${Python3_EXECUTABLE} tools/score.py
    WORKING_DIRECTORY ${PROJECT_SOURCE_DIR} USES_TERMINAL VERBATIM)
add_custom_target(art                                                     # build/cache keeps the slow parts
    COMMAND ${CMAKE_COMMAND} -E make_directory build/cache
    COMMAND ${Python3_EXECUTABLE} tools/art/make_room.py
    COMMAND ${Python3_EXECUTABLE} tools/art/make_world.py
    COMMAND ${Python3_EXECUTABLE} tools/art/make_face.py
    WORKING_DIRECTORY ${PROJECT_SOURCE_DIR} USES_TERMINAL VERBATIM)
